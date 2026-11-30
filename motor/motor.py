#!/usr/bin/env python3
"""Motor de vídeos interactivos de @elotrolado.ia.

Uso:
  python3 motor/motor.py guiones/X.json voz.mp3 salida.mp4
  python3 motor/motor.py guiones/X.json voz.mp3 salida.mp4 --muestras 1.0,5.2   (solo PNG de prueba)

Guion JSON: lista de "escenas". Cada escena tiene "tipo", "voz" (texto que dice Marcos,
con etiquetas [whispers] etc.) y "subtitulo". Las voces de todas las escenas se unen con
" [pause] " para generar UN solo audio en ElevenLabs (ver texto_voz()). Los tiempos de cada
escena se sacan de los silencios del audio.

Tipos: espalda, cara, monitor (contenido: silueta | cara_verde | caras | vacio), registro,
pasillo, eleccion, continuara.
"""
import json, math, os, random, re, subprocess, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, S, FPS = 720, 1280, 2, 30
FB = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FX = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
FK = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
_fc = {}
def F(path, size):
    k = (path, size)
    if k not in _fc: _fc[k] = ImageFont.truetype(path, int(size*S))
    return _fc[k]
def P(v): return int(v*S)
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(x): x = clamp(x); return 0.5-0.5*math.cos(math.pi*x)
def lerp(a, b, t): return a+(b-a)*t
def mix(c1, c2, t): return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))

SKIN, SKIN_D = (242, 196, 155), (214, 158, 118)
HAIR, NAVY, ORANGE = (58, 44, 76), (44, 50, 82), (204, 136, 48)
PHONE, IRIS = (22, 26, 38), (64, 140, 140)
GREEN_TXT = (150, 225, 170)
GPAL = ((140, 210, 150), (95, 160, 110), (40, 70, 50), (30, 60, 40), (70, 120, 80), (15, 35, 22), (40, 90, 60))
PILLC = {"verde": (120, 220, 170), "naranja": (245, 175, 70), "azul": (130, 190, 240), "rojo": (235, 80, 80)}
A_COL, B_COL = (245, 175, 70), (140, 190, 240)

random.seed(4)
STARS = [(random.random()*W, random.random()*H, random.random()) for _ in range(70)]

# ---------- fondos precalculados ----------
_cache = {}
def _grad(tint):
    img = Image.new("RGB", (P(W), P(H)))
    d = ImageDraw.Draw(img)
    for y in range(0, P(H), 4):
        k = y/P(H)
        c = mix((16, 24, 36), (6, 8, 13), k)
        if tint: c = mix(c, (90, 8, 16), 0.55*(0.4+0.6*k))
        d.rectangle([0, y, P(W), y+4], fill=c)
    return img
