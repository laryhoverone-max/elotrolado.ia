"""Muestra de estilo 2D plano (vectorial) para comparar con el 3D. Pedida por el dueño el 5-dic-2026.

python3 motor/muestra2d.py carpeta_salida
Genera 3 fotogramas 1080x1920 (bosque con linterna, cara de miedo, Leo entre los árboles).
"""
import math, os, random, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
SS = 2  # superm
FB = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FX = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
FM = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"

def P(v): return int(v*SS)
def F(path, s): return ImageFont.truetype(path, P(s))

def lienzo(): return Image.new("RGB", (P(W), P(H)), (0, 0, 0))

def degradado(img, top, bot, y0=0, y1=H):
    d = ImageDraw.Draw(img)
    for y in range(P(y0), P(y1)):
        k = (y-P(y0))/max(1, P(y1)-P(y0))
        d.line([(0, y), (P(W), y)], fill=tuple(int(a+(b-a)*k) for a, b in zip(top, bot)))

def capa(img, dibujo, alpha=255, blur=0):
    """Dibuja con transparencia: dibujo(draw) sobre una capa RGBA que se funde con img."""
    L = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dibujo(ImageDraw.Draw(L))
    if blur: L = L.filter(ImageFilter.GaussianBlur(P(blur)))
    if alpha < 255:
        a = L.split()[3].point(lambda v: v*alpha//255); L.putalpha(a)
    img.paste(L, (0, 0), L)

def brillo(img, x, y, r, col, fuerza=0.8):
    capa(img, lambda d: d.ellipse([P(x-r), P(y-r), P(x+r), P(y+r)], fill=col+(int(255*fuerza),)), blur=r*0.45)

def vineta(img, k=0.75):
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).ellipse([P(-250), P(-150), P(W+250), P(H+150)], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(P(220)))
    oscuro = Image.new("RGB", img.size, (0, 0, 0))
    img.paste(Image.composite(img, Image.blend(img, oscuro, k), m))

def particulas(img, n, zona, col, seed=1, rmax=4):
    rng = random.Random(seed)
    def dib(d):
        for _ in range(n):
            x = rng.uniform(zona[0], zona[2]); y = rng.uniform(zona[1], zona[3]); r = rng.uniform(1.2, rmax)
            d.ellipse([P(x-r), P(y-r), P(x+r), P(y+r)], fill=col+(rng.randint(60, 200),))
    capa(img, dib)

def arbol(d, x, base, alto, ancho, copa, tronco, borde=None):
    d.rectangle([P(x-ancho*0.09), P(base-alto*0.45), P(x+ancho*0.09), P(base)], fill=tronco)
    for i in range(3):
        yb = base-alto*0.25-i*alto*0.22; w = ancho*(1-i*0.22)
        d.polygon([(P(x-w/2), P(yb)), (P(x+w/2), P(yb)), (P(x), P(yb-alto*0.42))], fill=copa)
        if borde: d.line([(P(x-w/2), P(yb)), (P(x), P(yb-alto*0.42)), (P(x+w/2), P(yb))], fill=borde, width=P(3))

def bosque_fondo(img, tinte=(0, 0, 0)):
    degradado(img, (8, 12, 28), (22, 34, 52), 0, 1250)
    degradado(img, (14, 22, 24), (6, 9, 12), 1250, H)
    particulas(img, 90, (0, 0, W, 900), (200, 215, 255), seed=4, rmax=2.6)
    d = ImageDraw.Draw(img)
    rng = random.Random(7)
    capas = [((22, 40, 52), 0.55, 1180), ((16, 30, 38), 0.8, 1250), ((10, 18, 22), 1.1, 1330)]
    for col, esc, base in capas:
        x = -60
        while x < W+80:
            a = rng.uniform(520, 760)*esc; w = rng.uniform(170, 240)*esc
            arbol(d, x, base+rng.uniform(-20, 20), a, w, col, tuple(max(0, c-6) for c in col))
            x += w*rng.uniform(0.55, 0.8)
    # suelo
    d.rectangle([0, P(1320), P(W), P(H)], fill=(9, 13, 15))
    capa(img, lambda d_: d_.ellipse([P(-200), P(1280), P(W+200), P(1420)], fill=(20, 30, 34, 255)), blur=30)

