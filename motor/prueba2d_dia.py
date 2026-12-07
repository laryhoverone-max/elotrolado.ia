"""Prueba 2D plano DE DÍA (sin audio) — pedida por el dueño el 7-dic-2026.
Historia nueva: «El crucero» (te despiertas en un crucero vacío en mitad del mar).
Usa los mismos personajes/colores de muestra2d.py (piel, pelo, ropa de la chica).

python3 motor/prueba2d_dia.py salida.mp4 [--muestras 2,6,11]
"""
import math, os, random, subprocess, sys
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import muestra2d as m2
m2.SS = 1  # en vídeo, sin supermuestreo (P() usa SS global)
from muestra2d import P, F, FB, FX, capa, brillo, degradado, chica_cuerpo, cara, PIEL, PIEL_S, CHAQ, CAMI

W, H, FPS = 1080, 1920, 30
rnd = random.Random

# ------------------------------------------------------------------ guion (tiempos en s)
ESCENAS = [  # (inicio, fin, funcion)
    (0.0, 5.0, "cubierta"),
    (5.0, 10.0, "chica"),
    (10.0, 14.5, "movil"),
    (14.5, 18.5, "cara"),
    (18.5, 24.5, "piscina"),
    (24.5, 31.0, "eleccion"),
]
FRASES = [
    (0.3, 2.6, "Te despiertas en la tumbona."),
    (2.6, 5.0, "Y el crucero está vacío."),
    (5.2, 7.6, "Ni camareros. Ni música."),
    (7.6, 10.0, "Ni un solo pasajero."),
    (10.2, 12.2, "Te llega un mensaje."),
    (12.2, 14.5, "«No mires a la piscina.»"),
    (14.6, 16.4, "Pero ya es tarde."),
    (16.4, 18.5, "Ya has mirado."),
    (18.6, 21.2, "Todos los pasajeros están ahí."),
    (21.2, 24.5, "Quietos. Sonriendo. Mirándote."),
    (24.6, 27.4, "¿Qué haces?"),
]
PASTILLAS = [
    (0.6, 5.0, "12:00 · EN MITAD DEL MAR", (230, 140, 40)),
    (5.2, 10.0, "TÚ", (50, 120, 210)),
    (10.2, 14.5, "NÚMERO DESCONOCIDO", (205, 60, 60)),
    (18.8, 24.5, "NO PARPADEAN", (205, 60, 60)),
]
DUR = ESCENAS[-1][1]

# ------------------------------------------------------------------ colores de día
CIELO_A, CIELO_B = (64, 150, 232), (178, 222, 252)
MAR_A, MAR_B = (22, 98, 170), (40, 150, 205)
MADERA, MADERA_L = (206, 156, 104), (180, 132, 86)
BLANCO = (248, 248, 244)
AGUA, AGUA_L = (64, 200, 222), (150, 236, 245)

def ease(x): x = max(0.0, min(1.0, x)); return x*x*(3-2*x)

def cielo(img, t, sol=(860, 260)):
    degradado(img, CIELO_A, CIELO_B, 0, 980)
    brillo(img, sol[0], sol[1], 260, (255, 246, 200), 0.55)
    d = ImageDraw.Draw(img)
    d.ellipse([sol[0]-90, sol[1]-90, sol[0]+90, sol[1]+90], fill=(255, 250, 220))
    for i, (x, y, s) in enumerate(((180, 330, 1.0), (560, 210, 0.7), (980, 520, 0.8))):  # nubes que se mueven
        x = (x + t*12*(1+i*0.3)) % (W+400) - 200
        for dx, dy, r in ((0, 0, 60), (60, -25, 70), (125, 0, 58), (60, 15, 60)):
            d.ellipse([x+dx*s-r*s, y+dy*s-r*s, x+dx*s+r*s, y+dy*s+r*s], fill=(255, 255, 255))

def mar(img, t, y0=900, y1=1130):
    degradado(img, MAR_B, MAR_A, y0, y1)
    d = ImageDraw.Draw(img)
    rng = rnd(5)
    for _ in range(46):
        y = rng.uniform(y0+8, y1-6); k = (y-y0)/(y1-y0)
        x = (rng.uniform(0, W) + t*(20+40*k)) % (W+100) - 50
        w = 20+60*k
        d.line([(x, y), (x+w, y)], fill=(170, 220, 245), width=max(2, int(2+3*k)))

