import math, os, random, subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, S, FPS, DUR = 720, 1280, 2, 30, 10.0
OUT = "/home/claude/m1/frames"; os.makedirs(OUT, exist_ok=True)
FB = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FX = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
fcache = {}
def F(path, size):
    k = (path, size)
    if k not in fcache: fcache[k] = ImageFont.truetype(path, int(size*S))
    return fcache[k]
def P(v): return int(v*S)
def clamp(x, a=0, b=1): return max(a, min(b, x))
def ease(x): x = clamp(x); return 0.5-0.5*math.cos(math.pi*x)
def lerp(a, b, t): return a+(b-a)*t
def mix(c1, c2, t): return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))

SKIN, SKIN_D = (242, 196, 155), (214, 158, 118)
HAIR, NAVY, ORANGE = (58, 44, 76), (44, 50, 82), (204, 136, 48)
PHONE, IRIS = (22, 26, 38), (64, 140, 140)
GREEN_TXT = (150, 225, 170)

random.seed(4)
STARS = [(random.random()*W, random.random()*H, random.random()) for _ in range(70)]

def background(t, tint=(0, 0, 0), tint_a=0.0):
    img = Image.new("RGB", (P(W), P(H)))
    d = ImageDraw.Draw(img)
    for y in range(0, P(H), 4):
        k = y/P(H)
        c = mix((16, 24, 36), (6, 8, 13), k)
        if tint_a: c = mix(c, tint, tint_a*(0.4+0.6*k))
        d.rectangle([0, y, P(W), y+4], fill=c)
    for x, y, b in STARS:
        a = 0.25+0.35*(0.5+0.5*math.sin(t*1.5+b*20))
        c = mix((16, 24, 36), (120, 140, 170), a*b)
        r = P(1.2)
        d.ellipse([P(x)-r, P(y)-r, P(x)+r, P(y)+r], fill=c)
    return img

def vignette(img):
    v = Image.new("L", img.size, 0)
    dv = ImageDraw.Draw(v)
    dv.ellipse([-P(200), -P(150), P(W+200), P(H+150)], fill=255)
    v = v.filter(ImageFilter.GaussianBlur(P(120)))
    black = Image.new("RGB", img.size, (0, 0, 0))
    return Image.composite(img, black, v)

def pill(d, cx, y, text, col, size=22, fill=(10, 14, 20)):
    f = F(FB, size)
    tw = d.textlength(text, font=f)
    pw, ph = tw+P(36), P(size*1.75)
    x0 = P(cx)-pw/2
    d.rounded_rectangle([x0, P(y), x0+pw, P(y)+ph], radius=ph/2, fill=fill, outline=col, width=P(2.5))
    d.text((P(cx), P(y)+ph/2), text, font=f, fill=col, anchor="mm")

def subtitle(img, words, t0, t1, t, y=890):
    """words revealed progressively: spoken = white, upcoming = dim."""
    d = ImageDraw.Draw(img)
    f = F(FB, 46)
    n = len(words)
    k = clamp((t-t0)/max(0.01, (t1-t0)*0.85))
    shown = k*n
    lines, cur = [], []
    for w in words:
        test = " ".join(cur+[w])
        if d.textlength(test, font=f) > P(W-110) and cur: lines.append(cur); cur = [w]
        else: cur.append(w)
    lines.append(cur)
    yy = P(y)
    idx = 0
    sp = d.textlength(" ", font=f)
    for ln in lines:
        lw = sum(d.textlength(w, font=f) for w in ln)+sp*(len(ln)-1)
        x = P(W)/2-lw/2
        for w in ln:
            a = clamp(shown-idx)
            col = mix((70, 76, 88), (255, 255, 255), a)
            d.text((x+P(2), yy+P(3)), w, font=f, fill=(0, 0, 0))
            d.text((x, yy), w, font=f, fill=col)
            x += d.textlength(w, font=f)+sp
            idx += 1
        yy += P(60)