# ---------------------------------------------------------------- personajes (formas planas)
PIEL = (176, 118, 84); PIEL_S = (140, 88, 62)
PELO = (34, 24, 22); CHAQ = (86, 98, 62); CAMI = (88, 70, 118); PANT = (40, 50, 86)

def rizos(d, cx, cy, r, col, sombra):
    rng = random.Random(3)
    pts = []
    for i in range(16):
        a = math.pi*(1.02+i/15*0.96)  # arco superior
        pts.append((cx+math.cos(a)*r*1.02, cy+math.sin(a)*r*0.98))
    for i in range(10):
        a = math.pi*(0.82+i/9*0.45); pts.append((cx+math.cos(a)*r*1.1, cy+math.sin(a)*r*0.6+r*0.2))
        a2 = math.pi*(-0.27+i/9*0.45); pts.append((cx+math.cos(a2)*r*1.1, cy+math.sin(a2)*r*0.6+r*0.2))
    for x, y in pts:
        rr = r*rng.uniform(0.24, 0.32)
        d.ellipse([P(x-rr), P(y-rr), P(x+rr), P(y+rr)], fill=col)
    for x, y in pts[1:16:3]:  # brillo suave en algunos rizos
        rr = r*0.08
        d.ellipse([P(x-rr-r*0.06), P(y-rr-r*0.09), P(x+rr-r*0.06), P(y+rr-r*0.09)], fill=sombra)

def chica_cuerpo(img, cx, top, s=1.0, linterna=None):
    """Chica de frente, cuerpo entero. top = y de la coronilla. s = escala (1 = 1,0 px por unidad)."""
    d = ImageDraw.Draw(img)
    u = lambda v: v*s
    hy = top+u(95)  # centro de la cabeza
    # piernas
    for sx in (-1, 1):
        d.rounded_rectangle([P(cx+sx*u(22)-u(24)), P(hy+u(330)), P(cx+sx*u(22)+u(24)), P(hy+u(640))], radius=P(u(22)), fill=PANT)
        d.rounded_rectangle([P(cx+sx*u(26)-u(34)), P(hy+u(615)), P(cx+sx*u(26)+u(34)), P(hy+u(660))], radius=P(u(18)), fill=(30, 30, 34))
    # cuerpo: camiseta y chaqueta abierta
    d.rounded_rectangle([P(cx-u(78)), P(hy+u(110)), P(cx+u(78)), P(hy+u(360))], radius=P(u(48)), fill=CAMI)
    for sx in (-1, 1):
        d.rounded_rectangle([P(cx+sx*u(52)-u(36)), P(hy+u(110)), P(cx+sx*u(52)+u(36)), P(hy+u(370))], radius=P(u(30)), fill=CHAQ)
    # brazos
    d.rounded_rectangle([P(cx-u(118)), P(hy+u(125)), P(cx-u(78)), P(hy+u(355))], radius=P(u(20)), fill=CHAQ)
    d.ellipse([P(cx-u(122)), P(hy+u(338)), P(cx-u(74)), P(hy+u(386))], fill=PIEL)
    if linterna is not None:  # brazo derecho levantado hacia un lado con la linterna
        ax, ay = cx+u(90), hy+u(150)
        ex, ey = cx+u(230), hy+u(200)
        d.line([(P(ax), P(ay)), (P(ex), P(ey))], fill=CHAQ, width=P(u(42)))
        d.ellipse([P(ax-u(21)), P(ay-u(21)), P(ax+u(21)), P(ay+u(21))], fill=CHAQ)
        d.ellipse([P(ex-u(24)), P(ey-u(24)), P(ex+u(24)), P(ey+u(24))], fill=PIEL)
        d.rounded_rectangle([P(ex), P(ey-u(16)), P(ex+u(70)), P(ey+u(16))], radius=P(u(8)), fill=(230, 196, 60))
        linterna[:] = [ex+u(70), ey]
    else:
        d.rounded_rectangle([P(cx+u(78)), P(hy+u(125)), P(cx+u(118)), P(hy+u(355))], radius=P(u(20)), fill=CHAQ)
        d.ellipse([P(cx+u(74)), P(hy+u(338)), P(cx+u(122)), P(hy+u(386))], fill=PIEL)
    # cuello y cabeza
    d.rounded_rectangle([P(cx-u(20)), P(hy+u(60)), P(cx+u(20)), P(hy+u(125))], radius=P(u(10)), fill=PIEL_S)
    cara(img, cx, hy, u(82), miedo=0.4)

