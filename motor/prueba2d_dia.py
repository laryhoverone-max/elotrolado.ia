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

# ------------------------------------------------------------------ escenas
def esc_cubierta(t, k):
    img = Image.new("RGB", (W, H)); cielo(img, t); mar(img, t)
    barandilla(img); cubierta_suelo(img)
    d = ImageDraw.Draw(img)
    # piscina al fondo a la izquierda
    d.polygon([(40, 1250), (470, 1250), (520, 1420), (-10, 1420)], fill=AGUA)
    for i in range(5):
        yy = 1270+i*30; ph = t*1.6+i
        d.line([(30+10*math.sin(ph), yy), (470+10*math.sin(ph+1), yy)], fill=AGUA_L, width=3)
    sombrilla(d, 760, 1330, 1.0, (240, 110, 70), t)
    sombrilla(d, 230, 1250, 0.75, (60, 180, 160), t+1)
    for i, (x, y, s, c) in enumerate(((700, 1500, 1.0, (60, 170, 210)), (330, 1620, 1.25, (240, 190, 60)), (860, 1760, 1.45, (230, 100, 90)))):
        tumbona(d, x, y, s, c)
    # toalla tirada y gafas: alguien estaba aquí hace un momento
    d.rounded_rectangle([470, 1840, 640, 1880], radius=10, fill=(230, 100, 90))
    return zoom(img, 1.0+0.07*k, 0.5, 0.75)

def esc_chica(t, k):
    img = Image.new("RGB", (W, H)); cielo(img, t, sol=(200, 240)); mar(img, t, 860, 1060)
    barandilla(img, 1060); cubierta_suelo(img, 1060)
    d = ImageDraw.Draw(img)
    tumbona(d, 160, 1580, 1.1, (60, 170, 210)); tumbona(d, 960, 1500, 0.9, (240, 190, 60))
    capa(img, lambda d_: d_.ellipse([360, 1650, 720, 1720], fill=(120, 80, 50, 120)), blur=12)
    resp = math.sin(t*2.2)*4
    cx = 540 + math.sin(t*0.9)*10
    chica_cuerpo(img, cx, 860+resp, 1.08)
    return zoom(img, 1.04+0.05*k, 0.5, 0.55)

def telefono(img, t, k):
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = 250, 560, 830, 1720
    d.rounded_rectangle([x0-14, y0-14, x1+14, y1+14], radius=80, fill=(30, 30, 36))
    d.rounded_rectangle([x0, y0, x1, y1], radius=66, fill=(242, 244, 248))
    d.rounded_rectangle([x0, y0, x1, y0+190], radius=66, fill=(228, 232, 240))
    d.rectangle([x0, y0+120, x1, y0+190], fill=(228, 232, 240))
    d.ellipse([x0+40, y0+70, x0+130, y0+160], fill=(150, 156, 170))
    d.text((x0+40+45, y0+115), "?", font=F(FX, 50), fill=(255, 255, 255), anchor="mm")
    d.text((x0+160, y0+95), "Número desconocido", font=F(FB, 36), fill=(30, 30, 40))
    d.text((x0+160, y0+140), "en línea", font=F(FB, 26), fill=(40, 160, 90))
    msgs = [(0.15, "¿Estás en la cubierta?"), (0.45, "No mires a la piscina."), (0.7, "Por favor.")]
    y = y0+250
    for aparece, txt in msgs:
        if k < aparece: break
        a = ease((k-aparece)/0.08)
        f = F(FB, 38); w = d.textlength(txt, font=f)+60
        yy = y + (1-a)*20
        col = (255, 255, 255) if "piscina" not in txt else (255, 228, 228)
        d.rounded_rectangle([x0+36, yy, x0+36+w, yy+86], radius=30, fill=col, outline=(220, 222, 230), width=2)
        d.text((x0+66, yy+43), txt, font=f, fill=(30, 30, 40), anchor="lm")
        y += 110
    # mano que lo sujeta
    d.ellipse([x0-90, y1-330, x0+90, y1-110], fill=PIEL)
    d.rounded_rectangle([x0-60, y1-200, x1+60, y1+260], radius=120, fill=PIEL)
    d.ellipse([x1-40, y1-380, x1+70, y1-250], fill=PIEL_S)
    d.rounded_rectangle([x0-120, y1+140, x1+120, H+200], radius=120, fill=CHAQ)

def esc_movil(t, k):
    img = Image.new("RGB", (W, H)); cielo(img, t); mar(img, t); barandilla(img); cubierta_suelo(img)
    img = img.filter(ImageFilter.GaussianBlur(14))
    telefono(img, t, k)
    return zoom(img, 1.01+0.05*k, 0.5, 0.45, dy=math.sin(t*3)*3)