def barandilla(img, y=1100):
    d = ImageDraw.Draw(img)
    for yy in (y-150, y-75):
        d.rounded_rectangle([0, yy-7, W, yy+7], radius=7, fill=BLANCO)
    for x in range(-20, W+60, 120):
        d.rectangle([x-6, y-150, x+6, y], fill=(226, 228, 228))

def cubierta_suelo(img, y0=1100):
    d = ImageDraw.Draw(img)
    d.rectangle([0, y0, W, H], fill=MADERA)
    vx = W/2  # punto de fuga
    for i in range(-14, 15):
        d.line([(vx+i*26, y0), (vx+i*190, H)], fill=MADERA_L, width=3)
    for k in range(1, 9):
        yy = y0 + (H-y0)*(k/9)**1.6
        d.line([(0, yy), (W, yy)], fill=(196, 146, 96), width=2)

def tumbona(d, x, y, s=1.0, toalla=(60, 170, 210)):
    u = lambda v: v*s
    d.polygon([(x-u(150), y), (x+u(80), y), (x+u(150), y-u(70)), (x+u(95), y-u(80)), (x+u(60), y-u(20)), (x-u(150), y-u(20))], fill=BLANCO)
    d.polygon([(x-u(130), y-u(20)), (x+u(55), y-u(20)), (x+u(90), y-u(65)), (x+u(120), y-u(62)), (x+u(70), y-u(6)), (x-u(130), y-u(6))], fill=toalla)
    for px in (-130, 60):
        d.rectangle([x+u(px), y, x+u(px+10), y+u(40)], fill=(200, 200, 200))

def sombrilla(d, x, y, s, col, t):
    sw = math.sin(t*2.3+x)*4*s
    d.rectangle([x-4*s, y-260*s, x+4*s, y], fill=(235, 235, 230))
    d.pieslice([x-140*s+sw, y-330*s, x+140*s+sw, y-190*s], 180, 360, fill=col)
    for k in (-0.5, 0.0, 0.5):
        d.line([(x+sw, y-330*s+2), (x+k*140*s+sw, y-260*s)], fill=tuple(max(0, c-35) for c in col), width=int(3*s)+1)

def zoom(img, z, cx=0.5, cy=0.5, dx=0, dy=0):
    if z <= 1.0001 and not dx and not dy: return img
    w, h = W/z, H/z
    x0 = min(max(0, (W-w)*cx + dx), W-w); y0 = min(max(0, (H-h)*cy + dy), H-h)
    return img.resize((W, H), Image.BICUBIC, box=(x0, y0, x0+w, y0+h))

# ------------------------------------------------------------------ personaje animado
PELO_C = (34, 24, 22); CEJA = (28, 20, 18)

