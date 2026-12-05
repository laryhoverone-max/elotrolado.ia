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
import json, math, os, random, re, subprocess, sys, time
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, S, FPS = 720, 1280, 2, 30
OW, OH = 1080, 1920  # salida final (Full HD vertical)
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

# ---------- estilos: cada serie tiene su paleta y su protagonista ----------
PALETAS = {
    "noche":     {"bg": ((16, 24, 36), (6, 8, 13)),  "estrella": (120, 140, 170), "pantalla": "verde"},
    "ambar":     {"bg": ((38, 26, 14), (10, 7, 4)),  "estrella": (200, 160, 110), "pantalla": "ambar"},
    "carmesi":   {"bg": ((40, 12, 20), (10, 4, 7)),  "estrella": (200, 120, 140), "pantalla": "cian"},
    "esmeralda": {"bg": ((10, 34, 32), (3, 10, 10)), "estrella": (120, 200, 180), "pantalla": "ambar"},
    "violeta":   {"bg": ((30, 16, 44), (8, 5, 14)),  "estrella": (170, 140, 220), "pantalla": "cian"},
    "hielo":     {"bg": ((26, 34, 44), (8, 11, 15)), "estrella": (190, 210, 230), "pantalla": "blanco"},
    "oxido":     {"bg": ((34, 20, 16), (9, 5, 4)),   "estrella": (190, 130, 100), "pantalla": "verde"},
}
PANTALLAS = {  # (arriba, abajo, texto)
    "verde": ((26, 52, 34), (8, 18, 12), (150, 225, 170)),
    "ambar": ((60, 40, 10), (18, 12, 4), (255, 200, 110)),
    "cian": ((10, 46, 56), (3, 14, 18), (140, 220, 240)),
    "blanco": ((48, 52, 56), (14, 15, 17), (225, 230, 235)),
    "rojo": ((60, 14, 16), (18, 4, 5), (255, 140, 140)),
}
PIELES = {"clara": ((242, 196, 155), (214, 158, 118)), "media": ((214, 160, 118), (180, 124, 88)),
          "oscura": ((150, 100, 70), (118, 76, 52)), "palida": ((236, 214, 200), (204, 178, 164))}
BG0, BG1, STAR = (16, 24, 36), (6, 8, 13), (120, 140, 170)
SCR_TOP, SCR_BOT = (26, 52, 34), (8, 18, 12)
PEINADO, CASCOS = "rizos", True

def aplicar_estilo(g):
    """Pone los colores de la serie (g["paleta"], g["protagonista"]) en las variables globales."""
    global BG0, BG1, STAR, SCR_TOP, SCR_BOT, GREEN_TXT, GPAL, SKIN, SKIN_D, HAIR, NAVY, ORANGE, PHONE, IRIS, PEINADO, CASCOS
    pa = PALETAS.get(g.get("paleta", "noche"), PALETAS["noche"])
    BG0, BG1 = pa["bg"]; STAR = pa["estrella"]
    SCR_TOP, SCR_BOT, GREEN_TXT = PANTALLAS[g.get("pantalla", pa["pantalla"])]
    tc = GREEN_TXT; k = lambda a: mix(tc, (0, 0, 0), a)
    GPAL = (k(0.07), k(0.3), k(0.7), k(0.75), k(0.47), k(0.85), k(0.6))
    pr = g.get("protagonista", {})
    SKIN, SKIN_D = PIELES.get(pr.get("piel", "clara"), PIELES["clara"])
    HAIR = tuple(pr.get("pelo", (58, 44, 76))); NAVY = tuple(pr.get("jersey", (44, 50, 82)))
    ORANGE = tuple(pr.get("franja", (204, 136, 48))); IRIS = tuple(pr.get("ojos", (64, 140, 140)))
    PHONE = tuple(pr.get("cascos_color", (22, 26, 38)))
    PEINADO = pr.get("peinado", "rizos"); CASCOS = pr.get("cascos", True)
    _cache.clear()

random.seed(4)
STARS = [(random.random()*W, random.random()*H, random.random()) for _ in range(70)]

# ---------- fondos precalculados ----------
_cache = {}
def _grad(tint):
    img = Image.new("RGB", (P(W), P(H)))
    d = ImageDraw.Draw(img)
    for y in range(0, P(H), 4):
        k = y/P(H)
        c = mix(BG0, BG1, k)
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
        c = mix(BG0, STAR, a*b)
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