def man_back(d, cx, by, sc=1.0):
    def p(v): return P(v*sc)
    # shoulders
    d.rounded_rectangle([P(cx)-p(95), P(by)-p(70), P(cx)+p(95), P(by)+p(120)], radius=p(70), fill=NAVY)
    d.rectangle([P(cx)-p(92), P(by)-p(5), P(cx)+p(92), P(by)+p(8)], fill=ORANGE)
    d.rectangle([P(cx)-p(14), P(by)-p(100), P(cx)+p(14), P(by)-p(62)], fill=SKIN_D)
    # ears + head
    d.ellipse([P(cx)-p(62), P(by)-p(160), P(cx)-p(40), P(by)-p(128)], fill=SKIN_D)
    d.ellipse([P(cx)+p(40), P(by)-p(160), P(cx)+p(62), P(by)-p(128)], fill=SKIN_D)
    d.ellipse([P(cx)-p(52), P(by)-p(210), P(cx)+p(52), P(by)-p(92)], fill=(34, 28, 44))

def light_cone(img, cx, top, bot, a):
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    for i in range(30):
        k = i/30
        y0 = lerp(P(top), P(bot), k); y1 = lerp(P(top), P(bot), k+1/30)
        hw = lerp(P(60), P(190), k)
        ld.rectangle([P(cx)-hw, y0, P(cx)+hw, y1], fill=(255, 190, 90, int(a*70*(1-k*0.6))))
    lay = lay.filter(ImageFilter.GaussianBlur(P(10)))
    img.paste(lay, (0, 0), lay)
    d = ImageDraw.Draw(img)
    # hatch + ladder
    d.polygon([(P(cx-80), P(top)), (P(cx+80), P(top)-P(30)), (P(cx+86), P(top)-P(18)), (P(cx-74), P(top)+P(12))], fill=(120, 130, 150))
    for side in (-28, 28):
        d.line([P(cx+side), P(top), P(cx+side), P(bot-120)], fill=(70, 80, 100), width=P(5))
    for y in range(int(top)+30, int(bot)-120, 42):
        d.line([P(cx-28), P(y), P(cx+28), P(y)], fill=(70, 80, 100), width=P(4))