def esc_cara(t, k):
    img = Image.new("RGB", (W, H)); cielo(img, t, sol=(880, 300)); mar(img, t, 1000, 1250); barandilla(img, 1250)
    img = img.filter(ImageFilter.GaussianBlur(10))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([110, 1560, 970, 2300], radius=260, fill=CAMI)
    for sx in (-1, 1):
        d.rounded_rectangle([540+sx*300-170, 1560, 540+sx*300+170, 2300], radius=200, fill=CHAQ)
    d.rounded_rectangle([470, 1380, 610, 1600], radius=50, fill=PIEL_S)
    temb = math.sin(t*40)*3*ease((k-0.4)/0.3)
    cara(img, 540+temb, 1060, 330, miedo=0.5+0.5*ease(k/0.5), gotas=k > 0.45)
    return zoom(img, 1.0+0.08*ease(k), 0.5, 0.5)

def cabeza_piscina(d, x, y, r, piel, pelo, seed):
    d.ellipse([x-r, y-r*1.08, x+r, y+r], fill=piel)
    d.chord([x-r*1.02, y-r*1.15, x+r*1.02, y+r*0.25], 180, 360, fill=pelo)
    for sx in (-1, 1):
        ex, ey = x+sx*r*0.36, y+r*0.08
        d.ellipse([ex-r*0.2, ey-r*0.2, ex+r*0.2, ey+r*0.2], fill=(252, 252, 248))
        d.ellipse([ex-r*0.06, ey-r*0.06, ex+r*0.06, ey+r*0.06], fill=(10, 10, 10))
    d.arc([x-r*0.55, y+r*0.1, x+r*0.55, y+r*0.75], 15, 165, fill=(90, 30, 30), width=max(3, int(r*0.08)))

def esc_piscina(t, k):
    img = Image.new("RGB", (W, H)); cielo(img, t); mar(img, t, 880, 1000); barandilla(img, 1000)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1000, W, H], fill=MADERA)
    d.polygon([(140, 1060), (940, 1060), (1120, 1880), (-40, 1880)], fill=(240, 240, 236))
    d.polygon([(170, 1080), (910, 1080), (1080, 1860), (0, 1860)], fill=AGUA)
    rng = rnd(3)
    pieles = [(176, 118, 84), (226, 190, 160), (120, 80, 56), (210, 160, 120), (240, 205, 180), (150, 100, 70)]
    pelos = [(34, 24, 22), (120, 80, 40), (20, 18, 18), (200, 170, 90), (90, 50, 30)]
    filas = [(1150, 34, 7), (1290, 48, 6), (1460, 66, 5), (1660, 86, 4)]
    for fy, r, n in filas:  # de atrás hacia delante
        a = (fy-1080)/(1860-1080); xl = 170-170*a; xr = 910+170*a
        for i in range(n):
            x = xl+(xr-xl)*(i+0.5)/n + rng.uniform(-10, 10)
            y = fy + math.sin(t*1.3+i+fy)*3
            cabeza_piscina(d, x, y, r, rng.choice(pieles), rng.choice(pelos), i)
            # el agua les llega a la barbilla
            d.rectangle([x-r*1.3, y+r*0.85, x+r*1.3, y+r*1.4], fill=AGUA)
            d.line([(x-r*1.2, y+r*0.86), (x+r*1.2, y+r*0.86)], fill=AGUA_L, width=max(2, int(r*0.08)))
    for i in range(7):
        yy = 1120+i*110; ph = t*1.4+i
        d.line([(60+20*math.sin(ph), yy), (W-60+20*math.sin(ph+1), yy)], fill=AGUA_L, width=3)
    img = zoom(img, 1.0+0.16*ease(k), 0.5, 0.42)
    rojo = 0.22*ease((k-0.35)/0.6)
    if rojo > 0: img = Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), rojo)
    return img

_MINI = {}
def mini(nombre):
    if nombre not in _MINI:
        f = {"mar": lambda: esc_cubierta(1.0, 0.0), "piscina": lambda: esc_piscina(2.0, 0.0)}[nombre]
        im = f()
        box = (0, 640, W, 1240) if nombre == "mar" else (0, 1000, W, 1600)
        _MINI[nombre] = im.crop(box).resize((900, 500))
    return _MINI[nombre]