PILL_Y = 60
def pills(d, sc, lt):
    for i, (txt, col) in enumerate(sc.get("pills", [])):
        pill(d, 360, PILL_Y+52*i, txt, PILLC.get(col, col), a=ease((lt-0.1*i)/0.3))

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
    hb = mix(HAIR, (0, 0, 0), 0.4)
    if PEINADO == "largo":
        d.rounded_rectangle([P(cx)-p(58), P(by)-p(190), P(cx)+p(58), P(by)-p(40)], radius=p(40), fill=hb)
    d.ellipse([P(cx)-p(52), P(by)-p(210), P(cx)+p(52), P(by)-p(92)], fill=hb)
    if CASCOS:
        d.arc([P(cx)-p(60), P(by)-p(222), P(cx)+p(60), P(by)-p(100)], 200, 340, fill=PHONE, width=p(10))
        for sgn in (-1, 1):
            d.ellipse([P(cx)+sgn*p(56)-p(16), P(by)-p(165), P(cx)+sgn*p(56)+p(16), P(by)-p(120)], fill=PHONE)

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
    peinado, cascos = PEINADO, CASCOS
    if peinado == "largo":
        d.rounded_rectangle([X-p(200), Y-p(160), X+p(200), Y+p(250)], radius=p(100), fill=mix(hair, (0, 0, 0), 0.15))
    if cascos:
        d.arc([X-p(205), Y-p(250), X+p(205), Y+p(150)], 190, 350, fill=phone, width=p(26))
    else:
        for s in (-1, 1):
            d.ellipse([X+s*p(165)-p(24), Y-p(20), X+s*p(165)+p(24), Y+p(50)], fill=skin_d)
    d.ellipse([X-p(170), Y-p(185), X+p(170), Y+p(190)], fill=skin_d)
    d.ellipse([X-p(165), Y-p(185), X+p(165), Y+p(165)], fill=skin)
    if peinado == "corto":
        d.chord([X-p(168), Y-p(195), X+p(168), Y+p(10)], 180, 360, fill=hair)
    else:
        d.chord([X-p(172), Y-p(200), X+p(172), Y+p(40)], 180, 360, fill=hair)
    if peinado == "rizos":
        for hx in (-60, -10, 40):
            d.ellipse([X+p(hx-28), Y-p(225), X+p(hx+28), Y-p(170)], fill=hair)
    elif peinado in ("flequillo", "largo"):
        d.polygon([(X-p(150), Y-p(110)), (X+p(40), Y-p(150)), (X+p(150), Y-p(80)), (X+p(120), Y-p(60)), (X-p(20), Y-p(85)), (X-p(140), Y-p(50))], fill=hair)
    d.arc([X-p(120), Y-p(175), X+p(120), Y-p(40)], 205, 335, fill=mix(hair, (255, 255, 255), 0.18), width=p(8))
    for s in (-1, 1) if cascos else ():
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
        sd.rectangle([0, yy, P(w), yy+4], fill=mix(SCR_TOP, SCR_BOT, k*1.6))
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
            sd.rectangle([px, py, px+P(2), py+P(2)], fill=mix((0, 0, 0), GREEN_TXT, g/255))
    for yy in range(0, P(h), P(4)):
        sd.line([0, yy, P(w), yy], fill=(0, 0, 0), width=1)
    rb = int(t*25*S) % P(h)
    sd.rectangle([0, rb, P(w), rb+P(18)], fill=mix(SCR_TOP, GREEN_TXT, 0.12))
    mask = Image.new("L", scr.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, P(w), P(h)], radius=P(16), fill=255)
    img.paste(scr, (P(x), P(y)), mask)
    d = ImageDraw.Draw(img)
    d.text((P(x+22), P(y+24)), label, font=F(FB, 16), fill=GREEN_TXT, anchor="lm")
    if int(t*2) % 2 == 0:
        d.text((P(x+w-40), P(y+24)), "REC", font=F(FB, 16), fill=(230, 70, 70), anchor="rm")
        d.ellipse([P(x+w-32), P(y+18), P(x+w-20), P(y+30)], fill=(230, 60, 60))
    d.text((P(x+22), P(y+h-22)), stamp, font=F(FB, 14), fill=mix(GREEN_TXT, (0, 0, 0), 0.3), anchor="lm")

# ---------- escenas 3D (renderizadas con Blender por motor3d.py) ----------
FPS3D = int(os.environ.get("FPS3D", "15"))      # fps del render 3D (motor3d.py); FPS3D=30 = más fluido
DIR3D = {}      # índice de escena -> carpeta con 0001.png...
BG3D = {}       # índice de escena -> fondo 3D (desenfocado) para eleccion/continuara
LUZ = {"dia": (1.05, 1.03, 1.0, 1.08), "tarde": (1.12, 0.98, 0.82, 1.05), "noche": (0.86, 0.9, 1.08, 1.12),
       "tenue": (0.98, 0.94, 0.9, 1.1), "cine": (0.78, 0.84, 1.0, 0.92), "calido": (1.0, 0.84, 0.68, 0.95),
       "metal": (0.6, 0.64, 0.72, 0.82)}
_f3 = {}
def es3d(g): return g.get("estilo") == "3d"

def frame3d(i, lt, n=None):
    d = DIR3D[i]
    fs = _f3.get(d)
    if fs is None: fs = _f3[d] = sorted(x for x in os.listdir(d) if x.endswith(".png"))
    x = max(0.0, lt*FPS3D); k = min(len(fs)-1, int(x)); fr = x-int(x)
    im = Image.open(os.path.join(d, fs[k])).convert("RGB")
    if FPS3D < 30 and fr > 0.25 and k+1 < len(fs):
        im = Image.blend(im, Image.open(os.path.join(d, fs[k+1])).convert("RGB"), 0.5)
    return im

def gradua(img, sc, lt):
    r, g_, b, gam = LUZ.get(sc.get("luz", "tenue"), LUZ["tenue"])
    a = np.asarray(img, dtype=np.float32)/255.0
    a = np.power(a, 1/gam)*np.array([r, g_, b], dtype=np.float32)
    tint = np.array(BG0, dtype=np.float32)/255.0
    a = a*0.94+tint*0.12
    if sc.get("tension"):
        k = 0.45*ease(lt/0.6)*(0.85+0.15*math.sin(lt*6))
        a = a*(1-k)+np.array([0.55, 0.04, 0.06])*k*a.mean(axis=2, keepdims=True)*2.2
    return Image.fromarray(np.clip(a*255, 0, 255).astype(np.uint8))

def esc_3d(sc, t, lt, dur, idx):
    img = gradua(frame3d(idx, lt), sc, lt).resize((P(W), P(H)), Image.BILINEAR)
    if es_tu(G):
        img = bloom(img)
        img = efectos(img, sc, idx, lt, t)
        if sc.get("pills"):  # p. ej. «HABÉIS ESCOGIDO · B», debajo de los subtítulos
            d = ImageDraw.Draw(img)
            for k_, (txt, col) in enumerate(sc["pills"]):
                pill(d, 360, 440+52*k_, txt, PILLC.get(col, col), size=24, a=ease((lt-0.1*k_)/0.3))
        return img, 1.0
    d = ImageDraw.Draw(img)
    pills(d, sc, lt)
    return img, 1.0