def face(img, cx, cy, sc, t, talk=False, mood="worried", pal=None, scan=False):
    """front close-up face with headphones, as in the reference."""
    d = ImageDraw.Draw(img)
    def p(v): return P(v*sc)
    skin, skin_d, hair, navy, orange, phone, iris = SKIN, SKIN_D, HAIR, NAVY, ORANGE, PHONE, IRIS
    if pal: skin, skin_d, hair, navy, orange, phone, iris = pal
    X, Y = P(cx), P(cy)
    # torso
    d.rounded_rectangle([X-p(260), Y+p(170), X+p(260), Y+p(900)], radius=p(160), fill=navy)
    d.rectangle([X-p(260), Y+p(430), X+p(260), Y+p(470)], fill=orange)
    d.rectangle([X-p(45), Y+p(110), X+p(45), Y+p(200)], fill=skin_d)
    # headphone band
    d.arc([X-p(205), Y-p(250), X+p(205), Y+p(150)], 190, 350, fill=phone, width=p(26))
    # head with shading
    d.ellipse([X-p(170), Y-p(185), X+p(170), Y+p(190)], fill=skin_d)
    d.ellipse([X-p(165), Y-p(185), X+p(165), Y+p(165)], fill=skin)
    # hair cap
    d.chord([X-p(172), Y-p(200), X+p(172), Y+p(40)], 180, 360, fill=hair)
    for hx in (-60, -10, 40):
        d.ellipse([X+p(hx-28), Y-p(225), X+p(hx+28), Y-p(170)], fill=hair)
    d.arc([X-p(120), Y-p(175), X+p(120), Y-p(40)], 205, 335, fill=mix(hair, (255, 255, 255), 0.18), width=p(8))
    # ear cups
    for s in (-1, 1):
        d.ellipse([X+s*p(170)-p(48), Y-p(55), X+s*p(170)+p(48), Y+p(95)], fill=phone)
        d.ellipse([X+s*p(170)-p(30), Y-p(35), X+s*p(170)+p(30), Y+p(75)], fill=mix(phone, (255, 255, 255), 0.06))
    # blush
    for s in (-1, 1):
        d.ellipse([X+s*p(85)-p(36), Y+p(40), X+s*p(85)+p(36), Y+p(72)], fill=mix(skin, (230, 120, 120), 0.45))
    # eyes
    blink = (t % 3.3) < 0.11
    wide = 1.25 if mood == "shock" else 1.0
    for s in (-1, 1):
        ex, ey = X+s*p(62), Y-p(5)
        r = p(36)*wide
        if blink:
            d.line([ex-r, ey, ex+r, ey], fill=(30, 20, 20), width=p(5))
        else:
            d.ellipse([ex-r, ey-r*0.92, ex+r, ey+r*0.92], fill=(250, 250, 250), outline=(40, 30, 30), width=p(3))
            ir = r*0.58
            lx = p(4)*math.sin(t*0.7)
            d.ellipse([ex-ir+lx, ey-ir, ex+ir+lx, ey+ir], fill=iris)
            d.ellipse([ex-ir*0.5+lx, ey-ir*0.5, ex+ir*0.5+lx, ey+ir*0.5], fill=(15, 20, 25))
            d.ellipse([ex-ir*0.15+lx+p(6), ey-ir*0.65, ex+ir*0.35+lx+p(6), ey-ir*0.15], fill=(255, 255, 255))
            d.arc([ex-r, ey-r*0.92, ex+r, ey+r*0.92], 200, 340, fill=(40, 30, 30), width=p(6))
        # brows (worried: inner up)
        bx = ex
        inner = -s
        ys = (p(6), -p(8)) if s < 0 else (-p(8), p(6))
        d.line([bx-p(42), Y-p(68)+ys[0], bx+p(42), Y-p(68)+ys[1]], fill=(40, 30, 40), width=p(8))
    # nose
    d.arc([X-p(10), Y+p(20), X+p(14), Y+p(62)], 120, 260, fill=skin_d, width=p(5))
    # mouth
    m = (0.35+0.65*abs(math.sin(t*13))) if talk else 0.35
    if mood == "shock": m = 0.9
    d.ellipse([X-p(16), Y+p(95)-p(14)*m, X+p(16), Y+p(95)+p(14)*m], fill=(70, 20, 30))
    if scan:
        for yy in range(Y-p(260), Y+p(520), p(6)):
            d.line([X-p(300), yy, X+p(300), yy], fill=mix(skin_d, (0, 0, 0), 0.5), width=1)

GPAL = ((140, 210, 150), (95, 160, 110), (40, 70, 50), (30, 60, 40), (70, 120, 80), (15, 35, 22), (40, 90, 60))

def monitor(img, x, y, w, h, label, t, noise=0.0, red=0.0, stamp="DÍA 48 · 03:14:07"):
    d = ImageDraw.Draw(img)
    border = mix((44, 54, 66), (200, 40, 50), red)
    d.rounded_rectangle([P(x)-P(8), P(y)-P(8), P(x+w)+P(8), P(y+h)+P(8)], radius=P(22), fill=(12, 16, 22), outline=border, width=P(3))
    scr = Image.new("RGB", (P(w), P(h)))
    sd = ImageDraw.Draw(scr)
    for yy in range(0, P(h), 4):
        k = abs(yy/P(h)-0.45)
        sd.rectangle([0, yy, P(w), yy+4], fill=mix((26, 52, 34), (8, 18, 12), k*1.6))
    return scr, border