def cara2(img, cx, cy, r, miedo=0.5, mira=(0.0, 0.0), cierre=0.0, gotas=0.0, t=0.0):
    """Como muestra2d.cara pero con mirada (pupilas que se mueven), parpadeo y gotas de sudor que caen."""
    d = ImageDraw.Draw(img)
    for sx in (-1, 1):
        d.ellipse([cx+sx*r*0.98-r*0.16, cy-r*0.05, cx+sx*r*0.98+r*0.16, cy+r*0.3], fill=PIEL_S)
    d.ellipse([cx-r, cy-r*1.08, cx+r, cy+r*1.02], fill=PIEL)
    capa(img, lambda d_: d_.ellipse([cx-r*0.95, cy+r*0.25, cx+r*0.95, cy+r*1.05], fill=PIEL_S+(120,)), blur=r*0.12)
    d = ImageDraw.Draw(img)
    for sx in (-1, 1):
        ex, ey = cx+sx*r*0.36, cy+r*0.02
        rw, rh = r*0.2, r*(0.17+0.06*miedo)
        if cierre > 0.85:
            d.arc([ex-rw, ey-rh*0.6, ex+rw, ey+rh*0.6], 10, 170, fill=CEJA, width=max(2, int(r*0.05)))
        else:
            hh = rh*(1-cierre)
            d.ellipse([ex-rw, ey-hh, ex+rw, ey+hh], fill=(246, 242, 236))
            pr = min(r*(0.1-0.035*miedo), hh*0.9)
            px, py = ex+mira[0]*rw*0.55, ey+mira[1]*hh*0.4
            d.ellipse([px-pr, py-pr, px+pr, py+pr], fill=(22, 16, 14))
            d.ellipse([px+pr*0.1, py-pr*0.7, px+pr*0.5, py-pr*0.1], fill=(255, 255, 255))
        bx0, bx1 = ex-sx*r*0.22, ex+sx*r*0.24
        by_in = ey-rh-r*(0.16+0.12*miedo); by_out = ey-rh-r*0.06
        d.line([(bx0, by_in), (bx1, by_out)], fill=CEJA, width=max(2, int(r*0.11)))
        for xx, yy in ((bx0, by_in), (bx1, by_out)):
            q = r*0.055; d.ellipse([xx-q, yy-q, xx+q, yy+q], fill=CEJA)
    d.line([(cx+r*0.02, cy+r*0.12), (cx+r*0.08, cy+r*0.36), (cx-r*0.04, cy+r*0.4)], fill=PIEL_S, width=max(2, int(r*0.05)), joint="curve")
    mw, mh = r*(0.12+0.04*miedo), r*(0.05+0.1*miedo)
    d.ellipse([cx-mw, cy+r*0.6-mh, cx+mw, cy+r*0.6+mh], fill=(70, 24, 26))
    m2.rizos(d, cx, cy-r*0.15, r, PELO_C, (60, 44, 38))
    if gotas > 0:
        rg = rnd(9)
        for i in range(7):
            gx = cx+rg.uniform(-0.8, 0.8)*r; gy0 = cy+rg.uniform(-0.55, 0.3)*r
            if abs(gx-cx) < r*0.15: continue
            gy = gy0 + ((t*0.35+rg.random()) % 1.0)*r*0.5  # caen despacio
            g = r*rg.uniform(0.045, 0.07)*min(1, gotas)
            d.ellipse([gx-g, gy-g*1.3, gx+g, gy+g*1.3], fill=(225, 230, 240))
            d.ellipse([gx-g*0.4, gy-g*0.9, gx+g*0.1, gy-g*0.3], fill=(255, 255, 255))

def chica(img, cx, top, s=1.0, fase=0.0, anda=0.0, mira=(0, 0), cierre=0.0, miedo=0.4):
    """Chica de frente, cuerpo entero, con ciclo de andar (anda 0-1), brazos que se balancean, mirada y parpadeo."""
    d = ImageDraw.Draw(img)
    u = lambda v: v*s
    bob = abs(math.sin(fase))*u(10)*anda
    hy = top+u(95)-bob
    for k, sx in enumerate((-1, 1)):  # piernas: una sube mientras la otra apoya
        lift = max(0, math.sin(fase+k*math.pi))*u(34)*anda
        x = cx+sx*u(22)
        d.rounded_rectangle([x-u(24), hy+u(330), x+u(24), hy+u(640)-lift+bob], radius=int(u(22)), fill=m2.PANT)
        d.rounded_rectangle([x+sx*u(4)-u(34), hy+u(615)-lift+bob, x+sx*u(4)+u(34), hy+u(660)-lift+bob], radius=int(u(18)), fill=(30, 30, 34))
    d.rounded_rectangle([cx-u(78), hy+u(110), cx+u(78), hy+u(360)], radius=int(u(48)), fill=CAMI)
    for sx in (-1, 1):
        d.rounded_rectangle([cx+sx*u(52)-u(36), hy+u(110), cx+sx*u(52)+u(36), hy+u(370)], radius=int(u(30)), fill=CHAQ)
    for k, sx in enumerate((-1, 1)):  # brazos balanceándose (en contrafase con las piernas)
        sw = math.sin(fase+k*math.pi)*u(28)*anda
        x = cx+sx*u(98)
        d.line([(x, hy+u(140)), (x+sx*u(6)+sw*0.3, hy+u(340)-abs(sw)*0.4)], fill=CHAQ, width=int(u(40)))
        d.ellipse([x-u(20), hy+u(120), x+u(20), hy+u(160)], fill=CHAQ)
        hx, hy2 = x+sx*u(6)+sw*0.3, hy+u(345)-abs(sw)*0.4
        d.ellipse([hx-u(24), hy2-u(10), hx+u(24), hy2+u(38)], fill=PIEL)
    d.rounded_rectangle([cx-u(20), hy+u(60), cx+u(20), hy+u(125)], radius=int(u(10)), fill=PIEL_S)
    cara2(img, cx+mira[0]*u(6), hy, u(82), miedo=miedo, mira=mira, cierre=cierre)