def subtitle_top(img, text, s0, s1, t, y=150):
    """Subtítulos arriba como los vídeos virales 3D: grupos cortos, palabra a palabra."""
    if not text or t < s0-0.05: return
    words = text.split()
    d = ImageDraw.Draw(img)
    f = F(FX, 50)
    wts = [len(w)+2 for w in words]; tot = sum(wts)
    k = clamp((t-s0)/max(0.01, (s1-s0)))*tot
    # páginas de hasta 4 palabras que quepan en 2 líneas
    pages, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        if len(cur) >= 4 or w[-1] in ".?!…»" and len(cur) >= 2: pages.append(cur); cur = []
    if cur: pages.append(cur)
    cum = np.cumsum(wts)
    pg = pages[-1]
    for p_ in pages:
        if cum[p_[-1]] > k: pg = p_; break
    lines, ln = [], []
    for i in pg:
        if d.textlength(" ".join(words[j] for j in ln+[i]), font=f) > P(W-120) and ln: lines.append(ln); ln = [i]
        else: ln.append(i)
    lines.append(ln)
    sp = d.textlength(" ", font=f); yy = P(y)
    for ln in lines:
        lw = sum(d.textlength(words[i], font=f) for i in ln)+sp*(len(ln)-1)
        x = P(W)/2-lw/2
        for i in ln:
            a = clamp((k-(cum[i]-wts[i]))/wts[i]*1.6)
            col = mix((150, 152, 160), (255, 255, 255), a)
            for ox, oy in ((P(3), P(4)), (P(-1), P(2)), (P(2), P(-1))):
                d.text((x+ox, yy+oy), words[i], font=f, fill=(0, 0, 0))
            d.text((x, yy), words[i], font=f, fill=col)
            x += d.textlength(words[i], font=f)+sp
        yy += P(62)

# ---------- estilo "tu" (como @paralisisaldormir): narración en 2ª persona, efectos sobre el 3D ----------
FR = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"
FM = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"
FSB = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
def es_tu(g): return g.get("estilo") == "3d" and g.get("formato") == "tu"
_anc = {}
def ancla(i, nombre, lt):
    d = DIR3D[i]
    if d not in _anc:
        pth = os.path.join(d, "anclas.json")
        _anc[d] = json.load(open(pth)) if os.path.exists(pth) else {}
    a = _anc[d].get(nombre)
    if not a: return None
    k = min(len(a)-1, max(0, int(lt*FPS3D)))
    u, v, z = a[k]
    if z <= 0: return None
    return u*W, v*H