def _vmask():
    v = Image.new("L", (P(W)//4, P(H)//4), 0)
    ImageDraw.Draw(v).ellipse([-P(50), -P(38), P(W+200)//4, P(H+150)//4], fill=255)
    v = v.filter(ImageFilter.GaussianBlur(P(30)))
    return v.resize((P(W), P(H)), Image.BILINEAR)
def cached(name):
    if name not in _cache:
        _cache[name] = {"bg": lambda: _grad(False), "bgr": lambda: _grad(True), "vig": _vmask,
                        "blk": lambda: Image.new("RGB", (P(W), P(H)), (0, 0, 0))}[name]()
    return _cache[name]

def background(t, red=0.0):
    img = cached("bg").copy()
    if red > 0: img = Image.blend(img, cached("bgr"), clamp(red))
    d = ImageDraw.Draw(img)
    for x, y, b in STARS:
        a = 0.25+0.35*(0.5+0.5*math.sin(t*1.5+b*20))
        c = mix((16, 24, 36), (120, 140, 170), a*b)
        r = P(1.2)
        d.ellipse([P(x)-r, P(y)-r, P(x)+r, P(y)+r], fill=c)
    return img

def vignette(img): return Image.composite(img, cached("blk"), cached("vig"))

def pill(d, cx, y, text, col, size=22, fill=(10, 14, 20), a=1.0):
    f = F(FB, size)
    tw = d.textlength(text, font=f)
    pw, ph = tw+P(36), P(size*1.75)
    x0 = P(cx)-pw/2
    colA = mix(fill, col, a)
    d.rounded_rectangle([x0, P(y), x0+pw, P(y)+ph], radius=ph/2, fill=fill, outline=colA, width=P(2.5))
    d.text((P(cx), P(y)+ph/2), text, font=f, fill=colA, anchor="mm")

def pills(d, sc, lt):
    for i, (txt, col) in enumerate(sc.get("pills", [])):
        pill(d, 360, 60+52*i, txt, PILLC.get(col, col), a=ease((lt-0.1*i)/0.3))

def subtitle(img, text, s0, s1, t, y=880):
    if not text: return
    words = text.split()
    d = ImageDraw.Draw(img)
    f = F(FB, 46)
    n = len(words)
    # peso por longitud de palabra para que el avance siga el ritmo de la voz
    wts = [len(w)+2 for w in words]; tot = sum(wts)
    k = clamp((t-s0)/max(0.01, (s1-s0)))*tot
    lines, cur = [], []
    for w in words:
        if d.textlength(" ".join(cur+[w]), font=f) > P(W-110) and cur: lines.append(cur); cur = [w]
        else: cur.append(w)
    lines.append(cur)
    yy = P(y); idx = 0; acc = 0
    sp = d.textlength(" ", font=f)
    for ln in lines:
        lw = sum(d.textlength(w, font=f) for w in ln)+sp*(len(ln)-1)
        x = P(W)/2-lw/2
        for w in ln:
            a = clamp((k-acc)/wts[idx]*1.5)
            col = mix((70, 76, 88), (255, 255, 255), a)
            d.text((x+P(2), yy+P(3)), w, font=f, fill=(0, 0, 0))
            d.text((x, yy), w, font=f, fill=col)
            x += d.textlength(w, font=f)+sp
            acc += wts[idx]; idx += 1
        yy += P(60)

# ---------- personajes y decorados ----------
def man_back(d, cx, by, sc=1.0):
    def p(v): return P(v*sc)
    d.rounded_rectangle([P(cx)-p(95), P(by)-p(70), P(cx)+p(95), P(by)+p(120)], radius=p(70), fill=NAVY)
    d.rectangle([P(cx)-p(92), P(by)-p(5), P(cx)+p(92), P(by)+p(8)], fill=ORANGE)
    d.rectangle([P(cx)-p(14), P(by)-p(100), P(cx)+p(14), P(by)-p(62)], fill=SKIN_D)
    d.ellipse([P(cx)-p(62), P(by)-p(160), P(cx)-p(40), P(by)-p(128)], fill=SKIN_D)
    d.ellipse([P(cx)+p(40), P(by)-p(160), P(cx)+p(62), P(by)-p(128)], fill=SKIN_D)
    d.ellipse([P(cx)-p(52), P(by)-p(210), P(cx)+p(52), P(by)-p(92)], fill=(34, 28, 44))

def light_cone(img, cx, top, bot, a):
    lay = Image.new("RGBA", (P(W)//2, P(H)//2), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    for i in range(30):
        k = i/30
        y0 = lerp(P(top), P(bot), k)/2; y1 = lerp(P(top), P(bot), k+1/30)/2
        hw = lerp(P(60), P(190), k)/2
        ld.rectangle([P(cx)/2-hw, y0, P(cx)/2+hw, y1], fill=(255, 190, 90, int(a*70*(1-k*0.6))))
    lay = lay.filter(ImageFilter.GaussianBlur(P(5))).resize(img.size, Image.BILINEAR)
    img.paste(lay, (0, 0), lay)
    d = ImageDraw.Draw(img)
    d.polygon([(P(cx-80), P(top)), (P(cx+80), P(top)-P(30)), (P(cx+86), P(top)-P(18)), (P(cx-74), P(top)+P(12))], fill=(120, 130, 150))
    for side in (-28, 28):
        d.line([P(cx+side), P(top), P(cx+side), P(bot-120)], fill=(70, 80, 100), width=P(5))
    for y in range(int(top)+30, int(bot)-120, 42):
        d.line([P(cx-28), P(y), P(cx+28), P(y)], fill=(70, 80, 100), width=P(4))

def face(img, cx, cy, sc, t, talk=False, mood="preocupado", pal=None, scan=False):
    d = ImageDraw.Draw(img)
    def p(v): return P(v*sc)
    skin, skin_d, hair, navy, orange, phone, iris = pal or (SKIN, SKIN_D, HAIR, NAVY, ORANGE, PHONE, IRIS)
    X, Y = P(cx), P(cy)
    d.rounded_rectangle([X-p(260), Y+p(170), X+p(260), Y+p(900)], radius=p(160), fill=navy)
    d.rectangle([X-p(260), Y+p(430), X+p(260), Y+p(470)], fill=orange)
    d.rectangle([X-p(45), Y+p(110), X+p(45), Y+p(200)], fill=skin_d)
    d.arc([X-p(205), Y-p(250), X+p(205), Y+p(150)], 190, 350, fill=phone, width=p(26))
    d.ellipse([X-p(170), Y-p(185), X+p(170), Y+p(190)], fill=skin_d)
    d.ellipse([X-p(165), Y-p(185), X+p(165), Y+p(165)], fill=skin)
    d.chord([X-p(172), Y-p(200), X+p(172), Y+p(40)], 180, 360, fill=hair)
    for hx in (-60, -10, 40):
        d.ellipse([X+p(hx-28), Y-p(225), X+p(hx+28), Y-p(170)], fill=hair)
    d.arc([X-p(120), Y-p(175), X+p(120), Y-p(40)], 205, 335, fill=mix(hair, (255, 255, 255), 0.18), width=p(8))
    for s in (-1, 1):
        d.ellipse([X+s*p(170)-p(48), Y-p(55), X+s*p(170)+p(48), Y+p(95)], fill=phone)
        d.ellipse([X+s*p(170)-p(30), Y-p(35), X+s*p(170)+p(30), Y+p(75)], fill=mix(phone, (255, 255, 255), 0.06))
    for s in (-1, 1):
        d.ellipse([X+s*p(85)-p(36), Y+p(40), X+s*p(85)+p(36), Y+p(72)], fill=mix(skin, (230, 120, 120), 0.45))
    blink = (t % 3.3) < 0.11 and mood != "susto"
    wide = 1.22 if mood == "susto" else 1.0
    for s in (-1, 1):
        ex, ey = X+s*p(62), Y-p(5)
        r = p(36)*wide
        if blink:
            d.line([ex-r, ey, ex+r, ey], fill=(30, 20, 20), width=p(5))
        else:
            d.ellipse([ex-r, ey-r*0.92, ex+r, ey+r*0.92], fill=(250, 250, 250), outline=(40, 30, 30), width=p(3))
            ir = r*(0.46 if mood == "susto" else 0.58)
            lx = p(4)*math.sin(t*0.7) if mood != "susto" else p(2)*math.sin(t*30)
            d.ellipse([ex-ir+lx, ey-ir, ex+ir+lx, ey+ir], fill=iris)
            d.ellipse([ex-ir*0.5+lx, ey-ir*0.5, ex+ir*0.5+lx, ey+ir*0.5], fill=(15, 20, 25))
            d.ellipse([ex-ir*0.15+lx+p(6), ey-ir*0.65, ex+ir*0.35+lx+p(6), ey-ir*0.15], fill=(255, 255, 255))
            d.arc([ex-r, ey-r*0.92, ex+r, ey+r*0.92], 200, 340, fill=(40, 30, 30), width=p(6))
        lift = p(14) if mood == "susto" else 0
        ys = (p(6), -p(8)) if s < 0 else (-p(8), p(6))
        d.line([ex-p(42), Y-p(68)+ys[0]-lift, ex+p(42), Y-p(68)+ys[1]-lift], fill=(40, 30, 40), width=p(8))
    d.arc([X-p(10), Y+p(20), X+p(14), Y+p(62)], 120, 260, fill=skin_d, width=p(5))
    m = (0.35+0.65*abs(math.sin(t*13))) if talk else 0.35
    if mood == "susto": m = max(m, 0.85)
    d.ellipse([X-p(16), Y+p(95)-p(14)*m, X+p(16), Y+p(95)+p(14)*m], fill=(70, 20, 30))
    if scan:
        for yy in range(Y-p(260), Y+p(520), p(6)):
            d.line([X-p(300), yy, X+p(300), yy], fill=mix(skin_d, (0, 0, 0), 0.5), width=1)

def shadow_fig(scr, cx, cy, a, sc=1.0, eyes=True):
    lay = Image.new("RGBA", scr.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    al = int(255*clamp(a))
    ld.ellipse([P(cx-48*sc), P(cy-150*sc), P(cx+48*sc), P(cy-50*sc)], fill=(3, 8, 5, al))
    ld.rounded_rectangle([P(cx-95*sc), P(cy-50*sc), P(cx+95*sc), P(cy+160*sc)], radius=P(60*sc), fill=(3, 8, 5, al))
    if eyes:
        for s in (-1, 1):
            ld.ellipse([P(cx+s*18*sc-7*sc), P(cy-110*sc), P(cx+s*18*sc+7*sc), P(cy-100*sc)], fill=(230, 240, 230, int(al*0.9)))
    scr.paste(lay, (0, 0), lay)

# ---------- monitor ----------
MX, MY, MW, MH = 60, 150, 600, 680
def monitor_begin(w, h):
    scr = Image.new("RGB", (P(w), P(h)))
    sd = ImageDraw.Draw(scr)
    for yy in range(0, P(h), 4):
        k = abs(yy/P(h)-0.45)
        sd.rectangle([0, yy, P(w), yy+4], fill=mix((26, 52, 34), (8, 18, 12), k*1.6))
    return scr

def monitor_end(img, scr, label, stamp, t, noise=0.0, red=0.0, x=MX, y=MY, w=MW, h=MH):
    d = ImageDraw.Draw(img)
    border = mix((44, 54, 66), (200, 40, 50), red)
    d.rounded_rectangle([P(x)-P(8), P(y)-P(8), P(x+w)+P(8), P(y+h)+P(8)], radius=P(22), fill=(12, 16, 22), outline=border, width=P(3))
    sd = ImageDraw.Draw(scr)
    if noise > 0:
        rnd = random.Random(int(t*30))
        for _ in range(int(900*noise)):
            px, py = rnd.random()*P(w), rnd.random()*P(h)
            g = rnd.randint(60, 200)
            sd.rectangle([px, py, px+P(2), py+P(2)], fill=(g//3, g, g//2))
    for yy in range(0, P(h), P(4)):
        sd.line([0, yy, P(w), yy], fill=(0, 0, 0), width=1)
    rb = int(t*25*S) % P(h)
    sd.rectangle([0, rb, P(w), rb+P(18)], fill=(30, 60, 42))
    mask = Image.new("L", scr.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, P(w), P(h)], radius=P(16), fill=255)
    img.paste(scr, (P(x), P(y)), mask)
    d = ImageDraw.Draw(img)
    d.text((P(x+22), P(y+24)), label, font=F(FB, 16), fill=GREEN_TXT, anchor="lm")
    if int(t*2) % 2 == 0:
        d.text((P(x+w-40), P(y+24)), "REC", font=F(FB, 16), fill=(230, 70, 70), anchor="rm")
        d.ellipse([P(x+w-32), P(y+18), P(x+w-20), P(y+30)], fill=(230, 60, 60))
    d.text((P(x+22), P(y+h-22)), stamp, font=F(FB, 14), fill=(110, 150, 120), anchor="lm")

# ---------- escenas ----------
def esc_espalda(sc, t, lt, dur):
    img = background(t, 0.5*ease(lt/0.6) if sc.get("tension") else 0)
    light_cone(img, 360, 170, 1000, 0.85+0.15*math.sin(t*9)*(lt % 2.3 < 0.2))
    d = ImageDraw.Draw(img)
    man_back(d, 360, 1235, 1.15)
    pills(d, sc, lt)
    return img, 1+0.05*ease(lt/dur)

def esc_cara(sc, t, lt, dur, speaking):
    tens = sc.get("tension")
    img = background(t, 0.55*ease(lt/0.6) if tens else 0)
    sh = P(3)*math.sin(t*40) if sc.get("animo") == "susto" and lt < 0.6 else 0
    face(img, 360+sh/S, 545, 1.45, t, talk=speaking and sc.get("habla", False) or (tens and speaking), mood=sc.get("animo", "preocupado"))
    d = ImageDraw.Draw(img)
    pills(d, sc, lt)
    return img, 1+(0.07 if sc.get("animo") == "susto" else 0.03)*ease(lt/dur)

def esc_monitor(sc, t, lt, dur, speaking):
    tens = sc.get("tension")
    red = (0.5+0.5*math.sin(lt*6)) if tens and lt > 0.3 else 0
    img = background(t, 0.55*ease(lt/0.5) if tens else 0)
    scr = monitor_begin(MW, MH)
    c = sc.get("contenido", "vacio")
    noise = 0.5-0.4*ease(lt/1.5)
    if c == "silueta":
        shadow_fig(scr, 300, 420, ease((lt-0.2)/1.2))
    elif c == "cara_verde":
        face(scr, 300, 330, 0.85, t+1.3, talk=speaking, mood="preocupado", pal=GPAL, scan=True)
        noise = 0.9 if (lt % 2.7) < 0.08 else 0.1
    elif c == "caras":
        sd = ImageDraw.Draw(scr)
        n = 3
        for i in range(n):
            fx = 115+185*i
            face(scr, fx, 360, 0.42, t+i*0.9, mood="preocupado", pal=GPAL, scan=True)
        sd.rectangle([0, P(520), P(MW), P(560)], fill=(20, 44, 28))
        sd.line([0, P(520), P(MW), P(520)], fill=(70, 130, 90), width=P(3))
        for i in range(n):
            fx = 115+185*i
            shadow_fig(scr, fx+90, 470, 0.0)
        noise = 0.9 if (lt % 2.1) < 0.07 else 0.12
    if sc.get("texto_pantalla") and lt > 0.5:
        ImageDraw.Draw(scr).text((P(MW/2), P(MH-90)), sc["texto_pantalla"], font=F(FX, 30), fill=GREEN_TXT, anchor="mm")
    monitor_end(img, scr, sc.get("etiqueta", "CAM 01"), sc.get("sello", ""), t, noise, red)
    d = ImageDraw.Draw(img)
    pills(d, sc, lt)
    return img, 1+0.06*ease(lt/dur)

def esc_registro(sc, t, lt, dur):
    img = background(t)
    scr = monitor_begin(MW, MH)
    sd = ImageDraw.Draw(scr)
    rows = sc.get("filas", [])
    for i, (lab, val, col) in enumerate(rows):
        y0 = 70+i*112
        a = ease((lt-0.25-i*0.45)/0.3)
        if a <= 0: continue
        sd.rounded_rectangle([P(30), P(y0), P(MW-30), P(y0+84)], radius=P(8), fill=(14, 30, 20), outline=mix((14, 30, 20), (60, 110, 75), a), width=P(2))
        sd.text((P(56), P(y0+42)), lab, font=F(FB, 26), fill=mix((14, 30, 20), (120, 190, 140), a), anchor="lm")
        vc = (240, 80, 80) if col == "rojo" else (150, 235, 170)
        blinkv = col == "rojo" and int(t*3) % 2 == 0
        sd.text((P(MW-56), P(y0+42)), val, font=F(FX, 34), fill=mix((14, 30, 20), vc if not blinkv else mix(vc, (255, 255, 255), 0.3), a), anchor="rm")
    monitor_end(img, scr, sc.get("etiqueta", "REGISTRO"), sc.get("sello", ""), t, 0.08, 0)
    return img, 1+0.04*ease(lt/dur)

def esc_pasillo(sc, t, lt, dur):
    tens = sc.get("tension")
    img = background(t, 0.6*ease(lt/0.5) if tens else 0)
    d = ImageDraw.Draw(img)
    vx, vy = 360, 560
    bx0, bx1, by0, by1 = 280, 440, 450, 700
    wallL, wallR = (26, 34, 52), (22, 29, 45)
    if tens: wallL, wallR = mix(wallL, (90, 15, 20), 0.5), mix(wallR, (90, 15, 20), 0.5)
    d.polygon([(0, 0), (P(bx0), P(by0)), (P(bx0), P(by1)), (0, P(1280))], fill=wallL)
    d.polygon([(P(720), 0), (P(bx1), P(by0)), (P(bx1), P(by1)), (P(720), P(1280))], fill=wallR)
    d.polygon([(0, P(1280)), (P(bx0), P(by1)), (P(bx1), P(by1)), (P(720), P(1280))], fill=(11, 14, 21))
    d.polygon([(0, 0), (P(bx0), P(by0)), (P(bx1), P(by0)), (P(720), 0)], fill=(9, 12, 18))
    d.rectangle([P(bx0), P(by0), P(bx1), P(by1)], fill=(16, 21, 33))
    # puerta del fondo y cartel 13
    d.rectangle([P(330), P(560), P(390), P(700)], fill=(8, 10, 15), outline=(50, 60, 82), width=P(3))
    d.rounded_rectangle([P(330), P(495), P(390), P(540)], radius=P(6), fill=(12, 16, 22), outline=(120, 220, 170), width=P(2))
    d.text((P(360), P(518)), "13", font=F(FX, 26), fill=(120, 220, 170) if int(t*4) % 9 else (40, 70, 55), anchor="mm")
    # puertas laterales con luz cálida
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    for side in (-1, 1):
        for k in (0.18, 0.5):
            def wp(u, v):  # u: 0 borde, 1 fondo; v: 0 suelo, 1 techo
                xe = 0 if side < 0 else 720
                xb = bx0 if side < 0 else bx1
                x = lerp(xe, xb, u)
                yt = lerp(0, by0, u); yb = lerp(1280, by1, u)
                return (P(x), P(lerp(yb, yt, v)))
            u0, u1 = k, k+0.14
            door = [wp(u0, 0), wp(u1, 0), wp(u1, 0.62), wp(u0, 0.62)]
            flick = 0.85+0.15*math.sin(t*7+k*10+side)
            d.polygon(door, fill=(70, 52, 30) if not tens else (90, 30, 25))
            inner = [wp(u0+0.02, 0), wp(u1-0.01, 0), wp(u1-0.01, 0.58), wp(u0+0.02, 0.58)]
            d.polygon(inner, fill=mix((40, 30, 20), (255, 190, 100), 0.7*flick))
            spill = [wp(u0, 0), wp(u1, 0), (P(360+side*30), P(1280)), (P(360+side*200), P(1280))]
            ld.polygon(spill, fill=(255, 180, 90, int(28*flick)))
            if k < 0.3: continue  # figura sentada solo en las puertas del fondo
            mx_ = (inner[0][0]+inner[1][0])/2; my_ = inner[0][1]-(inner[0][1]-inner[3][1])*0.5
            hs = abs(inner[0][1]-inner[3][1])*0.09
            d.ellipse([mx_-hs, my_-hs, mx_+hs, my_+hs], fill=(20, 14, 12))
            d.rounded_rectangle([mx_-hs*1.5, my_+hs*0.9, mx_+hs*1.5, my_+hs*3.0], radius=hs, fill=(20, 14, 12))
    lay = lay.filter(ImageFilter.GaussianBlur(P(8)))
    img.paste(lay, (0, 0), lay)
    d = ImageDraw.Draw(img)
    for i, k in enumerate((0.38, 0.6, 0.82)):
        yy = lerp(0, by0, k); hw = lerp(120, 30, k)
        on = not (tens and int(t*8+i) % 3 == 0)
        d.rounded_rectangle([P(360-hw), P(yy+6), P(360+hw), P(yy+6+lerp(14, 5, k))], radius=P(4), fill=(230, 235, 210) if on else (50, 55, 60))
    man_back(d, 360, 1245, 1.05)
    pills(d, sc, lt)
    zoom = 0.1 if sc.get("avance") else 0.05
    return img, 1+zoom*ease(lt/dur)

def icon(d, kind, cx, cy, col, t):
    if kind == "trampilla":
        d.rounded_rectangle([P(cx-62), P(cy-38), P(cx+62), P(cy+38)], radius=P(6), fill=(66, 76, 96), outline=(20, 24, 32), width=P(4))
        d.rounded_rectangle([P(cx-16), P(cy-4), P(cx+16), P(cy+4)], radius=P(2), fill=(170, 180, 195))
    elif kind == "radio":
        d.rounded_rectangle([P(cx-64), P(cy-36), P(cx+64), P(cy+42)], radius=P(10), fill=(66, 76, 96), outline=(20, 24, 32), width=P(4))
        d.ellipse([P(cx-50), P(cy-22), P(cx-6), P(cy+22)], fill=(30, 36, 48))
        for i in range(3):
            d.line([P(cx+8), P(cy-14+i*12), P(cx+50), P(cy-14+i*12)], fill=(150, 160, 180), width=P(3))
        d.line([P(cx+40), P(cy-36), P(cx+60), P(cy-80)], fill=(150, 160, 180), width=P(4))
        if int(t*3) % 2: d.ellipse([P(cx+42), P(cy+24), P(cx+52), P(cy+34)], fill=(230, 70, 70))
    elif kind == "puerta":
        d.rectangle([P(cx-50), P(cy-70), P(cx+50), P(cy+60)], fill=(66, 76, 96), outline=(20, 24, 32), width=P(4))
        g = 6+10*abs(math.sin(t*2))
        d.rectangle([P(cx-g), P(cy-66), P(cx+g), P(cy+56)], fill=(255, 205, 120))
    elif kind == "silla":
        d.rectangle([P(cx-40), P(cy), P(cx+40), P(cy+12)], fill=(120, 90, 60))
        d.rectangle([P(cx+28), P(cy-70), P(cx+40), P(cy)], fill=(120, 90, 60))
        for x in (cx-36, cx+30):
            d.rectangle([P(x), P(cy+12), P(x+8), P(cy+60)], fill=(100, 74, 50))
    else:
        for i in range(16):
            a0 = i*22.5+t*20
            d.arc([P(cx-42), P(cy-42), P(cx+42), P(cy+42)], a0, a0+12, fill=col, width=P(3))
        d.text((P(cx), P(cy)), "?", font=F(FX, 40), fill=col, anchor="mm")

def esc_eleccion(sc, t, lt, dur):
    img = background(t)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    pulse = 0.5+0.5*math.sin(t*3)
    ld.rectangle([0, 0, P(360), P(1280)], fill=(245, 160, 60, int(14+10*pulse)))
    ld.rectangle([P(360), 0, P(720), P(1280)], fill=(90, 150, 240, int(14+10*(1-pulse))))
    img.paste(lay, (0, 0), lay)
    d = ImageDraw.Draw(img)
    d.line([P(360), P(130), P(360), P(1280)], fill=(200, 205, 215), width=P(2))
    pill(d, 360, 70, sc.get("pregunta", "¿QUÉ HACES?"), (235, 235, 240), a=ease(lt/0.3))
    for side, key, col, cx in ((0, "A", A_COL, 180), (1, "B", B_COL, 540)):
        a = ease((lt-0.2-side*0.35)/0.35)
        if a <= 0: continue
        o = sc[key]
        r = 46*(0.6+0.4*a)
        cy = 225
        d.ellipse([P(cx-r), P(cy-r), P(cx+r), P(cy+r)], fill=mix((10, 14, 20), col, a))
        d.text((P(cx), P(cy)), key, font=F(FX, 44), fill=(20, 22, 30), anchor="mm")
        gl = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(gl).ellipse([P(cx-110), P(370), P(cx+110), P(410)], fill=col+(int(110*a),))
        gl = gl.filter(ImageFilter.GaussianBlur(P(14)))
        img.paste(gl, (0, 0), gl); d = ImageDraw.Draw(img)
        icon(d, o.get("icono", "pregunta"), cx, 470, col, t)
        d.text((P(cx), P(640)), o["titulo"], font=F(FX, 30), fill=mix((10, 14, 20), (225, 228, 235), a), anchor="mm")
        f = F(FB, 22); words = o.get("detalle", "").split(); lines, cur = [], []
        for w in words:
            if d.textlength(" ".join(cur+[w]), font=f) > P(300) and cur: lines.append(cur); cur = [w]
            else: cur.append(w)
        lines.append(cur)
        for i, ln in enumerate(lines):
            d.text((P(cx), P(682+i*28)), " ".join(ln), font=f, fill=mix((10, 14, 20), (150, 158, 172), a), anchor="mm")
    return img, 1.0

def esc_continuara(sc, t, lt, dur):
    img = background(t)
    d = ImageDraw.Draw(img)
    a = ease(lt/0.4)
    d.text((P(360), P(380)), "CONTINUARÁ", font=F(FK, 74), fill=mix((10, 14, 20), (245, 165, 55), a), anchor="mm")
    txt = f"PARTE {sc.get('siguiente', '')}  ·  TÚ ELIGES"
    f = F(FX, 24); sp = P(5)
    tw = sum(d.textlength(ch, font=f) for ch in txt)+sp*(len(txt)-1)
    x = P(360)-tw/2
    for ch in txt:
        d.text((x, P(462)), ch, font=f, fill=mix((10, 14, 20), (230, 232, 238), a), anchor="lm")
        x += d.textlength(ch, font=f)+sp
    for i, (key, col) in enumerate((("boton_A", A_COL), ("boton_B", B_COL))):
        b = ease((lt-0.3-i*0.25)/0.3)
        if b <= 0: continue
        y0 = 560+i*96
        bump = 4*math.sin(t*4+i*3)*b
        d.rounded_rectangle([P(85-bump), P(y0), P(635+bump), P(y0+70)], radius=P(35), fill=mix((10, 14, 20), col, b))
        d.text((P(360), P(y0+35)), sc.get(key, key[-1]), font=F(FX, 26), fill=(25, 25, 35), anchor="mm")
    if int(t*2) % 2 == 0:
        d.ellipse([P(352), P(1012), P(366), P(1026)], fill=(220, 60, 60))
    return img, 1.0

# ---------- tiempos desde el audio ----------
TAG = re.compile(r"\[[^\]]*\]")
def limpia(s): return re.sub(r"\s+", " ", TAG.sub("", s)).strip()
def texto_voz(g): return " [pause] ".join(e["voz"] for e in g["escenas"])

def duracion(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).decode().strip())

def silencios(path, db=-35, dmin=0.22):
    out = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", f"silencedetect=noise={db}dB:d={dmin}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
    return list(zip(st, en))

def tiempos(g, audio):
    total = duracion(audio)
    sil = silencios(audio)
    lead = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
    tail = sil[-1][0] if sil and sil[-1][1] > total-0.05 else total
    inner = [s for s in sil if s[0] > lead+0.1 and s[1] < tail-0.1]
    esc = g["escenas"]; n = len(esc)
    chars = [len(limpia(e["voz"])) for e in esc]
    cum = np.cumsum(chars)/sum(chars)
    # Elegir n-1 silencios (en orden) que mejor repartan el habla según los caracteres de cada escena.
    m = len(inner)
    if m < n-1:
        bounds = [(lead+(tail-lead)*c,)*2 for c in cum[:-1]]
    else:
        habla = (tail-lead)-sum(b-a for a, b in inner)
        rate = habla/sum(chars)
        pts = [(None, lead)]+[(a, b) for a, b in inner]+[(tail, None)]
        def speech(j0, j1):  # habla entre el fin del silencio j0 y el inicio del j1
            s = pts[j1][0]-pts[j0][1]
            return s-sum(b-a for a, b in inner if a >= pts[j0][1] and b <= pts[j1][0])
        INF = 1e18
        dp = [[INF]*(m+2) for _ in range(n+1)]; bk = [[-1]*(m+2) for _ in range(n+1)]
        dp[0][0] = 0
        for i in range(1, n+1):
            exp = chars[i-1]*rate
            rng_ = range(1, m+1) if i < n else [m+1]
            for j in rng_:
                bonus = -0.6*(pts[j][1]-pts[j][0]) if i < n else 0
                for k in range(0 if i == 1 else 1, j):
                    if dp[i-1][k] >= INF: continue
                    if i == 1 and k != 0: continue
                    c = dp[i-1][k]+(speech(k, j)-exp)**2/max(exp, 0.5)+bonus
                    if c < dp[i][j]: dp[i][j] = c; bk[i][j] = k
        sel = []; j = m+1
        for i in range(n, 1, -1):
            j = bk[i][j]; sel.append(j)
        bounds = [inner[j-1] for j in reversed(sel)]
    # cada escena: [t0,t1) en el vídeo; s0,s1 = cuando se habla
    out = []
    for i in range(n):
        s0 = lead if i == 0 else bounds[i-1][1]
        s1 = tail if i == n-1 else bounds[i][0]
        t0 = 0.0 if i == 0 else (bounds[i-1][0]+bounds[i-1][1])/2
        t1 = None if i == n-1 else (bounds[i][0]+bounds[i][1])/2
        out.append([t0, t1, s0, s1])
    end = total+1.8
    out[-1][1] = end
    return out, end

# ---------- render ----------
G = None; T = None
def escena(sc, t, lt, dur, speaking=False):
    tp = sc["tipo"]
    if tp == "espalda": return esc_espalda(sc, t, lt, dur)
    if tp == "cara": return esc_cara(sc, t, lt, dur, speaking)
    if tp == "monitor": return esc_monitor(sc, t, lt, dur, speaking)
    if tp == "registro": return esc_registro(sc, t, lt, dur)
    if tp == "pasillo": return esc_pasillo(sc, t, lt, dur)
    if tp == "eleccion": return esc_eleccion(sc, t, lt, dur)
    if tp == "continuara": return esc_continuara(sc, t, lt, dur)
    raise ValueError(tp)

# ---------- miniatura (portada del Reel) ----------
def _wrap(d, text, f, maxw):
    lines, cur = [], []
    for w in text.split():
        if d.textlength(" ".join(cur+[w]), font=f) > maxw and cur: lines.append(cur); cur = [w]
        else: cur.append(w)
    lines.append(cur)
    return [" ".join(l) for l in lines]

def miniatura(g, out_jpg):
    """Portada 1080x1920. Todo el texto cae dentro del recorte 3:4 de la cuadrícula del perfil (y 160-1120)."""
    m = g.get("miniatura", {})
    sc = dict(g["escenas"][m.get("escena", 0)])
    sc["pills"] = []; sc["texto_pantalla"] = None
    t = 1.0
    base = background(t)
    sc_img, _ = escena(sc, t, 3.0, 3.0, False)
    dd = ImageDraw.Draw(base)
    nl = len(_wrap(dd, g["serie"].upper(), F(FK, 66), P(640)))
    sh = m.get("bajar", 250 if nl == 1 else 300)
    mask = Image.new("L", sc_img.size, 255)
    md = ImageDraw.Draw(mask)
    for y in range(0, P(200)):
        md.line([0, y, P(W), y], fill=int(255*y/P(200)))
    base.paste(sc_img, (0, P(sh)), mask)
    img = vignette(base)
    # oscurecer arriba para el título
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    for y in range(0, P(560), 4):
        ld.rectangle([0, y, P(W), y+4], fill=(4, 6, 10, int(235*(1-y/P(560))**1.2)))
    img.paste(lay, (0, 0), lay)
    d = ImageDraw.Draw(img)
    acc = PILLC.get(g.get("color", "rojo"), (235, 80, 80))
    # título de la serie
    f = F(FK, 66)
    lines = _wrap(d, g["serie"].upper(), f, P(640))
    if len(lines) > 2: f = F(FK, 52); lines = _wrap(d, g["serie"].upper(), f, P(660))
    lh = f.size/S*1.08
    y = 215
    for ln in lines:
        d.text((P(360)+P(3), P(y)+P(4)), ln, font=f, fill=(0, 0, 0), anchor="mm")
        d.text((P(360), P(y)), ln, font=f, fill=(255, 255, 255), anchor="mm")
        y += lh
    # PARTE N
    fp = F(FK, 50)
    txt = f"PARTE {g['parte']}"
    tw = d.textlength(txt, font=fp)
    y0 = y-lh/2+22
    d.rounded_rectangle([P(360)-tw/2-P(34), P(y0), P(360)+tw/2+P(34), P(y0+76)], radius=P(38), fill=(245, 175, 70))
    d.text((P(360), P(y0+38)), txt, font=fp, fill=(18, 18, 26), anchor="mm")
    # franja inferior: TÚ ELIGES + A/B
    yb = 1072
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    ld.rounded_rectangle([P(150), P(yb-30), P(570), P(yb+30)], radius=P(30), fill=(8, 10, 16, 220))
    img.paste(lay, (0, 0), lay); d = ImageDraw.Draw(img)
    d.ellipse([P(162), P(yb-22), P(206), P(yb+22)], fill=A_COL); d.text((P(184), P(yb)), "A", font=F(FX, 26), fill=(20, 22, 30), anchor="mm")
    d.ellipse([P(514), P(yb-22), P(558), P(yb+22)], fill=B_COL); d.text((P(536), P(yb)), "B", font=F(FX, 26), fill=(20, 22, 30), anchor="mm")
    d.text((P(360), P(yb)), "TÚ ELIGES", font=F(FX, 28), fill=(235, 236, 242), anchor="mm")
    d.text((P(360), P(1190)), "@elotrolado.ia", font=F(FB, 24), fill=(150, 158, 175), anchor="mm")
    img.resize((1080, 1920), Image.LANCZOS).save(out_jpg, "JPEG", quality=92)

def frame(t):
    for i, (t0, t1, s0, s1) in enumerate(T):
        if t0 <= t < t1: break
    sc = G["escenas"][i]
    lt, dur = t-t0, t1-t0
    speaking = s0 <= t <= s1
    tp = sc["tipo"]
    img, z = escena(sc, t, lt, dur, speaking)
    sy = 880 if tp not in ("continuara",) else 830
    subtitle(img, sc.get("subtitulo", limpia(sc["voz"])), s0, s0+(s1-s0)*0.92, t, y=sy)
    img = vignette(img)
    if z > 1:
        cw, ch = int(P(W)/z), int(P(H)/z)
        x0, y0 = (P(W)-cw)//2, (P(H)-ch)//2
        img = img.crop((x0, y0, x0+cw, y0+ch))
    img = img.resize((W, H), Image.LANCZOS)
    if lt < 0.1 and i > 0:
        img = Image.blend(img, Image.new("RGB", img.size, (0, 0, 0)), 1-lt/0.1)
    return np.asarray(img, dtype=np.uint8).tobytes()

def _init(g, tm):
    global G, T
    G, T = g, tm

# ---------- música ambiente ----------
def musica(path, T_, end, sr=44100):
    n = int(end*sr); t = np.arange(n)/sr
    rng = np.random.default_rng(7)
    lfo = 0.6+0.4*np.sin(2*np.pi*0.07*t)
    drone = (0.5*np.sin(2*np.pi*55*t)+0.3*np.sin(2*np.pi*82.4*t+0.5*np.sin(2*np.pi*0.2*t))+0.15*np.sin(2*np.pi*110.3*t))*lfo
    noise = rng.standard_normal(n)
    k = int(sr*0.004); wind = np.convolve(noise, np.ones(k)/k, mode="same")
    wind *= 0.5+0.5*np.sin(2*np.pi*0.11*t+1)
    y = 0.22*drone+0.9*wind
    # golpe grave en cada cambio de escena
    for i, (t0, *_r) in enumerate(T_):
        if i == 0: continue
        a = int(t0*sr); L = int(1.2*sr)
        if a+L > n: L = n-a
        tt = np.arange(L)/sr
        hit = np.sin(2*np.pi*(60-25*tt)*tt)*np.exp(-tt*4.5)
        y[a:a+L] += 0.55*hit
    # latido en escenas de tensión
    for (t0, t1, *_r), sc in zip(T_, G["escenas"]):
        if not sc.get("tension"): continue
        b = t0+0.15
        while b < t1-0.2:
            for off in (0, 0.22):
                a = int((b+off)*sr); L = min(int(0.25*sr), n-a)
                if L <= 0: continue
                tt = np.arange(L)/sr
                y[a:a+L] += 0.7*np.sin(2*np.pi*48*tt)*np.exp(-tt*18)
            b += 0.85
    fade = np.minimum(1, np.minimum(t/0.4, (end-t)/1.2))
    y *= fade
    y = y/np.max(np.abs(y))*0.5
    import wave
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((y*32767).astype(np.int16).tobytes())

def alargar(g, audio, tm, end, wav_out, sr=44100):
    """Mete silencio tras la voz de las escenas con "pausa" (por defecto 1.5 s en 'eleccion')."""
    pads = []
    for i, e in enumerate(g["escenas"]):
        p = e.get("pausa", 1.5 if e["tipo"] == "eleccion" else 0)
        if p > 0 and i < len(tm)-1: pads.append((i, p))
    if not pads: return audio, tm, end
    raw = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", audio, "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"])
    x = np.frombuffer(raw, dtype=np.int16)
    tm = [list(r) for r in tm]; parts = []; pos = 0; shift = 0.0
    for i, p in pads:
        cut = tm[i][1]  # fin de la escena (mitad del silencio)
        c = int(cut*sr); parts += [x[pos:c], np.zeros(int(p*sr), dtype=np.int16)]; pos = c
        tm[i][1] += p
        for r in tm[i+1:]:
            r[0] += p; r[2] += p; r[3] += p
            if r[1] is not None: r[1] += p
    parts.append(x[pos:])
    import wave
    with wave.open(wav_out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(np.concatenate(parts).tobytes())
    return wav_out, tm, end+sum(p for _, p in pads)

def render(gpath, audio, out, muestras=None):
    g = json.load(open(gpath))
    tm, end = tiempos(g, audio)
    audio, tm, end = alargar(g, audio, tm, end, out+".voz.wav")
    _init(g, tm)
    for i, (r, e) in enumerate(zip(tm, g["escenas"])):
        print(f"  escena {i+1} {e['tipo']:10s} {r[0]:6.2f}-{r[1]:6.2f}  voz {r[2]:6.2f}-{r[3]:6.2f}  {limpia(e['voz'])[:50]}")
    print(f"  duración total {end:.2f}s")
    if muestras:
        base = os.path.splitext(out)[0]
        for ts in muestras:
            Image.frombytes("RGB", (W, H), frame(ts)).save(f"{base}_{ts:05.2f}.png")
        return
    wav = out+".musica.wav"
    musica(wav, tm, end)
    nf = int(end*FPS)
    tmpv = out+".v.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", tmpv], stdin=subprocess.PIPE)
    with Pool(os.cpu_count(), initializer=_init, initargs=(g, tm)) as pool:
        for k, buf in enumerate(pool.imap(frame, [i/FPS for i in range(nf)], chunksize=4)):
            ff.stdin.write(buf)
            if k % 150 == 0: print(f"  fotograma {k}/{nf}", flush=True)
    ff.stdin.close(); ff.wait()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmpv, "-i", audio, "-i", wav, "-filter_complex",
                    "[1:a]volume=1.0,apad[v];[2:a]volume=0.32[m];[v][m]amix=inputs=2:duration=shortest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{end:.2f}", "-movflags", "+faststart", out], check=True)
    os.remove(tmpv); os.remove(wav)
    print("  listo:", out)

if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--miniatura":
        miniatura(json.load(open(a[1])), a[2]); print("  miniatura:", a[2]); sys.exit()
    m = None
    if "--muestras" in a:
        i = a.index("--muestras"); m = [float(x) for x in a[i+1].split(",")]; a = a[:i]+a[i+2:]
    render(a[0], a[1], a[2], m)