def parpadeo(t, cada=2.7, off=0.0):
    x = (t+off) % cada
    return max(0.0, 1-abs(x-0.08)/0.08) if x < 0.16 else 0.0

def gaviota(d, x, y, s, t):
    a = math.sin(t*9)*14*s
    d.line([(x-30*s, y-a), (x, y+6*s), (x+30*s, y-a)], fill=(250, 250, 250), width=int(5*s)+1, joint="curve")

def pelota(d, x, y, r, ang):
    d.ellipse([x-r, y-r, x+r, y+r], fill=(250, 250, 250))
    for i, c in enumerate(((235, 70, 70), (60, 140, 230), (250, 200, 40))):
        a0 = math.degrees(ang)+i*120
        d.pieslice([x-r, y-r, x+r, y+r], a0, a0+60, fill=c)
    d.ellipse([x-r*0.18, y-r*0.18, x+r*0.18, y+r*0.18], fill=(250, 250, 250))

# ------------------------------------------------------------------ escenas
def esc_cubierta(t, k):
    img = Image.new("RGB", (W, H)); cielo(img, t); mar(img, t)
    d = ImageDraw.Draw(img)
    for i in range(3):
        gaviota(d, (t*(110+i*30)+i*400) % (W+300)-150, 420+i*90+math.sin(t*1.5+i)*25, 0.8+i*0.25, t+i)
    barandilla(img); cubierta_suelo(img)
    d = ImageDraw.Draw(img)
    d.polygon([(40, 1250), (470, 1250), (520, 1420), (-10, 1420)], fill=AGUA)
    for i in range(5):
        yy = 1270+i*30; ph = t*2.2+i
        d.line([(30+14*math.sin(ph), yy), (470+14*math.sin(ph+1), yy)], fill=AGUA_L, width=3)
    sombrilla(d, 760, 1330, 1.0, (240, 110, 70), t*1.6)
    sombrilla(d, 230, 1250, 0.75, (60, 180, 160), t*1.6+1)
    for x, y, s, c in ((700, 1500, 1.0, (60, 170, 210)), (330, 1620, 1.25, (240, 190, 60)), (860, 1760, 1.45, (230, 100, 90))):
        tumbona(d, x, y, s, c)
    # toalla que ondea con el viento sobre la barandilla
    pts = [(600+i*22, 960+math.sin(t*6-i*0.8)*10*(i/8)) for i in range(9)]
    d.polygon(pts+[(p[0], p[1]+70) for p in reversed(pts)], fill=(240, 190, 60))
    # pelota de playa que rueda sola por la cubierta
    px = -80 + (W+160)*ease(k*1.1)
    pelota(d, px, 1700-abs(math.sin(k*9))*40, 55, k*14)
    return zoom(img, 1.14-0.04*k, 0.15+0.7*ease(k), 0.75)

def esc_chica(t, k):
    img = Image.new("RGB", (W, H)); cielo(img, t, sol=(200, 240)); mar(img, t, 860, 1060)
    barandilla(img, 1060); cubierta_suelo(img, 1060)
    d = ImageDraw.Draw(img)
    tumbona(d, 160, 1580, 1.1, (60, 170, 210)); tumbona(d, 960, 1500, 0.9, (240, 190, 60))
    gaviota(d, (t*140) % (W+300)-150, 480+math.sin(t*1.3)*30, 1.1, t)
    andar = 1.0 if k < 0.42 else max(0.0, 1-(k-0.42)/0.06)
    cx = 120 + 420*ease(min(1, k/0.46))
    # mirada: al pararse mira a un lado, al otro, y de golpe al frente
    if k < 0.5: mira = (0.3, 0)
    elif k < 0.66: mira = (-1, 0)
    elif k < 0.82: mira = (1, 0)
    else: mira = (0, 0.3)
    capa(img, lambda d_: d_.ellipse([cx-180, 1650, cx+180, 1720], fill=(120, 80, 50, 120)), blur=12)
    resp = math.sin(t*2.2)*4
    chica(img, cx, 860+resp, 1.08, fase=t*8.5, anda=andar, mira=mira, cierre=parpadeo(t, 2.1),
          miedo=0.3+0.5*ease((k-0.6)/0.3))
    return zoom(img, 1.12+0.06*k, 0.2+0.3*ease(min(1, k/0.46)), 0.55)