def bloom(img, umbral=200, fuerza=0.9):
    sm = img.resize((P(W)//6, P(H)//6), Image.BILINEAR)
    a = np.asarray(sm, dtype=np.float32)
    lum = a.max(axis=2, keepdims=True)
    m = np.clip((lum-umbral)/(255-umbral), 0, 1)
    br = Image.fromarray((a*m).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5))
    br = br.resize(img.size, Image.BILINEAR)
    return Image.fromarray(np.clip(np.asarray(img, dtype=np.float32)+fuerza*np.asarray(br, dtype=np.float32), 0, 255).astype(np.uint8))

def _glow(img, cx, cy, r, col, a):
    n = int(P(r*2))
    yy, xx = np.mgrid[0:n, 0:n]
    d2 = ((xx-n/2)**2+(yy-n/2)**2)/(n/2)**2
    fall = np.clip(1-d2, 0, 1)**2.2
    lay = Image.fromarray((fall[..., None]*np.array(col, dtype=np.float32)*a).astype(np.uint8))
    x0, y0 = int(P(cx-r)), int(P(cy-r))
    reg = img.crop((x0, y0, x0+lay.size[0], y0+lay.size[1]))
    reg = Image.fromarray(np.clip(np.asarray(reg, dtype=np.int16)+np.asarray(lay, dtype=np.int16), 0, 255).astype(np.uint8))
    img.paste(reg, (x0, y0))

def _val_seq(seq, lt):
    v = seq[0][1]
    for t0, val in seq:
        if lt >= t0: v = val
    return v

def movil(img, ef, lt):
    a = ease(lt/0.4)
    img2 = img.filter(ImageFilter.GaussianBlur(P(6)))
    img.paste(Image.blend(img, img2, a))
    d = ImageDraw.Draw(img)
    cx, cy0 = 360, 640+(1-a)*500
    w, h = 400, 560
    x0, y0 = cx-w/2, cy0-h/2
    d.rounded_rectangle([P(x0-12), P(y0-12), P(x0+w+12), P(y0+h+12)], radius=P(52), fill=(12, 12, 14))
    rojo = ef.get("alerta", False)
    bgc = (196, 40, 40) if rojo else (242, 242, 246)
    d.rounded_rectangle([P(x0), P(y0), P(x0+w), P(y0+h)], radius=P(42), fill=bgc)
    tc = (255, 255, 255) if rojo else (20, 20, 24)
    d.text((P(cx), P(y0+30)), ef.get("hora", "03:07"), font=F(FSB, 20), fill=tc, anchor="mm")
    if rojo:
        d.text((P(cx), P(y0+140)), "⚠", font=F(FB, 70), fill=(255, 255, 255), anchor="mm")
        yy = y0+230
        for ln in _wrap(d, ef.get("texto", ""), F(FX, 34), P(w-60)):
            d.text((P(cx), P(yy)), ln, font=F(FX, 34), fill=(255, 255, 255), anchor="mm"); yy += 44
    else:
        d.ellipse([P(x0+24), P(y0+66), P(x0+78), P(y0+120)], fill=(170, 175, 190))
        d.text((P(x0+92), P(y0+80)), ef.get("contacto", ""), font=F(FB, 22), fill=(20, 20, 24), anchor="lm")
        d.text((P(x0+92), P(y0+106)), "ahora", font=F(FR, 16), fill=(120, 120, 130), anchor="lm")
        msgs = ef.get("mensajes", [ef.get("texto", "")])
        yy = y0+160
        for i, m in enumerate(msgs):
            if lt < ef.get("cada", 1.2)*i: break
            f = F(FM, 22); lines = _wrap(d, m, f, P(w-110))
            bh = 30*len(lines)+24
            d.rounded_rectangle([P(x0+24), P(yy), P(x0+w-60), P(yy+bh)], radius=P(18), fill=(225, 226, 232))
            for j, ln in enumerate(lines): d.text((P(x0+42), P(yy+14+30*j)), ln, font=f, fill=(20, 20, 24))
            yy += bh+14

def efectos(img, sc, idx, lt, t):
    """Efectos 2D sobre el fotograma 3D, posicionados con las anclas de la escena."""
    sh = (0, 0)
    for ef in sc.get("efectos", []):
        tp = ef["tipo"]
        if "desde" in ef and lt < ef["desde"]: continue
        if "hasta" in ef and lt > ef["hasta"]: continue
        pos = ancla(idx, ef["ancla"], lt) if "ancla" in ef else None
        if "ancla" in ef and pos is None: continue
        if tp == "halo":
            r = ef.get("r", 90); fl = 1.0
            if ef.get("parpadeo"): fl = 0.3 if (math.sin(lt*23)+math.sin(lt*7.1)) > 1.2 else 1.0
            _glow(img, pos[0], pos[1], r, tuple(ef.get("color", (255, 200, 130))), ef.get("fuerza", 0.8)*fl)
        elif tp == "anillo":
            per = ef.get("periodo", 1.4); col = tuple(ef.get("color", (230, 240, 255)))
            for k in range(2):
                ph = ((lt/per)+k*0.5) % 1.0
                r = ef.get("r", 140)*(0.25+ph)
                a = (1-ph)*0.9
                lay = Image.new("L", img.size, 0)
                ImageDraw.Draw(lay).ellipse([P(pos[0]-r), P(pos[1]-r), P(pos[0]+r), P(pos[1]+r)], outline=int(255*a), width=P(5))
                lay = lay.filter(ImageFilter.GaussianBlur(P(2)))
                img.paste(Image.new("RGB", img.size, col), (0, 0), lay)
        elif tp in ("digitos", "cuenta"):
            if tp == "cuenta":
                n = max(0, ef.get("desde_n", 10)-int(lt-ef.get("inicio", 0)))
                txt = f"{n:02d}" if ef.get("formato") != "mmss" else f"{n//60:02d}:{n%60:02d}"
            else:
                txt = _val_seq(ef["seq"], lt)
            col = tuple(ef.get("color", (255, 50, 40)))
            sz = ef.get("tam", 70)
            _glow(img, pos[0], pos[1], sz*1.2, col, 0.35)
            d = ImageDraw.Draw(img)
            d.text((P(pos[0]), P(pos[1])), txt, font=F(MONO, sz), fill=col, anchor="mm")
        elif tp == "parpadeo":
            if (math.sin(lt*19)+math.sin(lt*5.3)) > 1.1:
                img.paste(Image.blend(img, Image.new("RGB", img.size, (0, 0, 0)), 0.75))
        elif tp == "temblor":
            f_ = ef.get("fuerza", 6)
            if ef.get("golpes"):
                g_ = 0
                for tg in ef["golpes"]:
                    if 0 <= lt-tg < 0.35: g_ = max(g_, 1-(lt-tg)/0.35)
                f_ *= g_
            sh = (int(P(f_*math.sin(lt*53))), int(P(f_*math.cos(lt*41))))
        elif tp == "movil":
            movil(img, ef, lt)
        elif tp == "rojo":
            k = ef.get("fuerza", 0.35)*(0.8+0.2*math.sin(lt*6))
            img.paste(Image.blend(img, Image.new("RGB", img.size, (120, 0, 0)), k))
    if sh != (0, 0):
        img2 = Image.new("RGB", img.size, (0, 0, 0)); img2.paste(img, sh); img.paste(img2)
    return img

def subtitle_tu(img, text, s0, s1, t, y=172):
    """Subtítulos arriba: grupos de 2-5 palabras; la palabra actual en blanco y negrita, el resto en gris."""
    if not text or t < s0-0.05: return
    words = text.split()
    d = ImageDraw.Draw(img)
    fr, fb = F(FM, 40), F(FB, 40)
    wts = [len(w)+2 for w in words]; tot = sum(wts)
    k = clamp((t-s0)/max(0.01, (s1-s0)))*tot
    cum = np.cumsum(wts)
    cur = int(np.searchsorted(cum, k, side="right")); cur = min(cur, len(words)-1)
    pages, pg = [], []
    for i, w in enumerate(words):
        pg.append(i)
        if len(pg) >= 4 or (w[-1] in ".,?!…:»" and len(pg) >= 2): pages.append(pg); pg = []
    if pg: pages.append(pg)
    page = next((p_ for p_ in pages if cur in p_), pages[-1])
    lines, ln = [], []
    for i in page:
        if d.textlength(" ".join(words[j] for j in ln+[i]), font=fb) > P(W-140) and ln: lines.append(ln); ln = [i]
        else: ln.append(i)
    lines.append(ln)
    sp = d.textlength(" ", font=fr); yy = P(y)
    for ln in lines:
        fonts = [fb if i == cur else fr for i in ln]
        lw = sum(d.textlength(words[i], font=f) for i, f in zip(ln, fonts))+sp*(len(ln)-1)
        x = P(W)/2-lw/2
        for i, f in zip(ln, fonts):
            col = (255, 255, 255) if i == cur else (150, 152, 160)
            d.text((x+P(2), yy+P(2)), words[i], font=f, fill=(0, 0, 0))
            d.text((x, yy), words[i], font=f, fill=col)
            x += d.textlength(words[i], font=f)+sp
        yy += P(52)

def marca(img):
    d = ImageDraw.Draw(img)
    d.text((P(360), P(935)), "@ELOTROLADO.IA", font=F(FX, 22), fill=(160, 160, 168), anchor="mm")

def tarjetas(img, sc, t, lt, dur):
    """Final A/B: dos tarjetas con imagen (de otras escenas) y la acción."""
    d = ImageDraw.Draw(img)
    for k, (key, col) in enumerate((("A", (90, 200, 120)), ("B", (240, 190, 60)))):
        o = sc[key]
        t_ap = o.get("aparece", 0.2+k*0.45)*dur
        a = ease((lt-t_ap)/0.35)
        if a <= 0: continue
        x0, y0, w, h = 110, 430+k*190, 500, 168
        y0 += (1-a)*40
        thumb = None
        if "imagen" in o and o["imagen"] in DIR3D:
            fs = sorted(x for x in os.listdir(DIR3D[o["imagen"]]) if x.endswith(".png"))
            thumb = Image.open(os.path.join(DIR3D[o["imagen"]], fs[len(fs)*2//3])).convert("RGB")
            thumb = gradua(thumb, G["escenas"][o["imagen"]], 9)
        lay = Image.new("RGBA", img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        ld.rounded_rectangle([P(x0), P(y0), P(x0+w), P(y0+h)], radius=P(18), fill=(10, 12, 16, int(225*a)), outline=col+(int(255*a),), width=P(4))
        img.paste(lay, (0, 0), lay); d = ImageDraw.Draw(img)
        if thumb:
            tw, th = 200, h-24
            tb = thumb.resize((P(tw), int(P(tw)*thumb.size[1]/thumb.size[0])), Image.BILINEAR)
            off = (tb.size[1]-P(th))//2
            tb = tb.crop((0, off, P(tw), off+P(th)))
            m = Image.new("L", tb.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, tb.size[0], tb.size[1]], radius=P(12), fill=int(255*a))
            img.paste(tb, (P(x0+12), int(P(y0+12))), m); d = ImageDraw.Draw(img)
        tx = x0+12+(212 if thumb else 10)
        d.ellipse([P(tx), P(y0+16), P(tx+42), P(y0+58)], fill=mix((10, 12, 16), col, a))
        d.text((P(tx+21), P(y0+37)), key, font=F(FX, 24), fill=(15, 15, 20), anchor="mm")
        yy = y0+72
        for ln in _wrap(d, o["titulo"], F(FB, 22), P(w-(tx-x0)-24)):
            d.text((P(tx), P(yy)), ln, font=F(FB, 22), fill=mix((10, 12, 16), (240, 240, 245), a)); yy += 28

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
        sd.rectangle([0, P(520), P(MW), P(560)], fill=mix(SCR_BOT, SCR_TOP, 0.8))
        sd.line([0, P(520), P(MW), P(520)], fill=mix(SCR_TOP, GREEN_TXT, 0.45), width=P(3))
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
        rf = mix(SCR_BOT, SCR_TOP, 0.6)
        sd.rounded_rectangle([P(30), P(y0), P(MW-30), P(y0+84)], radius=P(8), fill=rf, outline=mix(rf, mix(SCR_TOP, GREEN_TXT, 0.4), a), width=P(2))
        sd.text((P(56), P(y0+42)), lab, font=F(FB, 26), fill=mix(rf, mix(GREEN_TXT, (0, 0, 0), 0.2), a), anchor="lm")
        vc = (240, 80, 80) if col == "rojo" else GREEN_TXT
        blinkv = col == "rojo" and int(t*3) % 2 == 0
        sd.text((P(MW-56), P(y0+42)), val, font=F(FX, 34), fill=mix(rf, vc if not blinkv else mix(vc, (255, 255, 255), 0.3), a), anchor="rm")
    monitor_end(img, scr, sc.get("etiqueta", "REGISTRO"), sc.get("sello", ""), t, 0.08, 0)
    return img, 1+0.04*ease(lt/dur)

def esc_pasillo(sc, t, lt, dur):
    tens = sc.get("tension")
    img = background(t, 0.6*ease(lt/0.5) if tens else 0)
    d = ImageDraw.Draw(img)
    vx, vy = 360, 560
    bx0, bx1, by0, by1 = 280, 440, 450, 700
    wallL = tuple(min(255, int(c*1.55)) for c in BG0); wallR = tuple(min(255, int(c*1.3)) for c in BG0)
    if tens: wallL, wallR = mix(wallL, (90, 15, 20), 0.5), mix(wallR, (90, 15, 20), 0.5)
    d.polygon([(0, 0), (P(bx0), P(by0)), (P(bx0), P(by1)), (0, P(1280))], fill=wallL)
    d.polygon([(P(720), 0), (P(bx1), P(by0)), (P(bx1), P(by1)), (P(720), P(1280))], fill=wallR)
    d.polygon([(0, P(1280)), (P(bx0), P(by1)), (P(bx1), P(by1)), (P(720), P(1280))], fill=mix(BG1, BG0, 0.5))
    d.polygon([(0, 0), (P(bx0), P(by0)), (P(bx1), P(by0)), (P(720), 0)], fill=mix(BG1, BG0, 0.3))
    d.rectangle([P(bx0), P(by0), P(bx1), P(by1)], fill=BG0)
    # puerta del fondo y cartel 13
    d.rectangle([P(330), P(560), P(390), P(700)], fill=(8, 10, 15), outline=(50, 60, 82), width=P(3))
    d.rounded_rectangle([P(330), P(495), P(390), P(540)], radius=P(6), fill=(12, 16, 22), outline=(120, 220, 170), width=P(2))
    d.text((P(360), P(518)), str(sc.get("numero", "13")), font=F(FX, 26 if len(str(sc.get("numero", "13"))) < 3 else 20), fill=(120, 220, 170) if int(t*4) % 9 else (40, 70, 55), anchor="mm")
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
    elif kind == "ojo":
        d.ellipse([P(cx-62), P(cy-32), P(cx+62), P(cy+32)], fill=(235, 235, 240), outline=(20, 24, 32), width=P(4))
        lx = P(10)*math.sin(t*2)
        d.ellipse([P(cx-24)+lx, P(cy-24), P(cx+24)+lx, P(cy+24)], fill=col)
        d.ellipse([P(cx-10)+lx, P(cy-10), P(cx+10)+lx, P(cy+10)], fill=(10, 10, 14))
    elif kind == "telefono":
        d.rounded_rectangle([P(cx-36), P(cy-64), P(cx+36), P(cy+64)], radius=P(12), fill=(30, 34, 44), outline=(150, 160, 180), width=P(4))
        d.rounded_rectangle([P(cx-26), P(cy-50), P(cx+26), P(cy+46)], radius=P(6), fill=mix((30, 34, 44), col, 0.5+0.5*abs(math.sin(t*4))))
    elif kind == "bombilla":
        on = 0.6+0.4*abs(math.sin(t*3))
        d.ellipse([P(cx-40), P(cy-60), P(cx+40), P(cy+20)], fill=mix((60, 60, 50), (255, 230, 140), on))
        d.rectangle([P(cx-20), P(cy+14), P(cx+20), P(cy+46)], fill=(150, 160, 180))
    elif kind == "llave":
        d.ellipse([P(cx-56), P(cy-26), P(cx-4), P(cy+26)], outline=(220, 190, 90), width=P(9))
        d.rectangle([P(cx-6), P(cy-5), P(cx+60), P(cy+5)], fill=(220, 190, 90))
        for x in (cx+34, cx+52): d.rectangle([P(x), P(cy+5), P(x+8), P(cy+24)], fill=(220, 190, 90))
    else:
        for i in range(16):
            a0 = i*22.5+t*20
            d.arc([P(cx-42), P(cy-42), P(cx+42), P(cy+42)], a0, a0+12, fill=col, width=P(3))
        d.text((P(cx), P(cy)), "?", font=F(FX, 40), fill=col, anchor="mm")


def esc_movil(sc, t, lt, dur):
    """Móvil en primer plano. modo "llamada" (contacto, subtitulo_llamada) o "chat" (contacto, mensajes=[[quien,texto],...])."""
    tens = sc.get("tension")
    img = background(t, 0.55*ease(lt/0.5) if tens else 0)
    gl = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle([P(150), P(140), P(570), P(820)], radius=P(60), fill=GREEN_TXT+(60,))
    gl = gl.filter(ImageFilter.GaussianBlur(P(30))); img.paste(gl, (0, 0), gl)
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = 170, 130, 550, 830
    d.rounded_rectangle([P(x0), P(y0), P(x1), P(y1)], radius=P(48), fill=(10, 11, 14), outline=(60, 64, 74), width=P(4))
    d.rounded_rectangle([P(x0+14), P(y0+14), P(x1-14), P(y1-14)], radius=P(38), fill=mix(BG0, (0, 0, 0), 0.3))
    d.rounded_rectangle([P(318), P(y0+26), P(402), P(y0+46)], radius=P(10), fill=(0, 0, 0))
    hora = sc.get("hora", "03:17")
    d.text((P(x0+48), P(y0+36)), hora, font=F(FB, 18), fill=(220, 222, 230), anchor="lm")
    cx = 360
    if sc.get("modo", "chat") == "llamada":
        d.text((P(cx), P(250)), sc.get("arriba", "LLAMADA ENTRANTE"), font=F(FB, 18), fill=(170, 175, 188), anchor="mm")
        for i in range(3):
            k = ((lt*0.8+i/3) % 1)
            r = 70+90*k
            d.ellipse([P(cx-r), P(400-r), P(cx+r), P(400+r)], outline=mix(mix(BG0, (0, 0, 0), 0.3), GREEN_TXT, 1-k), width=P(3))
        d.ellipse([P(cx-70), P(330), P(cx+70), P(470)], fill=mix(GREEN_TXT, (0, 0, 0), 0.45))
        name = sc.get("contacto", "DESCONOCIDO")
        d.text((P(cx), P(400)), name[:1], font=F(FK, 64), fill=(245, 245, 250), anchor="mm")
        d.text((P(cx), P(530)), name, font=F(FX, 40), fill=(245, 245, 250), anchor="mm")
        d.text((P(cx), P(572)), sc.get("detalle", "móvil"), font=F(FB, 20), fill=(150, 155, 170), anchor="mm")
        sh = P(4)*math.sin(t*30) if int(t*2) % 2 == 0 else 0
        d.ellipse([P(230), P(680), P(300), P(750)], fill=(220, 60, 60))
        d.ellipse([P(420)+sh, P(680), P(490)+sh, P(750)], fill=(60, 200, 110))
        d.rounded_rectangle([P(250), P(712), P(280), P(720)], radius=P(4), fill=(255, 255, 255))
        d.rounded_rectangle([P(440)+sh, P(700), P(470)+sh, P(730)], radius=P(8), outline=(255, 255, 255), width=P(4))
    else:
        d.text((P(cx), P(196)), sc.get("contacto", "DESCONOCIDO"), font=F(FX, 24), fill=(240, 240, 245), anchor="mm")
        d.text((P(cx), P(222)), sc.get("detalle", "en línea"), font=F(FB, 15), fill=mix(GREEN_TXT, (255, 255, 255), 0.3), anchor="mm")
        d.line([P(x0+14), P(244), P(x1-14), P(244)], fill=(40, 44, 54), width=P(2))
        msgs = sc.get("mensajes", [])
        n = len(msgs); step = max(0.4, (dur*0.8)/max(1, n))
        f = F(FB, 21)
        y = 270
        for i, (quien, txt) in enumerate(msgs):
            a = ease((lt-0.15-i*step)/0.25)
            if a <= 0:
                if i == int((lt-0.15)/step)+0 and quien != "yo":
                    for j in range(3):
                        bb = 4*abs(math.sin(t*6+j))
                        d.ellipse([P(206+j*18), P(y+12-bb), P(218+j*18), P(y+24-bb)], fill=(150, 155, 168))
                break
            lines = _wrap(d, txt, f, P(250))
            bw = max(d.textlength(l, font=f) for l in lines)+P(32); bh = P(30*len(lines)+20)
            mine = quien == "yo"
            bx = P(x1-34)-bw if mine else P(x0+34)
            col = mix(GREEN_TXT, (0, 0, 0), 0.35) if mine else (44, 48, 58)
            if quien == "rojo": col = (150, 30, 40)
            col = mix(mix(BG0, (0, 0, 0), 0.3), col, a)
            d.rounded_rectangle([bx, P(y), bx+bw, P(y)+bh], radius=P(16), fill=col)
            for k, l in enumerate(lines):
                d.text((bx+P(16), P(y+12+30*k)), l, font=f, fill=mix(col, (250, 250, 252), a), anchor="la")
            y += bh/S+14
    pills(d, sc, lt)
    return img, 1+0.05*ease(lt/dur)

def esc_casa(sc, t, lt, dur):
    """Edificio de enfrente de noche visto desde la ventana. ventana=[col,fila] con figura; vacia=true la deja encendida sin nadie."""
    tens = sc.get("tension")
    img = background(t, 0.5*ease(lt/0.5) if tens else 0)
    d = ImageDraw.Draw(img)
    mx, my = 560, 200
    gl = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse([P(mx-90), P(my-90), P(mx+90), P(my+90)], fill=STAR+(90,))
    gl = gl.filter(ImageFilter.GaussianBlur(P(25))); img.paste(gl, (0, 0), gl); d = ImageDraw.Draw(img)
    d.ellipse([P(mx-46), P(my-46), P(mx+46), P(my+46)], fill=mix(STAR, (255, 255, 255), 0.6))
    fx0, fy0, fx1, fy1 = 130, 300, 590, 1000
    d.rectangle([P(fx0), P(fy0), P(fx1), P(fy1)], fill=mix(BG0, (0, 0, 0), 0.35))
    d.rectangle([P(fx0-10), P(fy0-14), P(fx1+10), P(fy0)], fill=mix(BG0, (0, 0, 0), 0.5))
    cols, rows = 3, 4
    lit = sc.get("encendidas", [])
    tgt = sc.get("ventana")
    for c in range(cols):
        for r in range(rows):
            wx0 = fx0+40+c*140; wy0 = fy0+40+r*160
            box = [P(wx0), P(wy0), P(wx0+100), P(wy0+110)]
            on = [c, r] in lit or [c, r] == tgt
            if [c, r] == tgt and sc.get("parpadeo"): on = int(t*5) % 4 != 0
            d.rectangle(box, fill=mix((255, 200, 120), GREEN_TXT, 0.25) if on else mix(BG0, (0, 0, 0), 0.1))
            d.line([P(wx0+50), P(wy0), P(wx0+50), P(wy0+110)], fill=mix(BG0, (0, 0, 0), 0.5), width=P(3))
            if [c, r] == tgt and on and not sc.get("vacia"):
                a = ease((lt-0.3)/0.8)
                sil = Image.new("RGBA", img.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(sil)
                fxc, fyc = wx0+50, wy0+70; al = int(255*a)
                sd.ellipse([P(fxc-14), P(fyc-44), P(fxc+14), P(fyc-16)], fill=(8, 6, 6, al))
                sd.rounded_rectangle([P(fxc-26), P(fyc-18), P(fxc+26), P(fyc+40)], radius=P(14), fill=(8, 6, 6, al))
                img.paste(sil, (0, 0), sil); d = ImageDraw.Draw(img)
                if a > 0.9 and (lt % 3) > 0.12:
                    for sg in (-1, 1): d.ellipse([P(fxc+sg*6-3), P(fyc-34), P(fxc+sg*6+3), P(fyc-28)], fill=(240, 240, 235))
    # marco de nuestra ventana y protagonista de espaldas
    fr = mix(BG1, (0, 0, 0), 0.4)
    d.rectangle([0, 0, P(720), P(60)], fill=fr); d.rectangle([0, P(1040), P(720), P(1280)], fill=fr)
    d.rectangle([0, 0, P(50), P(1280)], fill=fr); d.rectangle([P(670), 0, P(720), P(1280)], fill=fr)
    man_back(d, 360, 1250, 1.0)
    pills(d, sc, lt)
    return img, 1+0.06*ease(lt/dur)

def fondo_final(t):
    if BG3D: return BG3D[max(BG3D)].copy()
    return background(t)

def esc_eleccion(sc, t, lt, dur):
    if G is not None and es_tu(G):
        i = sc.get("fondo_escena")
        img = BG3D[i].copy() if i in BG3D else fondo_final(t)
        tarjetas(img, sc, t, lt, dur)
        return img, 1.0
    img = fondo_final(t)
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
    img = fondo_final(t)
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
def escena(sc, t, lt, dur, speaking=False, idx=None):
    tp = sc["tipo"]
    if tp == "3d": return esc_3d(sc, t, lt, dur, idx)
    if tp == "espalda": return esc_espalda(sc, t, lt, dur)
    if tp == "cara": return esc_cara(sc, t, lt, dur, speaking)
    if tp == "monitor": return esc_monitor(sc, t, lt, dur, speaking)
    if tp == "registro": return esc_registro(sc, t, lt, dur)
    if tp == "pasillo": return esc_pasillo(sc, t, lt, dur)
    if tp == "eleccion": return esc_eleccion(sc, t, lt, dur)
    if tp == "continuara": return esc_continuara(sc, t, lt, dur)
    if tp == "movil": return esc_movil(sc, t, lt, dur)
    if tp == "casa": return esc_casa(sc, t, lt, dur)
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
    global G
    G = g
    aplicar_estilo(g)
    m = g.get("miniatura", {})
    sc = dict(g["escenas"][m.get("escena", 0)])
    sc["pills"] = []; sc["texto_pantalla"] = None
    t = 1.0
    if sc["tipo"] == "3d":
        import tempfile
        idx = m.get("escena", 0)
        sc3 = dict(sc); sc3["camara"] = dict(sc.get("camara", {}))
        if "momento" in m:  # fracción del movimiento de cámara (0-1)
            c = sc3["camara"]; k = m["momento"]
            for a_, b_ in (("desde", "hasta"), ("hacia", "mira_fin")):
                if a_ in c and b_ in c: c[a_] = [x+(y-x)*k for x, y in zip(c[a_], c[b_])]
            c.pop("hasta", None); c.pop("mira_fin", None)
        gg = dict(g); gg["escenas"] = list(g["escenas"]); gg["escenas"][idx] = sc3
        tmp = tempfile.mkdtemp()
        DIR3D.clear(); DIR3D.update(render3d(gg, [(idx, 2)], tmp))
        img, _ = esc_3d(sc3, t, 0.0, 3.0, idx)
        img = Image.blend(img, vignette(img), 0.6)
        subprocess.run(["rm", "-rf", tmp])
    else:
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
    img, z = escena(sc, t, lt, dur, speaking, i)
    sub = sc.get("subtitulo", limpia(sc["voz"]))
    if es_tu(G):
        subtitle_tu(img, sub, s0, s0+(s1-s0)*0.95, t)
        marca(img)
    elif es3d(G) and tp not in ("eleccion", "continuara"):
        subtitle_top(img, sub, s0, s0+(s1-s0)*0.92, t)
    else:
        sy = 880 if tp not in ("continuara",) else 830
        subtitle(img, sub, s0, s0+(s1-s0)*0.92, t, y=sy)
    img = Image.blend(img, vignette(img), 0.5) if es3d(G) and (tp == "3d" or es_tu(G)) else vignette(img)
    if z > 1:
        cw, ch = int(P(W)/z), int(P(H)/z)
        x0, y0 = (P(W)-cw)//2, (P(H)-ch)//2
        img = img.crop((x0, y0, x0+cw, y0+ch))
    img = img.resize((OW, OH), Image.LANCZOS)
    if lt < 0.1 and i > 0:
        img = Image.blend(img, Image.new("RGB", img.size, (0, 0, 0)), 1-lt/0.1)
    return np.asarray(img, dtype=np.uint8).tobytes()

def _init(g, tm, dirs=None):
    global G, T, PILL_Y
    G, T = g, tm
    aplicar_estilo(g)
    PILL_Y = 300 if es3d(g) else 60
    DIR3D.clear(); BG3D.clear()
    if dirs:
        DIR3D.update({int(k): v for k, v in dirs.items()})
        for i in DIR3D:
            fs = sorted(x for x in os.listdir(DIR3D[i]) if x.endswith(".png"))
            sc = g["escenas"][i]
            im = gradua(Image.open(os.path.join(DIR3D[i], fs[-1])).convert("RGB"), sc, 9)
            im = im.resize((P(W), P(H)), Image.BILINEAR).filter(ImageFilter.GaussianBlur(P(9)))
            BG3D[i] = Image.blend(im, Image.new("RGB", im.size, (0, 0, 0)), 0.55)

def render3d(g, tomas, base):
    """tomas: lista (indice_escena, frames). Lanza Blender en 2 procesos en paralelo. Devuelve {i: carpeta}."""
    here = os.path.dirname(os.path.abspath(__file__))
    dirs = {i: os.path.join(base, f"esc{i:02d}") for i, _ in tomas}
    # reutilizar escenas ya renderizadas (si se cortó un render a medias)
    hechas = [(i, nf) for i, nf in tomas if os.path.isdir(dirs[i]) and len([x for x in os.listdir(dirs[i]) if x.endswith(".png")]) >= nf]
    if hechas: print("  reutilizo escenas ya hechas:", [i for i, _ in hechas])
    tomas = [t for t in tomas if t not in hechas]
    if not tomas: return dirs
    # Un proceso de Blender por escena (2 a la vez): Blender acumula memoria de una escena a otra
    # y con varias escenas por proceso el sistema lo mataba (sin memoria). Cada escena se reintenta 3 veces.
    os.makedirs(base, exist_ok=True)
    env = dict(os.environ, LIBGL_ALWAYS_SOFTWARE="1")
    n0 = int(os.environ.get("XVFB_N", "91"))
    pend = [(i, nf, 0) for i, nf in sorted(tomas, key=lambda x: -x[1])]
    activos = {}  # slot -> (proc, i, nf, intento)
    while pend or activos:
        for slot in range(int(os.environ.get("SLOTS3D", "2"))):  # SLOTS3D=1 = una escena cada vez (menos memoria)
            if slot not in activos and pend:
                i, nf, it = pend.pop(0)
                job = {"estilo": {"protagonista": g.get("protagonista", {}), "muneco": g.get("muneco")},
                       "tomas": [{"escena": g["escenas"][i], "frames": nf, "salida": dirs[i]+"/"}]}
                jp = os.path.join(base, f"job_esc{i:02d}.json")
                json.dump(job, open(jp, "w"), ensure_ascii=False)
                logf = open(jp[:-5]+".log", "w")
                pr = subprocess.Popen(["xvfb-run", "-a", "-n", str(n0+slot), "-s", "-screen 0 1280x1280x24", "python3",
                                       os.path.join(here, "motor3d.py"), jp], env=env, stdout=logf, stderr=subprocess.STDOUT)
                pr.logp = jp[:-5]+".log"; logf.close()
                activos[slot] = (pr, i, nf, it)
        time.sleep(2)
        for slot, (pr, i, nf, it) in list(activos.items()):
            if pr.poll() is None: continue
            out = open(pr.logp).read()
            del activos[slot]
            for l in out.splitlines():
                if "toma 3D" in l or "Error" in l or "Traceback" in l: print("  ", l.strip())
            if pr.returncode:
                if it < 2: print(f"  escena {i} falló (intento {it+1}); reintento"); pend.append((i, nf, it+1))
                else: print(out[-3000:]); raise SystemExit("Fallo en el render 3D")
    return dirs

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
    dirs = None
    if any(e["tipo"] == "3d" for e in g["escenas"]):
        tomas = []
        for i, (r, e) in enumerate(zip(tm, g["escenas"])):
            if e["tipo"] != "3d": continue
            if muestras and not any(r[0] <= ts < r[1] for ts in muestras): continue
            tomas.append((i, int(math.ceil((r[1]-r[0])*FPS3D))+2))
        import time; t3 = time.time()
        dirs = render3d(g, tomas, out+".3d")
        print(f"  render 3D: {time.time()-t3:.0f}s")
    _init(g, tm, dirs)
    for i, (r, e) in enumerate(zip(tm, g["escenas"])):
        print(f"  escena {i+1} {e['tipo']:10s} {r[0]:6.2f}-{r[1]:6.2f}  voz {r[2]:6.2f}-{r[3]:6.2f}  {limpia(e['voz'])[:50]}")
    print(f"  duración total {end:.2f}s")
    if muestras:
        base = os.path.splitext(out)[0]
        for ts in muestras:
            Image.frombytes("RGB", (OW, OH), frame(ts)).save(f"{base}_{ts:05.2f}.png")
        return
    wav = out+".musica.wav"
    musica(wav, tm, end)
    nf = int(end*FPS)
    tmpv = out+".v.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{OW}x{OH}", "-r", str(FPS),
                           "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-profile:v", "high", "-tune", "film", "-pix_fmt", "yuv420p", tmpv], stdin=subprocess.PIPE)
    with Pool(os.cpu_count(), initializer=_init, initargs=(g, tm, dirs)) as pool:
        for k, buf in enumerate(pool.imap(frame, [i/FPS for i in range(nf)], chunksize=4)):
            ff.stdin.write(buf)
            if k % 150 == 0: print(f"  fotograma {k}/{nf}", flush=True)
    ff.stdin.close(); ff.wait()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmpv, "-i", audio, "-i", wav, "-filter_complex",
                    "[1:a]volume=1.0,apad[v];[2:a]volume=0.32[m];[v][m]amix=inputs=2:duration=shortest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{end:.2f}", "-movflags", "+faststart", out], check=True)
    os.remove(tmpv); os.remove(wav)
    if dirs: subprocess.run(["rm", "-rf", out+".3d"])
    print("  listo:", out)

if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--miniatura":
        miniatura(json.load(open(a[1])), a[2]); print("  miniatura:", a[2]); sys.exit()
    m = None
    if "--muestras" in a:
        i = a.index("--muestras"); m = [float(x) for x in a[i+1].split(",")]; a = a[:i]+a[i+2:]
    render(a[0], a[1], a[2], m)