def cara(img, cx, cy, r, miedo=1.0, gotas=False):
    d = ImageDraw.Draw(img)
    for sx in (-1, 1):  # orejas
        d.ellipse([P(cx+sx*r*0.98-r*0.16), P(cy-r*0.05), P(cx+sx*r*0.98+r*0.16), P(cy+r*0.3)], fill=PIEL_S)
    d.ellipse([P(cx-r), P(cy-r*1.08), P(cx+r), P(cy+r*1.02)], fill=PIEL)
    # sombra suave del mentón
    capa(img, lambda d_: d_.ellipse([P(cx-r*0.95), P(cy+r*0.25), P(cx+r*0.95), P(cy+r*1.05)], fill=PIEL_S+(120,)), blur=r*0.12)
    d = ImageDraw.Draw(img)
    # ojos: grandes, blancos, pupila pequeña (miedo)
    for sx in (-1, 1):
        ex, ey = cx+sx*r*0.36, cy+r*0.02
        rw, rh = r*0.2, r*(0.17+0.06*miedo)
        d.ellipse([P(ex-rw), P(ey-rh), P(ex+rw), P(ey+rh)], fill=(246, 242, 236))
        pr = r*(0.1-0.035*miedo)
        d.ellipse([P(ex-pr), P(ey-pr), P(ex+pr), P(ey+pr)], fill=(22, 16, 14))
        d.ellipse([P(ex-pr*0.2+pr*0.3), P(ey-pr*0.7), P(ex+pr*0.5), P(ey-pr*0.0)], fill=(255, 255, 255))
        # ceja preocupada: sube por dentro
        bx0, bx1 = ex-sx*r*0.22, ex+sx*r*0.24
        by_in = ey-rh-r*(0.16+0.12*miedo); by_out = ey-rh-r*0.06
        d.line([(P(bx0), P(by_in)), (P(bx1), P(by_out))], fill=(28, 20, 18), width=P(r*0.11))
        for xx, yy in ((bx0, by_in), (bx1, by_out)):
            q = r*0.055; d.ellipse([P(xx-q), P(yy-q), P(xx+q), P(yy+q)], fill=(28, 20, 18))
    # nariz y boca
    d.line([(P(cx+r*0.02), P(cy+r*0.12)), (P(cx+r*0.08), P(cy+r*0.36)), (P(cx-r*0.04), P(cy+r*0.4))], fill=PIEL_S, width=P(r*0.05), joint="curve")
    mw, mh = r*(0.12+0.04*miedo), r*(0.05+0.1*miedo)
    d.ellipse([P(cx-mw), P(cy+r*0.6-mh), P(cx+mw), P(cy+r*0.6+mh)], fill=(70, 24, 26))
    rizos(d, cx, cy-r*0.15, r, PELO, (60, 44, 38))
    if gotas:
        rng = random.Random(9)
        for _ in range(7):
            gx = cx+rng.uniform(-0.8, 0.8)*r; gy = cy+rng.uniform(-0.55, 0.5)*r
            if abs(gx-cx) < r*0.15 and gy > cy: continue
            g = r*rng.uniform(0.045, 0.07)
            d.ellipse([P(gx-g), P(gy-g*1.3), P(gx+g), P(gy+g*1.3)], fill=(225, 230, 240))
            d.ellipse([P(gx-g*0.4), P(gy-g*0.9), P(gx+g*0.1), P(gy-g*0.3)], fill=(255, 255, 255))