def telefono(img, t, k, oy=0.0, vib=0.0):
    d = ImageDraw.Draw(img)
    sx = math.sin(t*70)*vib*10
    x0, y0, x1, y1 = 250+sx, 470+oy, 830+sx, 1630+oy
    d.rounded_rectangle([x0-14, y0-14, x1+14, y1+14], radius=80, fill=(30, 30, 36))
    d.rounded_rectangle([x0, y0, x1, y1], radius=66, fill=(242, 244, 248))
    d.rounded_rectangle([x0, y0, x1, y0+190], radius=66, fill=(228, 232, 240))
    d.rectangle([x0, y0+120, x1, y0+190], fill=(228, 232, 240))
    d.ellipse([x0+40, y0+70, x0+130, y0+160], fill=(150, 156, 170))
    d.text((x0+85, y0+115), "?", font=F(FX, 50), fill=(255, 255, 255), anchor="mm")
    d.text((x0+160, y0+95), "Número desconocido", font=F(FB, 36), fill=(30, 30, 40))
    escribiendo = any(a-0.1 < k < a for a, _ in MSGS)
    d.text((x0+160, y0+140), "escribiendo…" if escribiendo else "en línea", font=F(FB, 26), fill=(40, 160, 90))
    y = y0+250
    for aparece, txt in MSGS:
        if k < aparece-0.1: break
        f = F(FB, 38)
        if k < aparece:  # burbuja con los tres puntitos
            d.rounded_rectangle([x0+36, y, x0+186, y+80], radius=30, fill=(255, 255, 255), outline=(220, 222, 230), width=2)
            for j in range(3):
                b = (math.sin(t*10-j)+1)/2
                d.ellipse([x0+70+j*36-9, y+40-9-b*6, x0+70+j*36+9, y+40+9-b*6], fill=(150, 156, 170))
            break
        a = ease((k-aparece)/0.06)
        w = d.textlength(txt, font=f)+60
        yy = y + (1-a)*30
        col = (255, 255, 255) if "piscina" not in txt else (255, 222, 222)
        d.rounded_rectangle([x0+36, yy, x0+36+w, yy+86], radius=30, fill=col, outline=(220, 222, 230), width=2)
        d.text((x0+66, yy+43), txt, font=f, fill=(30, 30, 40), anchor="lm")
        y += 110
    d.ellipse([x0-90, y1-330, x0+90, y1-110], fill=PIEL)
    d.rounded_rectangle([x0-60, y1-200, x1+60, y1+260], radius=120, fill=PIEL)
    d.ellipse([x1-40, y1-380, x1+70, y1-250], fill=PIEL_S)
    d.rounded_rectangle([x0-120, y1+140, x1+120, max(H, y1+140)+400], radius=120, fill=CHAQ)

MSGS = [(0.25, "¿Estás en la cubierta?"), (0.5, "No mires a la piscina."), (0.75, "Por favor.")]

def esc_movil(t, k):
    img = Image.new("RGB", (W, H)); cielo(img, t); mar(img, t); barandilla(img); cubierta_suelo(img)
    img = img.filter(ImageFilter.GaussianBlur(14))
    vib = max((1-abs(k-a)/0.05) if abs(k-a) < 0.05 else 0 for a, _ in MSGS)
    telefono(img, t, k, oy=700*(1-ease(k/0.15)) + math.sin(t*2.5)*8, vib=vib)
    return zoom(img, 1.02+0.08*k, 0.5, 0.45, dx=math.sin(t*1.7)*6, dy=math.sin(t*2.1)*5)