def finish_monitor(img, scr, x, y, w, h, label, t, noise, border, stamp):
    sd = ImageDraw.Draw(scr)
    if noise > 0:
        rnd = random.Random(int(t*30))
        for _ in range(int(900*noise)):
            px, py = rnd.random()*P(w), rnd.random()*P(h)
            g = rnd.randint(60, 200)
            sd.rectangle([px, py, px+P(2), py+P(2)], fill=(g//3, g, g//2))
    for yy in range(0, P(h), P(4)):
        sd.line([0, yy, P(w), yy], fill=(0, 0, 0), width=1)
    rb = int(t*25) % P(h)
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

def silhouette(scr, cx, cy, a, sc=1.0):
    lay = Image.new("RGBA", scr.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    al = int(255*a)
    ld.ellipse([P(cx-48*sc), P(cy-150*sc), P(cx+48*sc), P(cy-50*sc)], fill=(3, 8, 5, al))
    ld.rounded_rectangle([P(cx-95*sc), P(cy-50*sc), P(cx+95*sc), P(cy+160*sc)], radius=P(60*sc), fill=(3, 8, 5, al))
    for s in (-1, 1):
        ld.ellipse([P(cx+s*18*sc-7*sc), P(cy-110*sc), P(cx+s*18*sc+7*sc), P(cy-100*sc)], fill=(230, 240, 230, int(al*0.9)))
    scr.paste(lay, (0, 0), lay)

# ---------------- timeline ----------------
SC = [
    (0.0, 1.75, "s1", "Habéis escogido la B.".split()),
    (1.75, 4.35, "s2", "Me acerqué al interfono y pregunté: «¿Quién eres?»".split()),
    (4.35, 6.75, "s3", "La voz tardó en responder…".split()),
    (6.75, 10.0, "s4", "«Soy tú. Dentro de tres días.»".split()),
]

def frame(t):
    for t0, t1, name, words in SC:
        if t0 <= t < t1: break
    lt = t-t0
    if name == "s1":
        img = background(t)
        light_cone(img, 360, 170, 1000, 1.0)
        d = ImageDraw.Draw(img)
        man_back(d, 360, 1130, 1.15)
        pill(d, 360, 60, "DÍA 48", (120, 220, 170))
        pill(d, 360, 112, "HABÉIS ESCOGIDO · B", (245, 175, 70))
        z = 1+0.04*ease(lt/1.75)
    elif name == "s2":
        img = background(t)
        face(img, 360, 470, 1.32, t, talk=True, mood="worried")
        d = ImageDraw.Draw(img)
        pill(d, 360, 60, "EL HOMBRE", (130, 190, 240))
        z = 1+0.03*ease(lt/2.6)
    elif name == "s3":
        img = background(t)
        x, y, w, h = 60, 150, 600, 680
        scr, border = monitor(img, x, y, w, h, "INTERFONO · TRAMPILLA", t)
        silhouette(scr, 300, 420, ease((lt-0.4)/1.6))
        finish_monitor(img, scr, x, y, w, h, "INTERFONO · TRAMPILLA", t, 0.6-0.4*ease(lt/2), border, "DÍA 48 · 03:14:07")
        z = 1+0.05*ease(lt/2.4)
    else:
        red = 0.5+0.5*math.sin(lt*6) if lt > 0.4 else 0
        img = background(t, (90, 8, 16), 0.55*ease(lt/0.6))
        x, y, w, h = 60, 150, 600, 680
        scr, border = monitor(img, x, y, w, h, "INTERFONO · TRAMPILLA", t, red=red)
        sub = Image.new("RGB", scr.size)
        face(scr, 300, 330, 0.85, t+1.3, talk=(lt < 2.2), mood="worried", pal=GPAL, scan=True)
        sd = ImageDraw.Draw(scr)
        if lt > 0.6:
            sd.text((P(w/2), P(h-90)), "SOY TÚ.", font=F(FX, 30), fill=GREEN_TXT, anchor="mm")
        glitch = 0.9 if 2.9 < lt < 3.1 else (0.25 if lt < 0.25 else 0.08)
        finish_monitor(img, scr, x, y, w, h, "INTERFONO · TRAMPILLA", t, glitch, border, "DÍA 51 · 03:14:07")
        z = 1+0.08*ease(lt/3.0)
    subtitle(img, words, t0, t1, t)
    img = vignette(img)
    if z > 1:
        cw, ch = int(P(W)/z), int(P(H)/z)
        x0, y0 = (P(W)-cw)//2, (P(H)-ch)//2
        img = img.crop((x0, y0, x0+cw, y0+ch)).resize((P(W), P(H)), Image.BICUBIC)
    # cut flash between scenes
    if lt < 0.12 and t > 0.1:
        img = Image.blend(img, Image.new("RGB", img.size, (0, 0, 0)), 1-lt/0.12)
    return img.resize((W, H), Image.LANCZOS)

if __name__ == "__main__":
    import sys
    n = int(DUR*FPS)
    for i in range(n):
        frame(i/FPS).save(f"{OUT}/{i:04d}.png")
    print("frames", n)