def leo(img, cx, top, s=1.0):
    d = ImageDraw.Draw(img)
    u = lambda v: v*s
    hy = top+u(95)
    ROJA = (168, 34, 40); ROJA_S = (120, 22, 28)
    for sx in (-1, 1):
        d.rounded_rectangle([P(cx+sx*u(24)-u(26)), P(hy+u(340)), P(cx+sx*u(24)+u(26)), P(hy+u(660))], radius=P(u(24)), fill=(62, 70, 92))
    d.rounded_rectangle([P(cx-u(86)), P(hy+u(105)), P(cx+u(86)), P(hy+u(370))], radius=P(u(52)), fill=ROJA)
    d.rounded_rectangle([P(cx-u(50)), P(hy+u(270)), P(cx+u(50)), P(hy+u(330))], radius=P(u(20)), fill=ROJA_S)  # bolsillo
    d.rounded_rectangle([P(cx-u(80)), P(hy+u(70)), P(cx+u(80)), P(hy+u(140))], radius=P(u(34)), fill=ROJA_S)  # capucha
    for sx in (-1, 1):
        d.rounded_rectangle([P(cx+sx*u(104)-u(22)), P(hy+u(120)), P(cx+sx*u(104)+u(22)), P(hy+u(360))], radius=P(u(22)), fill=ROJA)
        d.ellipse([P(cx+sx*u(104)-u(24)), P(hy+u(342)), P(cx+sx*u(104)+u(24)), P(hy+u(390))], fill=(226, 196, 176))
    # cabeza: piel pálida, sonrisa demasiado ancha, ojos fijos sin parpadear
    r = u(80)
    d.ellipse([P(cx-r), P(hy-r*1.08), P(cx+r), P(hy+r)], fill=(226, 196, 176))
    d.chord([P(cx-r*1.02), P(hy-r*1.15), P(cx+r*1.02), P(hy+r*0.3)], 180, 360, fill=(62, 40, 26))
    for sx in (-1, 1):
        ex, ey = cx+sx*r*0.36, hy+r*0.05
        d.ellipse([P(ex-r*0.2), P(ey-r*0.2), P(ex+r*0.2), P(ey+r*0.2)], fill=(250, 250, 246))
        d.ellipse([P(ex-r*0.06), P(ey-r*0.06), P(ex+r*0.06), P(ey+r*0.06)], fill=(10, 10, 10))
    d.arc([P(cx-r*0.55), P(hy+r*0.1), P(cx+r*0.55), P(hy+r*0.72)], 15, 165, fill=(60, 20, 22), width=P(r*0.08))

# ---------------------------------------------------------------- textos
def subtitulo(img, palabras, actual, y=330):
    d = ImageDraw.Draw(img)
    fr, fb = F(FB, 66), F(FX, 70)
    sp = d.textlength(" ", font=fr)
    fonts = [fb if i == actual else fr for i in range(len(palabras))]
    lw = sum(d.textlength(w, font=f) for w, f in zip(palabras, fonts))+sp*(len(palabras)-1)
    x = P(W)/2-lw/2
    for i, (w, f) in enumerate(zip(palabras, fonts)):
        col = (255, 255, 255) if i == actual else (150, 154, 166)
        d.text((x+P(3), P(y)+P(3)), w, font=f, fill=(0, 0, 0))
        d.text((x, P(y)), w, font=f, fill=col)
        x += d.textlength(w, font=f)+sp

def pastilla(img, texto, col, y=470):
    d = ImageDraw.Draw(img); f = F(FX, 30)
    w = d.textlength(texto, font=f)+P(56)
    d.rounded_rectangle([P(W)/2-w/2, P(y), P(W)/2+w/2, P(y+60)], radius=P(30), fill=col)
    d.text((P(W)/2, P(y+30)), texto, font=f, fill=(255, 255, 255), anchor="mm")

def marca(img):
    ImageDraw.Draw(img).text((P(W/2), P(1560)), "@ELOTROLADO.IA", font=F(FX, 34), fill=(190, 190, 200), anchor="mm")

def final(img):
    img = img.resize((W, H), Image.LANCZOS)
    return img