def esc_cara(t, k):
    img = Image.new("RGB", (W, H)); cielo(img, t, sol=(880, 300)); mar(img, t, 1000, 1250); barandilla(img, 1250)
    img = img.filter(ImageFilter.GaussianBlur(10))
    d = ImageDraw.Draw(img)
    resp = math.sin(t*5)*8*ease(k/0.3)  # respiración agitada
    d.rounded_rectangle([110, 1560+resp, 970, 2300], radius=260, fill=CAMI)
    for sx in (-1, 1):
        d.rounded_rectangle([540+sx*300-170, 1560+resp, 540+sx*300+170, 2300], radius=200, fill=CHAQ)
    d.rounded_rectangle([470, 1380+resp*0.5, 610, 1600], radius=50, fill=PIEL_S)
    temb = math.sin(t*40)*4*ease((k-0.45)/0.3)
    if k < 0.18: mira = (-1, 0.1)
    elif k < 0.32: mira = (1, 0.1)
    elif k < 0.42: mira = (-0.6, 0.6)
    else: mira = (0, 0)
    cara2(img, 540+temb, 1060+resp*0.4, 330, miedo=0.4+0.6*ease((k-0.4)/0.3), mira=mira,
          cierre=parpadeo(t, 1.7, 0.6), gotas=ease((k-0.3)/0.3), t=t)
    return zoom(img, 1.0+0.12*ease(k), 0.5, 0.45)

def cabeza_piscina(d, x, y, r, piel, pelo, mira, sonrisa):
    d.ellipse([x-r, y-r*1.08, x+r, y+r], fill=piel)
    d.chord([x-r*1.02, y-r*1.15, x+r*1.02, y+r*0.25], 180, 360, fill=pelo)
    for sx in (-1, 1):
        ex, ey = x+sx*r*0.36, y+r*0.08
        d.ellipse([ex-r*0.2, ey-r*0.2, ex+r*0.2, ey+r*0.2], fill=(252, 252, 248))
        px = ex+mira*r*0.11
        d.ellipse([px-r*0.06, ey-r*0.06, px+r*0.06, ey+r*0.06], fill=(10, 10, 10))
    sw = 0.35+0.25*sonrisa
    d.arc([x-r*sw, y+r*0.1, x+r*sw, y+r*(0.45+0.3*sonrisa)], 15, 165, fill=(90, 30, 30), width=max(3, int(r*0.08)))

def esc_piscina(t, k):
    img = Image.new("RGB", (W, H)); cielo(img, t); mar(img, t, 880, 1000); barandilla(img, 1000)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1000, W, H], fill=MADERA)
    d.polygon([(140, 1060), (940, 1060), (1120, 1880), (-40, 1880)], fill=(240, 240, 236))
    d.polygon([(170, 1080), (910, 1080), (1080, 1860), (0, 1860)], fill=AGUA)
    for i in range(7):
        yy = 1120+i*110; ph = t*1.8+i
        d.line([(60+24*math.sin(ph), yy), (W-60+24*math.sin(ph+1), yy)], fill=AGUA_L, width=3)
    rng = rnd(3)
    pieles = [(176, 118, 84), (226, 190, 160), (120, 80, 56), (210, 160, 120), (240, 205, 180), (150, 100, 70)]
    pelos = [(34, 24, 22), (120, 80, 40), (20, 18, 18), (200, 170, 90), (90, 50, 30)]
    filas = [(1150, 34, 7), (1290, 48, 6), (1460, 66, 5), (1660, 86, 4)]
    giro = ease((k-0.25)/0.06)  # todos giran los ojos hacia ti a la vez
    for fy, r, n in filas:
        a = (fy-1080)/(1860-1080); xl = 170-170*a; xr = 910+170*a
        for i in range(n):
            x = xl+(xr-xl)*(i+0.5)/n + rng.uniform(-10, 10)
            m0 = rng.choice((-1, 1))*rng.uniform(0.6, 1)
            sube = r*0.5*ease((k-0.55)/0.4) if (fy == 1660 and i == 1) else 0  # uno se levanta despacio
            y = fy + math.sin(t*1.6+i+fy)*4 - sube
            cabeza_piscina(d, x, y, r, rng.choice(pieles), rng.choice(pelos), m0*(1-giro), ease((k-0.35)/0.3))
            d.rectangle([x-r*1.3, fy+r*0.85+math.sin(t*1.6+i+fy)*4, x+r*1.3, fy+r*1.45], fill=AGUA)
            d.line([(x-r*1.2, fy+r*0.86+math.sin(t*1.6+i+fy)*4), (x+r*1.2, fy+r*0.86+math.sin(t*1.6+i+fy)*4)], fill=AGUA_L, width=max(2, int(r*0.08)))
    sac = math.sin(t*30)*6*ease((k-0.25)/0.05)*(1-ease((k-0.35)/0.1))  # sacudida al girarse
    img = zoom(img, 1.02+0.2*ease(k), 0.5, 0.42, dx=sac)
    rojo = 0.24*ease((k-0.3)/0.6)
    if rojo > 0: img = Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), rojo)
    return img