def esc_eleccion(t, k):
    img = Image.new("RGB", (W, H)); degradado(img, (30, 60, 110), (12, 22, 44))
    d = ImageDraw.Draw(img)
    for i, (letra, txt, col, nom, y) in enumerate((("A", "Saltas al mar y nadas", (240, 140, 40), "mar", 640),
                                                  ("B", "Bajas al comedor a buscar al capitán", (60, 130, 230), "piscina", 1220))):
        a = ease((k-0.05-i*0.12)/0.1)
        if a <= 0: continue
        yy = y + (1-a)*60
        im = mini(nom)
        img.paste(im, (90, int(yy)))
        d.rounded_rectangle([86, yy-4, 994, yy+504], radius=26, outline=col, width=8)
        d.ellipse([110, yy+20, 200, yy+110], fill=col)
        d.text((155, yy+65), letra, font=F(FX, 52), fill=(255, 255, 255), anchor="mm")
        f = F(FX, 40); tw = d.textlength(txt, font=f)
        d.rounded_rectangle([220, yy+30, 220+tw+40, yy+100], radius=20, fill=(0, 0, 0))
        d.text((240, yy+65), txt, font=f, fill=(255, 255, 255), anchor="lm")
    if k > 0.72:
        a = ease((k-0.72)/0.1)
        capa(img, lambda d_: d_.rectangle([0, 0, W, H], fill=(8, 10, 20, int(225*a))))
        d = ImageDraw.Draw(img)
        d.text((W/2, 820), "CONTINUARÁ", font=F(FX, 96), fill=(255, 255, 255), anchor="mm")
        d.text((W/2, 930), "EL CRUCERO · PARTE 1", font=F(FB, 44), fill=(200, 205, 220), anchor="mm")
        for j, (l, c) in enumerate((("A", (240, 140, 40)), ("B", (60, 130, 230)))):
            x = W/2 + (j*2-1)*130
            d.ellipse([x-80, 1060, x+80, 1220], fill=c)
            d.text((x, 1140), l, font=F(FX, 90), fill=(255, 255, 255), anchor="mm")
        d.text((W/2, 1320), "La parte 2 la decides tú", font=F(FB, 44), fill=(220, 224, 235), anchor="mm")
    return img

FUN = {"cubierta": esc_cubierta, "chica": esc_chica, "movil": esc_movil, "cara": esc_cara, "piscina": esc_piscina, "eleccion": esc_eleccion}

# ------------------------------------------------------------------ textos
def subtitulos(img, t):
    for a, b, txt in FRASES:
        if a <= t < b:
            pal = txt.split()
            act = min(len(pal)-1, int((t-a)/(max(0.1, (b-a)*0.8))*len(pal)))
            d = ImageDraw.Draw(img)
            fr, fb = F(FB, 64), F(FX, 68)
            sp = d.textlength(" ", font=fr)
            fonts = [fb if i == act else fr for i in range(len(pal))]
            # partir en líneas de máx. ~900 px
            lineas, cur, wcur = [], [], 0
            for i, (w, f) in enumerate(zip(pal, fonts)):
                ww = d.textlength(w, font=f)
                if cur and wcur+sp+ww > 920: lineas.append(cur); cur, wcur = [], 0
                cur.append(i); wcur += (sp if wcur else 0)+ww
            lineas.append(cur)
            y = 250
            for ln in lineas:
                lw = sum(d.textlength(pal[i], font=fonts[i]) for i in ln)+sp*(len(ln)-1)
                x = W/2-lw/2
                for i in ln:
                    col = (255, 255, 255) if i <= act else (215, 220, 230)
                    d.text((x, y), pal[i], font=fonts[i], fill=col, stroke_width=6, stroke_fill=(20, 24, 36))
                    x += d.textlength(pal[i], font=fonts[i])+sp
                y += 86
            return y

def pastillas(img, t, y):
    for a, b, txt, col in PASTILLAS:
        if a <= t < b:
            d = ImageDraw.Draw(img); f = F(FX, 30)
            w = d.textlength(txt, font=f)+56; y = max(y+20, 440)
            d.rounded_rectangle([W/2-w/2, y, W/2+w/2, y+60], radius=30, fill=col)
            d.text((W/2, y+30), txt, font=f, fill=(255, 255, 255), anchor="mm")

def frame(t):
    for a, b, nom in ESCENAS:
        if a <= t < b or (nom == "eleccion" and t >= a):
            img = FUN[nom](t, (t-a)/(b-a)); break
    # fundido corto entre escenas
    for a, b, nom in ESCENAS[1:]:
        if 0 <= t-a < 0.25:
            img = Image.blend(Image.new("RGB", (W, H), (255, 255, 255) if nom == "cara" else (0, 0, 0)), img, (t-a)/0.25)
    y = subtitulos(img, t) or 250
    pastillas(img, t, y)
    if t < ESCENAS[-1][0]: ImageDraw.Draw(img).text((W/2, 1580), "@ELOTROLADO.IA", font=F(FX, 32), fill=(255, 255, 255), anchor="mm",
                             stroke_width=3, stroke_fill=(30, 30, 40))
    return img.tobytes()

if __name__ == "__main__":
    out = sys.argv[1]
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