# ---------------------------------------------------------------- escenas
def escena_linterna():
    img = lienzo(); bosque_fondo(img)
    # tienda con luz dentro
    d = ImageDraw.Draw(img)
    d.polygon([(P(70), P(1360)), (P(330), P(1360)), (P(200), P(1080))], fill=(44, 70, 64))
    d.polygon([(P(170), P(1360)), (P(230), P(1360)), (P(200), P(1250))], fill=(255, 196, 120))
    brillo(img, 200, 1300, 150, (255, 170, 90), 0.35)
    # hoguera casi apagada
    brillo(img, 820, 1440, 120, (255, 110, 40), 0.45)
    d = ImageDraw.Draw(img)
    for a in (-0.4, 0.4): d.line([(P(820-90*math.cos(a)), P(1460+30*math.sin(a))), (P(820+90*math.cos(a)), P(1460-30*math.sin(a)))], fill=(70, 46, 30), width=P(18))
    d.ellipse([P(800), P(1425), P(840), P(1455)], fill=(255, 140, 50))
    lt = []
    chica_cuerpo(img, 470, 690, 1.0, linterna=lt)
    # haz de luz hacia la derecha
    lx, ly = lt
    capa(img, lambda d_: d_.polygon([(P(lx), P(ly-10)), (P(W+60), P(ly-230)), (P(W+60), P(ly+330)), (P(lx), P(ly+12))], fill=(255, 240, 170, 70)), blur=10)
    capa(img, lambda d_: d_.polygon([(P(lx), P(ly-6)), (P(W+60), P(ly-120)), (P(W+60), P(ly+200)), (P(lx), P(ly+8))], fill=(255, 245, 200, 60)), blur=6)
    brillo(img, lx, ly, 40, (255, 240, 180), 0.9)
    particulas(img, 40, (lx, ly-150, W, ly+250), (255, 240, 200), seed=11, rmax=3.2)
    vineta(img, 0.7)
    subtitulo(img, ["El", "saco", "de", "Leo"], 1)
    pastilla(img, "03:00 · EL BOSQUE", (60, 130, 90))
    marca(img)
    return final(img)

def escena_cara():
    img = lienzo()
    degradado(img, (6, 8, 16), (14, 16, 30))
    particulas(img, 120, (0, 0, W, H), (190, 200, 255), seed=2, rmax=2.4)
    brillo(img, 540, 1150, 520, (60, 70, 140), 0.35)
    d = ImageDraw.Draw(img)
    # hombros y chaqueta
    d.rounded_rectangle([P(110), P(1560), P(970), P(2300)], radius=P(260), fill=CAMI)
    for sx in (-1, 1):
        d.rounded_rectangle([P(540+sx*300-170), P(1560), P(540+sx*300+170), P(2300)], radius=P(200), fill=CHAQ)
    d.rounded_rectangle([P(470), P(1380), P(610), P(1600)], radius=P(50), fill=PIEL_S)
    cara(img, 540, 1060, 330, miedo=1.0, gotas=True)
    # luz de la pantalla del móvil desde abajo
    capa(img, lambda d_: d_.ellipse([P(250), P(1150), P(830), P(1750)], fill=(150, 190, 255, 60)), blur=80)
    vineta(img, 0.65)
    subtitulo(img, ["No", "salgas", "de", "la", "tienda."], 1)
    pastilla(img, "LEO · 03:02", (60, 110, 190))
    marca(img)
    return final(img)

def escena_leo():
    img = lienzo(); bosque_fondo(img)
    leo(img, 560, 760, 0.95)
    # foco de la linterna sobre él; el resto se oscurece
    m = Image.new("L", (P(W), P(H)), 0)
    ImageDraw.Draw(m).ellipse([P(260), P(640), P(860), P(1500)], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(P(90)))
    oscuro = Image.blend(img, Image.new("RGB", img.size, (0, 0, 0)), 0.72)
    img = Image.composite(img, oscuro, m)
    brillo(img, 560, 1050, 330, (255, 235, 170), 0.12)
    # tinte rojo de tensión
    img = Image.blend(img, Image.new("RGB", img.size, (110, 0, 0)), 0.16)
    vineta(img, 0.75)
    subtitulo(img, ["Sonríe.", "Pero", "no", "parpadea."], 3)
    pastilla(img, "NO LE MIRES A LOS OJOS", (190, 50, 50))
    marca(img)
    return final(img)

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    for n, f in (("1_linterna", escena_linterna), ("2_cara", escena_cara), ("3_leo", escena_leo)):
        f().save(os.path.join(out, f"2d_{n}.png"))
        print("ok", n)