_MINI = {}
def mini(nombre):
    if nombre not in _MINI:
        f = {"mar": lambda: esc_cubierta(1.0, 0.0), "piscina": lambda: esc_piscina(2.0, 0.6)}[nombre]
        im = f()
        box = (0, 640, W, 1240) if nombre == "mar" else (0, 1000, W, 1600)
        _MINI[nombre] = im.crop(box).resize((900, 500))
    return _MINI[nombre]

def esc_eleccion(t, k):
    img = Image.new("RGB", (W, H)); degradado(img, (30, 60, 110), (12, 22, 44))
    d = ImageDraw.Draw(img)
    for i, (letra, txt, col, nom, y) in enumerate((("A", "Saltas al mar y nadas", (240, 140, 40), "mar", 300),
                                                  ("B", "Bajas al comedor a buscar al capitán", (60, 130, 230), "piscina", 860))):
        a = ease((k-0.03-i*0.1)/0.1)
        if a <= 0: continue
        xx = 90 + (1-a)*(W if i else -W) + math.sin(t*2+i)*6
        yy = y + math.sin(t*1.6+i*2)*8
        img.paste(mini(nom), (int(xx), int(yy)))
        d.rounded_rectangle([xx-4, yy-4, xx+904, yy+504], radius=26, outline=col, width=8)
        pr = 45 + 6*math.sin(t*5+i)
        d.ellipse([xx+65-pr, yy+65-pr, xx+65+pr, yy+65+pr], fill=col)
        d.text((xx+65, yy+65), letra, font=F(FX, 52), fill=(255, 255, 255), anchor="mm")
        f = F(FX, 40); tw = d.textlength(txt, font=f)
        d.rounded_rectangle([xx+130, yy+30, xx+130+tw+40, yy+100], radius=20, fill=(0, 0, 0))
        d.text((xx+150, yy+65), txt, font=f, fill=(255, 255, 255), anchor="lm")
    if k > 0.72:
        a = ease((k-0.72)/0.1)
        capa(img, lambda d_: d_.rectangle([0, 0, W, H], fill=(8, 10, 20, int(225*a))))
        d = ImageDraw.Draw(img)
        z = 1+0.04*math.sin(t*4)
        d.text((W/2, 820), "CONTINUARÁ", font=F(FX, int(96*z)), fill=(255, 255, 255), anchor="mm")
        d.text((W/2, 930), "EL CRUCERO · PARTE 1", font=F(FB, 44), fill=(200, 205, 220), anchor="mm")
        for j, (l, c) in enumerate((("A", (240, 140, 40)), ("B", (60, 130, 230)))):
            x = W/2 + (j*2-1)*130; rr = 80+6*math.sin(t*5+j*1.5)
            d.ellipse([x-rr, 1140-rr, x+rr, 1140+rr], fill=c)
            d.text((x, 1140), l, font=F(FX, 90), fill=(255, 255, 255), anchor="mm")
        d.text((W/2, 1320), "La parte 2 la decides tú", font=F(FB, 44), fill=(220, 224, 235), anchor="mm")
    return img

FUN = {"cubierta": esc_cubierta, "chica": esc_chica, "movil": esc_movil, "cara": esc_cara, "piscina": esc_piscina, "eleccion": esc_eleccion}

# ------------------------------------------------------------------ textos (ABAJO, sin marca de agua)
Y_SUB = 1400

def subtitulos(img, t):
    for a, b, txt in FRASES:
        if a <= t < b:
            pal = txt.split()
            act = min(len(pal)-1, int((t-a)/(max(0.1, (b-a)*0.8))*len(pal)))
            d = ImageDraw.Draw(img)
            fr, fb = F(FB, 64), F(FX, 68)
            sp = d.textlength(" ", font=fr)
            fonts = [fb if i == act else fr for i in range(len(pal))]
            lineas, cur, wcur = [], [], 0
            for i, (w, f) in enumerate(zip(pal, fonts)):
                ww = d.textlength(w, font=f)
                if cur and wcur+sp+ww > 920: lineas.append(cur); cur, wcur = [], 0
                cur.append(i); wcur += (sp if wcur else 0)+ww
            lineas.append(cur)
            y = Y_SUB
            for ln in lineas:
                lw = sum(d.textlength(pal[i], font=fonts[i]) for i in ln)+sp*(len(ln)-1)
                x = W/2-lw/2
                for i in ln:
                    col = (255, 214, 40) if i == act else (255, 255, 255)
                    d.text((x, y), pal[i], font=fonts[i], fill=col, stroke_width=7, stroke_fill=(16, 18, 28))
                    x += d.textlength(pal[i], font=fonts[i])+sp
                y += 86
            return

def pastillas(img, t):
    for a, b, txt, col in PASTILLAS:
        if a <= t < b:
            d = ImageDraw.Draw(img); f = F(FX, 30)
            w = d.textlength(txt, font=f)+56; y = Y_SUB-100
            d.rounded_rectangle([W/2-w/2, y, W/2+w/2, y+60], radius=30, fill=col)
            d.text((W/2, y+30), txt, font=f, fill=(255, 255, 255), anchor="mm")

def frame(t):
    for a, b, nom in ESCENAS:
        if a <= t < b or (nom == "eleccion" and t >= a):
            img = FUN[nom](t, (t-a)/(b-a)); break
    for a, b, nom in ESCENAS[1:]:
        if 0 <= t-a < 0.25:
            img = Image.blend(Image.new("RGB", (W, H), (255, 255, 255) if nom == "cara" else (0, 0, 0)), img, (t-a)/0.25)
    if t < ESCENAS[-1][0]:
        subtitulos(img, t); pastillas(img, t)
    else:
        subtitulos(img, t)
    return img.tobytes()

# ------------------------------------------------------------------ miniatura: letras llamativas ABAJO y centradas
def miniatura(out, titulo="EL CRUCERO", parte=1):
    img = esc_piscina(2.0, 0.62)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    for y in range(1000, H, 4):  # oscurecer abajo para que el texto resalte
        ld.rectangle([0, y, W, y+4], fill=(6, 6, 14, int(215*((y-1000)/(H-1000))**0.9)))
    img.paste(lay, (0, 0), lay)
    d = ImageDraw.Draw(img)
    f = F(FK if os.path.exists(FK) else FX, 150)
    while d.textlength(titulo, font=f) > 980: f = F(FK if os.path.exists(FK) else FX, f.size-6)
    y = 1330  # dentro del recorte 3:4 del perfil (y 240-1680)
    d.text((W/2+8, y+10), titulo, font=f, fill=(0, 0, 0), anchor="mm", stroke_width=14, stroke_fill=(0, 0, 0))
    d.text((W/2, y), titulo, font=f, fill=(255, 214, 40), anchor="mm", stroke_width=12, stroke_fill=(14, 14, 22))
    fp = F(FX, 64); txt = f"PARTE {parte}"; tw = d.textlength(txt, font=fp)
    d.rounded_rectangle([W/2-tw/2-44, y+105, W/2+tw/2+44, y+205], radius=50, fill=(220, 40, 50))
    d.text((W/2, y+155), txt, font=fp, fill=(255, 255, 255), anchor="mm")
    d.text((W/2, y+265), "TÚ ELIGES · A o B", font=F(FX, 44), fill=(255, 255, 255), anchor="mm", stroke_width=5, stroke_fill=(14, 14, 22))
    img.save(out, "JPEG", quality=92)

FK = "/usr/share/fonts/opentype/inter/Inter-Black.otf"

if __name__ == "__main__":
    out = sys.argv[1]
    if "--miniatura" in sys.argv:
        miniatura(out); print("  miniatura:", out); sys.exit()
    if "--muestras" in sys.argv:
        ts = [float(x) for x in sys.argv[sys.argv.index("--muestras")+1].split(",")]
        for ts_ in ts:
            Image.frombytes("RGB", (W, H), frame(ts_)).save(f"{os.path.splitext(out)[0]}_{ts_:05.2f}.png")
        sys.exit()
    nf = int(DUR*FPS)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out],
                          stdin=subprocess.PIPE)
    with Pool(os.cpu_count()) as pool:
        for i, buf in enumerate(pool.imap(frame, [i/FPS for i in range(nf)], chunksize=6)):
            ff.stdin.write(buf)
            if i % 150 == 0: print(f"  fotograma {i}/{nf}", flush=True)
    ff.stdin.close(); ff.wait()
    print("  listo:", out)
