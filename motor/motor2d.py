"""ESTILO PREDETERMINADO (aprobado por el dueño el 8-dic-2026): 2D plano, de día, colores vivos, mucho movimiento,
subtítulos ABAJO (palabra actual en amarillo), sin marca de agua, miniatura con el título grande abajo.
Los personajes malos o inquietantes llevan cara de malo (cejas en V, ojos entornados) salvo que la historia lo oculte.

  python3 motor/motor2d.py guiones/X.json voz.mp3 videos/X.mp4 [--muestras 3,10.5]
  python3 motor/motor2d.py --miniatura guiones/X.json videos/X.jpg

Guion: "estilo": "2d-dia", "protagonista" y opcional "malo" (spec de personaje), "escenas" con "tipo" y "voz".
Spec de personaje: piel, piel_s, pelo, peinado (rizos|corto|largo), camiseta, chaqueta (o null), chaleco, gorra, pantalon, malo (true).
Tipos de escena: gafas (cuando), cine (modo alterna|giro, cuando), acomodador, pantalla_cine (cuando), fila5, delata, mano5 (cuando), busca5, senalan (cuando), creditos (cuando), salta5, empuja5, sala (modo entra [+quien: chico]|giro|papeles, cuando), gracias (cuando), vuelve (cuando), suena (cuando), salida, turno (modo saca|vuelta, cuando), enfermera, consulta, cambia, gym (modo giro|abre|pide, cuando, giro), mano7 (modo late, cuando), palanca (cuando, nota), palanca_baja, monitor_tu, marcos (cuando), pulsera_yo, pulsera_siete, consola (modo para|dias, cuando), pulsera, monitora (modo caja|brazo), salta, metro_anden, metro_vagon (modo billetes, cuando), revisor, pantalla (cuando), playa, playa_orilla (modo giro, cuando), socorrista (baja), ola, pelu (modo giro, cuando), pelu_prota (modo levanta, cuando), peluquero; fondos metro|playa|pelu;
cubierta, cubierta_prota, movil (contacto, mensajes, fondo), cara (fondo: mar|noria|cubierta),
piscina, piscina_doble, comedor (+pasos), comedor_prota, capitan, foto, bus_carretera, bus_interior (+dormidos), retrovisor, noria, cabina, trepa, trepa_movil, ventana_cabina (cara, aparece, mira: lado, gira, habla, golpes), reflejo, asiento14 (abre, mano), super (modo normal|espaldas|cantan), caja (habla, tarta, altavoz, espaldas, quien: prota, placa: [l1, l2]), tarta, almacen (modo fila|placa|abren|chaleco|cajera), chaleco, puente (modo vacio|radio|capitan), pasajeros (cuando), bajo_agua, eleccion (A/B con titulo e imagen = otro tipo).
Para una historia en otro sitio, añade aquí una función esc_xxx y regístrala en ESC.
"""
import json, math, os, random, re, subprocess, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import prueba2d_dia as pd
from prueba2d_dia import (W, H, F, FB, FX, capa, brillo, degradado, ease, zoom, cielo, mar, barandilla, cubierta_suelo,
                          tumbona, sombrilla, gaviota, pelota, parpadeo, AGUA, AGUA_L, MADERA, BLANCO)
import muestra2d as m2

FPS = 30
FK = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
G = {}
COL = {"naranja": (230, 140, 40), "azul": (50, 120, 210), "rojo": (205, 60, 60), "verde": (50, 160, 100), "morado": (130, 80, 200)}
CEJA = (28, 20, 18)
LIMA = (176, 232, 50)

def T(v): return tuple(int(c) for c in v)
def rnd(s): return random.Random(s)

# ======================================================================== personajes
def pelo(d, cx, cy, r, sp, detras=False):
    col = T(sp.get("pelo", (34, 24, 22))); pe = sp.get("peinado", "corto")
    if pe == "largo" and not detras:  # delante de la cara solo va el casco de arriba
        d.chord([cx-r*1.05, cy-r*1.22, cx+r*1.05, cy+r*0.2], 180, 360, fill=col)
        d.chord([cx-r*0.9, cy-r*1.0, cx+r*0.3, cy-r*0.35], 0, 180, fill=col)
    elif detras and pe != "largo": return
    elif pe == "rizos":
        m2.rizos(d, cx, cy-r*0.15, r, col, tuple(min(255, c+26) for c in col))
    elif pe == "largo" and detras:
        for sx in (-1, 1):  # dos mechones a los lados, nada debajo de la barbilla (que no parezca barba)
            xa, xb = sorted((cx+sx*r*0.66, cx+sx*r*1.14))
            d.rounded_rectangle([xa, cy-r*0.6, xb, cy+r*1.75], radius=int(r*0.22), fill=col)
        d.chord([cx-r*1.05, cy-r*1.22, cx+r*1.05, cy+r*0.35], 180, 360, fill=col)
    else:  # corto
        d.chord([cx-r*1.04, cy-r*1.2, cx+r*1.04, cy+r*0.28], 180, 360, fill=col)
        for sx in (-1, 1):
            d.rounded_rectangle([cx+sx*r*0.98-r*0.1, cy-r*0.55, cx+sx*r*0.98+r*0.1, cy+r*0.05], radius=int(r*0.08), fill=col)
        d.chord([cx-r*0.7, cy-r*1.05, cx+r*0.55, cy-r*0.45], 0, 180, fill=col)  # flequillo
    if sp.get("gorra") and not detras:
        gc = T(sp["gorra"])
        d.chord([cx-r*1.06, cy-r*1.3, cx+r*1.06, cy+r*0.1], 180, 360, fill=gc)
        d.rounded_rectangle([cx-r*1.1, cy-r*0.62, cx+r*1.25, cy-r*0.45], radius=int(r*0.08), fill=tuple(max(0, c-25) for c in gc))

def cara(img, cx, cy, r, sp, miedo=0.4, mira=(0, 0), cierre=0.0, gotas=0.0, t=0.0, sonrisa=None):
    """Cara plana. sp['malo'] = cejas en V, ojos entornados y sonrisa torcida (o boca de enfado)."""
    malo = sp.get("malo", False)
    piel, piel_s = T(sp.get("piel", (176, 118, 84))), T(sp.get("piel_s", (140, 88, 62)))
    d = ImageDraw.Draw(img)
    if sp.get("peinado") == "largo": 
        pelo(d, cx, cy, r, dict(sp, gorra=None), detras=True)
        d.rounded_rectangle([cx-r*0.34, cy+r*0.6, cx+r*0.34, cy+r*1.42], radius=int(r*0.1), fill=piel_s)  # cuello por delante de la melena (que no parezca barba)
    for sx in (-1, 1):
        d.ellipse([cx+sx*r*0.98-r*0.16, cy-r*0.05, cx+sx*r*0.98+r*0.16, cy+r*0.3], fill=piel_s)
    d.ellipse([cx-r, cy-r*1.08, cx+r, cy+r*1.02], fill=piel)
    if r > 40:
        capa(img, lambda d_: d_.ellipse([cx-r*0.95, cy+r*0.25, cx+r*0.95, cy+r*1.05], fill=piel_s+(110,)), blur=r*0.12)
    d = ImageDraw.Draw(img)
    for sx in (-1, 1):
        ex, ey = cx+sx*r*0.36, cy+r*0.02
        rw = r*0.2
        rh = r*(0.09 if malo else 0.17+0.06*miedo)
        if cierre > 0.85:
            d.arc([ex-rw, ey-rh*0.6, ex+rw, ey+rh*0.6], 10, 170, fill=CEJA, width=max(2, int(r*0.05)))
        else:
            hh = rh*(1-cierre)
            d.ellipse([ex-rw, ey-hh, ex+rw, ey+hh], fill=(246, 242, 236))
            pr = min(r*(0.085 if malo else 0.1-0.035*miedo), hh*0.95)
            px, py = ex+mira[0]*rw*0.55, ey+mira[1]*hh*0.4
            d.ellipse([px-pr, py-pr, px+pr, py+pr], fill=(22, 16, 14))
            if r > 30: d.ellipse([px+pr*0.1, py-pr*0.7, px+pr*0.5, py-pr*0.1], fill=(255, 255, 255))
            if malo:  # párpado de arriba caído (mirada dura)
                d.chord([ex-rw*1.05, ey-hh*1.6, ex+rw*1.05, ey+hh*0.4], 180, 360, fill=piel_s)
        w = max(2, int(r*0.11))
        if malo:  # cejas en V: bajan hacia el centro
            bx_in, bx_out = ex-sx*r*0.24, ex+sx*r*0.26
            d.line([(bx_in, ey-rh-r*0.04), (bx_out, ey-rh-r*0.22)], fill=CEJA, width=w)
        else:  # cejas preocupadas: suben por dentro
            bx0, bx1 = ex-sx*r*0.22, ex+sx*r*0.24
            d.line([(bx0, ey-rh-r*(0.16+0.12*miedo)), (bx1, ey-rh-r*0.06)], fill=CEJA, width=w)
    d.line([(cx+r*0.02, cy+r*0.12), (cx+r*0.08, cy+r*0.36), (cx-r*0.04, cy+r*0.4)], fill=piel_s, width=max(2, int(r*0.05)), joint="curve")
    if malo:
        s = 0.7 if sonrisa is None else sonrisa
        if s > 0.2:  # sonrisa torcida, demasiado ancha
            sw = r*(0.38+0.2*s)
            d.chord([cx-sw, cy+r*0.28, cx+sw*1.05, cy+r*(0.62+0.18*s)], 10, 170, fill=(70, 20, 24))
            d.chord([cx-sw*0.8, cy+r*0.3, cx+sw*0.85, cy+r*0.48], 10, 170, fill=(245, 240, 230))
        else:
            d.arc([cx-r*0.3, cy+r*0.52, cx+r*0.3, cy+r*0.8], 200, 340, fill=(80, 30, 30), width=max(2, int(r*0.07)))
    else:
        mw, mh = r*(0.12+0.04*miedo), r*(0.05+0.1*miedo)
        d.ellipse([cx-mw, cy+r*0.6-mh, cx+mw, cy+r*0.6+mh], fill=(70, 24, 26))
    pelo(d, cx, cy, r, sp)
    if gotas > 0:
        rg = rnd(9)
        for _ in range(7):
            gx = cx+rg.uniform(-0.8, 0.8)*r; gy0 = cy+rg.uniform(-0.55, 0.3)*r
            if abs(gx-cx) < r*0.15: continue
            gy = gy0+((t*0.35+rg.random()) % 1.0)*r*0.5
            g_ = r*rg.uniform(0.045, 0.07)*min(1, gotas)
            d.ellipse([gx-g_, gy-g_*1.3, gx+g_, gy+g_*1.3], fill=(225, 230, 240))

def cuerpo(img, cx, top, s, sp, fase=0.0, anda=0.0, mira=(0, 0), cierre=0.0, miedo=0.4, pose="de_pie", t=0.0, sonrisa=None):
    """Personaje de frente, cuerpo entero. pose: de_pie | saluda | trepa | movil."""
    d = ImageDraw.Draw(img)
    u = lambda v: v*s
    piel = T(sp.get("piel", (176, 118, 84)))
    cami = T(sp.get("camiseta", (88, 70, 118)))
    chaq = T(sp["chaqueta"]) if sp.get("chaqueta") else None
    manga = chaq or cami
    bob = abs(math.sin(fase))*u(10)*anda
    hy = top+u(95)-bob
    for k, sx in enumerate((-1, 1)):
        lift = max(0, math.sin(fase+k*math.pi))*u(34)*anda
        if pose == "trepa": lift = max(0, math.sin(t*6+k*math.pi))*u(60)
        x = cx+sx*u(22)
        d.rounded_rectangle([x-u(24), hy+u(330), x+u(24), hy+u(640)-lift+bob], radius=int(u(22)), fill=T(sp.get("pantalon", (40, 50, 86))))
        d.rounded_rectangle([x+sx*u(4)-u(34), hy+u(615)-lift+bob, x+sx*u(4)+u(34), hy+u(660)-lift+bob], radius=int(u(18)), fill=(30, 30, 34))
    d.rounded_rectangle([cx-u(78), hy+u(110), cx+u(78), hy+u(360)], radius=int(u(48)), fill=cami)
    if chaq:
        for sx in (-1, 1):
            d.rounded_rectangle([cx+sx*u(52)-u(36), hy+u(110), cx+sx*u(52)+u(36), hy+u(370)], radius=int(u(30)), fill=chaq)
    if sp.get("chaleco"):
        cc = T(sp["chaleco"])
        for sx in (-1, 1):
            d.rounded_rectangle([cx+sx*u(50)-u(30), hy+u(112), cx+sx*u(50)+u(30), hy+u(330)], radius=int(u(24)), fill=cc)
    for k, sx in enumerate((-1, 1)):
        x = cx+sx*u(98); sh = (x, hy+u(140))
        if pose == "saluda" and sx == 1:
            ang = math.sin(t*7)*0.35
            hx, hy2 = x+u(70)+math.sin(ang)*u(60), hy-u(60)
        elif pose == "trepa":
            up = math.sin(t*6+k*math.pi)
            hx, hy2 = x+sx*u(30), hy-u(40)-up*u(50)
        elif pose == "movil" and sx == 1:
            hx, hy2 = cx+u(40), hy+u(150)
        elif pose == "tijeras" and sx == 1:
            hx, hy2 = x+u(40), hy+u(20)
        elif pose == "linterna" and sx == 1:
            hx, hy2 = x+u(46)+math.sin(t*2)*u(6), hy+u(215)
        elif pose == "prismaticos":
            hx, hy2 = cx+sx*u(40), hy+u(40)
        elif pose == "corre":  # brazos doblados que suben y bajan (gimnasio)
            hx, hy2 = x-sx*u(26), hy+u(235)+math.sin(fase+k*math.pi)*u(62)
        elif pose == "mano":  # corre dando la mano: sp["mano"] = punto, sp["lado"] = brazo que la da
            hx, hy2 = sp["mano"] if sx == sp["lado"] else (x-sx*u(26), hy+u(235)+math.sin(fase+k*math.pi)*u(62))
        elif pose == "bolsillo" and sx == 1:  # de enseñar la pulsera a guardarla en el bolsillo
            b_ = sp.get("guarda", 0.0)
            hx, hy2 = x+u(60)*(1-b_)-u(40)*b_, hy+u(130)+u(245)*b_
            if b_ < 0.9:
                d.ellipse([hx-u(46), hy2-u(72), hx+u(46), hy2-u(6)], outline=LIMA, width=max(3, int(u(16))))
        elif pose == "tapa":  # se tapa los oídos
            hx, hy2 = cx+sx*u(84), hy+u(8)+math.sin(t*9+k)*u(4)
        else:
            sw = math.sin(fase+k*math.pi)*u(28)*anda
            hx, hy2 = x+sx*u(6)+sw*0.3, hy+u(345)-abs(sw)*0.4
        d.line([sh, (hx, hy2)], fill=manga, width=int(u(40)))
        d.ellipse([x-u(20), hy+u(120), x+u(20), hy+u(160)], fill=manga)
        d.ellipse([hx-u(24), hy2-u(24), hx+u(24), hy2+u(24)], fill=piel)
        if sp.get("pulsera") and sx == 1:
            px, py = hx+(sh[0]-hx)*0.2, hy2+(sh[1]-hy2)*0.2
            d.rounded_rectangle([px-u(25), py-u(11), px+u(25), py+u(11)], radius=int(u(9)), fill=T(sp["pulsera"]))
        if pose == "tijeras" and sx == 1:
            ab = 0.22+0.22*math.sin(t*9)
            for sg in (-1, 1):
                a_ = -math.pi/2+sg*ab
                d.line([(hx, hy2), (hx+math.cos(a_)*u(150), hy2+math.sin(a_)*u(150))], fill=(200, 206, 214), width=max(2, int(u(14))))
            for sg in (-1, 1): d.ellipse([hx+sg*u(18)-u(14), hy2+u(10), hx+sg*u(18)+u(14), hy2+u(38)], outline=(40, 40, 46), width=max(2, int(u(7))))
        if pose == "movil" and sx == 1:
            d.rounded_rectangle([hx-u(30), hy2-u(70), hx+u(30), hy2+u(20)], radius=int(u(10)), fill=(25, 25, 30))
            d.rounded_rectangle([hx-u(24), hy2-u(64), hx+u(24), hy2+u(12)], radius=int(u(8)), fill=(190, 230, 255))
    d.rounded_rectangle([cx-u(20), hy+u(60), cx+u(20), hy+u(125)], radius=int(u(10)), fill=T(sp.get("piel_s", (140, 88, 62))))
    cara(img, cx+mira[0]*u(6), hy, u(82), sp, miedo=miedo, mira=mira, cierre=cierre, t=t, sonrisa=sonrisa)

def prota(): return G.get("protagonista", {})
def malo(): return dict(G.get("malo", {}), malo=True)

# ======================================================================== escenas: crucero
def esc_cubierta(e, t, k): return pd.esc_cubierta(t, k)

def esc_cubierta_prota(e, t, k):
    img = Image.new("RGB", (W, H)); cielo(img, t, sol=(200, 240)); mar(img, t, 860, 1060)
    barandilla(img, 1060); cubierta_suelo(img, 1060)
    d = ImageDraw.Draw(img)
    tumbona(d, 160, 1580, 1.1, (60, 170, 210)); tumbona(d, 960, 1500, 0.9, (240, 190, 60))
    pts = [(820+i*22, 905+math.sin(t*6-i*0.8)*10*(i/8)) for i in range(9)]
    d.polygon(pts+[(p[0], p[1]+70) for p in reversed(pts)], fill=(60, 170, 210))
    gaviota(d, (t*140) % (W+300)-150, 480+math.sin(t*1.3)*30, 1.1, t)
    andar = 1.0 if k < 0.42 else max(0.0, 1-(k-0.42)/0.06)
    cx = 120+420*ease(min(1, k/0.46))
    mira = (0.3, 0) if k < 0.5 else (-1, 0) if k < 0.66 else (1, 0) if k < 0.82 else (0, 0.3)
    capa(img, lambda d_: d_.ellipse([cx-180, 1650, cx+180, 1720], fill=(120, 80, 50, 120)), blur=12)
    cuerpo(img, cx, 860+math.sin(t*2.2)*4, 1.08, prota(), fase=t*8.5, anda=andar, mira=mira, cierre=parpadeo(t, 2.1),
           miedo=0.3+0.5*ease((k-0.6)/0.3), t=t)
    return zoom(img, 1.12+0.06*k, 0.2+0.3*ease(min(1, k/0.46)), 0.55)

def cabeza_piscina(d, img, x, y, r, sp, mira, sonrisa):
    cara(img, x, y, r, dict(sp, malo=True), mira=(mira, 0.2), sonrisa=sonrisa)

def _piscina(t, k, giro, doble=0.0):
    img = Image.new("RGB", (W, H)); cielo(img, t); mar(img, t, 880, 1000); barandilla(img, 1000)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1000, W, H], fill=(206, 156, 104))
    d.polygon([(140, 1060), (940, 1060), (1120, 1880), (-40, 1880)], fill=(240, 240, 236))
    d.polygon([(170, 1080), (910, 1080), (1080, 1860), (0, 1860)], fill=AGUA)
    for i in range(7):
        yy = 1120+i*110; ph = t*1.8+i
        d.line([(60+24*math.sin(ph), yy), (W-60+24*math.sin(ph+1), yy)], fill=AGUA_L, width=3)
    rng = rnd(3)
    pieles = [((176, 118, 84), (140, 88, 62)), ((226, 190, 160), (196, 158, 130)), ((120, 80, 56), (92, 60, 42)),
              ((210, 160, 120), (176, 130, 96)), ((240, 205, 180), (210, 172, 148))]
    pelos = [(34, 24, 22), (120, 80, 40), (20, 18, 18), (200, 170, 90), (90, 50, 30)]
    filas = [(1150, 34, 7), (1290, 48, 6), (1460, 66, 5), (1660, 86, 4)]
    for fy, r, n in filas:
        a = (fy-1080)/(1860-1080); xl = 170-170*a; xr = 910+170*a
        for i in range(n):
            x = xl+(xr-xl)*(i+0.5)/n+rng.uniform(-10, 10)
            m0 = rng.choice((-1, 1))*rng.uniform(0.6, 1)
            pi_, ps_ = rng.choice(pieles)
            sp = {"piel": pi_, "piel_s": ps_, "pelo": rng.choice(pelos), "peinado": rng.choice(("corto", "corto", "largo"))}
            es_doble = doble > 0 and fy == 1290 and i == 2
            if es_doble:  # la doble: misma cara que la protagonista, saludando
                sp = dict(prota())
            bob = math.sin(t*1.6+i+fy)*4
            y = fy+bob
            if es_doble:  # mano saludando
                hx = x+r*1.5+math.sin(t*3)*r*0.4; hy = y-r*0.9
                d.line([(x+r*0.9, y+r*1.2), (hx, hy)], fill=T(sp["piel"]), width=int(r*0.4))
                d.ellipse([hx-r*0.3, hy-r*0.3, hx+r*0.3, hy+r*0.3], fill=T(sp["piel"]))
            cara(img, x, y, r, dict(sp, malo=True), mira=(m0*(1-giro), 0.25*giro), sonrisa=0.4+0.6*ease((k-0.3)/0.3))
            d = ImageDraw.Draw(img)
            d.rectangle([x-r*1.4, fy+r*0.85+bob, x+r*1.4, fy+r*1.45], fill=AGUA)
            d.line([(x-r*1.3, fy+r*0.86+bob), (x+r*1.3, fy+r*0.86+bob)], fill=AGUA_L, width=max(2, int(r*0.08)))
    return img

def esc_piscina(e, t, k):
    giro = ease((k-0.25)/0.06)
    img = _piscina(t, k, giro)
    sac = math.sin(t*30)*6*ease((k-0.25)/0.05)*(1-ease((k-0.35)/0.1))
    img = zoom(img, 1.02+0.16*ease(k), 0.5, 0.42, dx=sac)
    r = 0.22*ease((k-0.3)/0.6)
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), r) if r > 0 else img

def esc_piscina_doble(e, t, k):
    img = _piscina(t, 1.0, 1.0, doble=1.0)
    img = zoom(img, 1.15+0.85*ease(k/0.6), 0.5-0.17*ease(k/0.6), 0.93)
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), 0.18+0.12*ease(k))

# ======================================================================== escenas: feria / noria
CIELO_T = ((96, 140, 220), (255, 196, 140))
def cielo_tarde(img, t):
    degradado(img, CIELO_T[0], CIELO_T[1], 0, 1500)
    d0 = ImageDraw.Draw(img)  # colinas lejanas
    for i, (c, y0) in enumerate((((214, 150, 140), 1330), ((190, 130, 128), 1400))):
        pts = [(x, y0+math.sin(x/170+i*2)*40) for x in range(-20, W+40, 40)]
        d0.polygon(pts+[(W+40, 1500), (-20, 1500)], fill=c)
    brillo(img, 860, 1080, 330, (255, 200, 120), 0.6)
    d = ImageDraw.Draw(img)
    d.ellipse([760, 980, 960, 1180], fill=(255, 222, 150))
    for i, (x, y, s) in enumerate(((160, 300, 1.0), (620, 200, 0.7), (950, 480, 0.8))):
        x = (x+t*10*(1+i*0.3)) % (W+400)-200
        for dx, dy, r in ((0, 0, 60), (60, -25, 70), (125, 0, 58), (60, 15, 60)):
            d.ellipse([x+dx*s-r*s, y+dy*s-r*s, x+dx*s+r*s, y+dy*s+r*s], fill=(255, 236, 226))

def carpa(d, x, base, w, h, c1, c2):
    n = 6
    for i in range(n):
        x0 = x-w/2+w*i/n; x1 = x-w/2+w*(i+1)/n
        d.polygon([(x, base-h), (x0, base-h*0.45), (x1, base-h*0.45)], fill=c1 if i % 2 == 0 else c2)
        d.rectangle([x0, base-h*0.45, x1, base], fill=c1 if i % 2 else c2)
    d.rectangle([x-w*0.12, base-h*0.32, x+w*0.12, base], fill=(60, 30, 40))
    d.polygon([(x-4, base-h-40), (x+30, base-h-28), (x-4, base-h-16)], fill=c1)
    d.line([(x, base-h), (x, base-h-40)], fill=(80, 80, 80), width=3)

NCAB = 12
CABC = [(240, 90, 120), (50, 180, 190), (250, 200, 50), (140, 90, 210)]
def noria(img, t, cx, cy, R, rot, swing, luces=True, chico=True):
    d = ImageDraw.Draw(img)
    for sx in (-1, 1):  # patas
        d.line([(cx, cy), (cx+sx*R*0.75, cy+R*1.55)], fill=(235, 235, 240), width=22)
        d.line([(cx, cy), (cx+sx*R*0.5, cy+R*1.55)], fill=(215, 215, 222), width=12)
    d.ellipse([cx-R, cy-R, cx+R, cy+R], outline=(245, 245, 250), width=14)
    d.ellipse([cx-R*0.82, cy-R*0.82, cx+R*0.82, cy+R*0.82], outline=(230, 230, 238), width=6)
    for i in range(16):
        a = rot+i*math.pi/8
        d.line([(cx, cy), (cx+math.cos(a)*R, cy+math.sin(a)*R)], fill=(235, 235, 242), width=6)
    for i in range(32):
        a = rot+i*math.pi/16
        x, y = cx+math.cos(a)*R, cy+math.sin(a)*R
        if luces: brillo(img, x, y, 16, (255, 230, 120), 0.5)
        d = ImageDraw.Draw(img)
        d.ellipse([x-7, y-7, x+7, y+7], fill=(255, 236, 140) if luces else (150, 150, 160))
    d.ellipse([cx-40, cy-40, cx+40, cy+40], fill=(240, 90, 120))
    top = None
    for i in range(NCAB):
        a = rot+i*2*math.pi/NCAB
        x, y = cx+math.cos(a)*R, cy+math.sin(a)*R
        sw = swing*(1.0 if abs(((a+math.pi/2+math.pi) % (2*math.pi))-math.pi) < 0.3 else 0.4)
        bx, by = x+math.sin(sw)*70, y+math.cos(sw)*70
        d.line([(x, y), (bx, by)], fill=(90, 90, 100), width=5)
        c = CABC[i % 4]
        d.rounded_rectangle([bx-48, by-10, bx+48, by+62], radius=16, fill=c)
        d.rounded_rectangle([bx-40, by+2, bx+40, by+30], radius=8, fill=(255, 245, 225))
        d.chord([bx-56, by-34, bx+56, by+8], 180, 360, fill=tuple(max(0, v-40) for v in c))
        if abs(((a+math.pi/2+math.pi) % (2*math.pi))-math.pi) < 0.27:
            top = (bx, by)
    if chico and top:
        sp = prota(); bx, by = top
        cara(img, bx, by+18, 14, sp, miedo=0.8)
    return top

def suelo_feria(img, t, y0=1480):
    d = ImageDraw.Draw(img)
    d.rectangle([0, y0, W, H], fill=(214, 176, 120))
    d.polygon([(380, y0), (700, y0), (900, H), (180, H)], fill=(196, 160, 108))
    carpa(d, 140, y0+40, 260, 300, (235, 70, 80), (250, 240, 230))
    carpa(d, 960, y0+60, 240, 280, (60, 150, 210), (250, 240, 230))

def noria_rot(t, k, parar=0.28):
    """Gira y se para de golpe en k=parar (con un pequeño rebote). Devuelve (rot, swing)."""
    t_stop = parar
    base = -math.pi/2
    if k < t_stop:
        rot = base-(t_stop-k)*2.2
        return rot, 0.0
    dt = k-t_stop
    return base, math.sin(dt*40)*0.35*math.exp(-dt*9)

def esc_noria(e, t, k):
    img = Image.new("RGB", (W, H)); cielo_tarde(img, t)
    d = ImageDraw.Draw(img)
    for i in range(3):
        gaviota(d, (t*(90+i*30)+i*400) % (W+300)-150, 360+i*70+math.sin(t*1.5+i)*20, 0.7+i*0.2, t+i)
    suelo_feria(img, t)
    par = e.get("parar", 0.28)
    rot, swing = noria_rot(t, k, par)
    luces = e.get("luces", k < par+0.05 or (par+0.08 < k < par+0.1))  # se apagan (con un parpadeo)
    top = noria(img, t, 540, 820, 430, rot, swing, luces=luces)
    sac = math.sin(t*35)*8*math.exp(-max(0, k-0.28)*12) if k > 0.28 else 0
    return zoom(img, 1.0+0.25*ease((k-0.3)/0.7), 0.5, 0.22, dx=sac)

def suelo_desde_arriba(img, t, feriante=True, saluda=True, sonr=0.8, sube=0.0, quien=None):
    degradado(img, (210, 172, 118), (196, 158, 104), 0, H)
    d = ImageDraw.Draw(img)
    for x, y, r, c in ((180, 520, 170, (235, 70, 80)), (900, 700, 140, (60, 150, 210)), (300, 1350, 150, (250, 200, 50))):
        for j in range(8):
            d.pieslice([x-r, y-r, x+r, y+r], j*45+t*4, j*45+22.5+t*4, fill=c)
            d.pieslice([x-r, y-r, x+r, y+r], j*45+22.5+t*4, j*45+45+t*4, fill=(250, 240, 230))
        d.ellipse([x-18, y-18, x+18, y+18], fill=(80, 60, 50))
    d.rounded_rectangle([720, 1250, 960, 1440], radius=16, fill=(120, 80, 60))  # caseta
    d.rectangle([740, 1270, 940, 1420], fill=(150, 100, 70))
    d.text((840, 1345), "TAQUILLA", font=F(FX, 30), fill=(255, 240, 200), anchor="mm")
    for sx in (-1, 1):  # vigas de la noria hacia abajo
        d.line([(540+sx*700, H+100), (540+sx*80, 980)], fill=(235, 235, 240), width=46)
        d.line([(540+sx*700, H+100), (540+sx*80, 980)], fill=(205, 205, 214), width=14)
    if feriante:
        capa(img, lambda d_: d_.ellipse([440, 1060, 640, 1110], fill=(80, 50, 30, 110)), blur=6)
        cuerpo(img, 540, 700-sube, 0.48, quien or malo(), pose="saluda" if saluda else "de_pie", t=t, mira=(0, -0.6), sonrisa=sonr)

def marco_cabina(img, t, sp):
    d = ImageDraw.Draw(img)
    c = CABC[0]
    d.rectangle([0, 0, W, 120], fill=tuple(max(0, v-40) for v in c))
    d.rectangle([0, 0, 70, H], fill=c); d.rectangle([W-70, 0, W, H], fill=c)
    d.rounded_rectangle([-20, 1560, W+20, 1660], radius=30, fill=c)
    d.rectangle([0, 1660, W, H], fill=tuple(max(0, v-50) for v in c))
    piel = T(sp.get("piel", (176, 118, 84)))
    for x in (300, 780):  # tus manos agarrando la barra
        d.ellipse([x-70, 1530+math.sin(t*9+x)*3, x+70, 1640+math.sin(t*9+x)*3], fill=piel)
        for j in range(4):
            d.line([(x-45+j*30, 1560), (x-45+j*30, 1620)], fill=T(sp.get("piel_s", (140, 88, 62))), width=4)

def esc_cabina(e, t, k):
    img = Image.new("RGB", (W, H))
    q = dict(prota(), malo=True) if e.get("quien") == "doble" else None
    suelo_desde_arriba(img, t, sonr=0.8, quien=q)
    img = zoom(img, 1.0+0.15*ease(k), 0.5, 0.45, dx=math.sin(t*1.8)*18)  # la cabina se balancea
    marco_cabina(img, t, prota())
    return img

def fondo(nom, t):
    img = Image.new("RGB", (W, H))
    if nom == "noria":
        cielo_tarde(img, t); suelo_feria(img, t); noria(img, t, 540, 820, 430, -math.pi/2, 0, luces=False, chico=False)
    elif nom == "comedor":
        img = _comedor(t, 0.5)
    elif nom == "bus":
        img = _bus_interior(t, 0.5)
    elif nom == "super":
        img = _super(t, 0.5)
    elif nom == "puente":
        img = _puente(t, 0.5)
    elif nom == "almacen":
        img = _almacen(t, 0.5)
    elif nom == "portal":
        img = _portal(t, 0.5)
    elif nom == "metro":
        img = _metro_vagon(t)
    elif nom == "playa":
        _playa(img, t)
    elif nom == "dunas":
        _dunas(img, t)
    elif nom == "pelu":
        img = _pelu(t, 0.5, peluquero=False)
    elif nom == "casa":
        img = _salon(t, 0.5)
    elif nom == "bano":
        img = _bano(t)
    elif nom == "sala":
        img = _puesto_sala(t)
    elif nom == "calle":
        img = _calle_sala(t)
    elif nom == "cine":
        img = _cine_frente(t, lleno=0.0, prota_=False)
    elif nom == "gym":
        img = _gym(t)
    elif nom == "biblio":
        img = _biblio(t)
    elif nom == "hotel":
        img = _hotel(t, off=260)
    elif nom == "clase":
        img = _clase(t)
    elif nom == "sotano":
        img = _sotano(t, linterna=False, luz=1.0)
    elif nom == "mar":
        cielo(img, t, sol=(880, 300)); mar(img, t, 1000, 1250); barandilla(img, 1250)
    else:
        cielo(img, t); mar(img, t); barandilla(img); cubierta_suelo(img)
    return img

def esc_cara(e, t, k):
    sp = prota()
    img = fondo(e.get("fondo", "mar"), t).filter(ImageFilter.GaussianBlur(10))
    d = ImageDraw.Draw(img)
    resp = math.sin(t*5)*8*ease(k/0.3)
    cami = T(sp.get("camiseta", (88, 70, 118))); chaq = T(sp["chaqueta"]) if sp.get("chaqueta") else cami
    d.rounded_rectangle([110, 1560+resp, 970, 2300], radius=260, fill=cami)
    if sp.get("chaqueta"):
        for sx in (-1, 1):
            d.rounded_rectangle([540+sx*300-170, 1560+resp, 540+sx*300+170, 2300], radius=200, fill=chaq)
    d.rounded_rectangle([470, 1380+resp*0.5, 610, 1600], radius=50, fill=T(sp.get("piel_s", (140, 88, 62))))
    temb = math.sin(t*40)*4*ease((k-0.45)/0.3)
    mira = (-1, 0.1) if k < 0.18 else (1, 0.1) if k < 0.32 else (0, 0.9) if k < 0.5 else (0, 0)
    cara(img, 540+temb, 1060+resp*0.4, 330, sp, miedo=0.4+0.6*ease((k-0.4)/0.3), mira=mira,
         cierre=parpadeo(t, 1.7, 0.6), gotas=ease((k-0.3)/0.3), t=t)
    return zoom(img, 1.0+0.12*ease(k), 0.5, 0.45)

def vigas(img, t, cam=0.0):
    d = ImageDraw.Draw(img)
    for sx in (-1, 1):  # dos raíles de la noria que bajan hacia el suelo
        d.polygon([(540+sx*150, -50), (540+sx*210, -50), (540+sx*60, H+50), (540+sx*20, H+50)], fill=(236, 236, 242))
    for j in range(12):
        y = ((j*170+cam) % (H+200))-100
        w = 180-110*(y/H)
        d.line([(540-w, y), (540+w, y+60)], fill=(214, 214, 222), width=14)
        d.line([(540+w, y), (540-w, y+60)], fill=(214, 214, 222), width=14)

def esc_trepa(e, t, k):
    img = Image.new("RGB", (W, H))
    suelo_desde_arriba(img, t, feriante=False)
    img = img.filter(ImageFilter.GaussianBlur(6)).resize((W, H))
    vigas(img, t)
    s = 0.45+0.45*ease(k)
    y = 1050-650*ease(k)
    cuerpo(img, 540, y, s, malo(), pose="trepa", t=t, mira=(0, -0.8), sonrisa=0.9)
    img = zoom(img, 1.0+0.06*k, 0.5, 0.5, dx=math.sin(t*2)*10)
    r = 0.12*ease(k)
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), r) if r > 0 else img

def esc_trepa_movil(e, t, k):
    img = Image.new("RGB", (W, H))
    suelo_desde_arriba(img, t, feriante=False)
    img = img.filter(ImageFilter.GaussianBlur(10)).resize((W, H))
    vigas(img, t)
    sp = malo()
    d = ImageDraw.Draw(img)
    top = 640-100*ease(k); sc = 1.25; tt = t*0.6
    cuerpo(img, 540, top, sc, sp, pose="trepa", t=tt, mira=(0, -0.8), sonrisa=1.0)
    hy = top+95*sc; up = math.sin(tt*6+math.pi)
    px, py = 540+128*sc, hy-40*sc-up*50*sc-150  # el móvil en la mano derecha levantada
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([px-80, py-140, px+80, py+150], radius=24, fill=(25, 25, 30))
    d.rounded_rectangle([px-68, py-128, px+68, py+138], radius=18, fill=(240, 244, 248))
    d.rounded_rectangle([px-60, py-40, px+60, py+20], radius=14, fill=(220, 248, 210))
    d.text((px, py-10), "Ya casi estoy", font=F(FB, 22), fill=(30, 30, 40), anchor="mm")
    d.text((px, py-100), "Paco", font=F(FX, 24), fill=(30, 30, 40), anchor="mm")
    d.ellipse([px-34, py+110, px+34, py+178], fill=T(sp["piel"]))
    img = zoom(img, 1.0+0.1*ease(k), 0.5, 0.4, dx=math.sin(t*25)*4*ease(k))
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), 0.15+0.12*ease(k))


# ======================================================================== escenas: comedor del crucero (crucero_p2)
MOQUETA = (168, 46, 58); MOQ_L = (190, 70, 74); PARED = ((252, 238, 214), (232, 206, 172))

def pared_comedor(img, t, y1=1000):
    degradado(img, PARED[0], PARED[1], 0, y1)
    d = ImageDraw.Draw(img)
    for i, x in enumerate((70, 400, 730)):  # ventanales con el mar de día
        d.rounded_rectangle([x, 300, x+280, 820], radius=40, fill=(200, 160, 90))
        d.rounded_rectangle([x+16, 316, x+264, 804], radius=30, fill=(150, 205, 245))
        d.rectangle([x+16, 600, x+264, 804], fill=AGUA)
        for j in range(4):
            yy = 630+j*45; ph = t*1.5+j+i
            d.line([(x+30+10*math.sin(ph), yy), (x+250+10*math.sin(ph+1), yy)], fill=AGUA_L, width=3)
        d.line([(x+140, 316), (x+140, 804)], fill=(200, 160, 90), width=10)
    d.rectangle([0, y1-60, W, y1], fill=(150, 100, 60))

def lampara(img, t, x=540, y=0, s=1.0):
    d = ImageDraw.Draw(img)
    ang = math.sin(t*1.1)*0.06
    bx, by = x+math.sin(ang)*200*s, y+200*s
    d.line([(x, y), (bx, by)], fill=(200, 170, 90), width=int(6*s))
    brillo(img, bx, by+50*s, 150*s, (255, 236, 170), 0.45)
    d = ImageDraw.Draw(img)
    d.polygon([(bx-130*s, by+70*s), (bx+130*s, by+70*s), (bx+60*s, by), (bx-60*s, by)], fill=(240, 200, 90))
    for j in range(7):
        xx = bx-110*s+j*36*s
        d.line([(xx, by+70*s), (xx, by+110*s+8*math.sin(t*3+j))], fill=(255, 250, 220), width=int(5*s))
        d.ellipse([xx-8*s, by+105*s+8*math.sin(t*3+j), xx+8*s, by+121*s+8*math.sin(t*3+j)], fill=(255, 250, 230))

def suelo_comedor(img, y0=1000):
    d = ImageDraw.Draw(img)
    d.rectangle([0, y0, W, H], fill=MOQUETA)
    for j in range(8):
        y = y0+40+j*(j+3)*14
        for i in range(-2, 14):
            x = i*110+(j % 2)*55
            d.ellipse([x-10, y-6, x+10, y+6], fill=MOQ_L)

def humo(img, x, y, s, t):
    def dib(d_):
        for j in range(3):
            pts = [(x+(j-1)*16*s+math.sin(t*2.4+i*0.7+j)*12*s, y-i*14*s) for i in range(9)]
            d_.line(pts, fill=(255, 255, 255, 150), width=max(2, int(7*s)), joint="curve")
    capa(img, dib, blur=3*s)

def mesa(img, x, y, s, t, tarjeta=None, humea=True):
    d = ImageDraw.Draw(img)
    d.rectangle([x-12*s, y, x+12*s, y+150*s], fill=(120, 80, 50))
    d.ellipse([x-170*s, y-40*s, x+170*s, y+40*s], fill=(250, 250, 246))
    d.rectangle([x-170*s, y, x+170*s, y+70*s], fill=(250, 250, 246))
    d.ellipse([x-170*s, y+30*s, x+170*s, y+110*s], fill=(236, 236, 230))
    for i, dx in enumerate((-95, 0, 95)):
        px = x+dx*s; py = y-8*s+(abs(dx) < 1)*(-10*s)
        d.ellipse([px-38*s, py-14*s, px+38*s, py+14*s], fill=(255, 255, 255), outline=(210, 200, 190), width=max(1, int(2*s)))
        d.ellipse([px-22*s, py-8*s, px+22*s, py+8*s], fill=(214, 130, 70) if i != 1 else (120, 170, 80))
        if humea: humo(img, px, py-10*s, s, t+i+x*0.01)
        d = ImageDraw.Draw(img)
    for dx in (-140, 140):  # copas
        cx = x+dx*s
        d.polygon([(cx-14*s, y-70*s), (cx+14*s, y-70*s), (cx+6*s, y-40*s), (cx-6*s, y-40*s)], fill=(170, 30, 50))
        d.line([(cx, y-40*s), (cx, y-15*s)], fill=(220, 220, 230), width=max(1, int(3*s)))
    if tarjeta:
        d.polygon([(x-60*s, y+20*s), (x+60*s, y+20*s), (x+50*s, y-30*s), (x-50*s, y-30*s)], fill=(255, 250, 235), outline=(200, 170, 100))
        d.text((x, y-4*s), tarjeta, font=F(FX, max(10, int(24*s))), fill=(160, 30, 40), anchor="mm")

def silla(d, x, y, s, gira=0.0):
    c = (150, 40, 52)
    d.rounded_rectangle([x-50*s+gira*30*s, y-120*s, x+50*s+gira*30*s, y+10*s], radius=int(20*s), fill=c)
    d.rectangle([x-55*s, y, x+55*s, y+30*s], fill=(120, 30, 42))
    for sx in (-1, 1): d.line([(x+sx*45*s, y+30*s), (x+sx*48*s, y+110*s)], fill=(100, 60, 40), width=max(2, int(8*s)))

def _comedor(t, k, tarjeta=False):
    img = Image.new("RGB", (W, H)); pared_comedor(img, t); suelo_comedor(img)
    d = ImageDraw.Draw(img)
    for x, y, s in ((200, 1060, 0.5), (540, 1050, 0.5), (880, 1060, 0.5), (110, 1240, 0.75), (970, 1240, 0.75)):
        silla(d, x-60*s, y+20*s, s); silla(d, x+60*s, y+20*s, s, gira=0.6)
        mesa(img, x, y, s, t); d = ImageDraw.Draw(img)
    lampara(img, t, 540, 0, 1.0)
    return img

def esc_comedor(e, t, k):
    img = _comedor(t, k)
    d = ImageDraw.Draw(img)
    if e.get("pasos"):  # huellas mojadas que llegan desde la puerta, y caras asomando
        d.rounded_rectangle([420, 760, 660, 1000], radius=20, fill=(90, 60, 40))
        d.rectangle([440, 780, 640, 1000], fill=(50, 34, 28))
        rg = rnd(5)
        for i, (x, sp_) in enumerate(((480, 0.25), (540, 0.35), (600, 0.45))):
            a = ease((k-sp_)/0.2)
            if a > 0:
                pi_ = rg.choice([((226, 190, 160), (196, 158, 130)), ((120, 80, 56), (92, 60, 42)), ((176, 118, 84), (140, 88, 62))])
                cara(img, x, 830+(1-a)*60, 40, {"piel": pi_[0], "piel_s": pi_[1], "pelo": (40, 30, 26), "malo": True}, mira=(0, 0.4), sonrisa=0.9)
        d = ImageDraw.Draw(img)
        n = int(14*ease(k/0.9))
        for i in range(n):
            y = 1020+i*62; x = 540+(1 if i % 2 else -1)*(20+i*3)
            s = 0.6+i*0.08
            d.ellipse([x-18*s, y-10*s, x+18*s, y+26*s], fill=(110, 30, 44))
            d.ellipse([x-12*s, y-24*s, x+12*s, y-8*s], fill=(110, 30, 44))
        r = 0.2*ease(k)
        img = zoom(img, 1.05+0.3*ease(k), 0.5, 0.45, dx=math.sin(t*28)*5*ease(k))
        return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), r)
    return zoom(img, 1.0+0.2*ease(k), 0.5, 0.55, dx=math.sin(t*0.9)*20)

def esc_comedor_prota(e, t, k):
    img = _comedor(t, k)
    andar = 1.0 if k < 0.55 else max(0.0, 1-(k-0.55)/0.06)
    cx = 540; top = 1180-260*ease(min(1, k/0.6)); s = 0.85-0.25*ease(min(1, k/0.6))
    mira = (-1, 0) if k < 0.25 else (1, 0) if k < 0.45 else (0, 0.6)
    capa(img, lambda d_: d_.ellipse([cx-150*s, top+690*s, cx+150*s, top+740*s], fill=(80, 20, 30, 120)), blur=10)
    cuerpo(img, cx, top, s, prota(), fase=t*8, anda=andar, mira=mira, cierre=parpadeo(t, 2.3), miedo=0.4+0.4*ease((k-0.6)/0.3), t=t)
    mesa(img, 540, 1640, 1.25, t, tarjeta="TU SITIO" if k > 0.55 else None)
    return zoom(img, 1.0+0.25*ease((k-0.55)/0.4), 0.5, 0.85)

def esc_capitan(e, t, k):
    img = Image.new("RGB", (W, H)); pared_comedor(img, t, 1000); suelo_comedor(img)
    lampara(img, t, 540, 0, 0.8)
    d = ImageDraw.Draw(img)
    levanta = ease((k-0.45)/0.12)
    cuerpo(img, 540, 600-levanta*20, 0.62, malo(), mira=(0, 0.9-1.4*levanta), cierre=parpadeo(t, 3.1)*(1-levanta),
           sonrisa=0.1+0.9*levanta, t=t)
    d = ImageDraw.Draw(img)
    d.rectangle([300, 880, 780, 1000], fill=(250, 250, 246))  # mesa presidencial: el capitán está sentado detrás
    d.rectangle([300, 870, 780, 890], fill=(236, 236, 230))
    for x in (380, 700):
        d.polygon([(x-12, 820), (x+12, 820), (x+5, 850), (x-5, 850)], fill=(170, 30, 50)); d.line([(x, 850), (x, 872)], fill=(220, 220, 230), width=3)
    # mesa larga en perspectiva hacia el capitán
    d.polygon([(380, 1000), (700, 1000), (1100, H), (-20, H)], fill=(250, 250, 246))
    d.polygon([(380, 1000), (700, 1000), (700, 1012), (380, 1012)], fill=(230, 230, 224))
    for j in range(5):
        a = j/5; y = 1060+a*a*820; w = 170+520*a
        for sx in (-1, 1):
            px = 540+sx*w*0.6; s = 0.4+1.2*a
            d.ellipse([px-40*s, y-14*s, px+40*s, y+14*s], fill=(255, 255, 255), outline=(210, 200, 190), width=2)
            d.ellipse([px-24*s, y-8*s, px+24*s, y+8*s], fill=(214, 130, 70))
            humo(img, px, y-10*s, s*0.8, t+j+sx); d = ImageDraw.Draw(img)
    d.ellipse([500, 990, 580, 1016], fill=(255, 255, 255)); d.ellipse([515, 995, 565, 1011], fill=(214, 130, 70))
    img = zoom(img, 1.0+0.55*ease(k), 0.5, 0.33, dx=math.sin(t*0.8)*10)
    return img

def esc_foto(e, t, k):
    img = Image.new("RGB", (W, H)); degradado(img, PARED[0], PARED[1], 0, H)
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = 90, 420, 990, 1180
    d.rectangle([x0-40, y0-40, x1+40, y1+130], fill=(170, 120, 60))
    d.rectangle([x0, y0, x1, y1], fill=(170, 205, 230))
    d.rectangle([x0, y0+430, x1, y1], fill=(240, 240, 236))
    d.polygon([(x0+80, y0+430), (x1-80, y0+430), (x1-140, y0+120), (x0+140, y0+120)], fill=(245, 245, 250))  # el barco detrás
    d.rectangle([x0+300, y0+60, x0+380, y0+130], fill=(230, 80, 70))
    rg = rnd(11)
    pieles = [((226, 190, 160), (196, 158, 130)), ((120, 80, 56), (92, 60, 42)), ((210, 160, 120), (176, 130, 96)), ((240, 205, 180), (210, 172, 148))]
    yo = None
    for fila, (yy, r, n) in enumerate(((y0+330, 34, 9), (y0+440, 40, 8), (y0+570, 48, 7))):
        for i in range(n):
            x = x0+60+(x1-x0-120)*(i+0.5)/n
            sp = {"piel": rg.choice(pieles)[0], "pelo": rg.choice([(34, 24, 22), (120, 80, 40), (200, 170, 90)]),
                  "peinado": rg.choice(("corto", "largo"))}
            sp["piel_s"] = tuple(max(0, c-30) for c in sp["piel"])
            soy = fila == 2 and i == 3
            if soy: sp = dict(prota(), gorra=(250, 250, 252)) if e.get("gorra") else dict(prota()); yo = (x, yy)
            ropa = rg.choice(CABC)
            if soy: ropa = T(prota().get("chaqueta") or prota().get("camiseta"))
            d.rounded_rectangle([x-r*1.1, yy+r*0.9, x+r*1.1, yy+r*2.6], radius=int(r*0.5), fill=ropa)
            cara(img, x, yy, r, sp, miedo=0.0, sonrisa=0.0)
            d = ImageDraw.Draw(img)
            d.arc([x-r*0.3, yy+r*0.45, x+r*0.3, yy+r*0.8], 20, 160, fill=(80, 30, 30), width=3)
    if yo and k > 0.35:
        a = ease((k-0.35)/0.1)
        rr = max(10, 85*a+6*math.sin(t*8))
        d.ellipse([yo[0]-rr, yo[1]-rr, yo[0]+rr, yo[1]+rr], outline=(220, 30, 40), width=10)
    fl = F(FX, 54)
    d.text((W/2, y1+65), e.get("fecha", "EMBARQUE · AGOSTO 1998"), font=fl, fill=(255, 240, 210), anchor="mm")
    if k > 0.7:
        a = ease((k-0.7)/0.08)
        capa(img, lambda d_: d_.rectangle([0, 0, W, H], fill=(150, 0, 0, int(60*a))))
    zx = (yo[0]/W) if yo else 0.5
    return zoom(img, 1.0+0.7*ease((k-0.15)/0.5), 0.5+(zx-0.5)*0.6, 0.5, dx=math.sin(t*20)*3*ease((k-0.7)/0.1))


# ======================================================================== escenas: el autobús por el desierto (autobus_p1)
CIELO_D = ((70, 150, 235), (255, 226, 160)); ARENA = (232, 178, 104); ARENA_O = (206, 146, 80); BUS_C = (250, 196, 40)
ASIENTO = (220, 92, 60); ASIENTO_O = (180, 64, 44)

def _pega(img, x, y, n, dib, ang):
    """Dibuja en un recorte con dos fondos distintos: lo que no cambia es el dibujo (sin bordes de color)."""
    ps = []
    for key in ((1, 254, 1), (254, 1, 254)):
        p = Image.new("RGB", (n, n), key); dib(p)
        if ang: p = p.rotate(ang, resample=Image.NEAREST, fillcolor=key)
        ps.append(np.asarray(p).astype(int))
    m = Image.fromarray(((np.abs(ps[0]-ps[1]).sum(axis=2) < 30)*255).astype(np.uint8))
    img.paste(Image.fromarray(ps[0].astype(np.uint8)), (int(x-n/2), int(y-n/2)), m)

def cabeza(img, x, y, r, sp, ang=0.0, **kw):
    """Cara en un recorte aparte (rápido) y girada `ang` grados (cabeza caída)."""
    n = int(r*3.2)
    _pega(img, x, y, n, lambda p: cara(p, n/2, n/2, r, sp, **kw), ang)

def nuca(img, x, y, r, sp, ang=0.0):
    """Cabeza vista de espaldas (pelo, orejas y cuello)."""
    n = int(r*3.2)
    def dib(p):
        d = ImageDraw.Draw(p); c = n/2
        piel, ps_ = T(sp.get("piel", (200, 150, 110))), T(sp.get("piel_s", (170, 120, 90)))
        d.rounded_rectangle([c-r*0.4, c+r*0.5, c+r*0.4, c+r*1.5], radius=int(r*0.2), fill=ps_)
        for sx in (-1, 1): d.ellipse([c+sx*r*0.98-r*0.17, c-r*0.1, c+sx*r*0.98+r*0.17, c+r*0.3], fill=piel)
        col = T(sp.get("pelo", (40, 30, 26)))
        if sp.get("peinado") == "largo":
            d.rounded_rectangle([c-r*1.05, c-r*1.08, c+r*1.05, c+r*1.45], radius=int(r*0.7), fill=col)
        else:
            d.ellipse([c-r, c-r*1.08, c+r, c+r*0.95], fill=col)
            d.ellipse([c-r*0.35, c-r*0.6, c+r*0.35, c-r*0.25], fill=tuple(min(255, v+25) for v in col))
    _pega(img, x, y, n, dib, ang)

def desierto(img, t, y0=1100, vel=1.0):
    degradado(img, CIELO_D[0], CIELO_D[1], 0, y0)
    brillo(img, 820, 260, 240, (255, 250, 210), 0.6)
    d = ImageDraw.Draw(img)
    d.ellipse([740, 180, 900, 340], fill=(255, 252, 230))
    for j, (c, h, sp_) in enumerate((((214, 140, 110), 220, 0.15), ((196, 112, 80), 150, 0.35))):  # mesetas lejanas
        off = (t*40*sp_*vel) % 700
        for i in range(-1, 4):
            x = i*700-off+j*260
            d.polygon([(x, y0), (x+60, y0-h), (x+300, y0-h), (x+380, y0-h*0.4), (x+420, y0)], fill=c)
    d.rectangle([0, y0, W, H], fill=ARENA)
    rg = rnd(4)
    for i in range(40):  # piedras y matojos que pasan
        yy = y0+20+rg.random()**1.5*(H-y0)
        sp_ = 0.3+2.5*(yy-y0)/(H-y0)
        x = (rg.uniform(0, W+200)-t*260*sp_*vel) % (W+200)-100
        s = 0.4+1.4*(yy-y0)/(H-y0)
        d.ellipse([x-14*s, yy-6*s, x+14*s, yy+6*s], fill=ARENA_O)

def cactus(d, x, y, s):
    c = (60, 150, 90)
    d.rounded_rectangle([x-22*s, y-260*s, x+22*s, y], radius=int(22*s), fill=c)
    for sx, h in ((-1, 150), (1, 190)):
        xa, xb = sorted((x+sx*22*s, x+sx*80*s))
        d.rounded_rectangle([xa, y-h*s, xb, y-(h-36)*s], radius=int(18*s), fill=c)
        xe = x+sx*80*s
        d.rounded_rectangle([xe-18*s, y-(h+70)*s, xe+18*s, y-(h-36)*s], radius=int(18*s), fill=c)

def esc_bus_carretera(e, t, k):
    img = Image.new("RGB", (W, H)); desierto(img, t, 1060)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1180, W, 1420], fill=(80, 80, 88))  # carretera
    for i in range(8):
        x = (i*220-t*900) % (W+220)-110
        d.rectangle([x, 1292, x+120, 1308], fill=(250, 240, 200))
    for i, s in enumerate((1.1, 0.7)):
        x = (i*640+300-t*(500 if s > 1 else 180)) % (W+500)-250
        cactus(d, x, 1180 if s < 1 else 1600, s)
    by = 820+math.sin(t*18)*4; bx0, bx1 = 60, 1020
    capa(img, lambda d_: d_.ellipse([bx0, by+400, bx1, by+470], fill=(60, 40, 20, 110)), blur=14)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([bx0, by, bx1, by+430], radius=50, fill=BUS_C)
    d.rectangle([bx0, by+300, bx1, by+340], fill=(230, 110, 40))
    d.rounded_rectangle([bx1-120, by+40, bx1-20, by+250], radius=20, fill=(120, 180, 220))  # parabrisas
    d.text((bx0+480, by+390), "LÍNEA 7", font=F(FX, 44), fill=(120, 60, 20), anchor="mm")
    heads = [(0, 0.0), (1, 25), (2, -20), (3, 30), (4, 0)]  # ventanillas: cabezas caídas; la 4 eres tú
    for i, ang in heads:
        x = bx0+60+i*170
        d.rounded_rectangle([x, by+60, x+150, by+250], radius=18, fill=(150, 205, 235))
        if i == 4:
            sp = prota(); mira = (-1, 0) if k < 0.5 else (1, 0) if k < 0.75 else (0, 0)
            cabeza(img, x+75, by+170, 44, sp, mira=mira, miedo=0.6, cierre=parpadeo(t, 1.9))
        else:
            sp = {"piel": [(226, 190, 160), (150, 100, 70), (200, 150, 110), (240, 205, 180)][i % 4], "pelo": [(40, 30, 26), (180, 140, 70), (20, 20, 20), (110, 70, 40)][i % 4]}
            sp["piel_s"] = tuple(max(0, c-30) for c in sp["piel"])
            cabeza(img, x+75+ang*0.8, by+185+abs(ang)*0.5, 40, sp, ang=ang, cierre=1.0, miedo=0.0)
        d = ImageDraw.Draw(img)
    for wx in (bx0+180, bx1-200):  # ruedas
        d.ellipse([wx-75, by+360, wx+75, by+510], fill=(30, 30, 34))
        d.ellipse([wx-35, by+400, wx+35, by+470], fill=(170, 170, 176))
        a = t*14
        d.line([(wx+math.cos(a)*30, by+435+math.sin(a)*30), (wx-math.cos(a)*30, by+435-math.sin(a)*30)], fill=(90, 90, 96), width=8)
    img = zoom(img, 1.0+0.55*ease(k/0.9), 0.86, 0.47, dy=math.sin(t*18)*3)
    return img

FRENTE = (290, 430, 790, 820)
def _bus_interior(t, k, abiertos=0.0, frena=0.0, foco14=0.0):
    img = Image.new("RGB", (W, H))
    fx0, fy0, fx1, fy1 = FRENTE
    sub = Image.new("RGB", (W, H)); desierto(sub, t*(1-frena), 1000, vel=3.0)  # lo que se ve por el parabrisas
    img.paste(sub.resize((fx1-fx0, fy1-fy0), box=(0, 300, W, 1500)), (fx0, fy0))
    d = ImageDraw.Draw(img)
    d.rectangle([fx0, fy0+260, fx1, fy1], fill=(70, 70, 78))  # salpicadero
    d.polygon([(0, 0), (W, 0), (fx1, fy0), (fx0, fy0)], fill=(236, 230, 214))  # techo
    for i in range(1, 6):
        a = (i/6)**1.6; y = fy0*(1-a)
        d.line([(fx0*(1-a), y), (W-(W-fx1)*(1-a), y)], fill=(214, 206, 186), width=4)
    for sx in (-1, 1):  # paredes con ventanillas que dejan ver el desierto pasar
        xa, xb = (0, fx0) if sx < 0 else (W, fx1)
        d.polygon([(xa, 0), (xb, fy0), (xb, fy1), (xa, 1300)], fill=(214, 200, 170))
        for j in range(4):
            u0, u1 = 0.08+j*0.235, 0.08+j*0.235+0.19
            pts = []
            for u, v in ((u0, 0.18), (u1, 0.18), (u1, 0.52), (u0, 0.52)):
                x = xa+(xb-xa)*u; yt = 0+(fy0-0)*u; yb = 1300+(fy1-1300)*u
                pts.append((x, yt+(yb-yt)*v))
            d.polygon(pts, fill=(150, 205, 240))
            yy = [p[1] for p in pts]
            ym = pts[0][1]+(pts[3][1]-pts[0][1])*0.55
            d.polygon([pts[0][0:1]+(ym,), (pts[1][0], pts[1][1]+(pts[2][1]-pts[1][1])*0.55), pts[2], pts[3]], fill=ARENA)
            ph = (t*(1-frena)*2.2+j*0.37) % 1.0  # poste que pasa
            px = pts[0][0]+(pts[1][0]-pts[0][0])*ph
            d.line([(px, min(yy)), (px, max(yy))], fill=(120, 90, 60), width=max(3, int(12*abs(pts[1][0]-pts[0][0])/200)))
    d.polygon([(0, 1300), (fx0, fy1), (fx1, fy1), (W, 1300), (W, H), (0, H)], fill=(110, 110, 120))  # suelo
    d.polygon([(fx0+170, fy1), (fx1-170, fy1), (720, H), (360, H)], fill=(130, 130, 140))  # pasillo
    # conductor (de espaldas) y retrovisor
    cx_, cy_ = 390, 740
    d.rounded_rectangle([cx_-70, cy_+20, cx_+70, fy1], radius=24, fill=(40, 70, 130))
    d.ellipse([cx_-42, cy_-46, cx_+42, cy_+40], fill=(60, 56, 54))
    d.chord([cx_-46, cy_-60, cx_+46, cy_+10], 180, 360, fill=(40, 70, 130))
    d.rounded_rectangle([470, 450, 640, 500], radius=14, fill=(40, 40, 46))
    d.rounded_rectangle([478, 456, 632, 494], radius=10, fill=(170, 200, 220))
    for sx in (-1, 1):
        d.ellipse([555+sx*22-10, 468, 555+sx*22+10, 482], fill=(246, 242, 236)); d.ellipse([555+sx*22-4, 471, 555+sx*22+4, 479], fill=(20, 16, 14))
    filas = [0.3, 0.38, 0.48, 0.62, 0.8, 1.04]
    rg = rnd(21)
    pieles = [((226, 190, 160), (196, 158, 130)), ((150, 100, 70), (120, 76, 52)), ((200, 150, 110), (170, 122, 88)), ((240, 205, 180), (210, 172, 148))]
    pelos = [(40, 30, 26), (180, 140, 70), (20, 20, 20), (110, 70, 40), (150, 150, 150)]
    vx, vy = 540, 640
    for fi, s in enumerate(filas):
        ytop = vy+(1250-vy)*s
        for sx in (-1, 1):
            for col, off in enumerate((300, 560)):
                x = vx+sx*off*s
                num = 14 if (fi == 3 and sx == 1 and col == 0) else None
                pi_, ps_ = rg.choice(pieles)
                sp = {"piel": pi_, "piel_s": ps_, "pelo": rg.choice(pelos), "peinado": rg.choice(("corto", "corto", "largo"))}
                r = 88*s; ang = sx*rg.uniform(18, 30)
                vacio = fi == 5 and sx == -1 and col == 0
                hx, hy = x, ytop-r*0.72
                if not vacio:
                    if num:
                        sp = {"piel": (236, 200, 176), "piel_s": (206, 166, 140), "pelo": (230, 200, 120), "peinado": "largo"}
                    abre = abiertos if not num else 0.0
                    if abre > 0.5:
                        cabeza(img, hx, hy-r*0.05, r, dict(sp, malo=True), mira=(-sx*0.3*(1-s), 0.3), sonrisa=0.5+0.5*abiertos)
                    else:
                        cae = (1-2*abre)
                        nuca(img, hx-sx*r*0.35*cae, hy+r*0.18*cae, r, sp, ang=ang*cae+math.sin(t*17+fi)*1.5)
                d = ImageDraw.Draw(img)
                d.rounded_rectangle([x-125*s, ytop, x+125*s, ytop+330*s], radius=int(40*s), fill=ASIENTO)
                d.rounded_rectangle([x-125*s, ytop, x+125*s, ytop+60*s], radius=int(30*s), fill=(240, 236, 226))
                for j in range(3):
                    d.line([(x-100*s, ytop+(100+j*70)*s), (x+100*s, ytop+(100+j*70)*s)], fill=ASIENTO_O, width=max(2, int(10*s)))
                if num:
                    pr = 1+0.08*math.sin(t*6)*foco14
                    tw = 70*s*pr
                    d.rounded_rectangle([x-tw, ytop+12*s, x+tw, ytop+52*s*pr], radius=int(12*s), fill=(220, 40, 50) if foco14 > 0.1 else (60, 60, 70))
                    d.text((x, ytop+32*s*pr), "14", font=F(FX, max(10, int(36*s*pr))), fill=(255, 255, 255), anchor="mm")
    return img

def esc_bus_interior(e, t, k):
    if e.get("dormidos", False):
        img = _bus_interior(t, k)
        return zoom(img, 1.05+0.2*ease(k), 0.5, 0.5, dx=math.sin(t*0.7)*25, dy=math.sin(t*17)*3)
    frena = ease(k/0.08) if e.get("frena", True) else 0.0
    abiertos = ease((k-e.get("abren", 0.22))/0.04)
    foco = ease((k-0.42)/0.08)*(1-ease((k-0.72)/0.06))
    img = _bus_interior(t, k, abiertos=abiertos, frena=frena, foco14=foco)
    golpe = math.sin(min(k, 0.15)/0.15*math.pi)*0.12
    z = 1.0+golpe+0.25*foco+0.12*ease((k-0.75)/0.2)
    cx = 0.5+0.12*foco; cy = 0.5+0.06*foco
    img = zoom(img, z, cx, cy, dx=math.sin(t*30)*6*ease((k-0.78)/0.05))
    r = 0.08*abiertos+0.14*ease((k-0.75)/0.1)
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), r) if r > 0 else img

CHICA14 = {"piel": (236, 200, 176), "piel_s": (206, 166, 140), "pelo": (230, 200, 120), "peinado": "largo", "camiseta": (230, 120, 150)}
def esc_asiento14(e, t, k):
    """Primer plano de la chica del asiento 14 junto a la ventanilla. abre: momento en que abre los ojos; mano: te agarra la muñeca."""
    img = Image.new("RGB", (W, H)); desierto(img, t, 900, vel=3.0)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 180], fill=(214, 200, 170)); d.rectangle([0, 1250, W, H], fill=(214, 200, 170))
    d.rectangle([0, 0, 90, H], fill=(214, 200, 170)); d.rectangle([W-90, 0, W, H], fill=(214, 200, 170))
    d.rounded_rectangle([90, 180, W-90, 1250], radius=40, outline=(190, 176, 146), width=16)
    d.rounded_rectangle([60, 700, 1020, H+200], radius=120, fill=ASIENTO)
    d.rounded_rectangle([60, 700, 1020, 820], radius=60, fill=(240, 236, 226))
    d.text((540, 760), "14", font=F(FX, 70), fill=(220, 40, 50), anchor="mm")
    sp = CHICA14
    a0 = e.get("abre", 0.35)
    abierto = k > a0
    ang = 0 if abierto else 14
    cuerpo_y = 1260
    d.rounded_rectangle([300, cuerpo_y, 780, H+300], radius=200, fill=T(sp["camiseta"]))
    d.rounded_rectangle([480, 1080, 600, 1300], radius=40, fill=T(sp["piel_s"]))
    sal = math.sin(min(1, (k-a0)/0.05)*math.pi)*20 if abierto and k < a0+0.05 else 0
    cara(img, 540+(0 if abierto else 30), 900-sal, 260, sp, miedo=0.9 if abierto else 0.0, mira=(0.6, 0.3) if abierto else (0, 0),
         cierre=1.0 if not abierto else parpadeo(t, 4.1), t=t)
    if e.get("mano") and k > a0:
        a = ease((k-a0)/0.06)
        pp = T(prota().get("piel", (244, 214, 192))); pc = T(prota().get("camiseta", (40, 170, 160)))
        d = ImageDraw.Draw(img)
        y = H-380*a
        d.rounded_rectangle([700, y+60, 1180, y+260], radius=90, fill=pc)  # tu brazo
        d.ellipse([620, y+40, 800, y+250], fill=pp)
        d.rounded_rectangle([560, y+20, 900, y+120], radius=50, fill=T(sp["piel"]))  # su mano agarrándote
        for j in range(4): d.line([(600+j*60, y+30), (600+j*60, y+110)], fill=T(sp["piel_s"]), width=6)
        capa(img, lambda d_: d_.rectangle([0, 0, W, H], fill=(140, 200, 255, int(50*a))))
    img = zoom(img, 1.0+0.12*ease(k), 0.5, 0.45, dx=math.sin(t*1.4)*10, dy=math.sin(t*17)*3)
    rr = 0.12*ease((k-0.6)/0.3) if e.get("tension") else 0
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), rr) if rr > 0 else img

def esc_retrovisor(e, t, k):
    img = Image.new("RGB", (W, H)); desierto(img, t, 1150, vel=3.0)
    d = ImageDraw.Draw(img)
    d.polygon([(300, 1150), (780, 1150), (1300, H), (-220, H)], fill=(80, 80, 88))
    for i in range(6):
        p = ((i/6)+t*1.2) % 1.0; y = 1150+(H-1150)*p*p; w = 6+30*p*p
        d.rectangle([540-w, y, 540+w, y+20+90*p*p], fill=(250, 240, 200))
    d.rectangle([0, 1560, W, H], fill=(54, 54, 62))  # salpicadero
    d.ellipse([-260, 1500, 420, 2200], outline=(30, 30, 36), width=60)  # volante
    d.line([(760, 1560), (720, 1420)], fill=(30, 30, 36), width=14)  # micrófono
    d.rounded_rectangle([690, 1360, 760, 1440], radius=30, fill=(40, 40, 46))
    mx0, my0, mx1, my1 = 120, 330, 960, 760
    d.line([(540, 0), (540, my0)], fill=(40, 40, 46), width=26)
    d.rounded_rectangle([mx0-22, my0-22, mx1+22, my1+22], radius=70, fill=(36, 36, 42))
    m = Image.new("RGB", (mx1-mx0, my1-my0), (236, 230, 214))
    md = ImageDraw.Draw(m)
    md.rectangle([0, 300, m.width, m.height], fill=ASIENTO)
    sonr = 0.2+0.8*ease((k-0.25)/0.15)
    mira = (0, 0) if not (0.55 < k < 0.68) else (0.8, 0)
    sp = malo()
    cara(m, m.width/2-40, 250, 330, sp, mira=mira, sonrisa=sonr, cierre=parpadeo(t, 3.3))
    mm = Image.new("L", m.size, 0); ImageDraw.Draw(mm).rounded_rectangle([0, 0, m.width, m.height], radius=55, fill=255)
    img.paste(m, (mx0, my0), mm)
    capa(img, lambda d_: d_.polygon([(mx0+60, my0+10), (mx0+220, my0+10), (mx0+90, my1-10), (mx0+20, my1-10)], fill=(255, 255, 255, 50)))
    return zoom(img, 1.0+0.15*ease(k), 0.5, 0.3, dx=math.sin(t*1.3)*10, dy=math.sin(t*16)*3)

# ======================================================================== escenas: puente de mando (crucero_p3)
def _pez(d, x, y, s, col, t, dir_=1):
    a = math.sin(t*9+x*0.01)*14*s
    d.polygon([(x-dir_*60*s, y), (x-dir_*115*s, y-38*s+a), (x-dir_*115*s, y+38*s+a)], fill=tuple(max(0, c-40) for c in col))
    d.ellipse([x-75*s, y-40*s, x+75*s, y+40*s], fill=col)
    d.ellipse([x+dir_*42*s-9*s, y-18*s, x+dir_*42*s+9*s, y], fill=(255, 255, 255))
    d.ellipse([x+dir_*45*s-5*s, y-14*s, x+dir_*45*s+5*s, y-4*s], fill=(20, 20, 30))

def _bajo_agua(img, t, sol=(540, 330), peces=1.0):
    """Lo que parecía cielo es la superficie del mar vista desde abajo."""
    degradado(img, (150, 226, 246), (30, 120, 190), 0, H)
    brillo(img, sol[0], sol[1], 340, (255, 250, 215), 0.7)
    def rayos(d_):
        for i in range(7):
            x = 540+(i-3)*150+math.sin(t*0.9+i)*40
            d_.polygon([(sol[0]+(i-3)*26, sol[1]), (x-60, H), (x+80, H)], fill=(255, 255, 255, 26))
    capa(img, rayos, blur=8)
    d = ImageDraw.Draw(img)
    pts = [(sol[0]+math.cos(a*math.pi/12)*(115+12*math.sin(t*3+a*1.7)), sol[1]+math.sin(a*math.pi/12)*(95+10*math.sin(t*2.6+a*2.1))) for a in range(24)]
    d.polygon(pts, fill=(255, 253, 228))
    for j in range(5):  # ondas de la superficie
        yy = 60+j*75
        d.line([(x, yy+14*math.sin(x*0.012+t*2+j)) for x in range(-20, W+41, 30)], fill=(220, 246, 252), width=5)
    rg = rnd(8)
    for i in range(26):  # burbujas
        bx = rg.uniform(0, W)+math.sin(t*2+i)*14; by = H-((t*(90+rg.uniform(0, 90))+rg.uniform(0, H)) % (H+80)); br = rg.uniform(6, 18)
        d.ellipse([bx-br, by-br, bx+br, by+br], outline=(235, 250, 255), width=3)
    if peces > 0:
        for i, (y, sc, col, v, dr) in enumerate(((sol[1]+20, 1.3, (240, 130, 50), 210, 1), (780, 0.7, (250, 210, 70), 150, -1), (980, 0.9, (230, 90, 110), 170, 1), (600, 0.5, (250, 210, 70), 190, 1))):
            x = (t*v+i*370) % (W+500)-250
            if dr < 0: x = W-x
            _pez(d, x, y+math.sin(t*2+i)*20, sc*peces, col, t, dr)

def _timon(d, cx, cy, r, ang):
    c, c2 = (150, 92, 46), (112, 66, 32)
    for i in range(8):
        a = ang+i*math.pi/4; x, y = math.cos(a), math.sin(a)
        d.line([(cx, cy), (cx+x*r*1.22, cy+y*r*1.22)], fill=c2, width=int(r*0.1))
        ex, ey = cx+x*r*1.25, cy+y*r*1.25; q = r*0.09
        d.ellipse([ex-q, ey-q, ex+q, ey+q], fill=(214, 168, 80))
    d.ellipse([cx-r, cy-r, cx+r, cy+r], outline=c, width=int(r*0.17))
    d.ellipse([cx-r*0.24, cy-r*0.24, cx+r*0.24, cy+r*0.24], fill=(214, 168, 80))
    d.ellipse([cx-r*0.1, cy-r*0.1, cx+r*0.1, cy+r*0.1], fill=c2)

def _puente(t, k, bajo=False, timon=True, habla=False, gira=1.0):
    img = Image.new("RGB", (W, H))
    if bajo: _bajo_agua(img, t, (540, 420))
    else:
        cielo(img, t, sol=(830, 380)); mar(img, t, 800+math.sin(t*1.2)*10, 1020)
        d = ImageDraw.Draw(img)
        d.polygon([(360, 1020), (720, 1020), (560, 850), (520, 850)], fill=(206, 156, 104))  # proa
        gaviota(d, (t*130) % (W+300)-150, 520+math.sin(t*1.3)*30, 1.0, t)
    d = ImageDraw.Draw(img); marco = (232, 236, 240); som = (196, 204, 214)
    d.rectangle([0, 0, W, 230], fill=marco); d.rectangle([0, 214, W, 230], fill=som)
    for x in (-10, 340, 690, 1040):
        d.rectangle([x, 220, x+50, 1010], fill=marco); d.rectangle([x+40, 220, x+50, 1010], fill=som)
    for i, x in enumerate((180, 540, 900)):  # luces de techo
        on = math.sin(t*6+i*2) > -0.85
        d.rounded_rectangle([x-90, 90, x+90, 130], radius=20, fill=(255, 246, 200) if on else (190, 190, 180))
    d.rectangle([0, 1000, W, H], fill=(38, 74, 110))  # consola
    d.polygon([(0, 1000), (W, 1000), (W, 1070), (0, 1070)], fill=(58, 104, 148))
    rg = rnd(3)
    for i in range(30):  # botones
        x = 60+(i % 10)*106; y = 1640+(i//10)*90
        c = rg.choice([(240, 80, 70), (90, 210, 120), (250, 200, 70), (120, 200, 250)])
        if math.sin(t*rg.uniform(2, 6)+i) < 0: c = tuple(v//2 for v in c)
        d.ellipse([x-18, y-18, x+18, y+18], fill=c)
    rx, ry = 180, 1200  # radar
    d.ellipse([rx-135, ry-135, rx+135, ry+135], fill=(20, 50, 44), outline=(190, 200, 205), width=12)
    for r in (45, 90): d.ellipse([rx-r, ry-r, rx+r, ry+r], outline=(60, 150, 110), width=3)
    a = t*2.2; d.line([(rx, ry), (rx+math.cos(a)*122, ry+math.sin(a)*122)], fill=(120, 255, 170), width=6)
    n = 40 if habla else 1
    for i in range(n):
        aa, rr = rg.uniform(0, 6.28), rg.uniform(10, 112)
        if n == 1 or math.sin(t*4+i) > -0.3:
            px, py = rx+math.cos(aa)*rr, ry+math.sin(aa)*rr; d.ellipse([px-5, py-5, px+5, py+5], fill=(160, 255, 190))
    x0 = 780  # radio
    d.rounded_rectangle([x0, 1080, x0+250, 1330], radius=24, fill=(30, 34, 44), outline=(190, 200, 205), width=6)
    for j in range(4):
        w = 190 if not habla else 60+130*abs(math.sin(t*11+j*1.3))
        d.rounded_rectangle([x0+30, 1112+j*30, x0+30+w, 1128+j*30], radius=8, fill=(250, 190, 70) if habla else (90, 96, 110))
    led = (255, 70, 60) if math.sin(t*8) > 0 else (110, 30, 30)
    d.ellipse([x0+190, 1260, x0+225, 1295], fill=led)
    d.text((x0+30, 1278), "CANAL 16", font=F(FB, 28), fill=(220, 230, 240), anchor="lm")
    if timon: _timon(d, 480, 1180, 190, math.sin(t*0.9)*1.5*gira)
    return img

def esc_puente(e, t, k):
    """modo: vacio | radio | capitan (el capitán asoma detrás, cara de malo)"""
    m = e.get("modo", "vacio"); inc = math.sin(t*1.1)*14
    if m == "capitan":
        img = _puente(t, k, timon=False)
        a = ease((k-0.15)/0.25)
        cuerpo(img, 740+(1-a)*600, 400, 1.2, malo(), sonrisa=0.2+0.8*ease((k-0.45)/0.15), mira=(-0.6, 0.2), t=t, cierre=parpadeo(t, 3.1), fase=t*7, anda=1-a)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 1150, W, H], fill=(38, 74, 110)); d.rectangle([0, 1150, W, 1200], fill=(58, 104, 148))
        cuerpo(img, 290, 720, 1.5, prota(), pose="movil", miedo=0.5+0.5*ease((k-0.4)/0.2), mira=(1 if k > 0.42 else 0, 0), t=t, cierre=parpadeo(t, 2.2))
        return zoom(img, 1.0+0.28*ease(k), 0.62, 0.3, dx=inc)
    img = _puente(t, k, habla=m == "radio")
    if m == "radio":  # la mano con el micrófono
        sp = prota(); piel = T(sp.get("piel", (176, 118, 84))); ma = T(sp.get("chaqueta") or sp.get("camiseta", (88, 70, 118)))
        d = ImageDraw.Draw(img); a = ease(k/0.2); y = 700+(1-a)*900+math.sin(t*3)*10
        d.line([(900, 1260), (980, y+420), (600, y+240)], fill=(24, 24, 30), width=12, joint="curve")
        d.line([(130, y+1500), (520, y+260)], fill=ma, width=170)
        d.ellipse([430, y+130, 640, y+340], fill=piel)
        d.rounded_rectangle([470, y-60, 610, y+220], radius=50, fill=(36, 38, 48))
        for j in range(4): d.line([(495, y-20+j*26), (585, y-20+j*26)], fill=(120, 126, 140), width=8)
        for j in range(4): d.rounded_rectangle([475, y+135+j*46, 640, y+172+j*46], radius=18, fill=T(sp.get("piel_s", (140, 88, 62))) if j % 2 else piel)
        return zoom(img, 1.05+0.15*ease(k), 0.6, 0.5, dx=inc)
    return zoom(img, 1.02+0.2*ease(k), 0.45, 0.55, dx=inc, dy=math.sin(t*1.7)*8)

def esc_pasajeros(e, t, k):
    """Desde el puente: todos los pasajeros en cubierta, empapados; a la vez levantan la cabeza. 'cuando' (fracción)."""
    img = Image.new("RGB", (W, H)); cielo(img, t, sol=(200, 240)); mar(img, t, 520, 700); barandilla(img, 700); cubierta_suelo(img, 700)
    q = e.get("cuando", 0.6); lev = k >= q
    rg = rnd(21)
    pieles = [((226, 190, 160), (196, 158, 130)), ((120, 80, 56), (92, 60, 42)), ((210, 160, 120), (176, 130, 96)), ((240, 205, 180), (210, 172, 148))]
    for f, (y, s, n) in enumerate(((600, 0.38, 8), (760, 0.5, 6), (960, 0.66, 5), (1230, 0.9, 4))):
        for i in range(n):
            pi_ = rg.choice(pieles)
            sp = {"piel": pi_[0], "piel_s": pi_[1], "pelo": rg.choice([(34, 24, 22), (110, 70, 40), (190, 160, 90), (150, 150, 155)]), "peinado": rg.choice(("corto", "largo")),
                  "camiseta": rg.choice(CABC), "pantalon": (60, 70, 100), "malo": True}
            x = W*(i+0.5)/n+(f % 2)*30-15+math.sin(t*1.2+i+f)*5
            capa_y = y+740*s
            d = ImageDraw.Draw(img); d.ellipse([x-110*s, capa_y-20*s, x+110*s, capa_y+24*s], fill=(120, 170, 200))  # charco
            cuerpo(img, x, y, s, sp, mira=(0, -0.7 if lev else 1), cierre=0.0 if lev else 1.0, sonrisa=0.95 if lev else 0.0, t=t)
            d = ImageDraw.Draw(img)
            for j in range(3):  # agua que les cae
                gy = y+(160+((t*320+j*170+i*70) % 520))*s; gx = x+(j-1)*60*s
                d.ellipse([gx-7*s, gy-14*s, gx+7*s, gy+14*s], fill=(150, 220, 250))
    golpe = max(0, 1-abs(k-q)/0.06)
    img = zoom(img, 1.0+0.18*ease(k)+0.06*golpe, 0.5, 0.5, dx=math.sin(t*50)*14*golpe)
    if lev: img = Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), 0.12)
    return img

def esc_bajo_agua(e, t, k):
    """Por el ventanal del puente: el 'cielo' es la superficie del mar vista desde abajo."""
    img = _puente(t, k, bajo=True, gira=0.4)
    return zoom(img, 1.0+0.45*ease(k), 0.5, 0.12, dx=math.sin(t*1.1)*14)

# ======================================================================== escenas: dentro de la cabina (noria_p2)
VENT = (120, 200, 960, 1500)
def _exterior(t):
    img = Image.new("RGB", (W, H)); cielo_tarde(img, t)
    d = ImageDraw.Draw(img)
    d.line([(-100, 1500), (1200, 300)], fill=(236, 236, 242), width=34)
    d.line([(-100, 260), (760, 1600)], fill=(220, 220, 230), width=20)
    for i in range(6):
        x, y = -100+i*260, 1500-i*240
        brillo(img, x, y, 14, (255, 230, 120), 0.4)
    return img

def _marco_ventana(img, t):
    c = CABC[0]
    pared = Image.new("RGB", (W, H)); degradado(pared, tuple(min(255, v+10) for v in c), tuple(max(0, v-30) for v in c))
    m = Image.new("L", (W, H), 255); ImageDraw.Draw(m).rounded_rectangle(VENT, radius=70, fill=0)
    img.paste(pared, (0, 0), m)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(VENT, radius=70, outline=tuple(max(0, v-60) for v in c), width=18)
    capa(img, lambda d_: d_.polygon([(VENT[0]+80, VENT[1]+20), (VENT[0]+260, VENT[1]+20), (VENT[0]+120, VENT[3]-20), (VENT[0]+30, VENT[3]-20)], fill=(255, 255, 255, 40)))
    marco_cabina(img, t, prota())

def esc_ventana_cabina(e, t, k):
    img = _exterior(t)
    golpes = e.get("golpes", [0.3, 0.42, 0.54])
    sh = sum(math.exp(-((k-a)*45)**2) for a in golpes)
    if e.get("cara", True):
        a0 = e.get("aparece", 0.0)
        fy = 900+900*(1-ease((k-a0)/0.18)) if a0 > 0 else 900
        lado = e.get("mira") == "lado" and k > e.get("gira", 0.45)
        mira = (-1, 0.45) if lado else (0, 0.15)
        son = 0.5+0.5*abs(math.sin(t*8)) if e.get("habla") and k > 0.15 else 0.6+0.4*ease(k/0.5)
        cara(img, 540+math.sin(t*1.3)*12, fy, 330, malo(), mira=mira, sonrisa=son, cierre=parpadeo(t, 3.7))
        capa(img, lambda d_: d_.ellipse([380, fy+260, 700, fy+400], fill=(255, 255, 255, int(40+30*math.sin(t*3)))), blur=30)
    if k > golpes[0]-0.08 or e.get("cara", True):
        d = ImageDraw.Draw(img); sp = malo(); piel = T(sp["piel"]); ps = T(sp["piel_s"])
        hx, hy = 820, 560; z = 1+0.12*sh
        r = 110*z
        d.ellipse([hx-r, hy-r*0.9, hx+r, hy+r*1.1], fill=piel)
        for j in range(4):
            fx = hx-r*0.75+j*r*0.5
            d.rounded_rectangle([fx-r*0.2, hy-r*2.0+abs(j-1.5)*r*0.25, fx+r*0.2, hy-r*0.4], radius=int(r*0.2), fill=piel)
        d.rounded_rectangle([hx-r*1.45, hy-r*0.6, hx-r*0.85, hy+r*0.1], radius=int(r*0.25), fill=piel)
        d.arc([hx-r*0.6, hy-r*0.3, hx+r*0.6, hy+r*0.7], 200, 340, fill=ps, width=5)
    _marco_ventana(img, t)
    img = zoom(img, 1.02+0.1*ease(k), 0.5, 0.42, dx=math.sin(t*1.8)*14+math.sin(t*60)*14*sh, dy=math.sin(t*50)*8*sh)
    rr = 0.1*ease((k-0.5)/0.4) if e.get("tension") else 0
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), rr) if rr > 0 else img

def esc_reflejo(e, t, k):
    img = _exterior(t)
    sp = prota()
    refl = Image.new("RGB", (W, H), (70, 46, 56)); d = ImageDraw.Draw(refl)
    cami = T(sp.get("camiseta", (240, 176, 40)))
    for x in (330, 760):
        d.rounded_rectangle([x-250, 1250, x+250, 2000], radius=200, fill=cami)
        d.rounded_rectangle([x-60, 1120, x+60, 1300], radius=40, fill=T(sp["piel_s"]))
    gira = ease((k-0.55)/0.12)
    cara(refl, 760, 980, 210, sp, miedo=0.9, mira=(-0.6*ease((k-0.3)/0.1), 0.1), cierre=parpadeo(t, 2.3))
    dsp = dict(sp, malo=k > 0.72)
    cara(refl, 330-10*gira, 1000, 210, dsp, miedo=0.0, mira=(1.0*gira, 0.1), sonrisa=0.4+0.6*ease((k-0.72)/0.1), cierre=0 if k > 0.55 else 0.9)
    d = ImageDraw.Draw(refl); piel = T(sp["piel"])
    d.ellipse([470, 1430, 610, 1540], fill=piel); d.ellipse([520, 1450, 660, 1560], fill=T(sp["piel_s"]))  # manos cogidas
    al = 0.12+0.5*ease((k-0.08)/0.35)
    img = Image.blend(img, refl, al)
    _marco_ventana(img, t)
    img = zoom(img, 1.02+0.3*ease((k-0.5)/0.4), 0.38, 0.5, dx=math.sin(t*1.6)*10, dy=math.sin(t*40)*5*ease((k-0.72)/0.05))
    rr = 0.16*ease((k-0.7)/0.2)
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), rr) if rr > 0 else img

# ======================================================================== escenas: supermercado (super_p1)
SUELO_S = (232, 234, 228); PARED_S = ((214, 244, 232), (190, 226, 214)); VERDE_S = (40, 160, 110)
PROD = [(230, 70, 70), (250, 200, 50), (60, 140, 220), (240, 140, 40), (120, 190, 80), (200, 90, 170), (250, 250, 245)]
def _estantes(d, t):
    for sx in (-1, 1):
        for j in range(5):  # baldas en perspectiva
            y0 = 520+j*150; y1 = y0+40
            xa = 0 if sx < 0 else W; xb = 330 if sx < 0 else W-330
            d.polygon([(xa, y0-90+j*20), (xb, y0+60), (xb, y1+60), (xa, y1+30+j*20)], fill=(200, 200, 206))
            rg = rnd(j*7+sx)
            for i in range(9):
                u = i/9; x = xa+(xb-xa)*u; w = (xb-xa)/9*0.8
                hh = 90*(1-u*0.55)
                yb = (y0-90+j*20)*(1-u)+(y0+60)*u
                d.rectangle([min(x, x+w), yb-hh, max(x, x+w), yb], fill=rg.choice(PROD))

def _super(t, k, modo="normal", giro=0.0):
    img = Image.new("RGB", (W, H)); degradado(img, PARED_S[0], PARED_S[1], 0, 900)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 120], fill=(245, 248, 246))
    for i in range(4):  # fluorescentes
        x = 120+i*260; d.rounded_rectangle([x, 40, x+180, 70], radius=10, fill=(255, 255, 240))
    d.rounded_rectangle([300, 180, 780, 280], radius=24, fill=VERDE_S)
    d.text((540, 230), "SUPER 24 H", font=F(FX, 64), fill=(255, 255, 255), anchor="mm")
    d.polygon([(0, 900), (W, 900), (W, H), (0, H)], fill=SUELO_S)
    for i in range(12):  # baldosas
        y = 900+(i/12)**1.7*(H-900); d.line([(0, y), (W, y)], fill=(214, 216, 210), width=3)
    for i in range(-6, 7):
        d.line([(540+i*60, 900), (540+i*260, H)], fill=(214, 216, 210), width=3)
    _estantes(d, t)
    gente = [(250, 760, 0.42, 0), (520, 720, 0.36, 1), (800, 770, 0.44, 2), (380, 940, 0.62, 3), (700, 960, 0.66, 4), (180, 1180, 0.85, 5), (900, 1200, 0.88, 6)]
    rg = rnd(31)
    pieles = [((226, 190, 160), (196, 158, 130)), ((150, 100, 70), (120, 76, 52)), ((200, 150, 110), (170, 122, 88)), ((240, 205, 180), (210, 172, 148))]
    pelos = [(40, 30, 26), (180, 140, 70), (20, 20, 20), (110, 70, 40), (150, 150, 150)]
    ropas = [(230, 90, 90), (60, 120, 200), (240, 180, 60), (90, 170, 120), (150, 100, 200), (240, 240, 240), (60, 60, 70)]
    for x, y, sc, i in sorted(gente, key=lambda g: g[1]):
        pi_, ps_ = rg.choice(pieles)
        sp = {"piel": pi_, "piel_s": ps_, "pelo": rg.choice(pelos), "peinado": rg.choice(("corto", "largo", "rizos")), "camiseta": ropas[i % 7], "pantalon": (50, 60, 90)}
        if i == 1: sc *= 0.8  # un niño
        d = ImageDraw.Draw(img)
        r = 105*sc; hy = y-r*2.1
        d.rounded_rectangle([x-90*sc, y-r*1.25, x+90*sc, y+260*sc], radius=int(50*sc), fill=sp["camiseta"])
        d.rounded_rectangle([x-60*sc, y+250*sc, x+60*sc, y+560*sc], radius=int(30*sc), fill=sp["pantalon"])
        espaldas = modo == "espaldas" and giro > (i*0.08)
        if espaldas:
            nuca(img, x, hy+r*0.25, r, sp, ang=math.sin(t*2+i)*2)
        elif modo == "cantan":
            son = 0.5+0.5*abs(math.sin(t*6+i*0.4))
            cabeza(img, x, hy+r*0.25, r, dict(sp, malo=True), mira=(0, 1), sonrisa=son, ang=math.sin(t*1.5+i)*4)
        else:
            m = math.sin(t*0.9+i*1.7)
            cabeza(img, x, hy, r, sp, mira=(m, 0), miedo=0.1, cierre=parpadeo(t, 2.3+i*0.4, i*0.3))
    return img

def esc_super(e, t, k):
    modo = e.get("modo", "normal")
    giro = ease((k-0.15)/0.5) if modo == "espaldas" else 1.0
    img = _super(t, k, modo, giro)
    img = zoom(img, 1.05+0.18*ease(k), 0.5, 0.55, dx=math.sin(t*0.8)*24, dy=math.sin(t*1.1)*6)
    rr = 0.14*ease((k-0.2)/0.5) if e.get("tension") else 0
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), rr) if rr > 0 else img

def _tarta(d, img, cx, cy, s, t, texto=True):
    d.ellipse([cx-260*s, cy+120*s, cx+260*s, cy+200*s], fill=(240, 240, 245))
    d.rectangle([cx-220*s, cy-40*s, cx+220*s, cy+160*s], fill=(250, 230, 236))
    d.ellipse([cx-220*s, cy+110*s, cx+220*s, cy+200*s], fill=(250, 230, 236))
    d.ellipse([cx-220*s, cy-90*s, cx+220*s, cy+10*s], fill=(255, 244, 248))
    for i in range(9):  # borde de nata
        x = cx-200*s+i*50*s; d.ellipse([x-22*s, cy-30*s, x+22*s, cy+10*s], fill=(255, 255, 255))
    if texto:
        d.text((cx, cy+60*s), "FELIZ", font=F(FX, int(46*s)), fill=(110, 60, 40), anchor="mm")
        d.text((cx, cy+115*s), "ÚLTIMO DÍA", font=F(FX, int(46*s)), fill=(110, 60, 40), anchor="mm")
    for i in range(5):
        x = cx-120*s+i*60*s; y = cy-50*s-abs(i-2)*6*s
        d.rounded_rectangle([x-9*s, y-110*s, x+9*s, y], radius=int(5*s), fill=(90, 160, 230) if i % 2 else (240, 110, 150))
        fl = 1+0.2*math.sin(t*14+i*1.3)
        brillo(img, x, y-135*s, 40*s, (255, 200, 90), 0.6)
        d = ImageDraw.Draw(img)
        d.ellipse([x-12*s, y-160*s*fl, x+12*s, y-112*s], fill=(255, 190, 60))
        d.ellipse([x-6*s, y-140*s, x+6*s, y-116*s], fill=(255, 250, 200))
    return d

def esc_caja(e, t, k):
    img = _super(t, 0.0, "espaldas" if e.get("espaldas") else "normal", 1.0).filter(ImageFilter.GaussianBlur(8))
    d = ImageDraw.Draw(img)
    luz = 0.5+0.5*math.sin(t*8)
    d.rounded_rectangle([380, 140, 700, 260], radius=20, fill=(30, 40, 50))
    d.text((540, 200), "CAJA 3", font=F(FX, 70), fill=(255, 80, 80) if luz > 0.5 else (200, 60, 60), anchor="mm")
    sp_c = malo()
    if e.get("quien") == "prota":  # tu otro tú, con el chaleco y la gorra del súper (cara de malo)
        m = G.get("malo", {})
        sp_c = dict(prota(), chaleco=m.get("chaleco", (40, 160, 110)), gorra=m.get("gorra"), malo=True)
    cuerpo(img, 540, 330, 1.45, sp_c, t=t, mira=(0, 0.1), sonrisa=(0.5+0.5*abs(math.sin(t*8))) if e.get("habla") and k > 0.35 else 0.85,
           cierre=parpadeo(t, 3.1))
    if e.get("placa"):
        _placa(ImageDraw.Draw(img), 540, 330+95*1.45, 1.45, tuple(e["placa"]))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1250, W, H], fill=(70, 74, 82))  # mostrador
    d.rectangle([0, 1250, W, 1290], fill=(120, 124, 132))
    d.rounded_rectangle([720, 1050, 980, 1260], radius=16, fill=(40, 40, 48))  # caja registradora
    d.rounded_rectangle([745, 1075, 955, 1160], radius=10, fill=(120, 220, 160))
    d.text((850, 1118), "0,00 €", font=F(FX, 44), fill=(20, 60, 40), anchor="mm")
    d.rectangle([0, 1420, W, 1720], fill=(36, 36, 40))  # cinta que avanza
    for i in range(14):
        x = (i*90-t*120) % (W+90)-45; d.line([(x, 1420), (x, 1720)], fill=(56, 56, 62), width=6)
    if e.get("tarta"):
        _tarta(d, img, 540-200*(1-ease(k/0.6)), 1430, 0.9, t)
    else:
        d = ImageDraw.Draw(img)
        for i, (c, w_, h_) in enumerate(((230, 70, 70), (250, 200, 50), (60, 140, 220))):
            x = (300+i*220-t*120) % (W+300)-150
            d.rounded_rectangle([x, 1600-h_ if False else 1450, x+160, 1650], radius=16, fill=(c, w_, h_))
    if e.get("altavoz"):
        a = abs(math.sin(t*4))
        d.ellipse([60, 330, 220, 490], fill=(250, 250, 250)); d.polygon([(110, 370), (150, 370), (190, 330), (190, 490), (150, 450), (110, 450)], fill=(40, 40, 48))
        for j in range(3): d.arc([150-j*30-40*a, 340-j*30, 260+j*30+40*a, 480+j*30], 300, 60, fill=(255, 255, 255), width=8)
    img = zoom(img, 1.02+0.14*ease(k), 0.5, 0.42, dx=math.sin(t*1.2)*12)
    rr = 0.12*ease((k-0.4)/0.5) if e.get("tension") else 0
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), rr) if rr > 0 else img

def esc_tarta(e, t, k):
    img = Image.new("RGB", (W, H)); d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, H], fill=(36, 36, 40))
    for i in range(16):
        x = (i*90-t*40) % (W+90)-45; d.line([(x, 0), (x, H)], fill=(56, 56, 62), width=8)
    _tarta(d, img, 540, 980, 1.9, t, texto=k > 0.45)
    img = zoom(img, 1.0+0.35*ease((k-0.3)/0.6), 0.5, 0.6, dx=math.sin(t*1.4)*10)
    rr = 0.15*ease((k-0.5)/0.4)
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), rr) if rr > 0 else img

# ======================================================================== escenas: almacén del súper (super_p2)
def _fondo_almacen(img, t):
    degradado(img, (236, 230, 216), (206, 198, 182), 0, 1000)
    d = ImageDraw.Draw(img)
    for i in range(3):  # ventanas altas con sol
        x = 120+i*330; d.rounded_rectangle([x, 90, x+180, 230], radius=10, fill=(190, 230, 250))
        d.line([(x+90, 90), (x+90, 230)], fill=(160, 160, 160), width=6)
    capa(img, lambda d_: [d_.polygon([(120+i*330, 230), (300+i*330, 230), (420+i*330, 1300), (180+i*330, 1300)], fill=(255, 250, 220, 45)) for i in range(3)], blur=30)
    d = ImageDraw.Draw(img)
    # puerta verde de salida al fondo
    d.rounded_rectangle([450, 560, 630, 960], radius=12, fill=(40, 160, 90))
    d.rectangle([470, 580, 610, 940], outline=(30, 120, 70), width=6)
    d.ellipse([588, 760, 604, 776], fill=(230, 230, 230))
    luz = 0.6+0.4*math.sin(t*3)
    d.rounded_rectangle([455, 480, 625, 545], radius=10, fill=(int(40*luz+20), int(200*luz+40), int(110*luz+30)))
    d.text((540, 513), "SALIDA", font=F(FX, 40), fill=(255, 255, 255), anchor="mm")
    # estanterías metálicas con cajas a los lados (perspectiva)
    for sx in (-1, 1):
        xa, xb = (0, 360) if sx < 0 else (W, W-360)
        for j in range(5):
            ya = 260+j*190; yb = 520+j*95
            d.polygon([(xa, ya), (xb, yb), (xb, yb+14), (xa, ya+22)], fill=(230, 120, 40))
            rg = rnd(j*11+sx+5)
            for i in range(6):
                u0, u1 = i/6+0.02, (i+1)/6-0.02
                x0, x1 = xa+(xb-xa)*u0, xa+(xb-xa)*u1
                y0, y1 = ya+(yb-ya)*u0, ya+(yb-ya)*u1
                hh = 150*(1-u0*0.5)
                col = rg.choice(((196, 150, 100), (180, 134, 86), (210, 166, 112)))
                d.polygon([(x0, y0), (x1, y1), (x1, y1-hh*0.9), (x0, y0-hh)], fill=col)
                d.line([((x0+x1)/2, (y0+y1)/2-hh*0.95), ((x0+x1)/2, (y0+y1)/2)], fill=(230, 200, 150), width=4)
        for u in (0.0, 0.98):
            x = xa+(xb-xa)*u; d.rectangle([x-10, 200, x+10, 1300], fill=(60, 110, 190))
    d.polygon([(0, 1000), (W, 1000), (W, H), (0, H)], fill=(196, 196, 192))
    d.rectangle([0, 990, W, 1010], fill=(170, 168, 160))
    for sx in (-1, 1):
        d.polygon([(540+sx*160, 1000), (540+sx*175, 1000), (540+sx*640, H), (540+sx*590, H)], fill=(240, 200, 40))

FILAS_ALM = [(1000, 0.36, (230, 380, 700, 850)), (1200, 0.54, (150, 390, 690, 930)), (1480, 0.78, (230, 850))]

def _placa(d, cx, hy, s, texto=None):
    u = lambda v: v*s
    d.rounded_rectangle([cx-u(72), hy+u(170), cx+u(72), hy+u(236)], radius=int(u(10)), fill=(250, 250, 250), outline=(180, 180, 180), width=max(1, int(u(3))))
    if texto and s > 0.9:
        for j, l in enumerate(texto):
            d.text((cx, hy+u(190)+j*u(26)), l, font=F(FX, int(u(17))), fill=(170, 30, 30) if j else (40, 40, 48), anchor="mm")

def _almacen(t, k, modo="fila", abre=0.0, cajera=False, chaleco=0.0):
    img = Image.new("RGB", (W, H)); _fondo_almacen(img, t)
    sp = malo(); spc = dict(G.get("cajera", sp), malo=True)
    n = 0
    for fy, s, xs in FILAS_ALM:
        for x in xs:
            n += 1
            es_ella = cajera and fy == 1480 and x == 850
            top = fy-760*s+math.sin(t*0.8+n)*2
            capa(img, lambda d_: d_.ellipse([x-110*s, fy-25*s, x+110*s, fy+25*s], fill=(80, 70, 60, 80)), blur=8)
            if es_ella:
                brillo(img, x, top+300*s, 300*s, (255, 240, 180), 0.5)
                cuerpo(img, x, top, s, spc, t=t, pose="movil", mira=(0, 0.1), sonrisa=0.75, cierre=parpadeo(t, 2.9))
            else:
                ab = abre if abre < 1 else 1
                cie = 1.0 if ab < 0.5 else parpadeo(t, 3.3+n*0.2, n*0.4)
                cuerpo(img, x, top, s, sp, t=t, mira=(0, 0.15), sonrisa=0.3 if cie > 0.85 else 0.75, cierre=cie)
            _placa(ImageDraw.Draw(img), x, top+95*s, s)
    if chaleco > 0:  # una mano te ofrece un chaleco verde con placa
        d = ImageDraw.Draw(img)
        cx, cy = 540+200*(1-chaleco), 1080+math.sin(t*2)*8
        piel = T(sp.get("piel", (226, 190, 160)))
        d.line([(980, 1900), (cx+150, cy+120)], fill=(240, 240, 236), width=90)
        d.ellipse([cx+100, cy+70, cx+200, cy+170], fill=piel)
        vc = T(sp.get("chaleco", (40, 160, 110)))
        d.polygon([(cx-170, cy-150), (cx-60, cy-170), (cx, cy-60), (cx+60, cy-170), (cx+170, cy-150), (cx+190, cy+250), (cx-190, cy+250)], fill=vc)
        d.line([(cx, cy-60), (cx, cy+250)], fill=(30, 120, 80), width=8)
        d.rounded_rectangle([cx-170, cy+10, cx-20, cy+90], radius=10, fill=(250, 250, 250))
        d.text((cx-95, cy+35), "CAJA 3", font=F(FX, 26), fill=(40, 40, 48), anchor="mm")
        d.text((cx-95, cy+68), "NUEVO", font=F(FX, 26), fill=(190, 30, 30), anchor="mm")
    return img

def esc_almacen(e, t, k):
    modo = e.get("modo", "fila")
    if modo == "placa":  # primer plano de un cajero dormido y su placa
        img = Image.new("RGB", (W, H)); _fondo_almacen(img, t)
        img = img.filter(ImageFilter.GaussianBlur(10))
        s = 1.9; cx = 540; top = 330+math.sin(t*0.9)*6
        cuerpo(img, cx, top, s, malo(), t=t, mira=(0, 0.1), sonrisa=0.3, cierre=1.0)
        _placa(ImageDraw.Draw(img), cx, top+95*s, s, ("ANTES ERA CLIENTE", "CAJA 3"))
        img = zoom(img, 1.02+0.25*ease((k-0.25)/0.6), 0.5, 0.4, dx=math.sin(t*1.1)*8)
    elif modo == "abren":
        a = 1.0 if k > 0.62 else 0.0
        img = _almacen(t, k, abre=a)
        if 0.55 < k < 0.66:  # palmada: destello
            f = 1-abs(k-0.6)/0.06
            img = Image.blend(img, Image.new("RGB", (W, H), (255, 255, 255)), max(0, f)*0.5)
        img = zoom(img, 1.04+0.12*ease(k), 0.5, 0.5, dx=math.sin(t*40)*6*ease((k-0.58)/0.04)*(k < 0.75))
    elif modo == "chaleco":
        img = _almacen(t, k, abre=1.0, chaleco=ease((k-0.35)/0.3))
        img = zoom(img, 1.06+0.12*ease(k), 0.5, 0.6, dx=math.sin(t*0.9)*14)
    elif modo == "cajera":
        img = _almacen(t, k, abre=1.0, cajera=True)
        img = zoom(img, 1.0+0.8*ease((k-0.25)/0.55), 0.8, 0.5, dx=math.sin(t*1.2)*8)
    else:
        img = _almacen(t, k)
        img = zoom(img, 1.02+0.2*ease(k), 0.5, 0.42, dx=math.sin(t*0.8)*16)
    rr = 0.14*ease((k-0.4)/0.4) if e.get("tension") else 0
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), rr) if rr > 0 else img

def esc_chaleco(e, t, k): return esc_almacen(dict(e, modo="chaleco"), t, max(k, 0.8))

# ======================================================================== escenas comunes
def esc_movil(e, t, k):
    sp = prota()
    img = fondo(e.get("fondo", "cubierta"), t).filter(ImageFilter.GaussianBlur(14))
    msgs = e.get("mensajes", [])
    tiempos = [0.18+0.62*i/max(1, len(msgs)-1) for i in range(len(msgs))] if len(msgs) > 1 else [0.3]
    d = ImageDraw.Draw(img)
    vib = max([(1-abs(k-a)/0.05) if abs(k-a) < 0.05 else 0 for a in tiempos] or [0])
    oy = 700*(1-ease(k/0.15))+math.sin(t*2.5)*8
    sx = math.sin(t*70)*vib*10
    x0, y0, x1, y1 = 250+sx, 470+oy, 830+sx, 1630+oy
    d.rounded_rectangle([x0-14, y0-14, x1+14, y1+14], radius=80, fill=(30, 30, 36))
    d.rounded_rectangle([x0, y0, x1, y1], radius=66, fill=(242, 244, 248))
    d.rounded_rectangle([x0, y0, x1, y0+190], radius=66, fill=(228, 232, 240))
    d.rectangle([x0, y0+120, x1, y0+190], fill=(228, 232, 240))
    d.ellipse([x0+40, y0+70, x0+130, y0+160], fill=(150, 156, 170))
    d.text((x0+85, y0+115), (e.get("contacto", "?")[:1] if "desconocido" not in e.get("contacto", "").lower() else "?"), font=F(FX, 50), fill=(255, 255, 255), anchor="mm")
    nm = e.get("contacto", "Número desconocido")
    d.text((x0+160, y0+95), nm, font=F(FB, 36 if len(nm) < 20 else 30), fill=(30, 30, 40))
    escr = any(a-0.1 < k < a for a in tiempos)
    d.text((x0+160, y0+140), "escribiendo…" if escr else "en línea", font=F(FB, 26), fill=(40, 160, 90))
    y = y0+250
    if e.get("llamada"):  # pantalla de llamada en curso (noria_p5)
        d.rounded_rectangle([x0, y0, x1, y1], radius=66, fill=(34, 44, 64))
        cx = (x0+x1)/2
        for j in range(3):  # ondas de voz
            rr = 150+((t*120+j*60) % 180)
            al = int(120*(1-(rr-150)/180))
            d.ellipse([cx-rr, y0+420-rr, cx+rr, y0+420+rr], outline=(90+al//2, 200, 140), width=4)
        d.ellipse([cx-130, y0+290, cx+130, y0+550], fill=(150, 156, 170))
        cara(img, cx, y0+420, 105, sp, miedo=0.0, sonrisa=0.9, cierre=parpadeo(t, 2.9))
        d = ImageDraw.Draw(img)
        d.text((cx, y0+640), nm, font=F(FX, 46), fill=(255, 255, 255), anchor="mm")
        seg = int(k*e.get("dura", 14))
        d.text((cx, y0+710), f"00:{seg:02d}", font=F(FB, 36), fill=(170, 220, 190), anchor="mm")
        for i, ic in enumerate(("silencio", "altavoz", "teclado")):
            bx = x0+110+i*180
            d.ellipse([bx-45, y0+760, bx+45, y0+850], fill=(60, 72, 96))
        d.ellipse([cx-50, y0+865, cx+50, y0+955], fill=(230, 60, 60))
        d.rounded_rectangle([cx-30, y0+902, cx+30, y0+918], radius=8, fill=(255, 255, 255))
        msgs = []
    for a, txt in zip(tiempos, msgs):
        if k < a-0.1: break
        f = F(FB, 34)
        if k < a:
            d.rounded_rectangle([x0+36, y, x0+186, y+80], radius=30, fill=(255, 255, 255), outline=(220, 222, 230), width=2)
            for j in range(3):
                b = (math.sin(t*10-j)+1)/2
                d.ellipse([x0+70+j*36-9, y+40-9-b*6, x0+70+j*36+9, y+40+9-b*6], fill=(150, 156, 170))
            break
        aa = ease((k-a)/0.06)
        lines = []; cur = ""
        for w in txt.split():
            if d.textlength((cur+" "+w).strip(), font=f) > 440: lines.append(cur); cur = w
            else: cur = (cur+" "+w).strip()
        lines.append(cur)
        bw = max(d.textlength(l, font=f) for l in lines)+60; bh = 30+46*len(lines)
        yy = y+(1-aa)*30
        rojo = any(p in txt.lower() for p in ("no ", "no.", "casi"))
        d.rounded_rectangle([x0+36, yy, x0+36+bw, yy+bh], radius=30, fill=(255, 222, 222) if rojo else (255, 255, 255), outline=(220, 222, 230), width=2)
        for j, l in enumerate(lines):
            d.text((x0+66, yy+38+j*46), l, font=f, fill=(30, 30, 40), anchor="lm")
        y += bh+24
    piel, piel_s = T(sp.get("piel", (176, 118, 84))), T(sp.get("piel_s", (140, 88, 62)))
    manga = T(sp["chaqueta"]) if sp.get("chaqueta") else T(sp.get("camiseta", (88, 70, 118)))
    d.ellipse([x0-90, y1-330, x0+90, y1-110], fill=piel)
    d.rounded_rectangle([x0-60, y1-200, x1+60, y1+260], radius=120, fill=piel)
    d.ellipse([x1-40, y1-380, x1+70, y1-250], fill=piel_s)
    d.rounded_rectangle([x0-120, y1+140, x1+120, max(H, y1+140)+400], radius=120, fill=manga)
    return zoom(img, 1.02+0.08*k, 0.5, 0.45, dx=math.sin(t*1.7)*6, dy=math.sin(t*2.1)*5)

_MINI = {}
def mini(nom):
    if nom not in _MINI:
        im = ESC[nom]({"fondo": "noria"}, 2.0, 0.6 if nom not in ("noria",) else 0.5)
        y0 = {"piscina": 1020, "piscina_doble": 1000, "cabina": 700, "capitan": 300, "comedor": 700, "foto": 500, "bus_carretera": 700, "bus_interior": 650, "retrovisor": 250, "ventana_cabina": 500, "reflejo": 750, "asiento14": 600, "super": 600, "caja": 300, "tarta": 650, "puente": 800, "bajo_agua": 250, "pasajeros": 600, "parada": 650, "almacen": 520, "chaleco": 760, "metro_anden": 420, "metro_vagon": 520, "revisor": 520, "pantalla": 200, "playa": 600, "playa_orilla": 560, "socorrista": 160, "ola": 300, "pelu": 300, "pelu_prota": 250, "peluquero": 380, "dunas": 820, "casa": 900, "caseta": 700, "bano": 250, "carnet": 430, "puerta_tu": 480, "puerta_entra": 560, "gym": 560, "consola": 700, "pulsera": 420, "monitora": 420, "salta": 400, "pulsera_yo": 420, "pulsera_siete": 480, "marcos": 420, "consulta": 520, "cambia": 560, "salida": 470, "sala": 560, "turno": 560, "enfermera": 420, "fila5": 620, "salta5": 410, "empuja5": 450, "delata": 480, "cine": 760, "acomodador": 420, "calle": 520, "saca5": 330, "gorra_tu": 500, "nino5": 620, "gorra_nino": 500, "reflejo_cine": 420}.get(nom, MINI_Y.get(nom, 560))
        _MINI[nom] = im.crop((0, y0, W, y0+600)).resize((900, 500))
    return _MINI[nom]

def esc_eleccion(e, t, k, t_fin=None):
    img = Image.new("RGB", (W, H)); degradado(img, (30, 60, 110), (12, 22, 44))
    d = ImageDraw.Draw(img)
    for i, (letra, col, y) in enumerate((("A", (240, 140, 40), 300), ("B", (60, 130, 230), 860))):
        op = e[letra]
        a = ease((k-0.03-i*0.12)/0.1)
        if a <= 0: continue
        xx = 90+(1-a)*(W if i else -W)+math.sin(t*2+i)*6
        yy = y+math.sin(t*1.6+i*2)*8
        img.paste(mini(op.get("imagen", "noria")), (int(xx), int(yy)))
        d.rounded_rectangle([xx-4, yy-4, xx+904, yy+504], radius=26, outline=col, width=8)
        pr = 45+6*math.sin(t*5+i)
        d.ellipse([xx+65-pr, yy+65-pr, xx+65+pr, yy+65+pr], fill=col)
        d.text((xx+65, yy+65), letra, font=F(FX, 52), fill=(255, 255, 255), anchor="mm")
        f = F(FX, 38 if len(op["titulo"]) < 30 else 32); tw = d.textlength(op["titulo"], font=f)
        d.rounded_rectangle([xx+130, yy+30, xx+130+tw+40, yy+100], radius=20, fill=(0, 0, 0))
        d.text((xx+150, yy+65), op["titulo"], font=f, fill=(255, 255, 255), anchor="mm" if False else "lm")
    if t_fin is not None and t > t_fin-2.2:
        a = ease((t-(t_fin-2.2))/0.4)
        capa(img, lambda d_: d_.rectangle([0, 0, W, H], fill=(8, 10, 20, int(228*a))))
        d = ImageDraw.Draw(img)
        z = 1+0.04*math.sin(t*4)
        d.text((W/2, 760), "FIN" if G.get("final") else "CONTINUARÁ", font=F(FX, int(96*z)), fill=(255, 255, 255), anchor="mm")
        d.text((W/2, 870), f"{G['serie'].upper()} · PARTE {G['parte']}", font=F(FB, 44), fill=(200, 205, 220), anchor="mm")
        for j, (l, c) in enumerate((("A", (240, 140, 40)), ("B", (60, 130, 230)))):
            x = W/2+(j*2-1)*130; rr = 80+6*math.sin(t*5+j*1.5)
            d.ellipse([x-rr, 1060-rr, x+rr, 1060+rr], fill=c)
            d.text((x, 1060), l, font=F(FX, 90), fill=(255, 255, 255), anchor="mm")
        d.text((W/2, 1230), "La última decisión es tuya" if G.get("final") else f"La parte {G['parte']+1} la decides tú", font=F(FB, 44), fill=(220, 224, 235), anchor="mm")
    return img

def esc_parada(e, t, k):
    """El autobús parado en una parada del desierto: el conductor da una botella a 'tú esta mañana', que llega andando."""
    img = Image.new("RGB", (W, H)); desierto(img, t, 1100, vel=0.0)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1380, W, 1560], fill=(80, 80, 88))  # carretera
    d.rectangle([0, 1370, W, 1390], fill=(170, 160, 140))  # bordillo
    # poste y cartel de parada
    d.rectangle([952, 760, 968, 1500], fill=(90, 90, 98))
    d.rounded_rectangle([860, 700, 1060, 860], radius=20, fill=(40, 70, 130))
    d.text((960, 750), "PARADA", font=F(FX, 34), fill=(255, 255, 255), anchor="mm")
    d.text((960, 810), "LÍNEA 7", font=F(FX, 40), fill=(255, 214, 40), anchor="mm")
    # autobús parado a la izquierda, puerta abierta
    bx1 = 400
    d.rounded_rectangle([-200, 640, bx1, 1450], radius=50, fill=BUS_C)
    d.rectangle([-200, 1220, bx1, 1270], fill=(230, 110, 40))
    d.rounded_rectangle([170, 720, 360, 1400], radius=16, fill=(40, 34, 30))  # puerta abierta
    d.rounded_rectangle([-160, 720, 120, 1000], radius=20, fill=(150, 205, 235))
    d.ellipse([-40, 1360, 200, 1600], fill=(30, 30, 34)); d.ellipse([30, 1430, 130, 1530], fill=(170, 170, 176))
    # sombras
    capa(img, lambda d_: [d_.ellipse([400, 1470, 640, 1520], fill=(60, 40, 20, 90))], blur=10)
    # el conductor junto a la puerta, con la botella
    s = 0.95; cx = 520; top = 1500-760*s
    cuerpo(img, cx, top, s, malo(), t=t, mira=(0.6, 0.1), sonrisa=0.85, cierre=parpadeo(t, 3.2))
    # tú, esta mañana, llegando andando
    ll = ease(k/0.55)
    px = 1010-250*ll; anda = 1.0 if k < 0.55 else 0.0
    capa(img, lambda d_: d_.ellipse([px-110, 1470, px+110, 1520], fill=(60, 40, 20, 90)), blur=10)
    sp = dict(prota())
    cuerpo(img, px, top+10, s*0.98, sp, fase=t*7, anda=anda, t=t, mira=(-0.7, 0), miedo=0.0, sonrisa=0.4, cierre=parpadeo(t, 2.7))
    d = ImageDraw.Draw(img)
    hx, hy = cx+104*s, top+95*s+345*s
    a = ease((k-0.45)/0.15)
    bxp = hx+60*a; byp = hy-90*a
    d.rounded_rectangle([bxp-18, byp-70, bxp+18, byp+10], radius=12, fill=(170, 220, 250))
    d.rectangle([bxp-10, byp-86, bxp+10, byp-68], fill=(40, 110, 200))
    d.rectangle([bxp-18, byp-40, bxp+18, byp-20], fill=(240, 240, 240))
    img = zoom(img, 1.05+0.22*ease(k), 0.6, 0.55, dx=math.sin(t*0.9)*14)
    rr = 0.14*ease((k-0.6)/0.3) if e.get("tension") else 0
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), rr) if rr > 0 else img

# ======================================================================== gente genérica
PIELES = [((226, 190, 160), (196, 158, 130)), ((150, 100, 70), (120, 76, 52)), ((200, 150, 110), (170, 122, 88)), ((240, 205, 180), (210, 172, 148)), ((110, 72, 50), (86, 54, 38))]
PELOS = [(40, 30, 26), (180, 140, 70), (20, 20, 20), (110, 70, 40), (150, 150, 150), (200, 90, 40)]
ROPAS = [(230, 90, 90), (60, 120, 200), (240, 180, 60), (90, 170, 120), (150, 100, 200), (240, 240, 240), (60, 60, 70), (240, 140, 170)]
def gente(seed, i):
    rg = rnd(seed*31+i)
    pi_, ps_ = rg.choice(PIELES)
    return {"piel": pi_, "piel_s": ps_, "pelo": rg.choice(PELOS), "peinado": rg.choice(("corto", "largo", "rizos", "corto")),
            "camiseta": rg.choice(ROPAS), "pantalon": rg.choice([(50, 60, 90), (60, 60, 70), (90, 80, 60), (40, 40, 50)])}

def rojo(img, e, k, desde=0.5, fuerza=0.14):
    rr = fuerza*ease((k-desde)/0.3) if e.get("tension") else 0
    return Image.blend(img, Image.new("RGB", (W, H), (150, 0, 0)), rr) if rr > 0 else img

def espaldas(img, x, hy, s, sp, fase=0.0, anda=1.0, brazos_piel=False):
    """Persona de pie vista de espaldas (hy = centro de la cabeza)."""
    d = ImageDraw.Draw(img); u = lambda v: v*s
    for kk, sx in enumerate((-1, 1)):
        lift = max(0, math.sin(fase+kk*math.pi))*u(30)*anda
        xx = x+sx*u(22)
        d.rounded_rectangle([xx-u(23), hy+u(330), xx+u(23), hy+u(630)-lift], radius=int(u(20)), fill=T(sp.get("pantalon", (50, 60, 90))))
        d.rounded_rectangle([xx-u(30), hy+u(610)-lift, xx+u(30), hy+u(650)-lift], radius=int(u(16)), fill=(30, 30, 34))
    d.rounded_rectangle([x-u(76), hy+u(110), x+u(76), hy+u(360)], radius=int(u(46)), fill=T(sp.get("camiseta", (200, 80, 80))))
    for kk, sx in enumerate((-1, 1)):
        sw = math.sin(fase+kk*math.pi)*u(22)*anda
        d.line([(x+sx*u(92), hy+u(140)), (x+sx*u(98)+sw*0.3, hy+u(340))], fill=T(sp["piel"]) if brazos_piel else T(sp.get("camiseta", (200, 80, 80))), width=max(2, int(u(34))))
        d.ellipse([x+sx*u(98)+sw*0.3-u(22), hy+u(320), x+sx*u(98)+sw*0.3+u(22), hy+u(364)], fill=T(sp["piel"]))
    nuca(img, x, hy, u(82), sp)

def gotea(d, x, hy, s, t, i):
    for j in range(4):
        gy = hy+(((t*1.3+j*0.27+i*0.13) % 1.0)*620)*s; gx = x+(j-1.5)*44*s
        d.ellipse([gx-6*s, gy-12*s, gx+6*s, gy+12*s], fill=(150, 220, 250))

# ======================================================================== escenas: EL METRO
METRO_AZ = (40, 90, 170); METRO_AZ_O = (30, 72, 150); METRO_AM = (250, 200, 40)
def _tunel(w, h, t, vel=1.0):
    sub = Image.new("RGB", (int(w), int(h)), (34, 38, 50)); d = ImageDraw.Draw(sub)
    d.line([(0, 22), (w, 34)], fill=(60, 64, 76), width=4); d.line([(0, h-40), (w, h-30)], fill=(60, 64, 76), width=4)
    for j in range(5):
        yy = h*(0.15+0.17*j)
        ph = (t*vel*(1.3+0.25*j)+j*0.37) % 1.0
        xx = w+200-(w+600)*ph
        d.line([(xx, yy), (xx+40+320*min(1, vel), yy)], fill=(255, 226, 150) if j % 2 else (180, 200, 230), width=7)
    return sub

def sentado(img, x, yseat, s, sp, t, mira=(0, 1), billete=0.0, sonr=None, cierre=0.0, malo_=False, miedo=0.2):
    d = ImageDraw.Draw(img); u = lambda v: v*s
    pan = T(sp.get("pantalon", (50, 60, 90))); cami = T(sp.get("camiseta", (200, 80, 80))); piel = T(sp["piel"])
    pan_o = tuple(max(0, c-28) for c in pan)
    for sx in (-1, 1):  # sentado de frente: muslos hacia ti (escorzo), rodillas y espinillas abiertas
        xx = x+sx*u(36)
        d.rounded_rectangle([xx-u(34), yseat-u(30), xx+u(34), yseat+u(70)], radius=int(u(30)), fill=pan)
        d.ellipse([xx-u(36), yseat+u(30), xx+u(36), yseat+u(100)], fill=pan_o)
        kx = xx+sx*u(10)
        d.rounded_rectangle([kx-u(24), yseat+u(70), kx+u(24), yseat+u(230)], radius=int(u(20)), fill=pan)
        d.rounded_rectangle([kx-u(30)+sx*u(4), yseat+u(214), kx+u(34)+sx*u(4), yseat+u(250)], radius=int(u(14)), fill=(30, 30, 34))
    d.rounded_rectangle([x-u(72), yseat-u(250), x+u(72), yseat+u(20)], radius=int(u(44)), fill=cami)
    d.rounded_rectangle([x-u(18), yseat-u(290), x+u(18), yseat-u(240)], radius=int(u(8)), fill=T(sp["piel_s"]))
    # brazo izquierdo: móvil en el regazo; brazo derecho: móvil o billete en alto
    mv = (x-u(14), yseat-u(70)) if billete > 0 else (x, yseat-u(80))
    d.line([(x-u(66), yseat-u(220)), mv], fill=cami, width=int(u(32)))
    if billete > 0:
        hx, hy2 = x+u(100), yseat-u(140)-billete*u(250)
    else:
        hx, hy2 = x+u(14), yseat-u(80)
    d.line([(x+u(66), yseat-u(220)), (hx, hy2)], fill=cami, width=int(u(32)))
    d.rounded_rectangle([mv[0]-u(26), mv[1]-u(42), mv[0]+u(26), mv[1]+u(30)], radius=int(u(8)), fill=(25, 25, 30))
    d.rounded_rectangle([mv[0]-u(20), mv[1]-u(36), mv[0]+u(20), mv[1]+u(22)], radius=int(u(6)), fill=(170, 215, 245))
    for p in (mv, (hx, hy2)): d.ellipse([p[0]-u(20), p[1]-u(20), p[0]+u(20), p[1]+u(20)], fill=piel)
    if billete > 0:
        d.rounded_rectangle([hx-u(34), hy2-u(110), hx+u(34), hy2-u(14)], radius=int(u(6)), fill=METRO_AM)
        d.line([(hx-u(22), hy2-u(80)), (hx+u(22), hy2-u(80))], fill=(160, 110, 20), width=max(2, int(u(5))))
        d.line([(hx-u(22), hy2-u(55)), (hx+u(12), hy2-u(55))], fill=(160, 110, 20), width=max(2, int(u(5))))
    spc = dict(sp, malo=True) if malo_ else sp
    cabeza(img, x, yseat-u(345), u(76), spc, mira=mira, cierre=cierre, sonrisa=sonr, miedo=miedo)

def _metro_vagon(t, k=0.5, billetes=0.0, frena=0.0, excepto=3, vacio=-1):
    img = Image.new("RGB", (W, H)); degradado(img, (238, 240, 244), (214, 218, 226), 0, 1100)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 150], fill=(248, 248, 250))
    for i in range(3): d.rounded_rectangle([70+i*350, 50, 310+i*350, 86], radius=16, fill=(255, 255, 230))
    d.rounded_rectangle([60, 175, 1020, 265], radius=20, fill=(255, 255, 255), outline=(200, 204, 210), width=4)
    d.ellipse([80, 185, 150, 255], fill=METRO_AM); d.text((115, 220), "3", font=F(FX, 44), fill=(40, 40, 40), anchor="mm")
    d.line([(190, 220), (990, 220)], fill=METRO_AM, width=14)
    for j in range(8):
        x = 200+j*110; d.ellipse([x-14, 206, x+14, 234], fill=(255, 255, 255), outline=METRO_AM, width=6)
    for i, x0 in enumerate((40, 400, 760)):
        img.paste(_tunel(280, 330, t*(1-0.8*frena)+i*0.31, 1-frena), (x0, 330))
        d.rounded_rectangle([x0-10, 320, x0+290, 670], radius=30, outline=(190, 196, 204), width=14)
    d.rounded_rectangle([0, 292, W, 306], radius=7, fill=METRO_AM)
    d.rectangle([0, 1060, W, H], fill=(150, 154, 162))
    for j in range(6): d.line([(0, 1100+j*j*28), (W, 1100+j*j*28)], fill=(140, 144, 152), width=3)
    d.rounded_rectangle([-20, 700, W+20, 1010], radius=40, fill=METRO_AZ)
    for x in range(40, W, 180): d.line([(x, 720), (x, 990)], fill=METRO_AZ_O, width=6)
    d.rounded_rectangle([-20, 985, W+20, 1065], radius=26, fill=METRO_AZ_O)
    for i, x in enumerate((120, 330, 540, 750, 960)):
        if i == vacio: continue   # asiento vacío (la pelirroja ya se bajó)
        sp = gente(7, i)
        if i == excepto or billetes <= 0.5:
            m = (math.sin(t*0.7+i)*0.3, 1) if i != excepto or billetes <= 0.5 else (0.6*math.sin(t*3), 0.6)
            sentado(img, x, 1000, 0.95, sp, t, mira=m, cierre=parpadeo(t, 2.6+i*0.37, i*0.2)*0.8,
                    miedo=0.9 if (i == excepto and billetes > 0.5) else 0.15)
        else:
            sentado(img, x, 1000, 0.95, sp, t, mira=(0, 0.1), billete=billetes, sonr=0.4+0.5*billetes, malo_=True)
    d = ImageDraw.Draw(img)
    for x in (225, 855): d.rounded_rectangle([x-9, 300, x+9, H], radius=9, fill=METRO_AM)
    return img

def esc_metro_vagon(e, t, k):
    if e.get("modo") == "billetes":
        q = e.get("cuando", 0.3); a = ease((k-q)/0.05)
        img = _metro_vagon(t, k, billetes=a, excepto=-1 if e.get("todos") else 3, vacio=3 if e.get("todos") else -1)
        golpe = max(0, 1-abs(k-q-0.03)/0.05)
        img = zoom(img, 1.08+0.18*ease(k)+0.05*golpe, 0.5, 0.42, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*12)
        return rojo(img, e, k, q, 0.16)
    img = _metro_vagon(t, k)
    return rojo(zoom(img, 1.08+0.14*ease(k), 0.3+0.4*ease(k), 0.45, dy=math.sin(t*14)*3), e, k)

def esc_metro_anden(e, t, k):
    img = Image.new("RGB", (W, H)); degradado(img, (248, 242, 224), (232, 224, 204), 0, 1150)
    d = ImageDraw.Draw(img)
    for y in range(0, 1150, 64): d.line([(0, y), (W, y)], fill=(222, 214, 192), width=3)
    for x in range(0, W, 64): d.line([(x, 0), (x, 1150)], fill=(222, 214, 192), width=3)
    d.rounded_rectangle([150, 150, 930, 290], radius=26, fill=(200, 40, 50))
    d.text((540, 220), e.get("cartel", "ESTACIÓN CENTRAL"), font=F(FX, 62), fill=(255, 255, 255), anchor="mm")
    off = (t*3400) % 1240
    for n in range(-1, 2):
        x0 = n*1240+off-600
        d.rounded_rectangle([x0, 400, x0+1200, 1140], radius=60, fill=(236, 238, 242))
        d.rectangle([x0, 940, x0+1200, 990], fill=(200, 40, 50)); d.rectangle([x0, 1000, x0+1200, 1016], fill=METRO_AM)
        for j in range(5):
            wx = x0+60+j*230
            d.rounded_rectangle([wx, 480, wx+180, 760], radius=24, fill=(150, 200, 235))
            cabeza(img, wx+90, 690, 52, gente(3, j+n*5), mira=(0, 1), cierre=0.3)
            d = ImageDraw.Draw(img)
    rg = rnd(2)
    for i in range(14):  # rayas de velocidad
        y = rg.uniform(420, 1120); x = (rg.uniform(0, W)+t*2600) % (W+400)-200
        d.line([(x, y), (x+rg.uniform(120, 340), y)], fill=(255, 255, 255), width=4)
    d.rectangle([0, 1150, W, H], fill=(168, 168, 176)); d.rectangle([0, 1165, W, 1195], fill=METRO_AM)
    for i in range(30): d.ellipse([20+i*36, 1172, 34+i*36, 1186], fill=(200, 150, 20))
    img = zoom(img, 1.02+0.1*ease(k), 0.5, 0.4, dx=math.sin(t*35)*5, dy=math.sin(t*41)*4)
    return rojo(img, e, k)

def esc_revisor(e, t, k):
    img = _metro_vagon(t, k, vacio=3 if e.get("vacio") else -1).filter(ImageFilter.GaussianBlur(7))
    s = 1.05+0.45*ease(k/0.7); anda = 1.0 if k < 0.7 else 0.0
    top = 1720-755*s
    cuerpo(img, 540+math.sin(t*1.2)*10, top, s, malo(), fase=t*6.5, anda=anda, mira=(0, 0.15),
           sonrisa=0.2+0.75*ease((k-0.35)/0.2), cierre=parpadeo(t, 3.3), t=t)
    img = zoom(img, 1.0+0.2*ease((k-0.4)/0.5), 0.5, 0.35, dy=math.sin(t*14)*3)
    return rojo(img, e, k, 0.4)

def esc_pantalla(e, t, k):
    q = e.get("cuando", 0.45); fr = ease(k)
    img = Image.new("RGB", (W, H)); degradado(img, (238, 240, 244), (210, 214, 222), 0, H)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([60, 200, 1020, 500], radius=30, fill=(60, 62, 70))
    d.rounded_rectangle([90, 230, 990, 470], radius=16, fill=(14, 14, 18))
    d.text((540, 285), "PRÓXIMA ESTACIÓN", font=F(FX, 46), fill=(255, 150, 40), anchor="mm")
    if k < q:
        txt = "· · · · · · · ·"; x = 540+((t*300) % 400)-200
        d.text((x, 395), txt, font=F(FX, 70), fill=(255, 150, 40), anchor="mm")
    else:
        on = math.sin(t*9) > -0.4
        if on:
            brillo(img, 540, 395, 260, (255, 60, 40), 0.35); d = ImageDraw.Draw(img)
            d.text((540, 395), e.get("texto", "TU CASA"), font=F(FX, 120), fill=(255, 70, 50), anchor="mm")
    for i, (x0, x1) in enumerate(((150, 532), (548, 930))):
        d.rounded_rectangle([x0, 580, x1, 1700], radius=20, fill=(206, 210, 218), outline=(170, 176, 186), width=6)
        img.paste(_tunel(x1-x0-80, 420, t*(1-0.85*fr)+i*0.2, 1-0.9*fr), (x0+40, 660))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([x0+40, 660, x1-40, 1080], radius=26, outline=(170, 176, 186), width=8)
    d.line([(540, 580), (540, 1700)], fill=(60, 62, 70), width=8)
    led = (255, 60, 50) if (k > q and math.sin(t*10) > 0) else (110, 40, 40)
    d.ellipse([515, 520, 565, 570], fill=led)
    img = zoom(img, 1.0+0.28*ease((k-q)/0.3), 0.5, 0.15, dx=math.sin(t*20)*4*(1-fr))
    return rojo(img, e, k, q, 0.16)


# ---- el portal de tu casa, en medio de la estación (metro P2)
FACH = (232, 150, 110); FACH_O = (206, 122, 86)
VENT_P = (610, 560, 850, 860)   # ventana de "tu casa" (x0, y0, x1, y1)
def _portal(t, k, abre=0.0, cortina=0.0):
    img = Image.new("RGB", (W, H)); degradado(img, (248, 242, 224), (232, 224, 204), 0, 1500)
    d = ImageDraw.Draw(img)
    for y in range(0, 1500, 64): d.line([(0, y), (W, y)], fill=(222, 214, 192), width=3)
    for x in range(0, W, 64): d.line([(x, 0), (x, 1500)], fill=(222, 214, 192), width=3)
    d.rounded_rectangle([60, 60, 420, 150], radius=22, fill=(200, 40, 50))
    d.text((240, 105), "SALIDA", font=F(FX, 52), fill=(255, 255, 255), anchor="mm")
    d.rectangle([150, 300, 930, 1500], fill=FACH)
    for y in range(330, 1500, 46): d.line([(150, y), (930, y)], fill=FACH_O, width=3)
    d.rectangle([120, 270, 960, 310], fill=(170, 100, 70))
    for i, (x0, y0) in enumerate(((230, 360), (610, 360), (230, 560), (610, 560))):
        if (x0, y0) == VENT_P[:2]: continue
        d.rounded_rectangle([x0, y0+20, x0+240, y0+180], radius=14, fill=(150, 200, 235), outline=(255, 255, 255), width=10)
        d.line([(x0+120, y0+20), (x0+120, y0+180)], fill=(255, 255, 255), width=8)
    # tu ventana: luz encendida, alguien dentro
    x0, y0, x1, y1 = VENT_P
    d.rounded_rectangle([x0, y0+20, x1, y0+180], radius=14, fill=(255, 226, 150))
    tmp = img.copy()
    cuerpo(tmp, (x0+x1)/2-30*(1-cortina), y0+40, 0.42, dict(prota()), pose="saluda", t=t, mira=(0, 0.2), sonrisa=0.9, miedo=0.0, cierre=parpadeo(t, 3.1))
    td = ImageDraw.Draw(tmp)
    hx = (x0+x1)/2+40; td.rounded_rectangle([hx-10, y0+40, hx+40, y0+76], radius=5, fill=METRO_AM)  # billete amarillo
    if cortina > 0.02:
        m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).rounded_rectangle([x0+10, y0+30, x1-10, y0+170], radius=10, fill=int(255*cortina))
        img.paste(tmp, (0, 0), m); d = ImageDraw.Draw(img)
    cw = (x1-x0)*(0.5-0.42*cortina)
    d.rectangle([x0+8, y0+28, x0+8+cw*0.5, y0+172], fill=(250, 250, 244)); d.rectangle([x1-8-cw*0.5, y0+28, x1-8, y0+172], fill=(250, 250, 244))
    d.rounded_rectangle([x0, y0+20, x1, y0+180], radius=14, outline=(255, 255, 255), width=10)
    # portal
    d.rounded_rectangle([380, 900, 700, 1500], radius=30, fill=(120, 74, 44))
    d.rounded_rectangle([395, 915, 685, 1500], radius=24, fill=(40, 32, 30))
    d.rounded_rectangle([340, 820, 740, 890], radius=16, fill=(60, 64, 74))
    d.text((540, 855), "Nº 14", font=F(FX, 44), fill=(255, 255, 255), anchor="mm")
    if abre < 1:
        ww = 290*(1-abre)
        d.rectangle([395, 915, 395+ww, 1500], fill=(150, 92, 56))
        if ww > 40: d.ellipse([395+ww-40, 1200, 395+ww-16, 1224], fill=(240, 200, 60))
    # suelo del andén
    d.rectangle([0, 1500, W, H], fill=(168, 168, 176)); d.rectangle([0, 1515, W, 1545], fill=METRO_AM)
    for i in range(30): d.ellipse([20+i*36, 1522, 34+i*36, 1536], fill=(200, 150, 20))
    return img

def esc_portal(e, t, k):
    """modo: llega (te ves de espaldas llegando) | ventana (la otra tú saluda con el billete) | revisor (abre el portal con cara de malo)"""
    m = e.get("modo", "llega")
    if m == "ventana":
        q = e.get("cuando", 0.25)
        img = _portal(t, k, cortina=ease((k-q)/0.25))
        cx = (VENT_P[0]+VENT_P[2])/2/W; cy = (VENT_P[1]+100)/H
        img = zoom(img, 1.1+1.3*ease((k-0.05)/0.6), cx, cy, dx=math.sin(t*0.9)*8)
        return rojo(img, e, k, q+0.2, 0.16)
    if m == "revisor":
        q = e.get("cuando", 0.3); a = ease((k-q)/0.25)
        img = _portal(t, k, abre=a, cortina=1.0)
        if a > 0.05:
            cuerpo(img, 540, 1500-760*0.78, 0.78, malo(), t=t, mira=(0, 0.15), sonrisa=0.3+0.6*ease((k-q-0.2)/0.2), cierre=parpadeo(t, 3.4))
            d = ImageDraw.Draw(img)
            kx, ky = 540+0.78*110, 1500-760*0.78+0.78*440
            d.ellipse([kx-26, ky-10, kx+6, ky+22], outline=(220, 200, 90), width=6); d.rectangle([kx, ky, kx+40, ky+10], fill=(220, 200, 90))
        espaldas(img, 860+math.sin(t*0.6)*14, 1330, 1.2, prota(), anda=0.0)
        img = zoom(img, 1.05+0.18*ease((k-q)/0.6), 0.5, 0.55, dy=math.sin(t*14)*3*a)
        return rojo(img, e, k, q+0.1, 0.16)
    img = _portal(t, k)
    ll = ease(k/0.7); s = 1.5-0.55*ll
    espaldas(img, 540+math.sin(t*0.7)*30, 1300-260*ll, s, prota(), fase=t*8, anda=1.0 if k < 0.7 else 0.0)
    img = zoom(img, 1.05+0.12*ease(k), 0.5, 0.5, dx=math.sin(t*35)*4*(1-ll))
    return rojo(img, e, k)

# ======================================================================== escenas: LA PLAYA
ARENA_P = (246, 224, 164); ARENA_M = (206, 182, 132)
def _playa(img, t, orilla=690):
    cielo(img, t, sol=(820, 230))
    mar(img, t, 600, orilla)
    d = ImageDraw.Draw(img)
    d.rectangle([0, orilla, W, 960], fill=ARENA_M)
    d.line([(x, orilla+6*math.sin(x*0.02+t*3)) for x in range(-20, W+41, 30)], fill=(250, 252, 255), width=10)
    rg = rnd(12)
    for i in range(9):  # charcos y peces que saltan en la arena mojada
        x, y = rg.uniform(40, W-40), rg.uniform(orilla+40, 940); w = rg.uniform(40, 110)
        d.ellipse([x-w, y-w*0.22, x+w, y+w*0.22], fill=(150, 205, 225))
    for i in range(3):
        x = 150+i*360; y = 860-abs(math.sin(t*4+i))*40
        d.ellipse([x-26, y-10, x+26, y+10], fill=(170, 180, 190)); d.polygon([(x+22, y), (x+42, y-14), (x+42, y+14)], fill=(150, 160, 170))
    d.polygon([(860, 800), (1020, 790), (1000, 840), (880, 845)], fill=(200, 70, 50))  # barca varada
    d.rectangle([0, 960, W, H], fill=ARENA_P)
    for i in range(60):
        x, y = rg.uniform(0, W), rg.uniform(980, H); d.ellipse([x-4, y-3, x+4, y+3], fill=(226, 200, 140))

def cascos(img, cx, hy, r):
    d = ImageDraw.Draw(img)
    d.arc([cx-r*1.12, hy-r*1.35, cx+r*1.12, hy+r*0.6], 190, 350, fill=(30, 30, 36), width=int(r*0.16))
    for sx in (-1, 1):
        d.rounded_rectangle([cx+sx*r*1.02-r*0.2, hy-r*0.2, cx+sx*r*1.02+r*0.2, hy+r*0.36], radius=int(r*0.14), fill=(220, 50, 60))

def toalla(d, x, y, w, h, col, ang):
    c, s_ = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    pts = [(x+dx*c-dy*s_, y+dx*s_+dy*c) for dx, dy in ((-w, -h), (w, -h), (w, h), (-w, h))]
    d.polygon(pts, fill=col)
    for f in (-0.6, 0.0, 0.6):
        d.line([(x+(-w)*c-(h*f)*s_, y+(-w)*s_+(h*f)*c), (x+w*c-(h*f)*s_, y+w*s_+(h*f)*c)], fill=(255, 255, 255), width=6)

def esc_playa(e, t, k):
    img = Image.new("RGB", (W, H)); _playa(img, t)
    d = ImageDraw.Draw(img)
    for i in range(9):  # la gente, a lo lejos, caminando hacia el agua
        x = 80+i*115+math.sin(i*3)*30; hy = 800-k*40-(i % 3)*18
        espaldas(img, x, hy, 0.17+0.02*(i % 3), gente(5, i), fase=t*7+i, brazos_piel=True)
    d = ImageDraw.Draw(img)
    for x, y, col, ang in ((180, 1250, (240, 90, 80), -8), (880, 1220, (60, 140, 220), 10), (230, 1640, (250, 200, 60), 6), (860, 1650, (220, 40, 50), -12)):
        toalla(d, x, y, 150, 70, col, ang)
        for sx in (-1, 1): d.ellipse([x+150+sx*20-14, y+60, x+150+sx*20+14, y+100], fill=(60, 60, 70))
    sombrilla(d, 120, 1180, 1.4, (240, 90, 80), t); sombrilla(d, 960, 1150, 1.3, (60, 140, 220), t)
    s = 1.0; top = 1820-755*s; cx = 540
    mira = (-1, 0) if k < 0.3 else (1, 0) if k < 0.55 else (0, -0.3)
    cuerpo(img, cx, top, s, prota(), mira=mira, miedo=0.4+0.5*ease((k-0.5)/0.3), cierre=parpadeo(t, 2.2), t=t)
    cascos(img, cx+mira[0]*6, top+95*s, 82*s)
    img = zoom(img, 1.05+0.15*ease(k), 0.5, 0.6, dx=math.sin(t*0.8)*16)
    return rojo(img, e, k)

def esc_playa_orilla(e, t, k):
    img = Image.new("RGB", (W, H)); _playa(img, t)
    giro = e.get("modo") == "giro"; q = e.get("cuando", 0.3)
    gi = giro and k >= q
    filas = [(740, 0.2, 8), (820, 0.27, 7), (930, 0.36, 6), (1100, 0.5, 5)]
    n = 0
    for f, (hy, s, cant) in enumerate(filas):
        for i in range(cant):
            x = W*(i+0.5)/cant+(f % 2)*40-20+math.sin(i*2.3+f)*14
            sp = gente(11, n); n += 1
            yy = hy-(0 if giro else k*50*s)
            if gi and n != 9:
                cuerpo(img, x, yy-95*s, s, dict(sp, malo=True), mira=(0, 0.1), sonrisa=0.6+0.35*ease((k-q)/0.1), t=t)
                gotea(ImageDraw.Draw(img), x, yy, s, t, n)
            else:
                espaldas(img, x, yy, s, sp, fase=t*7+n, anda=0.0 if giro else 1.0, brazos_piel=True)
    golpe = max(0, 1-abs(k-q-0.02)/0.05) if giro else 0
    img = zoom(img, 1.05+0.15*ease(k)+0.05*golpe, 0.5, 0.42, dx=math.sin(t*40)*10*golpe+math.sin(t*0.7)*14)
    return rojo(img, e, k, q if giro else 0.6, 0.16)

def esc_socorrista(e, t, k):
    img = Image.new("RGB", (W, H)); _playa(img, t)
    d = ImageDraw.Draw(img)
    for x in (380, 700): d.line([(x, 1500), (x+(540-x)*0.25, 840)], fill=(248, 248, 248), width=26)
    for y in (1050, 1250): d.line([(420, y), (660, y)], fill=(248, 248, 248), width=16)
    d.rounded_rectangle([410, 1120, 670, 1200], radius=10, fill=(220, 40, 50)); d.text((540, 1160), "SOCORRISTA", font=F(FX, 32), fill=(255, 255, 255), anchor="mm")
    d.line([(760, 840), (760, 260)], fill=(200, 200, 200), width=10)
    ond = [(760+i*20, 280+14*math.sin(t*6-i*0.8)*(i/8)) for i in range(9)]
    d.polygon(ond+[(p[0], p[1]+90) for p in reversed(ond)], fill=(220, 40, 50))
    d.rounded_rectangle([340, 810, 740, 860], radius=12, fill=(220, 40, 50))
    s = 0.75; top = 820-700*s; cx = 540
    baja = k > e.get("baja", 0.35)
    cuerpo(img, cx, top, s, malo(), pose="de_pie" if baja else "prismaticos", mira=(-0.3, 0.5),
           sonrisa=0.15+0.8*ease((k-0.5)/0.15) if baja else 0.1, cierre=parpadeo(t, 3.4), t=t)
    d = ImageDraw.Draw(img); hy = top+95*s; r = 82*s
    if not baja:
        for sx in (-1, 1):
            d.ellipse([cx+sx*r*0.38-r*0.3, hy-r*0.28, cx+sx*r*0.38+r*0.3, hy+r*0.32], fill=(30, 30, 36))
            d.ellipse([cx+sx*r*0.38-r*0.17, hy-r*0.15, cx+sx*r*0.38+r*0.17, hy+r*0.19], fill=(120, 170, 220))
    else:
        d.rounded_rectangle([cx-r*0.55, hy+r*2.0, cx+r*0.55, hy+r*2.45], radius=int(r*0.1), fill=(30, 30, 36))
    d.line([(cx-r*0.3, hy+r*1.0), (cx+r*0.15, hy+r*1.9), (cx+r*0.3, hy+r*1.0)], fill=(250, 200, 40), width=4)
    d.rounded_rectangle([cx+r*0.05, hy+r*1.85, cx+r*0.4, hy+r*2.05], radius=6, fill=(250, 200, 40))
    img = zoom(img, 1.3+0.5*ease(k), 0.5, 0.18, dx=math.sin(t*0.9)*10)
    return rojo(img, e, k, 0.45)

def esc_ola(e, t, k):
    img = Image.new("RGB", (W, H)); _playa(img, t)
    d = ImageDraw.Draw(img)
    h = 60+760*ease(k/0.85); base = 700
    top = [(x, base-h+30*math.sin(x*0.012+t*2)) for x in range(-40, W+81, 40)]
    d.polygon([(-40, base)]+top+[(W+80, base)], fill=(28, 100, 150))
    d.polygon([(-40, base)]+[(x, y+h*0.35) for x, y in top]+[(W+80, base)], fill=(36, 130, 175))
    for x, y in top:
        rr = 22+10*math.sin(x+t*5); d.ellipse([x-rr, y-rr, x+rr, y+rr], fill=(240, 250, 255))
    rg = rnd(4)
    for i in range(8):
        x = 80+i*132; s = 0.32; hy = 880+(i % 2)*24
        sp = gente(11, i)
        cuerpo(img, x, hy-95*s, s, dict(sp, malo=True), mira=(0, 0.1), sonrisa=0.9, t=t)
        gotea(ImageDraw.Draw(img), x, hy, s, t, i)
    img = Image.blend(img, Image.new("RGB", (W, H), (10, 30, 50)), 0.22*ease(k))
    img = zoom(img, 1.05+0.1*ease(k), 0.5, 0.4, dx=math.sin(t*30)*8*ease(k), dy=math.sin(t*37)*6*ease(k))
    return rojo(img, e, k, 0.5)

# ======================================================================== escenas: LAS DUNAS (La playa P2)
def aliada(): return G.get("aliada", {"sexo": "mujer", "piel": (236, 196, 160), "piel_s": (206, 160, 126), "pelo": (180, 60, 30),
                                     "peinado": "largo", "camiseta": (250, 250, 250), "pantalon": (220, 40, 50)})
def _dunas(img, t, ola=0.0):
    cielo(img, t, sol=(200, 220))
    mar(img, t, 560, 700)
    d = ImageDraw.Draw(img)
    if ola > 0:  # la ola, al fondo, sin ruido
        h = 40+230*ola; top = [(x, 680-h+24*math.sin(x*0.013+t*2)) for x in range(-40, W+81, 40)]
        d.polygon([(-40, 700)]+top+[(W+80, 700)], fill=(28, 100, 150))
        for x, y in top:
            rr = 16+8*math.sin(x+t*5); d.ellipse([x-rr, y-rr, x+rr, y+rr], fill=(240, 250, 255))
    for j, (y0, col, amp) in enumerate(((760, (232, 206, 146), 60), (930, (240, 216, 156), 90), (1150, (247, 226, 168), 120))):
        pts = [(x, y0-amp*math.sin(x*0.004+j*1.7)-amp*0.4*math.sin(x*0.011+j)) for x in range(-20, W+41, 20)]
        d.polygon(pts+[(W+40, H), (-20, H)], fill=col)
        rg = rnd(40+j)
        for i in range(7+j*2):  # matas de barrón que se mueven con el viento
            x = rg.uniform(0, W); y = y0-amp*math.sin(x*0.004+j*1.7)-amp*0.4*math.sin(x*0.011+j)+rg.uniform(10, 60)
            for b in range(5):
                a = -math.pi/2+(b-2)*0.28+math.sin(t*2.2+i)*0.12
                ln = (30+j*18)*rg.uniform(0.8, 1.2)
                d.line([(x, y), (x+math.cos(a)*ln, y+math.sin(a)*ln)], fill=(120, 150, 70), width=4+j)
    for i in range(14):  # arena que vuela
        x = (i*97+t*260) % (W+100)-50; y = 1300+math.sin(i*1.3+t*3)*200
        d.ellipse([x-4, y-2, x+4, y+2], fill=(255, 240, 200))

def _cascos_cuello(img, cx, hy, r, t, luz=0.0):
    d = ImageDraw.Draw(img)
    d.arc([cx-r*1.05, hy+r*0.55, cx+r*1.05, hy+r*1.75], 0, 180, fill=(30, 30, 36), width=int(r*0.16))
    for sx in (-1, 1):
        x = cx+sx*r*1.0; y = hy+r*1.15
        d.rounded_rectangle([x-r*0.22, y-r*0.3, x+r*0.22, y+r*0.3], radius=int(r*0.14), fill=(220, 50, 60))
        if luz > 0 and math.sin(t*12) > 0:
            d.ellipse([x-r*0.07, y-r*0.07, x+r*0.07, y+r*0.07], fill=(255, 255, 160))
    if luz > 0:  # el silbato sale de los cascos: ondas
        for i in range(3):
            fr = ((t*1.5+i/3) % 1.0)
            rr = r*(0.5+fr*1.6); a = int(255*(1-fr))
            for sx in (-1, 1):
                x = cx+sx*r*1.0; y = hy+r*1.15
                d.arc([x-rr, y-rr, x+rr, y+rr], 300 if sx > 0 else 120, 60 if sx > 0 else 240, fill=(255, 250, 200), width=max(3, int(r*0.06*luz)))

def esc_dunas(e, t, k):
    """modo: corre (subes la duna tapándote los oídos, la ola detrás) | chica (la de la toalla roja) | cascos (tus cascos pitan solos)"""
    m = e.get("modo", "corre")
    img = Image.new("RGB", (W, H))
    if m == "corre":
        _dunas(img, t, ola=ease(k/0.9))
        s = 0.95+0.25*ease(k); top = 1880-755*s-40*ease(k)
        cuerpo(img, 540+math.sin(t*5)*20, top, s, prota(), fase=t*11, anda=1.0, pose="tapa", miedo=0.9, cierre=0.5*(math.sin(t*9) > 0.6), t=t)
        img = zoom(img, 1.05+0.1*ease(k), 0.5, 0.6, dx=math.sin(t*23)*9, dy=math.sin(t*31)*7)
        return rojo(img, e, k, 0.4)
    if m == "chica":
        _dunas(img, t)
        d = ImageDraw.Draw(img)
        toalla(d, 560, 1010, 190, 80, (220, 40, 50), -4)
        s = 0.62; top = 1060-755*s
        gesto = k > e.get("cuando", 0.45)
        cuerpo(img, 560, top, s, aliada(), pose="tapa" if not gesto else "de_pie", mira=(0, 0.2), miedo=0.6, cierre=parpadeo(t, 2.6), t=t)
        d = ImageDraw.Draw(img); hy = top+95*s; r = 82*s
        for sx in (-1, 1): d.ellipse([560+sx*r*0.98-10, hy+2, 560+sx*r*0.98+10, hy+22], fill=(255, 255, 255))  # algodón en los oídos
        if gesto: d.rounded_rectangle([556, hy+r*0.35, 568, hy+r*0.95], radius=5, fill=T(aliada()["piel"]))  # dedo: silencio
        ll = ease(k/0.6)
        espaldas(img, 520+math.sin(t*0.8)*20, 1500-200*ll, 1.25-0.35*ll, prota(), fase=t*8, anda=1.0 if k < 0.6 else 0.0)
        img = zoom(img, 1.05+0.2*ease(k), 0.52, 0.5, dx=math.sin(t*0.7)*12)
        return rojo(img, e, k)
    # cascos: primer plano de tu cara, los cascos del cuello se encienden solos
    _dunas(img, t)
    img = img.filter(ImageFilter.GaussianBlur(6))
    q = e.get("cuando", 0.3); luz = ease((k-q)/0.1)
    sp = prota(); d = ImageDraw.Draw(img)
    d.rounded_rectangle([290, 1180, 790, H+40], radius=120, fill=T(sp.get("camiseta", (250, 150, 50))))
    d.rounded_rectangle([470, 1000, 610, 1220], radius=40, fill=T(sp.get("piel_s", (216, 178, 152))))
    cara(img, 540, 820, 230, sp, miedo=0.3+0.65*luz, mira=(0, 0.6) if luz > 0.3 else (0.6*math.sin(t*1.5), 0), cierre=parpadeo(t, 2.4), t=t)
    _cascos_cuello(img, 540, 820, 230, t, luz)
    img = zoom(img, 1.0+0.25*ease((k-q)/0.6), 0.5, 0.62, dx=math.sin(t*40)*6*luz)
    return rojo(img, e, k, q+0.1, 0.18)

# ======================================================================== escenas: LA PELUQUERÍA
ROSA = ((250, 208, 218), (238, 176, 196)); ORO = (220, 180, 90)
def _pared_pelu(img, d, cartel=True):
    degradado(img, ROSA[0], ROSA[1], 0, 1150)
    d.rectangle([0, 0, W, 130], fill=(255, 238, 244))
    for i in range(7):
        x = 80+i*155; d.ellipse([x-22, 50, x+22, 94], fill=(255, 250, 220))
    if cartel:
        d.rounded_rectangle([200, 150, 880, 240], radius=18, fill=(255, 255, 255), outline=ORO, width=6)
        d.text((540, 195), "MÍRESE SIEMPRE AL ESPEJO", font=F(FX, 40), fill=(170, 40, 90), anchor="mm")

def _suelo_pelu(d, y0=1150):
    d.rectangle([0, y0, W, H], fill=(245, 245, 245))
    for j in range(9):
        ya = y0+(j/9)**1.5*(H-y0); yb = y0+((j+1)/9)**1.5*(H-y0)
        for i in range(-8, 9):
            if (i+j) % 2:
                d.polygon([(540+i*70+(i*70)*(ya-y0)/(H-y0)*1.6, ya), (540+(i+1)*70+((i+1)*70)*(ya-y0)/(H-y0)*1.6, ya),
                           (540+(i+1)*70+((i+1)*70)*(yb-y0)/(H-y0)*1.6, yb), (540+i*70+(i*70)*(yb-y0)/(H-y0)*1.6, yb)], fill=(40, 40, 46))

def _pelu(t, k=0.5, giro=0.0, peluquero=True, excepto=2):
    img = Image.new("RGB", (W, H)); d = ImageDraw.Draw(img)
    _pared_pelu(img, d); d = ImageDraw.Draw(img); _suelo_pelu(d)
    for i, mx in enumerate((190, 540, 890)):
        sp = gente(23, i)
        d.rounded_rectangle([mx-160, 290, mx+160, 880], radius=40, fill=ORO)
        d.rounded_rectangle([mx-142, 308, mx+142, 862], radius=30, fill=(206, 228, 238))
        capa(img, lambda d_: d_.polygon([(mx-120, 330), (mx-60, 330), (mx-130, 600)], fill=(255, 255, 255, 60)))
        d = ImageDraw.Draw(img)
        d.polygon([(mx-110, 862), (mx-60, 700), (mx+60, 700), (mx+110, 862)], fill=(248, 248, 250))
        for j in range(3): d.line([(mx-90+j*90, 862), (mx-45+j*45, 705)], fill=(170, 200, 230), width=5)
        a = giro if i != excepto else 0.0
        if a > 0.5:
            cabeza(img, mx+a*22, 590, 76, dict(sp, malo=True), mira=(1, 0.1), ang=-a*14, sonrisa=0.5+0.45*a)
        else:
            cabeza(img, mx, 590, 76, sp, mira=(0.5*math.sin(t*4), 0) if (i == excepto and giro > 0.5) else (0, 0),
                   cierre=0.0, miedo=0.9 if (i == excepto and giro > 0.5) else 0.05)
        d = ImageDraw.Draw(img)
    d.rectangle([0, 880, W, 930], fill=(255, 255, 255)); d.rectangle([0, 925, W, 940], fill=(220, 210, 214))
    rg = rnd(6)
    for i in range(10):
        x = 40+i*104; c = rg.choice([(170, 90, 200), (60, 160, 200), (240, 140, 60), (230, 80, 120)])
        d.rounded_rectangle([x, 840, x+26, 882], radius=8, fill=c); d.rectangle([x+8, 828, x+18, 842], fill=(60, 60, 70))
    for i, x in enumerate((190, 540, 890)):  # los clientes, de espaldas, en sus sillones
        sp = gente(23, i)
        d.rounded_rectangle([x-130, 1000, x+130, 1330], radius=50, fill=(40, 40, 46))
        d.polygon([(x-150, 1010), (x+150, 1010), (x+200, 1320), (x-200, 1320)], fill=(250, 250, 252))
        for j in range(4): d.line([(x-120+j*80, 1012), (x-160+j*107, 1318)], fill=(170, 200, 230), width=6)
        nuca(img, x, 930, 92, sp)
        d = ImageDraw.Draw(img)
        d.rectangle([x-12, 1320, x+12, 1420], fill=(180, 180, 190)); d.ellipse([x-110, 1400, x+110, 1450], fill=(150, 150, 160))
        d.text((x, 1365), str(i+1), font=F(FX, 40), fill=(220, 40, 90), anchor="mm")
    if peluquero:
        s = 0.72; top = 1440-755*s
        cuerpo(img, 365, top, s, malo(), pose="tijeras", mira=(0.6, 0.3), sonrisa=0.4, cierre=parpadeo(t, 3.0), t=t)
    return img

def esc_pelu(e, t, k):
    if e.get("modo") == "giro":
        q = e.get("cuando", 0.3); a = ease((k-q)/0.08)
        img = _pelu(t, k, giro=a, peluquero=False)
        golpe = max(0, 1-abs(k-q-0.04)/0.05)
        img = zoom(img, 1.1+0.2*ease(k)+0.05*golpe, 0.5, 0.3, dx=math.sin(t*40)*10*golpe+math.sin(t*0.7)*14)
        return rojo(img, e, k, q, 0.16)
    img = _pelu(t, k)
    return rojo(zoom(img, 1.05+0.15*ease(k), 0.35+0.3*ease(k), 0.35, dy=math.sin(t*1.1)*6), e, k)

def esc_pelu_prota(e, t, k):
    img = Image.new("RGB", (W, H)); d = ImageDraw.Draw(img)
    _pared_pelu(img, d, cartel=False); d = ImageDraw.Draw(img); _suelo_pelu(d, 1250)
    d.rounded_rectangle([110, 120, 970, 1080], radius=50, fill=ORO)
    M = Image.new("RGB", (820, 920)); dm = ImageDraw.Draw(M)
    degradado(M, (236, 196, 210), (222, 168, 188), 0, 920)
    dm.rounded_rectangle([200, 120, 620, 220], radius=16, fill=(255, 255, 255), outline=ORO, width=5)
    ct = Image.new("RGB", (400, 80), (255, 255, 255)); ImageDraw.Draw(ct).text((200, 40), "MÍRESE SIEMPRE", font=F(FX, 40), fill=(170, 40, 90), anchor="mm")
    M.paste(ct.transpose(Image.FLIP_LEFT_RIGHT), (210, 130))  # el cartel de la pared, reflejado
    lev = e.get("modo") == "levanta"; q = e.get("cuando", 0.35); a = ease((k-q)/0.25) if lev else 0.0
    sp = prota()
    dm.rounded_rectangle([230, 650, 590, 920], radius=50, fill=(40, 40, 46))  # respaldo del sillón (reflejo)
    if a < 0.05:
        dm.rounded_rectangle([250, 640, 570, 920], radius=80, fill=T(sp.get("camiseta", (150, 200, 60))))
        nuca(M, 410, 560, 120, sp)
    else:
        s = 0.85; top = 560-440*a
        cuerpo(M, 410, top, s, dict(sp, malo=True), mira=(0, 0.2), sonrisa=0.4+0.55*a, t=t)
    M = M.filter(ImageFilter.GaussianBlur(1.2))
    mk = Image.new("L", M.size, 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, M.width, M.height], radius=36, fill=255)
    img.paste(M, (130, 140), mk)
    capa(img, lambda d_: d_.polygon([(160, 160), (300, 160), (160, 520)], fill=(255, 255, 255, 50)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([170, 1180, 910, 1500], radius=60, fill=(40, 40, 46))  # tu sillón, girado
    cami = T(sp.get("camiseta", (150, 200, 60)))
    resp = math.sin(t*5)*6
    d.rounded_rectangle([230, 1240+resp, 850, 2000], radius=200, fill=cami)
    d.rounded_rectangle([480, 1150, 600, 1280], radius=40, fill=T(sp.get("piel_s", (86, 54, 38))))
    mira = (-1, 0.2) if lev and k > q else ((-0.8, 0) if k < 0.3 else (0.8, 0) if k < 0.6 else (0, 0.3))
    cara(img, 540, 1000+resp*0.4, 200, sp, miedo=0.9 if lev else 0.4+0.4*ease((k-0.5)/0.3), mira=mira,
         cierre=0.0 if (lev and k > q) else parpadeo(t, 2.1), gotas=ease((k-q)/0.2) if lev else 0.0, t=t)
    if not lev:
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([200, 20, 880, 105], radius=18, fill=(255, 255, 255), outline=ORO, width=6)
        d.text((540, 62), "MÍRESE SIEMPRE AL ESPEJO", font=F(FX, 38), fill=(170, 40, 90), anchor="mm")
    img = zoom(img, 1.0+0.12*ease(k), 0.5, 0.35 if not lev else 0.15, dx=math.sin(t*1.3)*8)
    return rojo(img, e, k, q if lev else 0.6, 0.15)

def esc_peluquero(e, t, k):
    img = _pelu(t, k, peluquero=False).filter(ImageFilter.GaussianBlur(7))
    s = 1.0+0.55*ease(k/0.75); anda = 1.0 if k < 0.75 else 0.0
    top = 1700-755*s
    cuerpo(img, 540, top, s, malo(), pose="tijeras", fase=t*6, anda=anda, mira=(0, 0.2),
           sonrisa=0.25+0.7*ease((k-0.45)/0.2), cierre=parpadeo(t, 3.1), t=t)
    img = zoom(img, 1.0+0.25*ease((k-0.3)/0.6), 0.5, 0.3)
    return rojo(img, e, k, 0.5)

# ======================================================================== escenas: TU CASA (metro P3)
PARED_C = ((250, 236, 206), (236, 214, 178)); SUELO_C = (196, 140, 96); SUELO_CO = (176, 122, 80)
def _pelirroja():
    return {"sexo": "mujer", "piel": (240, 205, 180), "piel_s": (210, 172, 148), "pelo": (214, 92, 40), "peinado": "largo",
            "camiseta": (90, 170, 120), "pantalon": (50, 60, 90)}

def _salon(t, k, mesa=True):
    img = Image.new("RGB", (W, H)); degradado(img, PARED_C[0], PARED_C[1], 0, 1250)
    d = ImageDraw.Draw(img)
    for x in range(40, W, 90): d.line([(x, 0), (x, 1250)], fill=(244, 226, 192), width=18)  # papel pintado de rayas
    d.rectangle([0, 1250, W, H], fill=SUELO_C)
    for i in range(12): d.line([(i*100-200, H), (540+(i*100-600)*0.35, 1250)], fill=SUELO_CO, width=5)
    d.rectangle([0, 1235, W, 1262], fill=(255, 250, 240))
    # ventana con cortinas (da a la estación: se ve el andén y el metro)
    d.rounded_rectangle([660, 200, 1000, 700], radius=16, fill=(190, 196, 206))
    d.rectangle([680, 520, 980, 680], fill=(168, 168, 176)); d.rectangle([680, 500, 980, 520], fill=METRO_AM)
    d.rounded_rectangle([680+((t*60) % 300)-150, 330, 980+((t*60) % 300)-150, 500], radius=20, fill=METRO_AZ)
    d.rounded_rectangle([660, 200, 1000, 700], radius=16, outline=(255, 255, 255), width=14)
    d.line([(830, 200), (830, 700)], fill=(255, 255, 255), width=10)
    for sx, x in ((-1, 640), (1, 1020)):
        d.polygon([(x, 170), (x+sx*-90, 170), (x+sx*-60+math.sin(t*1.5)*8, 740), (x+sx*10, 740)], fill=(220, 80, 90))
    d.rectangle([620, 160, 1040, 182], fill=(120, 80, 50))
    # fotos en la pared: en todas sale ella con el billete
    for i, (x, y) in enumerate(((90, 260), (300, 230), (150, 520), (380, 500))):
        d.rectangle([x, y, x+170, y+200], fill=(120, 80, 50)); d.rectangle([x+14, y+14, x+156, y+186], fill=(200, 226, 240))
        sp = prota(); d.rounded_rectangle([x+45, y+130, x+125, y+186], radius=20, fill=T(sp.get("chaqueta") or sp.get("camiseta")))
        d.ellipse([x+60, y+60, x+110, y+130], fill=T(sp["piel"])); d.chord([x+56, y+52, x+114, y+110], 180, 360, fill=T(sp["pelo"]))
        d.rectangle([x+112, y+120, x+146, y+140], fill=METRO_AM)
    # lámpara
    d.line([(540, 0), (540, 120)], fill=(60, 60, 60), width=5)
    d.polygon([(480, 120), (600, 120), (630, 190), (450, 190)], fill=(250, 200, 90))
    brillo(img, 540, 200, 260, (255, 230, 160), 0.18); d = ImageDraw.Draw(img)
    if mesa:
        d.ellipse([200, 1180, 880, 1300], fill=(150, 98, 60)); d.ellipse([200, 1160, 880, 1280], fill=(184, 124, 78))
        for x in (300, 780): d.rectangle([x-14, 1260, x+14, 1560], fill=(130, 84, 50))
        # dos tazas de café con humo
        for j, x in enumerate((420, 660)):
            d.rounded_rectangle([x-36, 1150, x+36, 1215], radius=12, fill=(255, 255, 255)); d.arc([x+22, 1162, x+60, 1200], 270, 90, fill=(255, 255, 255), width=8)
            for h in range(3):
                yy = 1130-((t*40+h*30+j*15) % 90)
                d.ellipse([x-8+math.sin(t*3+h)*10, yy-8, x+8+math.sin(t*3+h)*10, yy+8], fill=(255, 255, 255))
    return img

def _pasillo_casa(t):
    img = Image.new("RGB", (W, H)); degradado(img, PARED_C[0], PARED_C[1], 0, H)
    d = ImageDraw.Draw(img)
    vx, vy = 540, 760  # punto de fuga
    d.polygon([(0, H), (W, H), (vx+150, vy+170), (vx-150, vy+170)], fill=SUELO_C)
    d.polygon([(0, 0), (0, H), (vx-150, vy+170), (vx-150, vy-260)], fill=(240, 222, 186))
    d.polygon([(W, 0), (W, H), (vx+150, vy+170), (vx+150, vy-260)], fill=(230, 210, 172))
    d.polygon([(0, 0), (W, 0), (vx+150, vy-260), (vx-150, vy-260)], fill=(255, 248, 232))
    d.rectangle([vx-150, vy-260, vx+150, vy+170], fill=(214, 190, 150))
    d.rounded_rectangle([vx-60, vy-180, vx+60, vy+170], radius=8, fill=(120, 74, 44))
    for i in range(4):  # puertas laterales
        f = 0.25+i*0.2; xl = vx-150-(vx-150)*(1-f); 
    for j in range(5):  # plafones
        f = (j+1)/6; y = vy-260-(vy-260)*(1-f)**1.6
        d.ellipse([vx-60*(2-f), y-6, vx+60*(2-f), y+16], fill=(255, 240, 190))
    return img

def esc_casa(e, t, k):
    """modo: entra (la otra tú de espaldas en tu silla) | otra (se gira, cara de malo, billete) | fila (pasillo: fila de dobles de espaldas que se giran) | caras (todas con tu cara menos la pelirroja) | billete (te ofrece el billete)"""
    m = e.get("modo", "entra"); q = e.get("cuando", 0.3)
    sp = prota(); doble = dict(sp, malo=True)
    if m in ("fila", "caras"):
        img = _pasillo_casa(t)
        g = 1.0 if m == "caras" else ease((k-q)/0.06)
        n = 7
        for i in range(n-1, -1, -1):  # de la última (al fondo) a la primera
            f = i/(n-1); s = 0.95-0.72*f; x = 540+(1 if i % 2 else -1)*(40+120*(1-f))*0.9
            feet = 1850-f*(1850-960)
            hy = feet-650*s; top = hy-95*s
            ultima = (i == n-1)
            if ultima and m == "caras":
                cuerpo(img, x, top, s, _pelirroja(), mira=(0, 0), miedo=1.0, cierre=parpadeo(t, 1.7), t=t)
            elif g < 0.5:
                espaldas(img, x, hy, s, sp if not ultima else _pelirroja(), anda=0.0)
            else:
                cuerpo(img, x, top, s, doble if not ultima else _pelirroja(), mira=(0, 0.1), sonrisa=0.55 if not ultima else None,
                       miedo=1.0 if ultima else 0.2, cierre=0.0, t=t)
                if not ultima:
                    d = ImageDraw.Draw(img); bx, by = x+98*s, top+95*s+345*s
                    d.rounded_rectangle([bx-10*s, by-60*s, bx+60*s, by-20*s], radius=int(6*s)+1, fill=METRO_AM)
        golpe = max(0, 1-abs(k-q-0.03)/0.05) if m == "fila" else 0
        if m == "caras":
            img = zoom(img, 1.05+0.9*ease((k-q)/0.45), 0.5, 0.36, dx=math.sin(t*0.9)*8)
        else:
            img = zoom(img, 1.05+0.1*ease(k)+0.06*golpe, 0.5, 0.55, dx=math.sin(t*40)*10*golpe+math.sin(t*0.7)*10)
        return rojo(img, e, k, q, 0.16)
    img = _salon(t, k)
    if m == "entra":
        # la otra tú, sentada de espaldas a ti en tu silla
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([420, 1180, 660, 1560], radius=30, fill=(110, 70, 44))
        d.rounded_rectangle([450, 1250, 630, 1430], radius=50, fill=T(sp.get("chaqueta") or sp.get("camiseta")))
        nuca(img, 540, 1200+math.sin(t*1.6)*3, 92, sp)
        # marco de la puerta en primer plano (entras tú)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, 70, H], fill=(150, 96, 60)); d.rectangle([W-70, 0, W, H], fill=(150, 96, 60))
        d.polygon([(70, 0), (260-200*ease(k/0.5), 80), (260-200*ease(k/0.5), H-60), (70, H)], fill=(170, 110, 70))
        img = zoom(img, 1.0+0.3*ease(k), 0.5, 0.62, dx=math.sin(t*1.8)*8, dy=math.sin(t*3.6)*5)
        return rojo(img, e, k)
    # otra / billete: la otra tú, de frente, con cara de malo y el billete
    a = ease((k-q)/0.2) if m == "otra" else 1.0
    s = 0.95; top = 1560-755*s
    if a < 0.5:
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([420, 1180, 660, 1560], radius=30, fill=(110, 70, 44))
        d.rounded_rectangle([450, 1250, 630, 1430], radius=50, fill=T(sp.get("chaqueta") or sp.get("camiseta")))
        nuca(img, 540+a*30, 1200, 92, sp)
    else:
        ofrece = m == "billete"
        cuerpo(img, 540, top, s, doble, mira=(0, 0.15), sonrisa=0.4+0.5*ease((k-q-0.15)/0.2) if not ofrece else 0.8,
               cierre=parpadeo(t, 3.3), t=t, pose="saluda" if not ofrece else "de_pie")
        d = ImageDraw.Draw(img)
        if ofrece:  # el billete, cada vez más cerca
            bs = 1+2.2*ease(k/0.7); bx, by = 540+150*s, top+95*s+150*s
            d.rounded_rectangle([bx-60*bs, by-30*bs, bx+60*bs, by+30*bs], radius=int(8*bs), fill=METRO_AM)
            d.text((bx, by), "SOLO IDA", font=F(FX, int(18*bs)), fill=(120, 60, 0), anchor="mm")
        else:
            hx = 540+98*s+70*s; hy2 = top+95*s-60*s
            d.rounded_rectangle([hx-20, hy2-60, hx+70, hy2-20], radius=6, fill=METRO_AM)
    if m == "billete":
        # sombra que sube por la escalera (la puerta, a la derecha)
        d = ImageDraw.Draw(img)
        d.rectangle([W-70, 0, W, H], fill=(150, 96, 60))
        if k > q:
            sh = ease((k-q)/0.5)
            capa(img, lambda d_: d_.ellipse([W-260, 1250-40*sh, W+60, 1900], fill=(20, 10, 10, int(140*sh))))
        img = zoom(img, 1.08+0.25*ease(k), 0.5, 0.45, dx=math.sin(t*1.1)*8)
        return rojo(img, e, k, q, 0.16)
    golpe = max(0, 1-abs(k-q-0.12)/0.06)
    img = zoom(img, 1.05+0.35*ease((k-q)/0.5), 0.5, 0.4, dx=math.sin(t*40)*8*golpe+math.sin(t*0.8)*10)
    return rojo(img, e, k, q+0.1, 0.16)

# ======================================================================== escenas: LA CASETA (La playa P3)
MADERA = ((176, 120, 72), (150, 98, 56), (120, 78, 44))
def _cascos_colgados(d, x, y, r, col, tag=None, swing=0.0):
    x2 = x+swing*r*0.4
    d.line([(x, y-r*1.2), (x2, y-r*0.75)], fill=(90, 70, 50), width=3)
    d.ellipse([x-7, y-r*1.2-7, x+7, y-r*1.2+7], fill=(80, 80, 86))
    d.arc([x2-r, y-r*0.8, x2+r, y+r*0.9], 190, 350, fill=(30, 30, 36), width=max(4, int(r*0.16)))
    for sx in (-1, 1):
        d.rounded_rectangle([x2+sx*r*0.92-r*0.22, y-r*0.05, x2+sx*r*0.92+r*0.22, y+r*0.5], radius=int(r*0.15), fill=col)
    if tag:
        d.line([(x2+r*0.92, y+r*0.5), (x2+r*1.0, y+r*0.85)], fill=(120, 120, 120), width=2)
        d.rectangle([x2+r*0.7, y+r*0.85, x2+r*1.35, y+r*1.15], fill=tag)

def _caseta(img, t, puerta=True):
    d = ImageDraw.Draw(img)
    for i in range(0, W, 90):  # tablones
        d.rectangle([i, 0, i+90, H], fill=MADERA[(i//90) % 2])
        d.line([(i, 0), (i, H)], fill=MADERA[2], width=5)
        for j in range(3): d.ellipse([i+40, 200+j*560+(i % 7)*20, i+50, 210+j*560+(i % 7)*20], fill=MADERA[2])
    if puerta:  # una rendija de luz en la puerta
        a = 0.7+0.3*math.sin(t*2)
        d.polygon([(900, 0), (960, 0), (1080, H), (880, H)], fill=(int(255*a), int(240*a), int(190*a)))
    d.rectangle([0, 1500, W, H], fill=(214, 186, 130))
    for i in range(30):  # arena en el suelo
        x = (i*137) % W; y = 1520+(i*53) % 380; d.ellipse([x-6, y-3, x+6, y+3], fill=(236, 214, 160))
    rg = rnd(77)
    cols = [(220, 50, 60), (40, 40, 46), (60, 130, 220), (250, 200, 50), (240, 240, 240), (120, 200, 120)]
    for fila, (y, r) in enumerate(((260, 44), (520, 50), (800, 56), (1110, 62))):
        n = 8-fila
        for i in range(n):
            x = W*(i+0.5)/n+rg.uniform(-20, 20)
            _cascos_colgados(d, x, y, r, rg.choice(cols), tag=(248, 244, 230), swing=math.sin(t*1.3+i+fila))

def esc_caseta(e, t, k):
    """modo: entra (la caseta llena de cascos colgados) | etiquetas (lees las etiquetas) | pita (tú, pitando con el silbato) | chica (se quita el algodón: agua de mar; silbato)"""
    m = e.get("modo", "entra")
    img = Image.new("RGB", (W, H)); _caseta(img, t)
    if m == "entra":
        ll = ease(k/0.7)
        espaldas(img, 540+math.sin(t*0.8)*18, 1300-180*ll, 1.2-0.3*ll, prota(), fase=t*7, anda=1.0 if k < 0.7 else 0.0)
        img = zoom(img, 1.0+0.18*ease(k), 0.5, 0.4, dx=math.sin(t*0.6)*14)
        return rojo(img, e, k)
    if m == "etiquetas":
        img = zoom(img, 1.35, 0.5, 0.45).filter(ImageFilter.GaussianBlur(5))
        d = ImageDraw.Draw(img)
        lineas = e.get("etiquetas", ["AGOSTO 2019 · NO OYÓ EL SILBATO"])
        for i, txt in enumerate(lineas):
            q = 0.08+i*(0.8/len(lineas)); a = ease((k-q)/0.08)
            if a <= 0: continue
            ult = i == len(lineas)-1
            y = 420+i*300; x = 540+(1-a)*800*(1 if i % 2 else -1)+math.sin(t*1.5+i)*6
            ang = (-3, 2, -2, 3)[i % 4]
            card = Image.new("RGBA", (820, 210), (0, 0, 0, 0)); cd = ImageDraw.Draw(card)
            cd.rounded_rectangle([0, 0, 819, 209], radius=14, fill=(250, 246, 232, 255), outline=(150, 120, 80, 255), width=5)
            cd.ellipse([24, 90, 54, 120], fill=(120, 90, 60, 255))
            col = (200, 20, 40, 255) if ult else (40, 40, 50, 255)
            f = F(FX, 52 if len(txt) < 22 else 42)
            cd.text((440, 105), txt, font=f, fill=col, anchor="mm")
            card = card.rotate(ang, expand=True, resample=Image.BICUBIC)
            img.paste(card, (int(x-card.width/2), int(y-card.height/2)), card)
        img = zoom(img, 1.0+0.08*ease(k), 0.5, 0.5, dx=math.sin(t*0.7)*8)
        return rojo(img, e, k, 0.7, 0.18)
    if m == "pita":  # primer plano: tú, con el silbato amarillo en la boca, pitando con todas tus fuerzas
        img = zoom(img, 1.3, 0.5, 0.45).filter(ImageFilter.GaussianBlur(6))
        q = e.get("cuando", 0.25); p = ease((k-q)/0.08)
        sp = prota(); d = ImageDraw.Draw(img)
        d.rounded_rectangle([290, 1180, 790, H+40], radius=120, fill=T(sp.get("camiseta", (250, 150, 50))))
        d.rounded_rectangle([470, 1000, 610, 1220], radius=40, fill=T(sp.get("piel_s", (216, 178, 152))))
        cx, cy, r = 540, 820, 230
        cara(img, cx, cy, r, sp, miedo=0.9 if p < 0.5 else 0.6, mira=(0, 0) if p > 0.5 else (math.sin(t*2)*0.6, 0),
             cierre=0.9 if p > 0.5 else parpadeo(t, 2.2), gotas=p, t=t)
        d = ImageDraw.Draw(img)
        by = cy+r*0.6+(1-p)*r*1.4; bx = cx-r*0.05
        d.rounded_rectangle([bx-r*0.1, by-r*0.11, bx+r*0.55, by+r*0.11], radius=12, fill=(250, 200, 40))
        d.ellipse([bx+r*0.3, by-r*0.18, bx+r*0.7, by+r*0.18], fill=(250, 200, 40)); d.ellipse([bx+r*0.44, by-r*0.05, bx+r*0.56, by+r*0.05], fill=(150, 110, 20))
        if p > 0.5:  # ondas del pitido
            for i in range(4):
                fr = (t*1.8+i/4) % 1.0; rr = r*(1.1+fr*2.2); a = 1-fr
                d.ellipse([cx-rr, cy-rr, cx+rr, cy+rr], outline=(255, 250, 200), width=max(3, int(14*a)))
        img = zoom(img, 1.0+0.2*ease(k), 0.5, 0.45, dx=math.sin(t*45)*14*p, dy=math.cos(t*39)*10*p)
        return rojo(img, e, k, q, 0.16)
    # chica: la de la toalla roja, de frente; se quita el algodón y le sale agua de mar
    q = e.get("cuando", 0.25); q2 = e.get("silbato", 0.7)
    vuelta = ease((k-q)/0.12); sil = ease((k-q2)/0.15)
    sp = dict(aliada(), malo=True) if vuelta > 0.5 else aliada()
    s = 1.0; top = 1720-755*s; cx = 540
    cuerpo(img, cx, top, s, sp, pose="de_pie", mira=(0, 0.2), miedo=0.5*(1-vuelta),
           sonrisa=(0.3+0.6*vuelta) if vuelta > 0.5 else None, cierre=parpadeo(t, 2.8), t=t)
    d = ImageDraw.Draw(img); hy = top+95*s; r = 82*s
    for sx in (-1, 1):
        ox = cx+sx*r*0.98
        if vuelta < 0.5:
            d.ellipse([ox-12, hy+2, ox+12, hy+26], fill=(255, 255, 255))
        else:  # agua de mar saliendo de los oídos
            for j in range(6):
                fr = (t*1.6+j/6) % 1.0
                gy = hy+14+fr*700; gx = ox+sx*(10+fr*40)
                d.ellipse([gx-7, gy-13, gx+7, gy+13], fill=(120, 200, 240))
            d.line([(ox, hy+10), (ox+sx*18, hy+60)], fill=(120, 200, 240), width=8)
    # silbato amarillo colgado del cuello; al final se lo acerca a la boca
    by = hy+r*1.9-(r*1.45)*sil; bx = cx+r*0.15
    d.line([(cx-r*0.35, hy+r*1.0), (bx, by), (cx+r*0.35, hy+r*1.0)], fill=(250, 200, 40), width=4)
    d.rounded_rectangle([bx-r*0.05, by-r*0.12, bx+r*0.4, by+r*0.12], radius=8, fill=(250, 200, 40))
    d.ellipse([bx+r*0.2, by-r*0.16, bx+r*0.5, by+r*0.16], fill=(250, 200, 40))
    golpe = max(0, 1-abs(k-q-0.03)/0.05)
    img = zoom(img, 1.15+0.45*ease(k), 0.5, 0.36, dx=math.sin(t*40)*10*golpe+math.sin(t*0.7)*10)
    return rojo(img, e, k, q, 0.18)

# ======================================================================== escenas: EL ESPEJO ROTO (peluquería P3)
def _grietas(d, cx, cy, n, semilla=3, largo=900, ancho=6):
    rg = rnd(semilla)
    for i in range(n):
        a = rg.uniform(0, 2*math.pi); x, y = cx, cy; L = rg.uniform(0.5, 1.0)*largo
        pts = [(x, y)]
        for j in range(6):
            a += rg.uniform(-0.35, 0.35); x += math.cos(a)*L/6; y += math.sin(a)*L/6; pts.append((x, y))
        d.line(pts, fill=(255, 255, 255), width=ancho); d.line(pts, fill=(90, 110, 130), width=max(1, ancho//3))
    for rr in (60, 140, 240):
        if n > rr//25: d.ellipse([cx-rr, cy-rr*0.9, cx+rr, cy+rr*0.9], outline=(255, 255, 255), width=3)

def esc_espejo(e, t, k):
    """modo: grietas (desde DENTRO del espejo: golpeas y el cristal se raja) | rompe (estalla; caes fuera) | otra (la otra tú vuelve con tu bolso, cara de malo)"""
    m = e.get("modo", "grietas")
    if m in ("trozo", "traga"): return _espejo_trozo(e, t, k)
    if m == "grietas":
        img = _pelu(t, k).transpose(Image.FLIP_LEFT_RIGHT).filter(ImageFilter.GaussianBlur(4))
        capa(img, lambda d_: d_.rectangle([0, 0, W, H], fill=(170, 210, 230, 70)))
        golpes = [g for g in (0.15, 0.42, 0.7) if k > g]
        d = ImageDraw.Draw(img)
        if golpes: _grietas(d, 540, 820, 6*len(golpes)+2*len(golpes)**2, semilla=5, largo=380*len(golpes))
        # tu puño, golpeando desde dentro
        ult = golpes[-1] if golpes else -1
        g = max(0, 1-abs(k-ult)/0.06) if golpes else 0
        sp = prota(); piel = T(sp["piel"]); ps = T(sp["piel_s"]); cami = T(sp.get("camiseta", (150, 200, 60)))
        fy = 820+(1-g)*520; r = 150+40*g  # el puño sube hasta el punto del golpe
        d.polygon([(540-150, H), (540+150, H), (540+r*0.8, fy+r*0.6), (540-r*0.8, fy+r*0.6)], fill=cami)
        d.rounded_rectangle([540-r, fy-r*0.75, 540+r, fy+r*0.75], radius=int(r*0.45), fill=piel)
        for j in range(1, 4): d.line([(540-r+j*r/2, fy-r*0.7), (540-r+j*r/2, fy-r*0.05)], fill=ps, width=8)
        d.rounded_rectangle([540-r*0.95, fy-r*0.05, 540+r*0.2, fy+r*0.35], radius=int(r*0.18), fill=ps)
        img = zoom(img, 1.05+0.1*ease(k), 0.5, 0.45, dx=math.sin(t*45)*22*g, dy=math.cos(t*40)*14*g)
        return rojo(img, e, k, 0.42, 0.14)
    if m == "rompe":
        img = _pelu(t, k, peluquero=True)
        q = e.get("cuando", 0.15); a = ease((k-q)/0.5)
        d = ImageDraw.Draw(img); rg = rnd(9)
        for i in range(34):  # trozos de espejo volando hacia la cámara
            ang = rg.uniform(0, 2*math.pi); v = rg.uniform(300, 1100); sz = rg.uniform(20, 70)*(1+2*a)
            x = 540+math.cos(ang)*v*a; y = 620+math.sin(ang)*v*a+500*a*a
            if k < q: continue
            rot = rg.uniform(0, 6)+t*3
            pts = [(x+math.cos(rot+j*2.1)*sz, y+math.sin(rot+j*2.1)*sz*0.8) for j in range(3)]
            d.polygon(pts, fill=(214, 236, 246), outline=(255, 255, 255))
        fl = max(0, 1-abs(k-q)/0.07)
        if fl > 0: capa(img, lambda d_: d_.rectangle([0, 0, W, H], fill=(255, 255, 255, int(230*fl))))
        if k > 0.55:  # caes al suelo de verdad: tu cara, asustada
            b = ease((k-0.55)/0.15)
            capa(img, lambda d_: d_.rectangle([0, 0, W, H], fill=(250, 220, 230, int(200*b))))
            cara(img, 540, 900+(1-b)*400, 230, prota(), miedo=0.95, mira=(math.sin(t*3)*0.7, 0), cierre=parpadeo(t, 2.0), gotas=b, t=t)
        img = zoom(img, 1.1+0.2*ease(k), 0.5, 0.4, dx=math.sin(t*50)*20*fl)
        return rojo(img, e, k, 0.6, 0.15)
    # otra: el marco dorado con un agujero negro de cristal roto; la otra tú, con tu bolso
    img = Image.new("RGB", (W, H)); d = ImageDraw.Draw(img)
    _pared_pelu(img, d); d = ImageDraw.Draw(img); _suelo_pelu(d, 1250)
    d.rounded_rectangle([150, 280, 930, 1220], radius=50, fill=ORO)
    d.rounded_rectangle([172, 302, 908, 1198], radius=36, fill=(206, 228, 238))
    rg = rnd(4); pts = []
    for j in range(22):
        a = j/22*2*math.pi; rr = rg.uniform(220, 330)
        pts.append((540+math.cos(a)*rr, 720+math.sin(a)*rr*1.2))
    d.polygon(pts, fill=(14, 10, 20)); _grietas(d, 540, 720, 14, semilla=7, largo=450, ancho=4)
    q = e.get("cuando", 0.3); v = ease((k-q)/0.15)
    sp = dict(prota(), malo=True) if v > 0.5 else prota()
    s = 1.0; top = 1640-755*s; cx = 540+(1-ease(k/0.3))*500
    cuerpo(img, cx, top, s, sp, fase=t*6, anda=1.0 if k < 0.3 else 0.0, mira=(0, 0.2), sonrisa=(0.4+0.5*v) if v > 0.5 else None,
           miedo=0.1, cierre=parpadeo(t, 3.3), t=t)
    d = ImageDraw.Draw(img)  # tu bolso, colgado del brazo
    bx = cx+150*s; by = top+520*s
    d.arc([bx-55, by-90, bx+55, by+20], 180, 360, fill=(120, 40, 70), width=10)
    d.rounded_rectangle([bx-75, by-20, bx+75, by+110], radius=20, fill=(200, 60, 110))
    d.rectangle([bx-12, by+10, bx+12, by+34], fill=ORO)
    img = zoom(img, 1.0+0.3*ease((k-q)/0.6), 0.5, 0.55, dx=math.sin(t*0.9)*10)
    return rojo(img, e, k, q, 0.18)

def _bolso(d, bx, by, s=1.0):
    d.arc([bx-55*s, by-90*s, bx+55*s, by+20*s], 180, 360, fill=(120, 40, 70), width=int(10*s))
    d.rounded_rectangle([bx-75*s, by-20*s, bx+75*s, by+110*s], radius=int(20*s), fill=(200, 60, 110))
    d.rectangle([bx-12*s, by+10*s, bx+12*s, by+34*s], fill=ORO)

def _trozo(img, cx, cy, s, sp, t, traga=False, k=0.0):
    """Tu mano con un trozo de espejo en punta; dentro se refleja sp."""
    pts = [(cx-150*s, cy-330*s), (cx+60*s, cy-400*s), (cx+190*s, cy-120*s), (cx+120*s, cy+230*s), (cx-60*s, cy+330*s), (cx-190*s, cy+60*s)]
    R = Image.new("RGB", (W, H), (190, 222, 236)); degradado(R, (214, 236, 246), (150, 196, 216))
    if traga: cuerpo(R, cx, cy-300*s, 0.62*s, sp, pose="de_pie", miedo=1.0, t=t, mira=(math.sin(t*9), 0))
    else: cara(R, cx, cy-30*s, 165*s, sp, miedo=0.9, sonrisa=None, mira=(0, 0), cierre=0.0, gotas=0.6, t=t)
    capa(R, lambda d_: d_.polygon([(cx-120*s, cy-330*s), (cx-40*s, cy-360*s), (cx-120*s, cy+120*s), (cx-190*s, cy+40*s)], fill=(255, 255, 255, 90)))
    mk = Image.new("L", (W, H), 0); ImageDraw.Draw(mk).polygon(pts, fill=255)
    img.paste(R, (0, 0), mk)
    d = ImageDraw.Draw(img); d.line(pts+[pts[0]], fill=(255, 255, 255), width=int(12*s), joint="curve")
    p = prota(); piel, ps, cami = T(p["piel"]), T(p["piel_s"]), T(p.get("camiseta", (150, 200, 60)))
    y = cy+330*s
    d.polygon([(cx-110*s, y+150*s), (cx+110*s, y+150*s), (cx+260*s, H+200), (cx-60*s, H+200)], fill=cami)
    d.rounded_rectangle([cx-150*s, y-90*s, cx+150*s, y+170*s], radius=int(70*s), fill=piel)
    for j in range(1, 4): d.line([(cx-150*s+j*75*s, y-80*s), (cx-150*s+j*75*s, y+30*s)], fill=ps, width=int(8*s))
    d.rounded_rectangle([cx-140*s, y+30*s, cx+60*s, y+95*s], radius=int(32*s), fill=ps)

def _espejo_trozo(e, t, k):
    m = e["modo"]; q = e.get("cuando", 0.5)
    img = Image.new("RGB", (W, H)); d = ImageDraw.Draw(img)
    _pared_pelu(img, d); d = ImageDraw.Draw(img); _suelo_pelu(d, 1150)
    if m == "trozo":  # apuntas a la otra tú, que se ríe hasta que se ve
        v = ease((k-q)/0.12); sp = prota(); top = 1450-755*1.05
        cuerpo(img, 330+math.sin(t*1.2)*8, top, 1.05, dict(sp, malo=True) if v < 0.5 else sp, mira=(0.8, 0.2), sonrisa=0.6+0.3*abs(math.sin(t*7)) if v < 0.5 else None,
               miedo=0.95 if v > 0.5 else 0.0, t=t)
        _bolso(ImageDraw.Draw(img), 490, top+550, 1.05)
        a = ease(k/0.25)
        _trozo(img, 770, 780+(1-a)*900+math.sin(t*2.2)*10, 0.95, sp, t)
        fl = max(0, 1-abs(k-q)/0.06)
        if fl: capa(img, lambda d_: d_.rectangle([0, 0, W, H], fill=(255, 255, 255, int(190*fl))))
        img = zoom(img, 1.02+0.1*ease(k)+0.08*v, 0.55, 0.4, dx=math.sin(t*45)*12*fl)
        return rojo(img, e, k, q, 0.13)
    # traga: un remolino se la lleva dentro del trozo; el bolso cae al suelo
    a = ease((k-q)/0.3); cx, cy = 600, 700
    if a < 0.98:
        z = 1.05*(1-0.92*a); x = 250+(cx-250)*a; y = (1450-755*1.05)*(1-a)+cy*a
        for j in range(5):
            rr = 420*(1-a)+70*j+30*math.sin(t*8+j)
            d.arc([cx-rr, cy-rr, cx+rr, cy+rr], int(t*400+j*70) % 360, int(t*400+j*70) % 360+110, fill=(255, 255, 255), width=10)
        cuerpo(img, x+math.sin(t*18)*30*a, y, z, prota(), miedo=1.0, mira=(1, 0), t=t)
    d = ImageDraw.Draw(img); b = ease((k-q-0.1)/0.15)
    _bolso(d, 240, 800+(1290-800)*b*b-40*abs(math.sin(b*math.pi))*0.5, 1.3)
    _trozo(img, cx+60, cy+60+math.sin(t*(30 if k < 0.75 else 2))*6, 1.15, prota(), t, traga=a > 0.9)
    return rojo(zoom(img, 1.02+0.16*ease((k-0.35)/0.6), 0.62, 0.42), e, k, q, 0.13)

def _bano(t, puerta=True):
    """Tu baño de día: azulejo turquesa, lavabo y espejo (sin reflejo)."""
    img = Image.new("RGB", (W, H)); degradado(img, (206, 240, 236), (160, 218, 214)); d = ImageDraw.Draw(img)
    for x in range(0, W+1, 120): d.line([(x, 0), (x, 1300)], fill=(240, 252, 250), width=5)
    for y in range(0, 1301, 120): d.line([(0, y), (W, y)], fill=(240, 252, 250), width=5)
    d.rectangle([0, 1300, W, H], fill=(236, 214, 180))
    for x in range(-200, W+400, 180): d.line([(x, H), (540+(x-540)*0.6, 1300)], fill=(216, 190, 154), width=5)
    d.rounded_rectangle([150, 190, 930, 1010], radius=60, fill=(255, 196, 70)); d.rounded_rectangle([178, 218, 902, 982], radius=44, fill=(214, 236, 244))
    for i in range(3):  # bombillas
        x = 300+i*240; d.ellipse([x-34, 110, x+34, 178], fill=(255, 250, 214)); brillo(img, x, 144, 120, (255, 244, 190), 0.35)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([90, 1130, 990, 1230], radius=40, fill=(255, 255, 255)); d.pieslice([200, 1040, 880, 1480], 0, 180, fill=(246, 250, 252))
    d.rectangle([470, 1440, 610, 1720], fill=(232, 238, 242))
    d.rounded_rectangle([515, 1040, 565, 1150], radius=20, fill=(170, 180, 190)); d.rounded_rectangle([515, 1030, 640, 1066], radius=16, fill=(170, 180, 190))
    gy = 1070+((t*1.1) % 1)*90; d.ellipse([618, gy, 634, gy+24], fill=(90, 170, 220))
    d.rounded_rectangle([180, 1030, 250, 1135], radius=12, fill=(255, 120, 120)); d.line([(205, 1040), (190, 960)], fill=(60, 120, 220), width=12); d.line([(225, 1040), (240, 970)], fill=(60, 180, 110), width=12)
    return img

def esc_bano(e, t, k):
    """La de verdad, dentro del espejo, golpea llorando. Golpes en k = 0.3 y 0.5."""
    img = _bano(t); sp = prota()
    M = Image.new("RGB", (724, 764)); degradado(M, (170, 206, 220), (120, 160, 184)); 
    golpes = [g for g in (0.36, 0.5) if k > g]; ult = golpes[-1] if golpes else -1
    g = max(0, 1-abs(k-ult)/0.04) if golpes else 0
    dm = ImageDraw.Draw(M); oy = (1-ease(k/0.2))*500
    dm.rounded_rectangle([120, 600+oy, 604, 1200+oy], radius=150, fill=T(sp.get("camiseta", (150, 200, 60))))
    dm.rounded_rectangle([312, 520+oy, 412, 660+oy], radius=36, fill=T(sp["piel_s"]))
    cara(M, 362, 370+oy, 190, sp, miedo=1.0, mira=(0, 0.2), cierre=parpadeo(t, 1.6), t=t)
    dm = ImageDraw.Draw(M)
    for sx in (-1, 1):  # lágrimas
        for j in range(3):
            f = (t*0.8+j/3+0.15*sx) % 1; x = 362+sx*78; y = 420+oy+f*190
            dm.ellipse([x-9, y-14, x+9, y+14], fill=(90, 180, 240))
    for sx in (-1, 1):  # puños contra el cristal
        r = 74+16*g; x = 362+sx*245; y = 560+oy*1.2-60*g
        dm.rounded_rectangle([x-52, y, x+52, y+900], radius=40, fill=T(sp.get("camiseta", (150, 200, 60))))
        dm.rounded_rectangle([x-r, y-r*0.8, x+r, y+r*0.8], radius=int(r*0.45), fill=T(sp["piel"]))
        for j in range(1, 4): dm.line([(x-r+j*r/2, y-r*0.7), (x-r+j*r/2, y-r*0.05)], fill=T(sp["piel_s"]), width=6)
    if golpes: _grietas(dm, 607, 480, 5*len(golpes), semilla=8, largo=200*len(golpes), ancho=5)
    capa(M, lambda d_: d_.polygon([(30, 20), (170, 20), (30, 360)], fill=(255, 255, 255, 80)))
    mk = Image.new("L", M.size, 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, M.width, M.height], radius=44, fill=255)
    img.paste(M, (178, 218), mk)
    img = zoom(img, 1.0+0.22*ease(k), 0.5, 0.3, dx=math.sin(t*50)*20*g, dy=math.cos(t*44)*12*g)
    return rojo(img, e, k, 0.36, 0.13)

def esc_carnet(e, t, k):
    """Tu mano saca el carnet del bolso: las letras están del revés."""
    img = _salon(t, 0.5, mesa=False).filter(ImageFilter.GaussianBlur(9)); sp = prota()
    q = e.get("cuando", 0.4); a = ease((k-0.12)/0.28); v = ease((k-q)/0.15)
    d = ImageDraw.Draw(img); _bolso(d, 540, 1290, 3.2)
    C = Image.new("RGB", (860, 540), (236, 246, 250)); dc = ImageDraw.Draw(C); degradado(C, (214, 238, 250), (250, 224, 236), 0, 540)
    dc.rectangle([0, 0, 860, 96], fill=(40, 120, 190)); dc.text((36, 48), "CARNET DE IDENTIDAD", font=F(FX, 46), fill=(255, 255, 255), anchor="lm")
    dc.rounded_rectangle([40, 130, 330, 490], radius=24, fill=(255, 255, 255))
    P = Image.new("RGB", (270, 340), (200, 224, 236)); dp = ImageDraw.Draw(P); dp.rounded_rectangle([20, 270, 250, 500], radius=70, fill=T(sp.get("camiseta", (150, 200, 60))))
    cara(P, 135, 170, 88, sp, miedo=0.0, sonrisa=0.4, cierre=0.0, t=t); C.paste(P, (50, 140)); dc = ImageDraw.Draw(C)
    for j, (a1, b1) in enumerate((("NOMBRE", "ERES TÚ"), ("DOMICILIO", "TU CASA"), ("VÁLIDO HASTA", "HOY"))):
        dc.text((370, 150+j*118), a1, font=F(FB, 30), fill=(90, 110, 130)); dc.text((370, 186+j*118), b1, font=F(FX, 52), fill=(30, 40, 60))
    C = C.transpose(Image.FLIP_LEFT_RIGHT)
    mk = Image.new("L", C.size, 0); ImageDraw.Draw(mk).rounded_rectangle([0, 0, 859, 539], radius=44, fill=255)
    ang = 7*math.sin(t*1.4)*(1-0.6*v); C = C.rotate(ang, expand=True, resample=Image.BICUBIC); mk = mk.rotate(ang, expand=True, resample=Image.BICUBIC)
    y = int(1300-640*a)
    if a > 0.02:
        img.paste(C, (540-C.width//2, y-C.height//2+80), mk); d = ImageDraw.Draw(img)
        for sx in (1,):  # tu mano, por abajo a la derecha
            x = 540+sx*250; yy = y+330
            d.polygon([(x-70, yy+60), (x+80, yy+60), (x+260, H+100), (x+20, H+100)], fill=T(sp.get("camiseta", (150, 200, 60))))
            d.rounded_rectangle([x-95, yy-50, x+95, yy+130], radius=60, fill=T(sp["piel"])); d.rounded_rectangle([x-60, yy-120, x+10, yy+50], radius=34, fill=T(sp["piel_s"]))
    img = zoom(img, 1.02+0.16*v+0.05*k, 0.5, 0.4, dx=math.sin(t*40)*8*max(0, 1-abs(k-q)/0.08))
    return rojo(img, e, k, q, 0.12)

# ======================================================================== escenas: EL METRO P5 (final)
def esc_regalo(e, t, k):
    """Primer plano: tu mano pone el billete en la mano de la pelirroja; al cerrarse, el metro frena de golpe."""
    q = e.get("cuando", 0.5); sp = prota(); pr = _pelirroja()
    a = ease(k/max(0.05, q*0.75)); golpe = max(0, 1-abs(k-q-0.05)/0.08)
    img = _metro_vagon(t, k, frena=ease((k-q)/0.1), vacio=3).filter(ImageFilter.GaussianBlur(8))
    s = 1.75; top = 250
    cuerpo(img, 540+golpe*40, top, s, pr, t=t, mira=(0, 0.7) if k < q else (0, 0), miedo=0.8, cierre=parpadeo(t, 2.3))
    d = ImageDraw.Draw(img)
    # su palma abierta, al final de su brazo
    px, py = 690+golpe*40, 1000
    d.ellipse([px-90, py-34, px+130, py+86], fill=T(pr["piel"]))
    # tu mano con el billete (viene de abajo a la izquierda)
    hx, hy = -60+(px-110)*a, 1500-(1500-py+30)*a
    bx, by = hx+110, hy-10
    d.rounded_rectangle([bx-110, by-58, bx+110, by+58], radius=14, fill=METRO_AM, outline=(200, 150, 20), width=5)
    d.text((bx+14, by), "SOLO IDA", font=F(FX, 38), fill=(120, 60, 0), anchor="mm")
    d.line([(hx-1030, hy+1050), (hx-30, hy+50)], fill=T(sp.get("chaqueta") or sp["camiseta"]), width=130)
    d.ellipse([hx-90, hy-50, hx+60, hy+90], fill=T(sp["piel"]))
    d.rounded_rectangle([hx-10, hy-34, hx+96, hy+6], radius=20, fill=T(sp["piel"]))
    if k > q*0.75:  # sus dedos se cierran sobre el billete
        c = ease((k-q*0.75)/0.1)
        for j in range(4):
            fx = px-40+j*44
            d.rounded_rectangle([fx-20, py+50-110*c, fx+20, py+70], radius=19, fill=T(pr["piel"]), outline=T(pr["piel_s"]), width=3)
    img = zoom(img, 1.04+0.12*ease(k)+0.06*golpe, 0.5, 0.5, dx=math.sin(t*42)*26*golpe+math.sin(t*0.9)*6)
    return rojo(img, e, k)

def _puerta(t, abre, fuera=None, sp=None):
    """La puerta del metro vista desde dentro. fuera(img): dibuja lo que hay en el andén."""
    x0, x1, y0, y1 = 210, 870, 330, 1560
    an = Image.new("RGB", (W, H)); degradado(an, (250, 244, 226), (236, 226, 204), 0, 1300)
    d = ImageDraw.Draw(an)
    for y in range(0, 1300, 64): d.line([(0, y), (W, y)], fill=(222, 214, 192), width=3)
    for x in range(0, W, 64): d.line([(x, 0), (x, 1300)], fill=(222, 214, 192), width=3)
    d.rounded_rectangle([300, 420, 780, 520], radius=22, fill=(50, 160, 100))
    d.text((540, 470), "SALIDA  >", font=F(FX, 58), fill=(255, 255, 255), anchor="mm")
    d.rectangle([0, 1300, W, H], fill=(176, 176, 184)); d.rectangle([0, 1490, W, 1520], fill=METRO_AM)
    brillo(an, 540, 760, 520, (255, 250, 210), 0.35)
    if fuera: fuera(an)
    img = Image.new("RGB", (W, H)); degradado(img, (238, 240, 244), (206, 210, 220), 0, H)
    img.paste(an.crop((x0, y0, x1, y1)), (x0, y0))
    d = ImageDraw.Draw(img); hw = (x1-x0)/2
    for sx in (-1, 1):  # las dos hojas
        hx0 = x0-hw*abre if sx < 0 else 540+hw*abre
        hoja = [hx0, y0, hx0+hw, y1]
        d.rectangle([hoja[0], y0, hoja[2], y0+110], fill=(206, 210, 218)); d.rectangle([hoja[0], 1000, hoja[2], y1], fill=(206, 210, 218))
        for xx in (hoja[0], hoja[2]-50): d.rectangle([xx, y0, xx+50, y1], fill=(206, 210, 218))
        d.rounded_rectangle([hoja[0]+44, y0+104, hoja[2]-44, 1006], radius=26, outline=(160, 166, 178), width=10)
        bx = hoja[2]-9 if sx < 0 else hoja[0]
        d.rectangle([bx, y0, bx+9, y1], fill=(50, 52, 60))
    # pared del vagón a los lados (tapa las hojas abiertas)
    for a_, b_ in ((-20, x0), (x1, W+20)):
        d.rectangle([a_, 0, b_, H], fill=(232, 235, 241))
        d.rectangle([a_, 1100, b_, H], fill=METRO_AZ)
    d.rectangle([0, 0, W, y0], fill=(240, 242, 246)); d.rectangle([0, y1, W, H], fill=(150, 154, 162))
    d.rectangle([0, y1, W, y1+26], fill=METRO_AM)
    d.rounded_rectangle([x0-16, y0-16, x1+16, y1+10], radius=20, outline=(170, 176, 188), width=16)
    on = math.sin(t*10) > 0
    d.ellipse([505, 215, 575, 285], fill=(255, 60, 50) if on else (110, 40, 40))
    if on: brillo(img, 540, 250, 110, (255, 60, 40), 0.4); d = ImageDraw.Draw(img)
    d.rounded_rectangle([250, 60, 830, 170], radius=20, fill=(20, 20, 26))
    d.text((540, 115), "LÍNEA 3", font=F(FX, 60), fill=(255, 150, 40), anchor="mm")
    for x in (120, 960): d.rounded_rectangle([x-11, 0, x+11, H], radius=10, fill=METRO_AM)
    return img

def esc_puerta_sale(e, t, k, quien=None):
    """La pelirroja salta al andén, se gira y te dice adiós; la puerta se cierra en tu cara."""
    sp = quien or _pelirroja()
    ab = ease(k/0.1) if k < 0.5 else 1-ease((k-0.66)/0.1)
    if quien: ab = 1.0
    def fuera(im):
        if k < 0.36 and not quien:
            f = ease((k-0.06)/0.28); s = 1.45-0.5*f; hop = math.sin(min(1, f)*math.pi)*90
            espaldas(im, 540, 700-30*f-hop, s, sp, fase=t*9, anda=1.0)
        else:
            s = 0.95; cuerpo(im, 540, 670-95*s, s, sp, pose="saluda", t=t, mira=(0, 0.1), miedo=0.5 if not quien else 0.3, sonrisa=0.5, cierre=parpadeo(t, 1.9))
            d = ImageDraw.Draw(im)
            if not quien:
                for sx in (-1, 1):  # lágrimas
                    for j in range(2):
                        g = (t*0.9+j*0.5+sx*0.1) % 1.0; x = 540+sx*36; y = 700+g*70
                        d.ellipse([x-7, y-11, x+7, y+11], fill=(90, 170, 240))
    img = _puerta(t, ab, fuera)
    cerr = max(0, 1-abs(k-0.76)/0.04)
    if not quien: espaldas(img, 860+math.sin(t*0.7)*10, 1010, 1.35, _jersey(prota()), anda=0.0)
    img = zoom(img, 1.03+0.16*ease(k), 0.5, 0.42, dx=math.sin(t*44)*14*cerr, dy=math.sin(t*2)*4)
    return rojo(img, e, k)

def _jersey(sp): return dict(sp, camiseta=sp.get("chaqueta") or sp["camiseta"])   # de espaldas se ve la chaqueta

def esc_puerta_tu(e, t, k): return esc_puerta_sale(dict(e), t, 0.5, quien=prota())

def _colado():
    return {"sexo": "hombre", "piel": (246, 214, 190), "piel_s": (216, 178, 152), "pelo": (110, 70, 40), "peinado": "corto",
            "camiseta": (250, 210, 60), "pantalon": (60, 90, 150)}

def esc_puerta_entra(e, t, k):
    """La puerta se abre: un chico con mochila corre hacia el vagón para colarse; a un lado, el revisor."""
    q = e.get("cuando", 0.2); ab = ease((k-q*0.5)/0.1)
    f = ease((k-q*0.5)/0.6); s = 0.55+0.6*f
    def fuera(im):
        feet = 1390+130*f; x = 560+60*math.sin(f*2.4)
        anda = 1.0 if f < 0.98 else 0.0
        cuerpo(im, x, feet-755*s, s, _colado(), fase=t*9, anda=anda, t=t, mira=(math.sin(t*2)*0.6, 0.1), miedo=0.3, cierre=parpadeo(t, 2.7))
        d = ImageDraw.Draw(im); hy = feet-660*s
        for sx in (-1, 1): d.line([(x+sx*44*s, hy+116*s), (x+sx*50*s, hy+310*s)], fill=(220, 70, 70), width=max(3, int(20*s)))
    img = _puerta(t, ab, fuera)
    m = malo(); sube = ease((k-0.55)/0.15)
    cuerpo(img, 200-260*(1-sube), 640, 1.25, m, t=t, mira=(0.8, 0.0), sonrisa=0.85, cierre=parpadeo(t, 3.3))
    espaldas(img, 900+math.sin(t*0.7)*10, 1010, 1.35, _jersey(prota()), anda=0.0)
    img = zoom(img, 1.03+0.13*ease(k), 0.5, 0.45, dx=math.sin(t*1.1)*8)
    return rojo(img, e, k, q, 0.14)

def esc_noticia(e, t, k):
    """Pantalla del vagón con las noticias: foto de la pelirroja; luego 'YA NO FALTA NADIE'."""
    q = e.get("cuando", 0.6); b = ease((k-q)/0.06); golpe = max(0, 1-abs(k-q-0.03)/0.05)
    img = _metro_vagon(t, k, vacio=3).filter(ImageFilter.GaussianBlur(9)); d = ImageDraw.Draw(img)
    for x in (300, 780): d.rectangle([x-14, 0, x+14, 260], fill=(90, 94, 104))
    d.rounded_rectangle([60, 240, 1020, 1200], radius=40, fill=(40, 42, 50))
    d.rectangle([90, 270, 990, 1170], fill=(24, 60, 120))
    for j in range(9):
        x = 90+((j*130+t*60) % 1170)-100
        d.line([(max(90, min(990, x)), 270), (max(90, min(990, x-160)), 1170)], fill=(34, 76, 146), width=10)
    d.rectangle([90, 270, 990, 360], fill=(205, 40, 50)); d.text((130, 315), "ÚLTIMA HORA", font=F(FX, 52), fill=(255, 255, 255), anchor="lm")
    if math.sin(t*6) > -0.3: d.ellipse([930, 297, 966, 333], fill=(255, 255, 255))
    # foto
    foto = Image.new("RGB", (400, 440)); degradado(foto, (190, 226, 240), (150, 196, 220), 0, 440)
    cuerpo(foto, 200, 60, 1.25, _pelirroja(), t=t, mira=(0, 0), miedo=0.2, sonrisa=0.6, cierre=parpadeo(t, 2.5))
    img.paste(foto, (130, 400)); d = ImageDraw.Draw(img); d.rectangle([130, 400, 530, 840], outline=(255, 255, 255), width=10)
    for j, (tx, sz, c) in enumerate((("APARECE", 66, (255, 255, 255)), ("VIVA", 110, (255, 214, 40)), ("tras 3 años", 54, (255, 255, 255)), ("Línea 3", 54, (200, 220, 250)))):
        if k > 0.08+j*0.08: d.text((570, 450+[0, 95, 205, 285][j]), tx, font=F(FX, sz), fill=c, anchor="lm")
    d.rectangle([90, 900, 990, 1080], fill=(255, 255, 255))
    if b <= 0: d.text((540, 990), "DESAPARECIDOS: BUSCANDO…", font=F(FX, 50), fill=(60, 64, 80), anchor="mm")
    else:
        d.rectangle([90, 900, 990, 1080], fill=(205, 40, 50))
        d.text((540, 990), "YA NO FALTA NADIE", font=F(FX, int(60+22*b)), fill=(255, 255, 255), anchor="mm")
    d.rectangle([90, 1100, 990, 1170], fill=(14, 34, 70)); d.text((540, 1135), "08:10 · LÍNEA 3 · EN DIRECTO", font=F(FB, 34), fill=(220, 228, 245), anchor="mm")
    espaldas(img, 540+math.sin(t*0.6)*12, 1500, 1.5, _jersey(prota()), anda=0.0)
    img = zoom(img, 1.0+0.1*ease(k/q)+0.12*b+0.04*golpe, 0.5, 0.45 if b <= 0 else 0.45+0.03*b, dx=math.sin(t*42)*10*golpe)
    return rojo(img, e, k, q, 0.12)

# ======================================================================== escenas: EL GIMNASIO
VIO, VIO_O, CORAL = (122, 92, 214), (92, 66, 176), (255, 120, 80)
PASO = 8.5   # todos corren al MISMO ritmo
def _siete():
    return {"sexo": "mujer", "piel": (240, 205, 180), "piel_s": (210, 172, 148), "pelo": (176, 178, 186), "peinado": "largo",
            "camiseta": (255, 120, 80), "pantalon": (50, 60, 90)}

def _pared_gym(img, t, y1=1010):
    degradado(img, (206, 190, 250), (176, 154, 238), 0, y1)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 120], fill=(240, 236, 252))
    for i in range(4): d.rounded_rectangle([40+i*265, 44, 245+i*265, 76], radius=14, fill=(255, 255, 255))
    for i in range(3):  # ventanales con la ciudad de día
        x0 = 40+i*345
        v = Image.new("RGB", (310, 470)); degradado(v, (110, 190, 245), (206, 236, 252), 0, 470)
        dv = ImageDraw.Draw(v); rg = rnd(40+i)
        nx = (t*14+i*140) % 460-90
        for dx, dy, rr in ((0, 0, 26), (30, -12, 32), (62, 0, 26)): dv.ellipse([nx+dx-rr, 100+dy-rr, nx+dx+rr, 100+dy+rr], fill=(255, 255, 255))
        x = -10
        while x < 310:
            w = rg.randint(50, 90); h = rg.randint(120, 260); c = rg.choice([(240, 196, 150), (236, 160, 130), (160, 190, 220), (250, 220, 170)])
            dv.rectangle([x, 470-h, x+w, 470], fill=c)
            for yy in range(470-h+16, 460, 34):
                for xx in range(x+10, x+w-12, 22): dv.rectangle([xx, yy, xx+10, yy+16], fill=(255, 250, 225))
            x += w+6
        img.paste(v, (x0, 250)); d.rectangle([x0, 250, x0+310, 720], outline=(250, 250, 255), width=12)
    d.rounded_rectangle([190, 140, 890, 232], radius=20, fill=VIO_O)
    d.text((540, 186), "NO PARES NUNCA", font=F(FX, 62), fill=LIMA, anchor="mm")
    d.rectangle([0, y1-24, W, y1], fill=LIMA)

def _suelo_gym(d, y0=1010):
    d.rectangle([0, y0, W, H], fill=(96, 100, 124))
    for j in range(7):
        y = y0+(j/7)**1.6*(H-y0); d.line([(0, y), (W, y)], fill=(86, 90, 112), width=4)
    for i in range(-8, 9): d.line([(540+i*80, y0), (540+i*260, H)], fill=(86, 90, 112), width=4)

def corredor(img, x, pie, s, sp, t, num, mira=(0, 0), sonr=None, miedo=0.1, cierre=0.0, corre=True, vel=1.0):
    """Alguien corriendo en su cinta, de frente. pie = y de los pies."""
    u = lambda v: v*s; d = ImageDraw.Draw(img)
    d.polygon([(x-u(120), pie-u(70)), (x+u(120), pie-u(70)), (x+u(165), pie+u(60)), (x-u(165), pie+u(60))], fill=(44, 46, 58))
    for j in range(5):  # la banda se mueve hacia atrás
        f = ((j/5)+(t*1.9*vel if corre else 0)) % 1.0
        y = pie+u(56)-f*u(120); w = u(148)-f*u(36)
        d.line([(x-w, y), (x+w, y)], fill=(74, 78, 94), width=max(2, int(u(7))))
    for sx in (-1, 1): d.polygon([(x+sx*u(120), pie-u(70)), (x+sx*u(142), pie-u(70)), (x+sx*u(196), pie+u(60)), (x+sx*u(165), pie+u(60))], fill=(232, 234, 242))
    cuerpo(img, x, pie-u(755), s, sp, fase=t*PASO, anda=1.0 if corre else 0.0, pose="corre" if corre else "de_pie", mira=mira, sonrisa=sonr, miedo=miedo, cierre=cierre, t=t)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([x-u(196), pie+u(56), x+u(196), pie+u(112)], radius=int(u(20)), fill=(232, 234, 242))
    for sx in (-1, 1): d.line([(x+sx*u(178), pie+u(80)), (x+sx*u(150), pie-u(330))], fill=(214, 217, 228), width=max(3, int(u(24))))
    d.rounded_rectangle([x-u(172), pie-u(370), x+u(172), pie-u(262)], radius=int(u(26)), fill=(240, 242, 248))
    d.rounded_rectangle([x-u(60), pie-u(356), x+u(60), pie-u(276)], radius=int(u(14)), fill=VIO_O)
    d.text((x, pie-u(316)), str(num), font=F(FX, max(10, int(u(66)))), fill=LIMA, anchor="mm")

def _gym(t, giro=0.0, siete=True, pulseras=True, pide=False):
    img = Image.new("RGB", (W, H)); _pared_gym(img, t); d = ImageDraw.Draw(img); _suelo_gym(d)
    for fila, (xs, pie, s, n0) in enumerate((((140, 407, 673, 940), 1080, 0.56, 1), ((190, 540, 890), 1330, 0.82, 5))):
        for i, x in enumerate(xs):
            n = n0+i; sp = dict(gente(41, n), pulsera=LIMA if pulseras else None)
            if n == 7:
                if not siete: continue
                sp = dict(_siete(), pulsera=LIMA if pulseras else None)
            if giro > 0.5 and pide:  # piden ayuda: cara de susto, no de malos
                corredor(img, x, pie, s, sp, t, n, mira=((540-x)/900, 0.1), miedo=0.55+0.45*abs(math.sin(t*6)), cierre=parpadeo(t, 2.2, n))
            elif giro > 0.5 and n != 7:
                corredor(img, x, pie, s, dict(sp, malo=True), t, n, mira=((540-x)/900, 0.1), sonr=0.4+0.55*giro)
            else:
                asus = n == 7 and giro > 0.5
                corredor(img, x, pie, s, sp, t, n, mira=(0.7*math.sin(t*4), 0.1) if asus else (-0.8, 0), miedo=0.95 if asus else 0.1,
                         cierre=0.0 if n != 7 else parpadeo(t, 1.9))
    return img

def _aro(img, x, y, r, t, i=0):
    """Pulsera suelta que cae girando."""
    a = abs(math.cos(t*7+i)); d = ImageDraw.Draw(img)
    d.ellipse([x-r, y-r*(0.25+0.7*a), x+r, y+r*(0.25+0.7*a)], outline=(120, 170, 20), width=max(4, int(r*0.42)))
    d.ellipse([x-r, y-r*(0.25+0.7*a)-r*0.1, x+r, y+r*(0.25+0.7*a)-r*0.1], outline=LIMA, width=max(3, int(r*0.34)))

def esc_gym(e, t, k):
    if e.get("modo") == "abre":  # dan las ocho, se abren todas las pulseras y todos te miran
        q = e.get("cuando", 0.12); q2 = e.get("giro", 0.5); a = ease((k-q2)/0.05); ab = k > q
        img = _gym(t, giro=a, pulseras=not ab); d = ImageDraw.Draw(img)
        d.rounded_rectangle([330, 250, 750, 420], radius=30, fill=(30, 24, 50), outline=(250, 250, 255), width=10)
        d.text((540, 336), "20:00" if ab else "19:59", font=F(FX, 120), fill=(255, 80, 70) if ab and int(t*3) % 2 == 0 else LIMA, anchor="mm")
        if ab:
            for i, (x, pie, s) in enumerate(((140, 1080, 0.56), (407, 1080, 0.56), (673, 1080, 0.56), (940, 1080, 0.56), (190, 1330, 0.82), (540, 1330, 0.82), (890, 1330, 0.82))):
                f = min(1.0, (k-q)/0.16); y0 = pie-430*s; y = y0+(pie+130*s-y0)*f*f-math.sin(f*math.pi)*90*s
                _aro(img, x+(75+60*f)*s, y, 40*s, t if f < 1 else 0.0, i)
        golpe = max(max(0, 1-abs(k-q-0.02)/0.04), max(0, 1-abs(k-q2-0.03)/0.05))
        return rojo(zoom(img, 1.03+0.2*ease(k)+0.05*golpe, 0.5, 0.40, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*10), e, k, q2, 0.14)
    if e.get("modo") in ("giro", "pide"):
        q = e.get("cuando", 0.3); a = ease((k-q)/0.05); golpe = max(0, 1-abs(k-q-0.03)/0.05)
        img = zoom(_gym(t, giro=a, pide=e["modo"] == "pide"), 1.06+0.2*ease(k)+0.05*golpe, 0.5, 0.42, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*12)
        return rojo(img, e, k, q, 0.14)
    return rojo(zoom(_gym(t), 1.04+0.16*ease(k), 0.3+0.5*ease(k), 0.45, dy=math.sin(t*PASO*2)*3), e, k)

def esc_consola(e, t, k):
    """Tu cinta vista por ti. modo 'para': pulsas STOP y la tuya se para (las demás no). modo 'dias': la pantalla marca DÍAS y llevas la pulsera."""
    dias = e.get("modo") == "dias"; q = e.get("cuando", 0.16); a = ease((k-q)/0.05)
    img = _gym(t, giro=1.0 if dias else 0.0).filter(ImageFilter.GaussianBlur(5 if dias else 2.5))
    img.paste(img.crop((0, 130, W, H)), (0, 0)); d = ImageDraw.Draw(img)
    vib = 0 if (not dias and a > 0.9) else math.sin(t*38)*4
    y = 730+vib
    for sx in (-1, 1): d.line([(540+sx*430, y+200), (540+sx*560, H)], fill=(214, 217, 228), width=70)
    d.rounded_rectangle([50, y, 1030, y+620], radius=70, fill=(240, 242, 248)); d.rounded_rectangle([50, y+560, 1030, y+620], radius=40, fill=(206, 210, 224))
    d.rounded_rectangle([110, y+50, 970, y+300], radius=36, fill=(34, 26, 70))
    if dias:
        d.text((540, y+96), "LLEVAS CORRIENDO", font=F(FX, 46), fill=(200, 190, 240), anchor="mm")
        n = min(4, 1+int(ease(k/max(0.01, q))*3.01))
        d.text((540, y+200), f"{n} DÍAS" if n > 1 else "1 DÍA", font=F(FX, int(130+10*math.sin(t*9))), fill=(255, 90, 80), anchor="mm")
    else:
        v = 8.0*(1-ease((k-q)/0.12))
        d.text((330, y+110), "VELOCIDAD", font=F(FB, 38), fill=(200, 190, 240), anchor="mm")
        d.text((330, y+205), f"{v:.1f}".replace(".", ","), font=F(FX, 120), fill=LIMA if v > 0.05 else (255, 90, 80), anchor="mm")
        d.text((740, y+110), "ESTADO", font=F(FB, 38), fill=(200, 190, 240), anchor="mm")
        d.text((740, y+205), "PARADA" if a > 0.5 else "EN MARCHA", font=F(FX, 64), fill=(255, 90, 80) if a > 0.5 else LIMA, anchor="mm")
    bx, by = 540, y+430; pul = a*10 if not dias else 0
    d.ellipse([bx-110, by-96, bx+110, by+110], fill=(150, 20, 34)); d.ellipse([bx-104, by-104+pul, bx+104, by+92+pul], fill=(230, 46, 58))
    d.text((bx, by-6+pul), "STOP", font=F(FX, 66), fill=(255, 255, 255), anchor="mm")
    # tu mano
    sp = prota(); piel, ps = T(sp["piel"]), T(sp["piel_s"])
    if dias:
        sube = ease(k/0.15); hx, hy = 830, 1330+500*(1-sube)+math.sin(t*9)*6; tx, ty = hx, hy
        d.line([(hx+150, H+260), (hx+20, hy+130)], fill=piel, width=150)
        pxx, pyy = hx+52, hy+250
        g = 0.5+0.5*math.sin(t*10)
        brillo(img, pxx, pyy, 230, LIMA, 0.5*g*ease((k-q)/0.1)); d = ImageDraw.Draw(img)
        d.line([(pxx-92, pyy+22), (pxx+92, pyy-22)], fill=LIMA, width=66); d.line([(pxx-92, pyy+40), (pxx+92, pyy-4)], fill=(120, 170, 20), width=10)
        for j in range(4):
            fx = hx-72+j*46; d.line([(fx, hy+20), (fx-6, hy-110+abs(j-1.5)*18)], fill=piel, width=42); d.ellipse([fx-27, hy-131+abs(j-1.5)*18, fx+15, hy-89+abs(j-1.5)*18], fill=piel)
        d.rounded_rectangle([hx-96, hy-10, hx+92, hy+150], radius=60, fill=piel); d.line([(hx-80, hy+90), (hx-140, hy+10)], fill=piel, width=44); d.ellipse([hx-162, hy-12, hx-118, hy+32], fill=piel)
    else:
        ida = ease(k/q) if k < q else 1-0.45*ease((k-q-0.12)/0.2)
        tx, ty = bx+26+260*(1-ida), by+10+560*(1-ida)+pul
        d.line([(tx+360, ty+760), (tx+120, ty+250)], fill=piel, width=150)
        d.rounded_rectangle([tx+6, ty+130, tx+210, ty+320], radius=70, fill=piel)
        for j in range(3): d.ellipse([tx+60+j*46, ty+118+j*14, tx+116+j*46, ty+186+j*14], fill=ps)
        d.line([(tx+46, ty+190), (tx, ty)], fill=piel, width=56); d.ellipse([tx-28, ty-28, tx+28, ty+28], fill=piel)
        d.ellipse([tx-16, ty-22, tx+14, ty+6], fill=(250, 226, 214))
    golpe = max(0, 1-abs(k-q-0.02)/0.05)
    img = zoom(img, 1.02+0.12*ease(k)+0.04*golpe, 0.5, 0.5, dx=math.sin(t*42)*9*golpe)
    return rojo(img, e, k, q, 0.14)

def esc_pulsera(e, t, k):
    """La entrada: pulseras gratis. Todos se la ponen; tú te la guardas en el bolsillo."""
    img = Image.new("RGB", (W, H)); _pared_gym(img, t, 1080); d = ImageDraw.Draw(img); _suelo_gym(d, 1080)
    for i, x0 in enumerate((1180, 1480)):  # otros que ya la llevan pasan por detrás
        x = x0-((t*110) % 1500); s2 = 0.72
        cuerpo(img, x, 1190-755*s2, s2, dict(gente(41, i+2), pulsera=LIMA), fase=t*7+i, anda=1.0, mira=(-0.6, 0), miedo=0.0, t=t, cierre=parpadeo(t, 2.9, i))
    s = 0.95; cuerpo(img, 250, 1330-755*s, s, malo(), t=t, mira=(0.8, 0.1), sonrisa=0.6, cierre=parpadeo(t, 3.1)); d = ImageDraw.Draw(img)
    d.rounded_rectangle([-30, 960, 520, 1420], radius=30, fill=VIO); d.rounded_rectangle([-40, 925, 540, 985], radius=24, fill=(250, 250, 255))
    d.rounded_rectangle([30, 1040, 490, 1220], radius=22, fill=(255, 255, 255))
    d.text((260, 1095), "PULSERA GRATIS", font=F(FX, 46), fill=VIO_O, anchor="mm"); d.text((260, 1165), "Póntela al entrar", font=F(FB, 42), fill=(230, 70, 70), anchor="mm")
    d.chord([330, 800, 510, 990], 0, 180, fill=(200, 225, 240))
    for j in range(5): d.ellipse([336+j*30, 856-abs(j-2)*-8, 386+j*30, 900-abs(j-2)*-8], outline=LIMA, width=12)
    g = ease((k-0.55)/0.25); s = 1.25
    if e.get("siete"):
        s7 = 1.12; cuerpo(img, 560, 1620-755*s7, s7, _siete(), t=t, mira=(0.9, 0.1), miedo=0.0, sonrisa=0.4+0.55*ease((k-0.5)/0.2), cierre=parpadeo(t, 2.8))
    cuerpo(img, 780, 1640-755*s, s, dict(prota(), guarda=g), pose="bolsillo", t=t, mira=(0.5, 0.6) if k > 0.3 else (-0.8, 0), miedo=0.15, cierre=parpadeo(t, 2.4))
    return rojo(zoom(img, 1.02+0.16*ease(k), 0.4+0.5*ease(k), 0.5, dy=math.sin(t*1.1)*6), e, k)

def esc_monitora(e, t, k):
    img = _gym(t).filter(ImageFilter.GaussianBlur(7))
    s = 1.0+0.5*ease(k/0.7); anda = 1.0 if k < 0.7 else 0.0
    cuerpo(img, 540, 1710-755*s, s, dict(malo(), pulsera=None), fase=t*6.5, anda=anda, mira=(0, 0.15), sonrisa=0.25+0.7*ease((k-0.35)/0.2), cierre=parpadeo(t, 3.2), t=t)
    if e.get("modo") == "caja":  # trae una caja con pulseras nuevas
        u = lambda v: v*s
        hy = 1710-660*s-abs(math.sin(t*6.5))*u(10)*anda; d = ImageDraw.Draw(img); y = hy+u(215)
        for j in range(9): _aro(img, 540+u((j-4)*29), y-u(4+14*(j % 3))+math.sin(t*6.5+j)*u(3), u(30), j*0.21, j)
        d = ImageDraw.Draw(img); d.rounded_rectangle([540-u(160), y, 540+u(160), y+u(150)], radius=int(u(16)), fill=VIO); d.rounded_rectangle([540-u(172), y-u(6), 540+u(172), y+u(30)], radius=int(u(12)), fill=VIO_O)
        d.text((540, y+u(92)), "20:00", font=F(FX, int(u(62))), fill=LIMA, anchor="mm")
        for sx in (-1, 1):
            d.line([(540+sx*u(104), hy+u(150)), (540+sx*u(168), y+u(80))], fill=T(malo()["chaqueta"]), width=int(u(40))); d.ellipse([540+sx*u(162)-u(26), y+u(56), 540+sx*u(162)+u(26), y+u(108)], fill=T(malo()["piel"]))
    if e.get("modo") == "brazo": return _brazo(e, t, k)
    return rojo(zoom(img, 1.0+0.22*ease((k-0.35)/0.55), 0.5, 0.33), e, k, 0.5)

def _brazo(e, t, k):
    """La monitora se sube la manga: el brazo lleno de pulseras que laten."""
    img = _gym(t).filter(ImageFilter.GaussianBlur(7)); m = malo(); s = 1.75; q = e.get("cuando", 0.22); sube = ease((k-q*0.4)/q)
    cuerpo(img, 400, 1900-755*s, s, dict(m, pulsera=None, mano=(780, 1330), lado=1), pose="mano", t=t, mira=(0.6*(1-ease((k-0.45)/0.1)), 0.1), sonrisa=0.3+0.65*ease((k-0.4)/0.2), cierre=parpadeo(t, 3.2))
    d = ImageDraw.Draw(img); piel = T(m["piel"]); ch = T(m["chaqueta"])
    cx, cy = 780, 1330; hx, hy = 850+math.sin(t*1.7)*8, 560+math.sin(t*2.1)*8  # codo y mano
    d.line([(560, 960), (cx, cy)], fill=ch, width=130); d.ellipse([cx-66, cy-66, cx+66, cy+66], fill=ch)
    d.line([(cx, cy), (hx, hy)], fill=piel, width=104)
    for j in range(4):
        a = -0.45+j*0.27; d.line([(hx, hy-20), (hx+math.sin(a)*130, hy-20-math.cos(a)*130)], fill=piel, width=38); ex, ey = hx+math.sin(a)*130, hy-20-math.cos(a)*130; d.ellipse([ex-19, ey-19, ex+19, ey+19], fill=piel)
    d.line([(hx-20, hy+30), (hx-110, hy-40)], fill=piel, width=40); d.ellipse([hx-130, hy-60, hx-90, hy-20], fill=piel)
    d.ellipse([hx-72, hy-70, hx+72, hy+74], fill=piel)
    P = lambda f: (hx+(cx-hx)*f, hy+(cy-hy)*f)
    for j in range(8):  # de la muñeca al codo
        f = 0.17+j*0.082
        if f > 0.12+0.75*sube: continue
        x, y = P(f); la = max(0, math.sin(t*7-j*0.9)); w = 62+10*la
        if "apaga" in e and k > e["apaga"]+j*0.05:
            d.line([(x-62, y-4), (x+62, y+8)], fill=(70, 72, 80), width=40); d.line([(x-62, y-9), (x+62, y+3)], fill=(110, 112, 120), width=32); continue
        if la > 0.5: brillo(img, x, y, 95, LIMA, 0.28*la); d = ImageDraw.Draw(img)
        d.line([(x-w, y-4), (x+w, y+8)], fill=(120, 170, 20), width=40); d.line([(x-w, y-9), (x+w, y+3)], fill=LIMA, width=32)
        d.text((x, y-3), "♥", font=F("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", int(28+8*la)), fill=(220, 40, 70), anchor="mm")
    a_, b_ = P(0.14+0.72*sube), P(1.0)
    d.line([a_, b_], fill=ch, width=134); d.ellipse([a_[0]-68, a_[1]-30, a_[0]+68, a_[1]+30], fill=tuple(int(c*0.8) for c in ch))
    return rojo(zoom(img, 1.0+0.16*ease(k), 0.5+0.2*ease(k/0.5)-0.25*ease((k-0.55)/0.3), 0.36), e, k, 0.5)

def _palanca(t, baja=0.0, nota=1.0):
    """Hueco detrás del espejo: cuadro eléctrico con la palanca general."""
    img = Image.new("RGB", (W, H)); degradado(img, (206, 190, 250), (170, 146, 236), 0, H); d = ImageDraw.Draw(img)
    d.rectangle([70, 190, 1010, 1500], fill=(58, 48, 92)); d.rectangle([100, 220, 980, 1470], fill=(84, 72, 126))
    for j in range(5): d.line([(100, 300+j*260), (980, 260+j*260)], fill=(70, 60, 108), width=8)
    d.rounded_rectangle([200, 290, 640, 1230], radius=34, fill=(236, 200, 60)); d.rounded_rectangle([232, 322, 608, 1198], radius=24, fill=(250, 226, 110))
    d.rounded_rectangle([250, 340, 590, 440], radius=16, fill=(40, 34, 60)); d.text((420, 390), "CINTAS 1-8", font=F(FX, 50), fill=LIMA, anchor="mm")
    d.rounded_rectangle([385, 500, 455, 1060], radius=34, fill=(60, 54, 80))
    y = 560+440*baja+math.sin(t*9)*3; col = (230, 46, 58)
    d.line([(420, 780), (420, y)], fill=(170, 176, 190), width=44); d.rounded_rectangle([290, y-44, 550, y+44], radius=42, fill=(160, 20, 34)); d.rounded_rectangle([290, y-52, 550, y+30], radius=40, fill=col)
    on = baja < 0.5; lx = (90, 220, 110) if on else (255, 70, 60)
    brillo(img, 420, 1130, 100, lx, 0.5+0.3*math.sin(t*8)); d = ImageDraw.Draw(img); d.ellipse([388, 1098, 452, 1162], fill=lx)
    if nota > 0:  # nota con tu letra
        n = Image.new("RGBA", (400, 470), (0, 0, 0, 0)); nd = ImageDraw.Draw(n); nd.rectangle([0, 0, 399, 469], fill=(255, 250, 200, 255)); nd.rectangle([0, 0, 399, 52], fill=(250, 232, 140, 255))
        f = F(FB, 50)
        for j, l in enumerate(("Ya la", "bajaste", "una vez.", "No lo", "repitas.")): nd.text((36, 72+j*76), l, font=f, fill=(30, 50, 140, 255)); nd.line([(24, 132+j*76), (376, 132+j*76)], fill=(200, 210, 230, 255), width=3)
        n = n.resize((340, 400), Image.LANCZOS).rotate(-5+1.5*math.sin(t*2), expand=True, resample=Image.BICUBIC); img.paste(n, (580, int(590+40*(1-nota))), n)
    return img

def _marco_roto(img, f, t):
    """Espejo que se rompe: f 0 entero, 1 ya no queda."""
    if f >= 1: return
    sp = prota(); esp = Image.new("RGB", (W, H)); degradado(esp, (200, 236, 250), (160, 206, 236), 0, H)
    cuerpo(esp, 540, 560, 1.35, sp, t=t, miedo=0.9, pose="corre", fase=t*PASO, anda=1.0, cierre=0.0)
    ed = ImageDraw.Draw(esp)
    for j in range(3): ed.line([(150+j*300, 1480), (500+j*300, 200)], fill=(224, 246, 255), width=26)
    c = (560, 800); rg = rnd(12); n = 14
    ang = [j*2*math.pi/n+rg.uniform(-0.12, 0.12) for j in range(n)]
    for j in range(n):
        a0, a1 = ang[j], ang[(j+1) % n]+(2*math.pi if j == n-1 else 0); am = (a0+a1)/2; R = 1500
        m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).polygon([c, (c[0]+math.cos(a0)*R, c[1]+math.sin(a0)*R), (c[0]+math.cos(a1)*R, c[1]+math.sin(a1)*R)], fill=255)
        caja = Image.new("L", (W, H), 0); ImageDraw.Draw(caja).rectangle([100, 220, 980, 1470], fill=255)
        m = Image.composite(m, Image.new("L", (W, H), 0), caja)
        dx = int(math.cos(am)*900*f); dy = int(math.sin(am)*500*f+1700*f*f)
        img.paste(esp, (dx, dy), m)
        if f > 0: ImageDraw.Draw(img).line([(c[0]+dx, c[1]+dy), (c[0]+dx+math.cos(a0)*420, c[1]+dy+math.sin(a0)*420)], fill=(255, 255, 255), width=6)

def esc_palanca(e, t, k):
    """Rompes el espejo: detrás están la palanca y una nota con tu letra."""
    q = e.get("cuando", 0.2); qn = e.get("nota", 0.5); img = _palanca(t, nota=1.0)
    _marco_roto(img, max(0.0, (k-q)/0.16), t); d = ImageDraw.Draw(img); d.rectangle([70, 190, 1010, 1500], outline=(250, 250, 255), width=34)
    if k < q:  # tu puño viene hacia el espejo
        sp = prota(); piel = T(sp["piel"]); f = ease(k/q)**2; x, y = 900-340*f, 1720-900*f
        d.line([(x+330, y+700), (x+30, y+60)], fill=piel, width=170); d.rounded_rectangle([x-110, y-100, x+110, y+100], radius=66, fill=piel)
        for j in range(4): d.rounded_rectangle([x-108+j*54, y-112, x-60+j*54, y-10], radius=22, fill=T(sp["piel_s"]))
    z = ease((k-qn)/0.14); golpe = max(0, 1-abs(k-q-0.02)/0.06)
    return rojo(zoom(img, 1.03+0.05*ease(k)+0.5*z+0.04*golpe, 0.5+0.42*z, 0.45-0.03*z, dx=math.sin(t*42)*14*golpe, dy=math.sin(t*1.3)*6), e, k, qn, 0.14)

def esc_palanca_baja(e, t, k):
    """Tu mano baja la palanca (opción A)."""
    b = 0.42+0.38*math.sin(t*2.2)
    if "cuando" in e: b = 0.04+0.92*ease(k/e["cuando"])
    img = _palanca(t, baja=b, nota=0.0); d = ImageDraw.Draw(img); sp = prota(); piel, ps = T(sp["piel"]), T(sp["piel_s"]); y = 560+440*b
    d.line([(1300, y+1090), (600, y+30)], fill=piel, width=150); d.rounded_rectangle([400, y-80, 660, y+110], radius=70, fill=piel)
    for j in range(4): d.rounded_rectangle([372, y-76+j*42, 520, y-40+j*42], radius=18, fill=ps if j % 2 else piel, outline=ps, width=4)
    if "cuando" in e:
        golpe = max(0, 1-abs(k-e["cuando"]-0.02)/0.05)
        return rojo(zoom(img, 1.2+0.05*golpe, 0.4, 0.0, dx=math.sin(t*42)*9*golpe), e, k, e["cuando"], 0.12)
    return zoom(img, 1.2, 0.4, 0.0)

def esc_monitor_tu(e, t, k):
    """Tú con la chaqueta de la monitora y una pulsera en la mano; los demás siguen corriendo (opción B)."""
    img = _gym(t).filter(ImageFilter.GaussianBlur(4)); s = 1.3; hx, hy = 800, 700+math.sin(t*4)*10
    cuerpo(img, 500, 1600-755*s, s, dict(prota(), chaqueta=malo()["chaqueta"], camiseta=(250, 250, 250), mano=(hx, hy), lado=1), t=t, pose="mano", mira=(0.5, 0.1), miedo=0.25, cierre=parpadeo(t, 2.6))
    brillo(img, hx, hy-60, 130, LIMA, 0.4); ImageDraw.Draw(img).ellipse([hx-58, hy-120, hx+58, hy-6], outline=LIMA, width=20)
    return zoom(img, 1.04, 0.5, 0.45)

def esc_mano7(e, t, k):
    """Tú y la cinta 7 corréis de la mano. Su pantalla: 0 pulsaciones. modo 'pulsera': le pones la última pulsera."""
    late = e.get("modo") == "late"; pone = e.get("modo") == "pulsera" or late
    q = e.get("cuando", 0.62); rev = ease((k-q)/0.06) if late else 1.0 if pone else ease((k-q)/0.06)
    img = _gym(t, siete=False).filter(ImageFilter.GaussianBlur(7)); s = 1.2; pie = 1440
    une = ease(k/0.28) if not pone else 1.0
    mx, my = 540+math.sin(t*PASO)*8, 905+abs(math.sin(t*PASO))*-16
    for x, sp, lado, ph in ((262, prota(), 1, 0.0), (818, _siete(), -1, 0.0)):
        hx = mx-lado*(22+150*(1-une)); hy = my+60*(1-une)
        yo = lado == 1
        cuerpo(img, x, pie-755*s, s, dict(sp, mano=(hx, hy), lado=lado, pulsera=None if pone else LIMA), fase=t*PASO, anda=1.0, pose="mano",
               mira=(0.8*lado, 0.25 if yo else 0.1), miedo=(0.35+0.6*rev) if yo else 0.25, sonrisa=None, cierre=parpadeo(t, 2.3 if yo else 3.4), t=t)
    if pone:
        brillo(img, 600, my, 210, LIMA, 0.45+0.2*math.sin(t*8)); d = ImageDraw.Draw(img)
        d.line([(606, my-38), (622, my+34)], fill=(120, 170, 20), width=40); d.line([(602, my-38), (618, my+34)], fill=LIMA, width=30)
    d = ImageDraw.Draw(img)
    for x, num, vivo in ((262, "8", not (late and k > q)), (818, "7", late and k > q-0.2)):  # consolas con las pulsaciones
        d.rounded_rectangle([x-236, 1085, x+236, 1300], radius=44, fill=(240, 242, 248)); d.rounded_rectangle([x-208, 1108, x+208, 1276], radius=28, fill=(34, 26, 70))
        pts = []
        for j in range(60):
            f = ((j/60)*2.2-t*1.6) % 1.0
            h = 0 if not vivo else (46 if 0.45 < f < 0.5 else -26 if 0.5 <= f < 0.55 else 0)
            pts.append((x-190+j*3.1, 1192-h))
        col = LIMA if vivo else (255, 80, 70)
        d.line(pts, fill=col, width=7, joint="curve")
        if vivo: txt = str((148 if num == "8" else 72)+int(2*math.sin(t*2)))
        else: txt = "0" if rev > 0.4 or late else "--"
        z = 1+(0.12*abs(math.sin(t*6)) if not vivo and rev > 0.4 else 0)
        d.text((x+112, 1178), txt, font=F(FX, int(84*z)), fill=col, anchor="mm"); d.text((x+112, 1246), "PULSO", font=F(FB, 32), fill=(200, 190, 240), anchor="mm")
    golpe = max(0, 1-abs(k-q-0.02)/0.05) if late or not pone else 0
    if late: return rojo(zoom(img, 1.0+0.06*ease(k)+0.22*ease((k-q)/0.15), 0.5-0.35*ease((k-q)/0.15), 0.62, dx=math.sin(t*42)*9*golpe, dy=math.sin(t*PASO*2)*3), e, k, q, 0.14)
    return rojo(zoom(img, 1.0+0.06*ease(k)+0.22*(0 if pone else ease((k-q)/0.2)), 0.5+(0.0 if pone else 0.2*ease((k-q)/0.2)), 0.5, dx=math.sin(t*42)*9*golpe, dy=math.sin(t*PASO*2)*3), e, k, q)

def esc_pulsera_siete(e, t, k): return esc_mano7(dict(e, modo="pulsera"), t, k)

def esc_pulsera_yo(e, t, k):
    """Tú con la última pulsera puesta, corriendo (imagen de la opción A)."""
    img = _gym(t).filter(ImageFilter.GaussianBlur(6)); s = 1.35
    hx, hy = 790, 560+math.sin(t*6)*10; brillo(img, hx-10, hy+50, 240, LIMA, 0.5)
    cuerpo(img, 500, 1640-755*s, s, dict(prota(), mano=(hx, hy), lado=1, pulsera=LIMA), fase=t*PASO, anda=1.0, pose="mano", mira=(0.8, -0.3), miedo=0.5, cierre=parpadeo(t, 2.4), t=t)
    return zoom(img, 1.04, 0.5, 0.45)

def esc_marcos(e, t, k):
    """La pared de socios: la foto de la 7 con lazo negro y, al lado, un marco con tu cara."""
    img = Image.new("RGB", (W, H)); degradado(img, (206, 190, 250), (170, 146, 236), 0, H); d = ImageDraw.Draw(img)
    q = e.get("cuando", 0.66); p = ease((k-q+0.06)/0.14)
    for j in range(8): d.rectangle([j*150-40, 0, j*150+20, H], fill=(196, 178, 246))
    d.rounded_rectangle([140, 200, 940, 310], radius=24, fill=VIO_O); d.text((540, 256), "SOCIOS PARA SIEMPRE", font=F(FX, 60), fill=LIMA, anchor="mm")
    ver = ease((k-q)/0.05)
    for i, (x, sp, l1, l2) in enumerate(((290, _siete(), "CINTA 7", "Martes"), (790, prota(), "CINTA 8", "Hoy"))):
        x0, x1, y0, y1 = x-215, x+215, 370, 890
        d.rounded_rectangle([x0+14, y0+18, x1+14, y1+18], radius=20, fill=(140, 118, 206)); d.rounded_rectangle([x0, y0, x1, y1], radius=20, fill=(214, 164, 70)); d.rectangle([x0+28, y0+28, x1-28, y1-28], fill=(176, 226, 250))
        foto = Image.new("RGB", (x1-x0-56, y1-y0-56), (176, 226, 250)); fd = ImageDraw.Draw(foto); cx = foto.width/2
        if i == 0 or ver > 0.02:
            fd.rounded_rectangle([cx-165, 350, cx+165, 640], radius=90, fill=T(sp["camiseta"]))
            fd.rounded_rectangle([cx-40, 300, cx+40, 390], radius=20, fill=T(sp["piel_s"]))
            cara(foto, cx, 225, 118, sp, t=t, miedo=0.15 if i == 0 else 0.95, mira=(0, 0) if i == 0 else (0.5*math.sin(t*3), 0), cierre=0.0 if i == 0 else parpadeo(t, 2.0))
            fd = ImageDraw.Draw(foto)
            if i == 1 and ver < 1: foto = Image.blend(Image.new("RGB", foto.size, (255, 255, 255)), foto, ver)
            if i == 0: fd.line([(foto.width-150, foto.height+10), (foto.width+10, foto.height-150)], fill=(20, 20, 26), width=56)
        else: fd.text((cx, foto.height/2), "?", font=F(FX, 220), fill=(120, 180, 220), anchor="mm")
        img.paste(foto, (x0+28, y0+28)); d = ImageDraw.Draw(img)
        if i == 0:  # lazo
            bx, by = x1-40, y0+30
            for sx in (-1, 1): d.polygon([(bx, by), (bx+sx*74, by-44), (bx+sx*74, by+44)], fill=(20, 20, 26)); d.polygon([(bx, by), (bx+sx*20, by+120), (bx+sx*62, by+106)], fill=(20, 20, 26))
            d.ellipse([bx-22, by-22, bx+22, by+22], fill=(50, 50, 60))
        d.rounded_rectangle([x-150, 920, x+150, 1060], radius=20, fill=(250, 250, 255)); d.text((x, 965), l1, font=F(FX, 50), fill=VIO_O, anchor="mm"); d.text((x, 1022), l2, font=F(FB, 42), fill=(210, 60, 60), anchor="mm")
    golpe = max(0, 1-abs(k-q-0.02)/0.05)
    img = zoom(img, 1.28+0.1*ease(k)+0.06*golpe, 0.12+0.76*p, 0.34, dx=math.sin(t*42)*9*golpe, dy=math.sin(t*1.3)*6)
    return rojo(img, e, k, q, 0.14)

def esc_salta(e, t, k):
    """Tú saltas de la cinta hacia la salida."""
    img = Image.new("RGB", (W, H)); _pared_gym(img, t); d = ImageDraw.Draw(img); _suelo_gym(d)
    d.rounded_rectangle([640, 560, 1000, 1150], radius=20, fill=(236, 250, 255), outline=(60, 170, 100), width=18)
    d.rounded_rectangle([690, 640, 950, 725], radius=16, fill=(60, 170, 100)); d.text((820, 682), "SALIDA", font=F(FX, 54), fill=(255, 255, 255), anchor="mm")
    corredor(img, 200, 1300, 0.85, dict(gente(41, 6), pulsera=LIMA, malo=True), t, 6, mira=(1, 0), sonr=0.9)
    sp = dict(prota(), pulsera=LIMA); sal = abs(math.sin(t*4))*70
    cuerpo(img, 570+40*math.sin(t*2), 560-sal, 0.95, sp, fase=t*12, anda=1.0, pose="corre", mira=(1, 0), miedo=0.9, t=t)
    return zoom(img, 1.05, 0.5, 0.45)

# ---- gimnasio P4 (FINAL): bajas la palanca, se bajan todos, reinicio
def esc_bajan(e, t, k):
    """Las cintas paradas: todos se bajan y se van hacia la salida; pulseras en el suelo; la cinta 7 te dice adiós."""
    img = Image.new("RGB", (W, H)); _pared_gym(img, t); d = ImageDraw.Draw(img); _suelo_gym(d)
    ab = ease(k/0.3)
    d.rounded_rectangle([760, 520, 1060, 1020], radius=20, fill=(255, 252, 230), outline=(60, 170, 100), width=16)
    brillo(img, 910, 780, 260, (255, 250, 200), 0.5*ab); d = ImageDraw.Draw(img)
    d.rounded_rectangle([790, 560, 1030, 640], radius=16, fill=(60, 170, 100)); d.text((910, 600), "SALIDA", font=F(FX, 50), fill=(255, 255, 255), anchor="mm")
    for i, x in enumerate((140, 407, 673)):  # cintas de atrás, paradas y vacías poco a poco
        if k < 0.25+i*0.12: corredor(img, x, 1080, 0.56, gente(41, i+1), t, i+1, mira=(0.8, 0), sonr=0.7, miedo=0.0, corre=False)
        else:
            f = min(1.0, (k-0.25-i*0.12)/0.4); cuerpo(img, x+(830-x)*f, 1080-755*0.56, 0.56, gente(41, i+1), fase=t*7+i, anda=1.0 if f < 1 else 0.0, mira=(1, 0), miedo=0.0, sonrisa=0.8, t=t)
    for i, (x, y) in enumerate(((200, 1240), (330, 1300), (720, 1270), (880, 1340), (470, 1380), (610, 1230))):
        _aro(img, x, y, 34, 0.0, i)
    s = 1.05; ch = _siete(); cuerpo(img, 520, 1620-755*s, s, ch, t=t, pose="saluda" if k > 0.35 else "de_pie", mira=(0, 0.1), miedo=0.0, sonrisa=0.95, cierre=parpadeo(t, 2.7))
    return zoom(img, 1.03+0.14*ease(k), 0.5, 0.5, dy=math.sin(t*1.1)*5)

def esc_reinicio(e, t, k):
    """Tu pantalla se enciende sola: REINICIO Nº 2. Y se apagan las luces."""
    q = e.get("cuando", 0.25); a = ease((k-q)/0.05); apaga = ease((k-0.72)/0.12)
    img = _gym(t, pulseras=False).filter(ImageFilter.GaussianBlur(6)); d = ImageDraw.Draw(img)
    d.rounded_rectangle([80, 520, 1000, 1180], radius=50, fill=(240, 242, 248))
    d.rounded_rectangle([130, 570, 950, 1130], radius=36, fill=(34, 26, 70))
    if k > q:
        on = int(t*3) % 2 == 0
        d.text((540, 700), "REINICIO", font=F(FX, 120), fill=(255, 90, 80) if on else LIMA, anchor="mm")
        d.text((540, 860), "Nº 2", font=F(FX, int(170+12*math.sin(t*8))), fill=(255, 255, 255), anchor="mm")
        d.text((540, 1020), "Bienvenido de nuevo", font=F(FB, 52), fill=(200, 190, 240), anchor="mm")
    else:
        d.text((540, 720), "TU CORAZÓN", font=F(FX, 70), fill=(200, 190, 240), anchor="mm")
        d.text((540, 900), "0", font=F(FX, 220), fill=(255, 90, 80), anchor="mm")
    golpe = max(0, 1-abs(k-q-0.02)/0.05)
    img = zoom(img, 1.02+0.14*ease(k)+0.05*golpe, 0.5, 0.5, dx=math.sin(t*42)*9*golpe)
    if apaga > 0: img = Image.blend(img, Image.new("RGB", (W, H), (0, 0, 0)), 0.92*apaga)
    return rojo(img, e, k, q, 0.14)

# ======================================================================== escenas: LA SALA DE ESPERA
MENTA, MENTA_O, NARA = (190, 238, 222), (70, 178, 156), (250, 138, 62)

def _puerta_consulta(img, d, t, abre=0.0, x0=400, x1=680, y0=440, y1=1010):
    d.rectangle([x0-22, y0-22, x1+22, y1], fill=(250, 252, 250))
    v = Image.new("RGB", (x1-x0, y1-y0)); degradado(v, (34, 60, 74), (14, 26, 38), 0, y1-y0)
    dv = ImageDraw.Draw(v); cx = (x1-x0)/2  # pasillo que se pierde
    for j in range(5):
        q = ((j/5+t*0.05) % 1.0)**1.5; w = cx*(0.15+0.85*q); h = (y1-y0)*0.5
        dv.rectangle([cx-w, h-h*(0.15+0.85*q), cx+w, h+h*(0.15+0.85*q)], outline=(60, 110, 120), width=3)
    img.paste(v, (x0, y0)); d = ImageDraw.Draw(img)
    if abre < 0.98:
        xa = x0+(x1-x0)*(1-0.82*abre); sk = 34*abre
        d.polygon([(x0, y0), (xa, y0-sk), (xa, y1+sk), (x0, y1)], fill=MENTA_O, outline=(44, 140, 120))
        if abre < 0.5:
            d.rounded_rectangle([x0+40, y0+70, xa-40, y0+150], radius=12, fill=(255, 255, 255))
            if abre < 0.05: d.text(((x0+xa)/2, y0+110), "CONSULTA", font=F(FX, 34), fill=MENTA_O, anchor="mm")
        d.ellipse([xa-50, y0+300, xa-20, y0+330], fill=(250, 220, 110))

def _pared_sala(img, t, turno="23", abre=0.0, y1=1010, puerta=True):
    degradado(img, (214, 248, 236), MENTA, 0, y1); d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 96], fill=(246, 252, 250))
    for x in (90, 620): d.rounded_rectangle([x, 34, x+370, 66], radius=14, fill=(255, 255, 255))
    d.rectangle([0, 800, W, y1], fill=(150, 220, 200)); d.rectangle([0, 792, W, 806], fill=(250, 252, 250))
    # ventana de día
    v = Image.new("RGB", (270, 330)); degradado(v, (110, 196, 248), (212, 240, 252), 0, 330); dv = ImageDraw.Draw(v)
    nx = (t*16) % 420-90
    for dx, dy, rr in ((0, 0, 24), (28, -12, 30), (60, 0, 24)): dv.ellipse([nx+dx-rr, 90+dy-rr, nx+dx+rr, 90+dy+rr], fill=(255, 255, 255))
    b = math.sin(t*1.3)*8
    dv.rectangle([176, 220, 196, 330], fill=(130, 90, 60)); dv.ellipse([110+b, 110, 260+b, 260], fill=(90, 190, 100)); dv.ellipse([150+b, 90, 236+b, 190], fill=(120, 210, 120))
    img.paste(v, (50, 300)); d.rectangle([50, 300, 320, 630], outline=(255, 255, 255), width=14); d.line([(185, 300), (185, 630)], fill=(255, 255, 255), width=10)
    # reloj
    d.ellipse([790, 290, 990, 490], fill=(255, 255, 255), outline=(60, 80, 90), width=12)
    for a, l, w in ((t*1.0, 70, 6), (-math.pi/2+0.6, 48, 12), (math.pi/2, 62, 10)): d.line([(890, 390), (890+math.cos(a)*l, 390+math.sin(a)*l)], fill=(230, 70, 60) if w == 6 else (40, 54, 64), width=w)
    d.rounded_rectangle([760, 540, 1020, 700], radius=16, fill=(255, 255, 255)); d.text((890, 590), "ESPERE", font=F(FX, 46), fill=MENTA_O, anchor="mm"); d.text((890, 648), "SU TURNO", font=F(FX, 40), fill=MENTA_O, anchor="mm")
    # marcador
    d.rounded_rectangle([330, 150, 750, 380], radius=28, fill=(30, 36, 48))
    d.text((540, 196), "TURNO", font=F(FX, 42), fill=(210, 226, 226), anchor="mm")
    tf = 130 if len(turno) < 4 else 100
    if math.sin(t*4) > -0.93: d.text((540, 292), turno, font=F(FX, tf), fill=(255, 96, 70), anchor="mm")
    if puerta: _puerta_consulta(img, d, t, abre)

def _suelo_sala(d, y0=1010):
    d.rectangle([0, y0, W, H], fill=(244, 234, 214))
    for j in range(8):
        y = y0+(j/8)**1.6*(H-y0); d.line([(0, y), (W, y)], fill=(226, 212, 188), width=4)
    for i in range(-8, 9): d.line([(540+i*80, y0), (540+i*260, H)], fill=(226, 212, 188), width=4)

def _silla(d, x, y, s):
    u = lambda v: v*s
    for sx in (-1, 1): d.line([(x+sx*u(84), y+u(40)), (x+sx*u(96), y+u(250))], fill=(150, 160, 170), width=max(3, int(u(14))))
    d.rounded_rectangle([x-u(112), y-u(270), x+u(112), y+u(20)], radius=int(u(34)), fill=(226, 112, 40))
    d.rounded_rectangle([x-u(122), y-u(10), x+u(122), y+u(70)], radius=int(u(28)), fill=NARA)

def papelito(img, x, y, w, l1, l2=None, ang=0.0, mano=False):
    """Un papelito de turno de ancho w, girado ang grados. mano=True: escrito a mano (por detrás)."""
    h = int(w*0.82); n = int(w*1.6)
    def dib(p):
        d = ImageDraw.Draw(p); x0, y0 = (n-w)/2, (n-h)/2
        d.rectangle([x0, y0, x0+w, y0+h], fill=(255, 252, 236) if not mano else (250, 240, 214))
        for j in range(9): d.polygon([(x0+j*w/9, y0), (x0+(j+1)*w/9, y0), (x0+(j+0.5)*w/9, y0-w*0.04)], fill=(255, 252, 236) if not mano else (250, 240, 214))
        if not mano: d.rectangle([x0, y0+h-w*0.07, x0+w, y0+h], fill=MENTA_O); d.text((n/2, y0+h*0.2), "SU TURNO", font=F(FB, int(w*0.085)), fill=(120, 140, 140), anchor="mm")
        ls = [l for l in (l1, l2) if l]
        for j, l in enumerate(ls):
            f = F(FX, int(w*0.2)); 
            while d.textlength(l, font=f) > w*0.88: f = F(FX, f.size-2)
            yy = y0+h*(0.54 if len(ls) == 1 else 0.36+0.3*j)
            d.text((n/2, yy), l, font=f, fill=(206, 40, 46) if not mano else (40, 60, 170), anchor="mm")
            if mano: d.line([(n/2-w*0.36, yy+w*0.12), (n/2+w*0.36, yy+w*0.105)], fill=(40, 60, 170), width=max(2, int(w*0.012)))
    _pega(img, x, y, n, dib, ang)

def _puesto_sala(t, giro=0.0, abre=0.0, turno="23", cambia=False, papeles=0.0):
    img = Image.new("RGB", (W, H)); _pared_sala(img, t, turno, abre); d = ImageDraw.Draw(img); _suelo_sala(d)
    for fila, (xs, ys, s, n0) in enumerate((((120, 300, 780, 960), 960, 0.62, 0), ((170, 910), 1225, 0.95, 4))):
        for i, x in enumerate(xs):
            sp = gente(77, n0+i); d = ImageDraw.Draw(img); _silla(d, x, ys, s)
            if giro > 0.02:
                pie = ys+250*s+30*s; sg = 0.82*s+0.18*s*giro; m = ((540-x)/900, 0.15)
                cuerpo(img, x, pie-755*s*1.04, s*1.04, dict(sp, malo=True), t=t, mira=m, sonrisa=0.3+0.6*giro, cierre=parpadeo(t, 3.3, n0+i))
                papelito(img, x-104*s, pie-310*s, int(110*s), str(24+n0+i), ang=6*math.sin(t*3+i))
            else:
                sentado(img, x, ys, s, sp, t, mira=(0.3*math.sin(t*0.9+i*2)*(1-papeles)+papeles*(540-x)/900, 0.8-0.7*papeles), cierre=parpadeo(t, 2.7, n0+i), miedo=0.2+0.6*papeles)
                if papeles > 0.01:  # todos enseñan a la vez su papelito
                    d = ImageDraw.Draw(img); hx, hy = x, ys-(70+110*papeles)*s
                    d.rounded_rectangle([x-72*s, ys-160*s, x+72*s, ys+20*s], radius=int(40*s), fill=T(sp["camiseta"]))
                    for sx in (-1, 1):
                        d.line([(x+sx*72*s, ys-215*s), (x+sx*92*s, ys-120*s), (hx+sx*78*s, hy+20*s)], fill=T(sp["camiseta"]), width=int(32*s), joint="curve")
                    papelito(img, hx, hy, int(190*s), "NO ENTRES", ang=3*math.sin(t*3+i)); d = ImageDraw.Draw(img)
                    for sx in (-1, 1): d.ellipse([hx+sx*88*s-20*s, hy, hx+sx*88*s+20*s, hy+40*s], fill=T(sp["piel"]))
    return img

def esc_sala(e, t, k):
    """La sala de espera. modo 'giro': se ponen de pie a la vez y te miran. modo 'entra': uno entra en la consulta y no sale."""
    q = e.get("cuando", 0.3); modo = e.get("modo")
    if modo == "giro":
        a = ease((k-q)/0.05); golpe = max(0, 1-abs(k-q-0.03)/0.05)
        img = _puesto_sala(t, giro=a, abre=ease((k-q)/0.15)*0.6, turno="TÚ" if k > q else "24")
        img = zoom(img, 1.05+0.18*ease(k)+0.05*golpe, 0.5, 0.45, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*10)
        return rojo(img, e, k, q, 0.14)
    if modo == "entra":
        ab = ease((k-0.08)/0.12)*(1-ease((k-0.62)/0.1))
        img2 = _puesto_sala(t, abre=ab)
        if k < 0.62:  # entra y la oscuridad se lo traga
            z = ease((k-0.02)/0.5); s = 0.98-0.36*z; pie = 1500-460*z; sin = img2.copy()
            espaldas(img2, 540, pie-655*s, s, _chico() if e.get("quien") == "chico" else gente(77, 9), fase=t*7, anda=1.0)
            img2 = Image.blend(img2, sin, ease((k-0.5)/0.12))
        return zoom(img2, 1.03+0.16*ease(k), 0.5, 0.42, dy=math.sin(t*1.2)*5)
    if modo == "papeles":
        a = ease((k-q)/0.07); golpe = max(0, 1-abs(k-q-0.04)/0.05)
        return rojo(zoom(_puesto_sala(t, papeles=a, turno="24"), 1.02+0.07*ease(k)+0.03*golpe, 0.5, 0.5, dx=math.sin(t*40)*8*golpe), e, k, q, 0.12)
    return rojo(zoom(_puesto_sala(t), 1.04+0.14*ease(k), 0.4+0.2*ease(k), 0.45), e, k)

def _mano(img, hx, hy, piel, ps):
    """Mano que entra por abajo a la derecha y pellizca algo en (hx, hy)."""
    d = ImageDraw.Draw(img)
    d.line([(hx+330, hy+800), (hx+120, hy+230)], fill=piel, width=150)
    d.rounded_rectangle([hx+10, hy+100, hx+220, hy+300], radius=76, fill=piel)
    for j in range(3): d.ellipse([hx+74+j*46, hy+92+j*14, hx+132+j*46, hy+164+j*14], fill=ps)
    d.line([(hx+50, hy+170), (hx+8, hy+12)], fill=piel, width=54); d.ellipse([hx-20, hy-16, hx+36, hy+40], fill=piel); d.ellipse([hx-8, hy-10, hx+22, hy+18], fill=(250, 226, 214))
    d.line([(hx+20, hy+220), (hx-34, hy+66)], fill=ps, width=50); d.ellipse([hx-60, hy+40, hx-8, hy+92], fill=ps)

def esc_turno(e, t, k):
    """modo 'saca': arrancas el papelito de la máquina y pone «NO ENTRES». modo 'vuelta': le das la vuelta y está tu letra."""
    sp = prota(); piel, ps = T(sp["piel"]), T(sp["piel_s"]); q = e.get("cuando", 0.2)
    img = _puesto_sala(t, giro=1.0 if e.get("modo") == "vuelta" else 0.0, abre=0.6 if e.get("modo") == "vuelta" else 0.0, turno="TÚ" if e.get("modo") == "vuelta" else "23").filter(ImageFilter.GaussianBlur(9))
    d = ImageDraw.Draw(img)
    if e.get("modo") == "vuelta":
        a = ease((k-q)/0.12); c = abs(math.cos(a*math.pi)); dorso = a > 0.5
        x, y = 540+math.sin(t*1.8)*8, 800+math.sin(t*2.3)*10
        tam = 760
        big = Image.new("RGB", (W, H), (1, 254, 1))
        dl = e.get("dorso", ["YA HAS ENTRADO", "TRES VECES"])
        papelito(big, 540, 800, tam, dl[0] if dorso else e.get("frente", "NO ENTRES"), (dl[1] if len(dl) > 1 else None) if dorso else None, ang=0, mano=dorso)
        cut = big.crop((100, 440, 980, 1160)); w2 = max(6, int(880*c)); cut = cut.resize((w2, 720), Image.NEAREST)
        arr = np.asarray(cut).astype(int); m = Image.fromarray(((np.abs(arr-np.array([1, 254, 1])).sum(axis=2) > 30)*255).astype(np.uint8))
        img.paste(cut, (int(x-w2/2), int(y-360)), m)
        # dos pulgares
        d = ImageDraw.Draw(img)
        for sx in (-1, 1):
            xx = x+sx*(60+320*c)
            d.line([(xx+sx*190, y+900), (xx+sx*40, y+400)], fill=piel, width=170)
            d.ellipse([xx-95+sx*30, y+230, xx+95+sx*30, y+450], fill=piel); d.line([(xx+sx*20, y+330), (xx-sx*16, y+190)], fill=ps, width=64); d.ellipse([xx-sx*16-32, y+158, xx-sx*16+32, y+222], fill=ps)
        golpe = max(0, 1-abs(k-q-0.1)/0.05)
        return rojo(zoom(img, 1.0+0.16*ease(k)+0.04*golpe, 0.5, 0.42, dx=math.sin(t*42)*8*golpe), e, k, q, 0.14)
    # la máquina roja de los números
    d.rounded_rectangle([505, 900, 575, H], radius=20, fill=(170, 180, 190))
    d.ellipse([270, 240, 810, 800], fill=(206, 40, 46)); d.ellipse([285, 235, 795, 775], fill=(236, 62, 62)); d.rounded_rectangle([300, 640, 780, 960], radius=60, fill=(236, 62, 62))
    d.ellipse([400, 330, 680, 610], fill=(255, 255, 255)); d.text((540, 440), "COJA SU", font=F(FX, 46), fill=(206, 40, 46), anchor="mm"); d.text((540, 506), "NÚMERO", font=F(FX, 46), fill=(206, 40, 46), anchor="mm")
    d.rounded_rectangle([390, 800, 690, 850], radius=22, fill=(90, 14, 20))
    sal = ease((k-q*0.4)/(q*0.5)); arr_ = ease((k-q)/0.14)
    tam = int(230+430*arr_); x = 540+math.sin(t*2)*6*arr_; y = 830+tam*0.41*sal+10*arr_-20*arr_
    img2 = img.copy(); papelito(img2, x, y, tam, "NO ENTRES", ang=(-8+14*arr_)*(1 if arr_ > 0 else 0)+2*math.sin(t*2.6)*arr_)
    if arr_ < 0.05: img2.paste(img.crop((0, 0, W, 828)), (0, 0))
    img = img2
    ida = ease(k/(q*0.55)); hx, hy = x+tam*0.36+(1-ida)*320, y+tam*0.22+(1-ida)*640
    _mano(img, hx, hy, piel, ps)
    golpe = max(0, 1-abs(k-q-0.03)/0.05)
    return zoom(img, 1.02+0.14*ease(k)+0.04*golpe, 0.5, 0.48, dx=math.sin(t*42)*8*golpe)

def _carpeta(img, x, y, s):
    d = ImageDraw.Draw(img); u = lambda v: v*s
    d.rounded_rectangle([x-u(78), y-u(96), x+u(78), y+u(96)], radius=int(u(14)), fill=(150, 100, 60)); d.rectangle([x-u(64), y-u(76), x+u(64), y+u(84)], fill=(255, 255, 255))
    d.rounded_rectangle([x-u(30), y-u(108), x+u(30), y-u(82)], radius=int(u(8)), fill=(170, 180, 190))
    for j in range(5): d.line([(x-u(50), y-u(54)+j*u(28)), (x+u(50-(j % 2)*24), y-u(54)+j*u(28))], fill=(230, 70, 60) if j < 4 else (150, 170, 180), width=max(2, int(u(8))))

def esc_enfermera(e, t, k):
    """La enfermera sale de la consulta con su lista y se te acerca."""
    img = _puesto_sala(t, abre=1.0 if k > 0.05 else k*20).filter(ImageFilter.GaussianBlur(6))
    s = 0.85+0.65*ease(k/0.6); anda = 1.0 if k < 0.6 else 0.0; pie = 1200+510*ease(k/0.6)
    m = malo(); cuerpo(img, 540, pie-755*s, s, m, fase=t*6.5, anda=anda, mira=(0, 0.15), sonrisa=0.2+0.75*ease((k-0.35)/0.2), cierre=parpadeo(t, 3.2), t=t)
    _carpeta(img, 540+10*s, pie-390*s, s); d = ImageDraw.Draw(img)
    for sx in (-1, 1):
        hx, hy = 540+sx*80*s+10*s, pie-370*s
        d.line([(540+sx*98*s, pie-520*s), (540+sx*112*s, pie-400*s), (hx, hy)], fill=T(m["chaqueta"]), width=int(38*s), joint="curve"); d.ellipse([hx-24*s, hy-24*s, hx+24*s, hy+24*s], fill=T(m["piel"]))
    return rojo(zoom(img, 1.0+0.2*ease((k-0.35)/0.55), 0.5, 0.36), e, k, 0.5)

def esc_consulta(e, t, k):
    """Tú entras en la consulta (imagen de la opción A)."""
    img = _puesto_sala(t, giro=1.0, abre=1.0, turno="TÚ")
    s = 0.86; espaldas(img, 540, 1270-655*s, s, dict(prota(), camiseta=prota().get("chaqueta") or prota()["camiseta"]), fase=t*6, anda=1.0)
    return zoom(img, 1.12, 0.5, 0.45)

def _chico():
    return {"sexo": "hombre", "piel": (240, 205, 180), "piel_s": (210, 172, 148), "pelo": (120, 74, 40), "peinado": "corto", "camiseta": (70, 120, 220), "pantalon": (60, 60, 80)}

def esc_cambia(e, t, k):
    """Le das tu papel al chico de al lado (imagen de la opción B)."""
    img = Image.new("RGB", (W, H)); _pared_sala(img, t, "TÚ", 0.6); d = ImageDraw.Draw(img); _suelo_sala(d)
    cuerpo(img, 250, 1420-755*1.15, 1.15, prota(), t=t, mira=(1, 0.2), miedo=0.6, cierre=parpadeo(t, 2.4))
    cuerpo(img, 830, 1420-755*1.02, 1.02, _chico(), t=t, mira=(-1, 0.3), miedo=0.15, cierre=parpadeo(t, 2.9))
    sp = prota(); d = ImageDraw.Draw(img); man = T(sp.get("chaqueta") or sp["camiseta"]); hy = 985+math.sin(t*3)*8
    d.line([(362, 940), (510, hy)], fill=man, width=46); papelito(img, 575, hy-20, 150, "NO ENTRES", ang=8*math.sin(t*3)); d = ImageDraw.Draw(img); d.ellipse([484, hy-28, 540, hy+28], fill=T(sp["piel"]))
    return zoom(img, 1.04, 0.5, 0.5)

def esc_gracias(e, t, k):
    """Le pones el papel en la mano al chico; al leerlo te sonríe."""
    q = e.get("cuando", 0.45); a = ease((k-q+0.12)/0.14); g_ = ease((k-q)/0.1)
    img = Image.new("RGB", (W, H)); _pared_sala(img, t, "TÚ", 0.6); d = ImageDraw.Draw(img); _suelo_sala(d)
    ent = ease(k/0.14); sp, ch = prota(), _chico()
    hy = 1010+math.sin(t*3)*8; px = 520+80*a; py = hy-30-20*a; hx = 400+110*ent*(1-0.75*a)
    cuerpo(img, 250-60*(1-ent), 1500-755*1.2, 1.2, dict(sp, mano=(hx, hy+10), lado=1), t=t, mira=(1, 0.2), miedo=0.4+0.6*g_, cierre=parpadeo(t, 2.4), pose="mano")
    cuerpo(img, 830, 1500-755*1.1, 1.1, dict(ch, malo=g_ > 0.5, mano=(px+95, hy+20), lado=-1), t=t, mira=(-1, 0.1) if a < 0.5 or g_ > 0.5 else (-0.6, 0.9), miedo=0.2, sonrisa=0.5, cierre=parpadeo(t, 2.9), pose="mano")
    papelito(img, px, py, 190, "NO ENTRES", ang=6*math.sin(t*3)); d = ImageDraw.Draw(img)
    for c, q_ in (((hx, hy+10), sp), ((px+95, hy+20), ch)): d.ellipse([c[0]-28, c[1]-28, c[0]+28, c[1]+28], fill=T(q_["piel"]))
    return zoom(img, 1.03+0.2*ease(k), 0.5+0.22*g_, 0.42)

def esc_vuelve(e, t, k):
    """El chico se sienta otra vez a tu lado, con la mirada vacía: no te conoce."""
    q = e.get("cuando", 0.35); a = ease((k-q)/0.12)
    img = Image.new("RGB", (W, H)); _pared_sala(img, t, "24", 0.0); d = ImageDraw.Draw(img); _suelo_sala(d)
    for x in (270, 810): _silla(d, x, 1190, 1.45)
    sentado(img, 270, 1190, 1.45, prota(), t, mira=(0.2+0.8*a, 0.5-0.4*a), miedo=0.3+0.7*a, cierre=parpadeo(t, 2.2))
    if a > 0: sentado(img, 810+420*(1-a), 1190-50*math.sin(a*math.pi), 1.45, _chico(), t, mira=(0, 0), miedo=0.0, cierre=parpadeo(t, 4.5))
    return rojo(zoom(img, 1.02+0.16*ease(k), 0.5+0.15*a, 0.45), e, k, q, 0.12)

def esc_suena(e, t, k):
    """Llamas al 23 y suena un segundo móvil en tu propio bolsillo."""
    q = e.get("cuando", 0.5); a = ease((k-q)/0.1); sp = prota(); piel = T(sp["piel"]); man = T(sp.get("chaqueta") or sp["camiseta"])
    img = _puesto_sala(t, turno="24").filter(ImageFilter.GaussianBlur(9))
    mx, my = 225+math.sin(t*2)*6, 850+math.sin(t*2.4)*8
    s = 1.75; top = 420; cuerpo(img, 560, top, s, dict(sp, mano=(mx+60, my+180), lado=-1), pose="mano", t=t, mira=(-0.7*(1-a)+0.5*a, 0.3+0.7*a), miedo=0.3+0.7*a, cierre=parpadeo(t, 2.3))
    d = ImageDraw.Draw(img)
    # móvil con el que llamas (izquierda)
    d.rounded_rectangle([mx-120, my-210, mx+120, my+210], radius=34, fill=(26, 28, 36)); d.rounded_rectangle([mx-106, my-196, mx+106, my+196], radius=26, fill=(34, 44, 64))
    d.text((mx, my-130), "LLAMANDO", font=F(FB, 30), fill=(170, 220, 190), anchor="mm"); d.text((mx, my-30), "23", font=F(FX, 110), fill=(255, 255, 255), anchor="mm")
    for j in range(3): d.ellipse([mx-46+j*36, my+62, mx-26+j*36, my+82], fill=(90, 220, 140) if int(t*3) % 3 == j else (70, 84, 110))
    d.ellipse([mx-34, my+112, mx+34, my+180], fill=(230, 60, 60)); d.ellipse([mx+18, my+138, mx+102, my+222], fill=piel)
    # bolsillo con el otro móvil sonando
    bx, by = 604, 1035
    if a > 0:
        for j in range(3):
            r_ = 110+((t*230+j*80) % 240); d.arc([bx-r_, by-60-r_, bx+r_, by-60+r_], 200, 340, fill=(255, 120, 60), width=10)
        v = math.sin(t*75)*9*a; yy = by+60-150*a
        d.rounded_rectangle([bx-62+v, yy-90, bx+62+v, yy+120], radius=20, fill=(26, 28, 36)); d.rounded_rectangle([bx-52+v, yy-80, bx+52+v, yy+110], radius=14, fill=(90, 230, 150))
        d.text((bx+v, yy-22), "23", font=F(FX, 66), fill=(16, 50, 34), anchor="mm")
    osc = tuple(max(0, c-34) for c in T(sp["camiseta"]))
    d.rounded_rectangle([bx-78, by, bx+78, by+140], radius=24, fill=osc); d.rounded_rectangle([bx-78, by, bx+78, by+22], radius=10, fill=tuple(max(0, c-60) for c in T(sp["camiseta"])))
    golpe = max(0, 1-abs(k-q-0.04)/0.05)
    return rojo(zoom(img, 1.0+0.12*ease((k-q)/0.4)+0.03*golpe, 0.45, 0.5, dx=math.sin(t*44)*8*golpe), e, k, q, 0.14)

def esc_salida(e, t, k):
    """Te vas por la puerta de la calle y los dejas a todos sentados (opción B de espera_p2)."""
    img = Image.new("RGB", (W, H)); _pared_sala(img, t, "24", puerta=False); d = ImageDraw.Draw(img); _suelo_sala(d)
    d.rectangle([360, 420, 720, 1010], fill=(250, 252, 250)); v = Image.new("RGB", (316, 570)); degradado(v, (120, 204, 250), (226, 246, 255), 0, 570); dv = ImageDraw.Draw(v)
    dv.ellipse([210, 40, 290, 120], fill=(255, 226, 90))
    for j, (c, h) in enumerate((((250, 170, 120), 250), ((250, 214, 120), 320), ((170, 200, 240), 210))): dv.rectangle([j*110, 470-h, j*110+100, 470], fill=c)
    dv.rectangle([0, 470, 316, 570], fill=(150, 156, 168)); img.paste(v, (382, 440)); d = ImageDraw.Draw(img)
    d.rounded_rectangle([450, 424, 630, 474], radius=12, fill=(40, 170, 90)); d.text((540, 449), "SALIDA", font=F(FX, 32), fill=(255, 255, 255), anchor="mm")
    for i, x in enumerate((120, 300, 780, 960)): _silla(ImageDraw.Draw(img), x, 960, 0.62); sentado(img, x, 960, 0.62, gente(77, i) if i != 2 else _chico(), t, mira=((540-x)/500, 0), miedo=0.7, cierre=parpadeo(t, 2.7, i))
    espaldas(img, 540, 1290-655*0.9, 0.9, prota(), fase=t*7, anda=1.0)
    return zoom(img, 1.1, 0.5, 0.45)


# ---------------------------------------------------------------- la calle de la sala de espera (espera_p3)
def _calle_sala(t, turno="24", puerta=0.0):
    """Calle soleada delante del centro de salud: edificios de colores, acera, farmacia con marcador de turno."""
    img = Image.new("RGB", (W, H)); degradado(img, (110, 196, 248), (220, 244, 255), 0, 760); d = ImageDraw.Draw(img)
    d.ellipse([820, 90, 960, 230], fill=(255, 230, 100))
    for j in range(3):
        cx = (130+j*380+t*14) % (W+300)-150; d.ellipse([cx-90, 170+j*40, cx+90, 230+j*40], fill=(255, 255, 255)); d.ellipse([cx-40, 140+j*40, cx+60, 220+j*40], fill=(255, 255, 255))
    for x0, x1, h, c in ((-20, 300, 520, (250, 176, 120)), (300, 780, 640, (240, 236, 222)), (780, 1100, 560, (170, 206, 240))):
        d.rectangle([x0, 900-h, x1, 900], fill=c)
        for wy in range(900-h+50, 700, 110):
            for wx in range(x0+40, x1-60, 110): d.rectangle([wx, wy, wx+56, wy+70], fill=(120, 176, 210)); d.rectangle([wx, wy+60, wx+56, wy+70], fill=(255, 255, 255))
    # centro de salud con la puerta
    d.rectangle([330, 330, 750, 400], fill=MENTA_O); d.text((540, 365), "CENTRO DE SALUD", font=F(FX, 44), fill=(255, 255, 255), anchor="mm")
    d.rectangle([450, 640, 630, 900], fill=(250, 252, 250)); ab = int(170*puerta); d.rectangle([455, 645, 455+max(4, 170-ab), 900], fill=(160, 220, 210))
    if ab > 4: d.rectangle([455+170-ab, 645, 625, 900], fill=(40, 46, 56))
    # farmacia con el marcador
    d.rectangle([830, 470, 1050, 520], fill=(40, 170, 90)); d.text((940, 495), "FARMACIA", font=F(FX, 32), fill=(255, 255, 255), anchor="mm")
    d.rounded_rectangle([850, 540, 1030, 660], radius=18, fill=(30, 36, 48)); d.text((940, 566), "TURNO", font=F(FX, 26), fill=(210, 226, 226), anchor="mm")
    if math.sin(t*4) > -0.93: d.text((940, 618), turno, font=F(FX, 64 if len(turno) < 4 else 50), fill=(255, 96, 70), anchor="mm")
    d.rectangle([0, 900, W, 1000], fill=(214, 214, 206))
    for i in range(12): d.line([(i*100, 900), (i*100-30, 1000)], fill=(190, 190, 182), width=4)
    d.rectangle([0, 1000, W, H], fill=(120, 126, 136)); d.rectangle([0, 1000, W, 1016], fill=(240, 240, 236))
    for i in range(6): d.rectangle([((i*240-t*90) % (W+240))-160, 1500, ((i*240-t*90) % (W+240))-40, 1520], fill=(250, 250, 250))
    return img

def _pasantes(img, t, para=0.0, giro=0.0, papeles=0.0):
    """Gente que pasa por la acera; para=1 se detienen; giro=1 te miran con cara de malo; papeles: enseñan su papel de turno."""
    for i, (x0, v, s, y) in enumerate(((140, 60, 0.72, 1090), (420, -50, 0.66, 1060), (700, 70, 0.74, 1100), (950, -60, 0.7, 1075), (260, -40, 0.95, 1300), (840, 45, 0.98, 1320))):
        sp = gente(91, i)
        x = x0+v*t*(1-para) - v*2.0
        x = (x+200) % (W+400)-200 if para < 0.5 else x
        pie = y+300*s
        cuerpo(img, x, pie-755*s, s, dict(sp, malo=giro > 0.5), fase=t*6.5, anda=1-para, mira=((540-x)/700*giro+(0.8 if v > 0 else -0.8)*(1-giro), 0.15), sonrisa=0.3+0.6*giro if giro > 0.5 else None, cierre=parpadeo(t, 3.0, i), miedo=0.2, t=t)
        if papeles > 0.01: papelito(img, x+90*s, pie-430*s-60*papeles*s, int(130*s+40*papeles*s), "NO ENTRES" if giro < 0.5 else "TÚ", ang=5*math.sin(t*3+i))

def esc_calle(e, t, k):
    """modo 'sale': sales corriendo del centro de salud | 'papeles': toda la calle lleva papel de turno | 'giro': se paran y se giran a la vez."""
    m = e.get("modo"); q = e.get("cuando", 0.3)
    if m == "sale":
        img = _calle_sala(t, "24", puerta=1-ease((k-0.45)/0.15)); _pasantes(img, t)
        z = ease(k/0.55); s = 0.6+0.75*z; pie = 900+700*z
        cuerpo(img, 540, pie-755*s, s, prota(), fase=t*9, anda=1.0, mira=(0.6*math.sin(t*2.2), 0.1), miedo=0.8, cierre=parpadeo(t, 2.4), t=t)
        return zoom(img, 1.02+0.12*ease(k), 0.5, 0.5, dx=math.sin(t*1.3)*8)
    if m == "papeles":
        img = _calle_sala(t, "24"); _pasantes(img, t, para=0.0, papeles=ease((k-q)/0.15))
        return rojo(zoom(img, 1.03+0.12*ease(k), 0.5, 0.55), e, k, q)
    if m == "giro":
        a = ease((k-q)/0.06); golpe = max(0, 1-abs(k-q-0.03)/0.05)
        img = _calle_sala(t, "TÚ" if k > q else "24"); _pasantes(img, t, para=ease((k-q+0.15)/0.12), giro=a, papeles=1.0)
        img = zoom(img, 1.04+0.16*ease(k)+0.05*golpe, 0.5, 0.55, dx=math.sin(t*40)*10*golpe)
        return rojo(img, e, k, q, 0.14)
    img = _calle_sala(t); _pasantes(img, t)
    return zoom(img, 1.06, 0.5, 0.55)

def esc_placa(e, t, k):
    """Sacas del bolsillo una placa de ENFERMERA con tu foto."""
    sp = prota(); piel, ps = T(sp["piel"]), T(sp["piel_s"]); q = e.get("cuando", 0.4)
    img = _calle_sala(t, "TÚ").filter(ImageFilter.GaussianBlur(10)); d = ImageDraw.Draw(img)
    sal = ease((k-0.05)/0.3); x, y = 540+math.sin(t*1.8)*8, 1500-640*sal+math.sin(t*2.3)*8
    d.rounded_rectangle([x-330, y-220, x+330, y+220], radius=36, fill=(250, 252, 252)); d.rectangle([x-330, y-220, x+330, y-120], fill=MENTA_O)
    d.text((x, y-170), "ENFERMERA", font=F(FX, 64), fill=(255, 255, 255), anchor="mm")
    d.rounded_rectangle([x-300, y-95, x-80, y+190], radius=16, fill=(200, 230, 240))
    cara = Image.new("RGB", (W, H), (200, 230, 240)); cuerpo(cara, 540, 300, 1.3, dict(sp, malo=False), t=t, mira=(0, 0), miedo=0.1, cierre=parpadeo(t, 3.0))
    c2 = cara.crop((540-190, 290, 540+190, 290+492)).resize((220, 285))
    img.paste(c2, (int(x-300), int(y-95))); d = ImageDraw.Draw(img)
    d.text((x+110, y-40), "PLANTA 2", font=F(FX, 46), fill=(40, 54, 64), anchor="mm")
    d.text((x+110, y+40), "TURNO: 23", font=F(FX, 46), fill=(206, 40, 46), anchor="mm")
    d.line([(x-40, y+120), (x+290, y+120)], fill=(170, 180, 190), width=6)
    for sx in (-1, 1):
        hx = x+sx*300; d.line([(hx+sx*160, y+700), (hx+sx*20, y+160)], fill=piel, width=170); d.ellipse([hx-90, y+40, hx+90, y+240], fill=piel); d.line([(hx, y+120), (hx-sx*40, y-10)], fill=ps, width=60); d.ellipse([hx-sx*40-30, y-40, hx-sx*40+30, y+20], fill=ps)
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.0+0.14*ease((k-q)/0.4)+0.04*golpe, 0.5, 0.45, dx=math.sin(t*42)*8*golpe), e, k, q, 0.14)


# ---------------------------------------------------------------- espera_p4 (FINAL)
def esc_tira(e, t, k):
    """Tiras la placa a una papelera de la calle y te vas corriendo (de espaldas)."""
    q = e.get("cuando", 0.3)
    img = _calle_sala(t, "TÚ"); _pasantes(img, t); d = ImageDraw.Draw(img)
    px, py = 850, 1180  # papelera
    d.rounded_rectangle([px-90, py, px+90, py+250], radius=20, fill=(40, 150, 90)); d.rounded_rectangle([px-104, py-20, px+104, py+20], radius=14, fill=(30, 120, 70))
    for j in range(4): d.line([(px-60+j*40, py+40), (px-60+j*40, py+220)], fill=(30, 120, 70), width=8)
    if k < q+0.02:  # la placa vuela en arco hasta la papelera
        a = ease(k/q); x = 400+(px-400)*a; y = 1350-520*math.sin(a*math.pi)+(py-1350)*a
        ang = a*540; c = abs(math.cos(math.radians(ang))); w_ = max(10, int(170*c))
        d.rounded_rectangle([x-w_/2, y-56, x+w_/2, y+56], radius=12, fill=(250, 252, 252)); d.rectangle([x-w_/2, y-56, x+w_/2, y-30], fill=MENTA_O)
    if k > q:
        z = ease((k-q)/(1-q)); s_ = 1.25-0.7*z; pie = 1750-760*z
        espaldas(img, 420, pie-655*s_, s_, prota(), fase=t*9, anda=1.0)
    golpe = max(0, 1-abs(k-q)/0.04)
    return zoom(img, 1.03+0.1*ease(k)+0.03*golpe, 0.5, 0.55, dx=math.sin(t*40)*6*golpe+math.sin(t*1.1)*8)

def esc_portal23(e, t, k):
    """Tu portal, número 23: la llave entra, la puerta se abre y dentro está la sala de espera."""
    q = e.get("cuando", 0.4)
    img = Image.new("RGB", (W, H)); degradado(img, (110, 196, 248), (220, 244, 255), 0, 700); d = ImageDraw.Draw(img)
    d.rectangle([0, 700, W, 1500], fill=(176, 214, 240)); d.rectangle([0, 420, 60, 1500], fill=(240, 160, 150)); d.rectangle([1020, 380, W, 1500], fill=(170, 220, 190))
    d.rectangle([60, 180, 1020, 1500], fill=(250, 214, 150))
    for wx in (120, 800):
        for wy in (260, 640):
            d.rectangle([wx, wy, wx+160, wy+220], fill=(120, 176, 210)); d.rectangle([wx-14, wy+220, wx+174, wy+240], fill=(255, 255, 255))
            d.rectangle([wx+72, wy, wx+88, wy+220], fill=(255, 255, 255))
    d.rectangle([0, 1500, W, H], fill=(200, 200, 192))
    x0, y0, x1, y1 = 330, 560, 750, 1500
    d.rectangle([x0-30, y0-30, x1+30, y1], fill=(170, 110, 70))
    ab = ease((k-q)/0.18)
    dentro = _puesto_sala(t, turno="TÚ").resize((x1-x0, int((x1-x0)*H/W)))
    img.paste(dentro.crop((0, 120, x1-x0, 120+y1-y0)), (x0, y0)); d = ImageDraw.Draw(img)
    wpu = int((x1-x0)*(1-ab))
    if wpu > 4:
        d.rectangle([x0, y0, x0+wpu, y1], fill=(60, 120, 200))
        if wpu > 60:
            d.rectangle([x0+20, y0+30, x0+wpu-20, y0+300], outline=(40, 96, 170), width=8)
            d.rectangle([x0+20, y0+360, x0+wpu-20, y1-40], outline=(40, 96, 170), width=8)
        if wpu > 300:
            d.ellipse([x0+wpu*0.5-80, y0+90, x0+wpu*0.5+80, y0+240], fill=(250, 220, 90)); d.text((x0+wpu*0.5, y0+165), "23", font=F(FX, 90), fill=(60, 50, 40), anchor="mm")
        d.ellipse([x0+wpu-70, y0+520, x0+wpu-30, y0+560], fill=(250, 220, 90))
    if k < q:  # la llave entra y gira
        sp = prota(); kx, ky = x0+wpu-50, y0+540; g = ease((k-q*0.5)/(q*0.4))
        d.line([(kx+10, ky), (kx+130, ky)], fill=(200, 200, 210), width=22); d.ellipse([kx+110, ky-55, kx+220, ky+55], fill=(230, 196, 60)); d.ellipse([kx+150, ky-15, kx+180, ky+15], fill=(176, 214, 240))
        d.line([(kx+300, ky+600), (kx+210, ky+60+30*g)], fill=T(sp["piel"]), width=120); d.ellipse([kx+150, ky-10-10*g, kx+280, ky+120], fill=T(sp["piel"]))
    z = ease((k-q-0.1)/0.5)
    return zoom(img, 1.02+1.3*z, 0.5, 0.55+0.0*z, dy=math.sin(t*1.2)*5)

# ======================================================================== escenas: el cine (rojo butaca + azul + crema)
BUT = (214, 44, 56); BUT_O = (168, 28, 42); BUT_L = (238, 84, 90)
def gafas3d(img, x, y, r):
    """Gafas 3D de cartón (cristal rojo y cristal azul) sobre una cara de radio r centrada en (x, y)."""
    d = ImageDraw.Draw(img); u = lambda v: v*r
    d.line([(x-u(1.0), y-u(0.02)), (x+u(1.0), y-u(0.02))], fill=(236, 236, 240), width=max(2, int(u(0.12))))
    for sx, c, l in ((-1, (226, 50, 60), (255, 130, 130)), (1, (40, 150, 230), (150, 220, 255))):
        ex = x+sx*u(0.4)
        d.rounded_rectangle([ex-u(0.38), y-u(0.27), ex+u(0.38), y+u(0.29)], radius=max(1, int(u(0.1))), fill=(250, 250, 252))
        d.rounded_rectangle([ex-u(0.28), y-u(0.17), ex+u(0.28), y+u(0.19)], radius=max(1, int(u(0.07))), fill=c)
        d.line([(ex-u(0.16), y+u(0.08)), (ex-u(0.02), y-u(0.1))], fill=l, width=max(1, int(u(0.07))))

def _boca_risa(img, x, y, r, a):
    d = ImageDraw.Draw(img); h = r*(0.2+0.28*a)
    d.chord([x-r*0.42, y+r*0.62-h, x+r*0.42, y+r*0.62+h], 0, 180, fill=(110, 24, 34))
    d.rectangle([x-r*0.34, y+r*0.62, x+r*0.34, y+r*0.7], fill=(250, 248, 242))

def _peli(t):
    """La película: un dibujo animado muy alegre."""
    v = Image.new("RGB", (860, 500)); degradado(v, (90, 190, 250), (220, 246, 255), 0, 360); d = ImageDraw.Draw(v)
    for i in range(12):
        a = t*0.5+i*math.pi/6; d.line([(690, 110), (690+math.cos(a)*110, 110+math.sin(a)*110)], fill=(255, 220, 90), width=10)
    d.ellipse([625, 45, 755, 175], fill=(255, 206, 50))
    for i, c in enumerate(((150, 220, 110), (100, 196, 90))): d.ellipse([-200+i*340, 300+i*30, 640+i*700, 900], fill=c)
    for i, c in enumerate(((255, 130, 170), (255, 220, 70), (150, 110, 240))):  # tres globos que saltan
        x = (120+i*230+t*60) % 960-50; y = 330-abs(math.sin(t*3.2+i))*130
        d.ellipse([x-52, y-52, x+52, y+52], fill=c)
        for sx in (-1, 1): d.ellipse([x+sx*18-8, y-18, x+sx*18+8, y+4], fill=(30, 30, 40))
        d.chord([x-24, y-6, x+24, y+32], 0, 180, fill=(120, 20, 40))
    return v

def _paredes_cine(img, t):
    degradado(img, (255, 238, 206), (246, 210, 160), 0, 1000); d = ImageDraw.Draw(img)
    for sx in (0, 1):
        for j in range(3):  # cortinas
            x = j*36 if sx == 0 else W-36-j*36; on = math.sin(t*1.2+j)*4
            d.rectangle([x+on, 130, x+36+on, 1000], fill=(BUT, BUT_O, BUT_L)[j])
    d.rectangle([0, 0, W, 130], fill=(44, 84, 168)); d.rectangle([0, 122, W, 140], fill=(250, 206, 90))
    for i in range(9):
        on = (int(t*5)+i) % 3 != 0; x = 60+i*120
        if on: brillo(img, x, 68, 40, (255, 240, 170), 0.5)
        ImageDraw.Draw(img).ellipse([x-18, 50, x+18, 86], fill=(255, 240, 160) if on else (226, 176, 90))

def _butaca_atras(d, x, y, s):
    u = lambda v: v*s
    d.rounded_rectangle([x-u(124), y+u(10), x+u(124), y+u(420)], radius=int(u(44)), fill=BUT_O)
    d.rounded_rectangle([x-u(110), y, x+u(110), y+u(400)], radius=int(u(44)), fill=BUT)
    d.rounded_rectangle([x-u(80), y+u(30), x+u(80), y+u(54)], radius=int(u(10)), fill=BUT_L)

FILAS_C = ((900, 0.56, (150, 306, 462, 618, 774, 930), 0), (1070, 0.78, (110, 325, 540, 755, 970), 6), (1300, 1.08, (90, 390, 690, 990), 11))
def _cine_pov(t, lleno=1.0, giro=0.0, pantalla=None, risa=1.0):
    """Desde tu butaca, detrás de todos: la pantalla y las filas. giro=1: todos te miran."""
    img = Image.new("RGB", (W, H)); _paredes_cine(img, t); d = ImageDraw.Draw(img)
    brillo(img, 540, 490, 560, (255, 255, 255), 0.35); d = ImageDraw.Draw(img)
    d.rounded_rectangle([96, 216, 984, 764], radius=20, fill=(40, 44, 60)); img.paste(pantalla or _peli(t), (110, 240))
    d.rectangle([0, 850, W, H], fill=(96, 60, 110))
    for y, s, xs, n0 in FILAS_C:
        for i, x in enumerate(xs):
            sp = gente(52, n0+i); r = 82*s; b = -abs(math.sin(t*9+i*0.4))*12*s*risa*(1-giro); hy = y-58*s+b
            if giro < 0.5:
                if lleno > 0.5:
                    d = ImageDraw.Draw(img); d.rounded_rectangle([x-96*s, hy+96*s, x+96*s, hy+300*s], radius=int(50*s), fill=T(sp["camiseta"])); nuca(img, x, hy, r, sp)
                _butaca_atras(ImageDraw.Draw(img), x, y+20*s, s)
            else:
                _butaca_atras(ImageDraw.Draw(img), x, y+20*s, s); hy -= 14*s
                cabeza(img, x, hy, r, dict(sp, malo=True), sonrisa=0.5+0.4*giro, cierre=0, t=t, ang=3*math.sin(t*1.4+i)); gafas3d(img, x, hy, r)
                d = ImageDraw.Draw(img)
                for sx in (-1, 1): d.rounded_rectangle([x+sx*80*s-24*s, y+6*s, x+sx*80*s+24*s, y+48*s], radius=int(16*s), fill=T(sp["piel"]))
    return img

def _palomitas(img, x, y, s, t, salta=1.0):
    d = ImageDraw.Draw(img); u = lambda v: v*s
    for j in range(6):
        ph = (t*1.5+j*0.17) % 1.0; px = x+(j-2.5)*u(20)+math.sin(j*9)*u(10); py = y-u(62)-math.sin(ph*math.pi)*u(96)*salta
        d.ellipse([px-u(15), py-u(13), px+u(13), py+u(13)], fill=(255, 246, 210)); d.ellipse([px-u(4), py-u(17), px+u(17), py+u(4)], fill=(255, 226, 140))
    for j in range(5): d.ellipse([x-u(66)+j*u(24), y-u(84), x-u(30)+j*u(24), y-u(44)], fill=(255, 240, 190))
    for j in range(6):
        a0, a1 = -62+j*124/6, -62+(j+1)*124/6
        d.polygon([(x+u(a0), y-u(62)), (x+u(a1), y-u(62)), (x+u(a1*0.74), y+u(76)), (x+u(a0*0.74), y+u(76))], fill=(230, 50, 60) if j % 2 == 0 else (255, 255, 255))

def _cine_frente(t, lleno=1.0, gafas=1.0, rie=False, risa=1.0, prota_=True, malo_=False):
    """Desde la pantalla: las filas de frente y tú en el centro de la primera. lleno=0: butacas vacías y palomitas flotando."""
    img = Image.new("RGB", (W, H)); _paredes_cine(img, t); d = ImageDraw.Draw(img)
    d.rounded_rectangle([440, 250, 640, 390], radius=14, fill=(40, 44, 60)); ImageDraw.Draw(img).ellipse([505, 285, 575, 355], fill=(255, 255, 240))  # proyector
    d = ImageDraw.Draw(img); d.rectangle([0, 660, W, H], fill=(96, 60, 110))
    n = 30
    for y, s, xs in ((800, 0.6, (90, 270, 450, 630, 810, 990)), (1010, 0.82, (110, 325, 540, 755, 970)), (1330, 1.22, (170, 540, 910))):
        for i, x in enumerate(xs):
            n += 1; d = ImageDraw.Draw(img); u = lambda v: v*s; yo = s > 1 and i == 1 and prota_
            d.rounded_rectangle([x-u(126), y-u(260), x+u(126), y+u(190)], radius=int(u(46)), fill=BUT_O); d.rounded_rectangle([x-u(108), y-u(244), x+u(108), y+u(60)], radius=int(u(40)), fill=BUT)
            d.rounded_rectangle([x-u(120), y+u(30), x+u(120), y+u(120)], radius=int(u(30)), fill=BUT_L)
            for sx in (-1, 1): d.rounded_rectangle([x+sx*u(130)-u(22), y-u(60), x+sx*u(130)+u(22), y+u(170)], radius=int(u(16)), fill=(60, 50, 80))
            if lleno < 0.5 and not yo:
                if (n*7) % 3 == 0 or s > 1: _palomitas(img, x, y-u(40)+math.sin(t*2.4+n)*u(26), s*0.9, t+n*0.3)
                continue
            sp = prota() if yo else gente(64, n); ri = (not yo) or rie; b = -abs(math.sin(t*9+i*0.4))*u(13)*(risa if ri else 0); hy = y-u(215)+b
            d.rounded_rectangle([x-u(80), hy+u(98), x+u(80), y+u(70)], radius=int(u(46)), fill=T(sp["camiseta"]))
            for sx in (-1, 1): d.line([(x+sx*u(78), hy+u(140)), (x+sx*u(94), y-u(40)), (x+sx*u(46), y+u(10))], fill=tuple(max(0, c-22) for c in T(sp["camiseta"])), width=int(u(36)), joint="curve")
            d.rounded_rectangle([x-u(20), hy+u(60), x+u(20), hy+u(120)], radius=int(u(8)), fill=T(sp["piel_s"]))
            if ri:
                cabeza(img, x, hy, u(80), dict(sp, malo=malo_), t=t, sonrisa=1.0); 
                if not malo_: _boca_risa(img, x, hy, u(80), abs(math.sin(t*9+i*0.4))*risa)
                gafas3d(img, x, hy, u(80))
            else:
                cabeza(img, x, hy, u(80), sp, t=t, miedo=0.2+0.8*(1-gafas), mira=(math.sin(t*3), 0), cierre=parpadeo(t, 2.3))
                gy = hy+(1-gafas)*u(150)
                if gafas > 0.05 or not lleno: gafas3d(img, x+(1-gafas)*u(40), gy, u(80))
                if gafas < 0.98:
                    d = ImageDraw.Draw(img); hx = x+(1-gafas)*u(40)+u(80)
                    d.line([(x+u(80), hy+u(150)), (x+u(140), gy+u(90)), (hx, gy)], fill=T(sp["camiseta"]), width=int(u(38)), joint="curve"); d.ellipse([hx-u(24), gy-u(24), hx+u(24), gy+u(24)], fill=T(sp["piel"]))
            if yo or n % 3 == 0: _palomitas(img, x-(u(50) if yo else 0), y+u(16), s*0.72, t+n, 0.15)
    return img

def esc_gafas(e, t, k):
    """Gancho: miras a través de las gafas 3D (sala llena), las bajas y no hay nadie."""
    q = e.get("cuando", 0.3); a = ease((k-q)/0.14); sp = prota(); piel, ps = T(sp["piel"]), T(sp["piel_s"])
    img = _cine_pov(t, lleno=1.0 if a < 0.45 else 0.0); oy = 560+a*760+math.sin(t*2.4)*8; ox = math.sin(t*1.7)*8
    def vidrios(d_):
        for sx, c in ((-1, (240, 40, 60, 70)), (1, (30, 140, 250, 70))): d_.rounded_rectangle([540+ox+sx*260-200, oy-170, 540+ox+sx*260+200, oy+170], radius=50, fill=c)
    capa(img, vidrios); d = ImageDraw.Draw(img)
    for sx in (-1, 1):
        x = 540+ox+sx*260
        d.rounded_rectangle([x-236, oy-206, x+236, oy+206], radius=70, outline=(250, 250, 252), width=44)
        d.rounded_rectangle([x-200, oy-170, x+200, oy+170], radius=50, outline=(206, 40, 56) if sx < 0 else (40, 130, 220), width=10)
    d.rounded_rectangle([540+ox-34, oy-60, 540+ox+34, oy+10], radius=16, fill=(250, 250, 252))
    for sx in (-1, 1):
        hx = 540+ox+sx*490
        d.line([(hx+sx*60, oy+900), (hx, oy+150)], fill=piel, width=170); d.ellipse([hx-96, oy+20, hx+96, oy+230], fill=piel)
        d.line([(hx, oy+110), (hx-sx*76, oy+70)], fill=ps, width=58); d.ellipse([hx-sx*76-29, oy+41, hx-sx*76+29, oy+99], fill=ps)
    golpe = max(0, 1-abs(k-q-0.1)/0.06)
    return zoom(img, 1.03+0.16*ease(k)+0.04*golpe, 0.5, 0.42, dx=math.sin(t*42)*8*golpe)

def esc_cine(e, t, k):
    """modo 'alterna': con gafas lleno / sin gafas vacío (de frente). modo 'giro': se giran todos a la vez hacia ti."""
    q = e.get("cuando", 0.3); golpe = max(0, 1-abs(k-q-0.03)/0.05)
    if e.get("modo") == "giro":
        a = ease((k-q)/0.05)
        img = _cine_pov(t, giro=a, risa=1-ease((k-0.04)/0.05))
        img = zoom(img, 1.05+0.2*ease(k)+0.05*golpe, 0.5, 0.6, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*10)
        return rojo(img, e, k, q, 0.14)
    if e.get("modo") == "alterna":
        g = 1-ease((k-q)/0.05) if k > 0.1 else ease(k/0.07)
        return zoom(_cine_frente(t, lleno=1.0 if g > 0.5 else 0.0, gafas=g), 1.02+0.16*ease(k)+0.03*golpe, 0.5, 0.6, dx=math.sin(t*42)*7*golpe)
    return zoom(_cine_frente(t), 1.04, 0.5, 0.6)

def _linterna(img, hx, hy, s, t):
    """Linterna que te apunta a ti: foco blanco con aros de luz que crecen."""
    u = lambda v: v*s; f = 0.9+0.1*math.sin(t*17); d = ImageDraw.Draw(img)
    d.rounded_rectangle([hx-u(26), hy-u(80), hx+u(26), hy], radius=int(u(8)), fill=(50, 54, 70))
    for rr, al in ((300, 46), (200, 70), (120, 110)): capa(img, lambda d_: d_.ellipse([hx-u(rr)*f, hy-u(rr)*f, hx+u(rr)*f, hy+u(rr)*f], fill=(255, 248, 180, al)))
    ImageDraw.Draw(img).ellipse([hx-u(52), hy-u(52), hx+u(52), hy+u(52)], fill=(255, 255, 240), outline=(50, 54, 70), width=max(2, int(u(8))))

def _yo_acomodador():
    m = malo(); return dict(prota(), gorra=m.get("gorra", (30, 60, 130)), chaleco=m.get("chaleco", (30, 60, 130)), camiseta=m.get("camiseta", (250, 244, 230)), pantalon=m.get("pantalon", (30, 36, 60)))

def _nino5():
    """El niño de la fila 5: tus mismos rizos naranjas y tu camiseta verde (eres tú de pequeño)."""
    sp = prota(); return dict(sp, camiseta=sp.get("camiseta", (50, 170, 120)), pantalon=(60, 80, 140))

def esc_acomodador(e, t, k):
    """El acomodador baja por el pasillo con la linterna y te alumbra. quien: yo (tú con su gorra) | nino (el niño con la gorra)."""
    img = _cine_frente(t, lleno=0.0, prota_=False).filter(ImageFilter.GaussianBlur(6))
    q_ = e.get("quien"); a = ease(k/0.5); s = (0.85+0.65*a)*(0.8 if q_ == "nino" else 1.0); pie = 1200+510*a
    m = _yo_acomodador() if q_ == "yo" else dict(_nino5(), gorra=malo().get("gorra", (30, 60, 130)), chaleco=malo().get("chaleco"), malo=True) if q_ == "nino" else malo()
    cuerpo(img, 540, pie-755*s, s, m, fase=t*6.5, anda=1.0 if k < 0.5 else 0.0, mira=(0, 0.15), sonrisa=0.2+0.75*ease((k-0.35)/0.2), cierre=parpadeo(t, 3.2), pose="linterna", t=t)
    hx, hy = 540+(144+math.sin(t*2)*6)*s, pie-445*s
    _linterna(img, hx, hy+34*s, s, t); ImageDraw.Draw(img).ellipse([hx-28*s, hy-34*s, hx+28*s, hy+14*s], fill=T(m["piel"]))
    return rojo(zoom(img, 1.0+0.2*ease((k-0.35)/0.55), 0.5, 0.36), e, k, 0.5)

def esc_pantalla_cine(e, t, k):
    """En la pantalla sale la propia sala en directo y tú riéndote; tú (de espaldas, abajo) no te ríes."""
    q = e.get("cuando", 0.45); z = ease((k-q)/0.16)
    v = _cine_frente(t, rie=True, malo_=k > 0.82)
    w = 1080-560*z; h = w*500/860; cy = 1010+80*z; cy = min(cy, 1900-h/2); v = v.crop((int(540-w/2), int(cy-h/2), int(540+w/2), int(cy+h/2))).resize((860, 500))
    dv = ImageDraw.Draw(v); dv.rounded_rectangle([24, 22, 330, 80], radius=14, fill=(20, 20, 30))
    if math.sin(t*6) > -0.3: dv.ellipse([42, 38, 68, 64], fill=(240, 40, 50))
    dv.text((84, 51), "EN DIRECTO", font=F(FX, 34), fill=(255, 255, 255), anchor="lm")
    img = _cine_pov(t, lleno=0.0, pantalla=v); sp = prota()
    img = zoom(img, 1.0+0.12*ease(k), 0.5, 0.22)
    d = ImageDraw.Draw(img); hy = 1230+math.sin(t*2)*4
    d.rounded_rectangle([320, hy+190, 760, H+200], radius=130, fill=T(sp["camiseta"])); nuca(img, 540, hy, 165, sp)
    if sp.get("peinado") == "rizos":
        d = ImageDraw.Draw(img); col = T(sp["pelo"])
        for j in range(16): a = math.pi*(0.86+1.28*j/15); d.ellipse([540+math.cos(a)*158-50, hy-14+math.sin(a)*160-50, 540+math.cos(a)*158+50, hy-14+math.sin(a)*160+50], fill=col)
        for j in range(11): a = j*2.4; q_ = 34+j*10; d.arc([540+math.cos(a)*q_-30, hy-20+math.sin(a)*q_-30, 540+math.cos(a)*q_+30, hy-20+math.sin(a)*q_+30], 180, 330, fill=tuple(min(255, c+30) for c in col), width=8)
    return rojo(img, e, k, 0.6, 0.14)

def _chica5():
    return {"sexo": "mujer", "piel": (200, 150, 110), "piel_s": (170, 122, 88), "pelo": (36, 26, 40), "peinado": "largo", "camiseta": (255, 204, 60), "pantalon": (60, 70, 120)}

def esc_fila5(e, t, k):
    """La chica de la fila 5 escondida entre las butacas, sin gafas (imagen de la opción A)."""
    img = _cine_frente(t, lleno=0.0, prota_=False); hy = 860+math.sin(t*3)*8
    d = ImageDraw.Draw(img); d.rounded_rectangle([420, hy+120, 660, 1250], radius=80, fill=T(_chica5()["camiseta"]))
    cabeza(img, 540, hy, 125, _chica5(), t=t, miedo=0.9, mira=(math.sin(t*2.5), 0), cierre=parpadeo(t, 2.6)); d = ImageDraw.Draw(img)
    for x in (320, 540, 760): _butaca_atras(d, x, 1040, 0.88)
    for x in (440, 640): d.rounded_rectangle([x-34, 1020, x+34, 1080], radius=24, fill=T(_chica5()["piel"]))
    d.rounded_rectangle([700, 830, 860, 910], radius=14, fill=(250, 206, 90)); d.text((780, 870), "FILA 5", font=F(FX, 40), fill=(60, 40, 50), anchor="mm")
    return img

def esc_delata(e, t, k):
    """Le señalas al acomodador dónde está ella (imagen de la opción B)."""
    img = _cine_frente(t, lleno=0.0, prota_=False).filter(ImageFilter.GaussianBlur(4)); sp = prota(); hy = 900+math.sin(t*3)*8
    cuerpo(img, 760, 1420-755*1.18, 1.18, malo(), t=t, mira=(-1, 0.1), sonrisa=0.95, cierre=parpadeo(t, 3.1))
    cuerpo(img, 400, 1420-755*1.1, 1.1, sp, t=t, mira=(1, 0), miedo=0.7, cierre=parpadeo(t, 2.4)); d = ImageDraw.Draw(img)
    d.line([(296, 925), (110, hy-40)], fill=T(sp["camiseta"]), width=46); d.ellipse([82, hy-70, 138, hy-14], fill=T(sp["piel"])); d.line([(104, hy-42), (40, hy-62)], fill=T(sp["piel"]), width=20)
    return img

def _pie_fila5(img, t, junta=0.0, mira_ella=0.0):
    """Abajo, de espaldas: tú (izquierda) y la chica de la fila 5 (derecha), cogidos de la mano."""
    sp, ch = prota(), _chica5(); d = ImageDraw.Draw(img); hy = 1040+math.sin(t*2)*5; hx2 = 790+60*(1-junta)
    for x, q_, y in ((300, sp, hy), (hx2, ch, hy+20)): d.rounded_rectangle([x-165, y+150, x+165, H+200], radius=110, fill=T(q_["camiseta"]))
    for q_, x0, x1 in ((sp, 420, 545-70*(1-junta)), (ch, hx2-120, 560+90*(1-junta))):
        d.line([(x0, 1380), (x1, 1190)], fill=tuple(max(0, c-18) for c in T(q_["camiseta"])), width=70); d.ellipse([x1-44, 1146, x1+44, 1234], fill=T(q_["piel"]))
    nuca(img, 300, hy, 130, sp)
    d = ImageDraw.Draw(img); col = T(sp["pelo"])
    if sp.get("peinado") == "rizos":
        for j in range(16): a = math.pi*(0.86+1.28*j/15); d.ellipse([300+math.cos(a)*125-40, hy-11+math.sin(a)*126-40, 300+math.cos(a)*125+40, hy-11+math.sin(a)*126+40], fill=col)
        for j in range(11): a = j*2.4; q_ = 27+j*8; d.arc([300+math.cos(a)*q_-24, hy-16+math.sin(a)*q_-24, 300+math.cos(a)*q_+24, hy-16+math.sin(a)*q_+24], 180, 330, fill=tuple(min(255, c+30) for c in col), width=6)
    if mira_ella > 0.5: cabeza(img, hx2, hy+20, 130, ch, t=t, miedo=0.0, mira=(-0.9, 0.2), cierre=parpadeo(t, 3.4))
    else: nuca(img, hx2, hy+20, 130, ch)

def _directo(t):
    """Lo que sale en la pantalla: tú, solo en la fila, cogiendo la mano de nadie."""
    v = _cine_frente(t, lleno=0.0, prota_=False); sp = prota(); piel = T(sp["piel"]); hy = 1010+math.sin(t*2)*5; d = ImageDraw.Draw(v)
    cam = T(sp["camiseta"]); osc = tuple(max(0, c-22) for c in cam); mx, my = 735+math.sin(t*3)*6, 1130+math.sin(t*2.6)*8
    d.rounded_rectangle([340, hy+118, 560, 1420], radius=60, fill=cam)
    d.line([(365, hy+160), (345, 1300)], fill=osc, width=46); d.line([(535, hy+165), (620, hy+215), (mx-20, my)], fill=osc, width=46, joint="curve")
    d.rounded_rectangle([426, hy+70, 474, hy+140], radius=10, fill=T(sp["piel_s"])); cabeza(v, 450, hy, 100, sp, t=t, miedo=0.2, mira=(0.9, 0.1), cierre=parpadeo(t, 2.3))
    d = ImageDraw.Draw(v); d.ellipse([mx-32, my-32, mx+32, my+32], fill=piel)
    for j in range(4): d.ellipse([mx+8, my-30+j*15, mx+44, my-12+j*15], fill=T(sp["piel_s"]) if j % 2 else piel)
    r = 92+8*math.sin(t*6); d.ellipse([mx+10-r, my-r, mx+10+r, my+r], outline=(240, 50, 60), width=10)
    return v

def _marco_directo(v, t, cx, cy, w):
    h = w*500/860; v = v.crop((int(cx-w/2), int(cy-h/2), int(cx+w/2), int(cy+h/2))).resize((860, 500)); dv = ImageDraw.Draw(v)
    dv.rounded_rectangle([24, 22, 330, 80], radius=14, fill=(20, 20, 30))
    if math.sin(t*6) > -0.3: dv.ellipse([42, 38, 68, 64], fill=(240, 40, 50))
    dv.text((84, 51), "EN DIRECTO", font=F(FX, 34), fill=(255, 255, 255), anchor="lm")
    return v

def esc_mano5(e, t, k):
    """Le das la mano a la chica de la fila 5; en la pantalla, en directo, no hay nadie a tu lado."""
    q = e.get("cuando", 0.5); a = ease((k-q)/0.05); golpe = max(0, 1-abs(k-q-0.03)/0.05)
    v = _marco_directo(_directo(t), t, 570, 1050, 840-120*ease((k-q)/0.4)) if a > 0.5 else _peli(t)
    img = _cine_pov(t, lleno=0.0, pantalla=v)
    img = zoom(img, 1.0+0.06*ease((k-q)/0.35), 0.5, 0.2); _pie_fila5(img, t, junta=ease((k-0.12)/0.2))
    return zoom(img, 1.02+0.1*ease(k)+0.04*golpe, 0.5, 0.3, dx=math.sin(t*42)*8*golpe)

def esc_busca5(e, t, k):
    """Los dos agachados tras las butacas; el acomodador pasa la linterna por encima."""
    img = _cine_frente(t, lleno=0.0, prota_=False).filter(ImageFilter.GaussianBlur(4)); m = malo()
    x = 250+560*ease(k/0.9); s = 0.95; pie = 1210; lado = math.sin(t*1.5)
    cuerpo(img, x, pie-755*s, s, m, fase=t*6, anda=0.8, mira=(lado*0.9, 0.5), sonrisa=0.3+0.65*ease((k-0.45)/0.15), cierre=parpadeo(t, 3.2), pose="linterna", t=t)
    hx, hy = x+(144+math.sin(t*2)*6)*s, pie-445*s; bx = 540+lado*400
    capa(img, lambda d_: d_.polygon([(hx-20, hy), (hx+20, hy), (bx+190, 985), (bx-190, 985)], fill=(255, 246, 170, 120))); capa(img, lambda d_: d_.ellipse([bx-200, 925, bx+200, 1045], fill=(255, 250, 200, 150)))
    d = ImageDraw.Draw(img); d.rounded_rectangle([hx-24, hy-70, hx+24, hy+14], radius=8, fill=(50, 54, 70)); d.ellipse([hx-28, hy-50, hx+28, hy+6], fill=T(m["piel"]))
    for xx in (60, 300, 540, 780, 1020): _butaca_atras(ImageDraw.Draw(img), xx, 985, 1.0)
    b = math.sin(t*9)*3
    for xx, q_, mi in ((370, prota(), 0.6), (700, _chica5(), -0.6)):  # vosotros, más cerca, por debajo del respaldo
        d = ImageDraw.Draw(img); d.rounded_rectangle([xx-140, 1255+b, xx+140, H+200], radius=90, fill=T(q_["camiseta"]))
        cabeza(img, xx, 1105+b, 118, q_, t=t, miedo=0.9, mira=(mi if math.sin(t*1.3) > 0 else lado, -0.8), cierre=parpadeo(t, 2.4, xx*0.01), gotas=0.8)
    return rojo(zoom(img, 1.02+0.12*ease(k), 0.5, 0.55, dx=math.sin(t*1.2)*8), e, k, 0.5, 0.12)

def esc_senalan(e, t, k):
    """Te pones las gafas: la sala está llena y todos os señalan a la vez."""
    q = e.get("cuando", 0.2); a = ease((k-0.02)/(q*0.8)); lleno = k > q; g_ = ease((k-q-0.15)/0.05); golpe = max(0, 1-abs(k-q-0.17)/0.05)
    img = _cine_pov(t, lleno=1.0 if lleno else 0.0, giro=1.0 if lleno else 0.0)
    if lleno and g_ > 0:
        for y, s, xs, n0 in FILAS_C:
            for i, x in enumerate(xs):
                sp = gente(52, n0+i); u = lambda v: v*s; sx = -1 if x > 540 else 1; d = ImageDraw.Draw(img)
                hx = x+sx*u(84); hy = y+u(52)-g_*u(52)+math.sin(t*5+i)*u(5); cam = tuple(max(0, c-20) for c in T(sp["camiseta"]))
                d.ellipse([hx+sx*u(16)-u(54), hy+u(20)-u(50), hx+sx*u(16)+u(54), hy+u(20)+u(50)], fill=cam); d.ellipse([hx-u(42), hy-u(40), hx+u(42), hy+u(44)], fill=T(sp["piel"]))
                for j in range(3): d.arc([hx-u(36), hy-u(4)+j*u(13), hx+u(2), hy+u(16)+j*u(13)], 90, 270, fill=T(sp["piel_s"]), width=max(2, int(u(5))))
                d.ellipse([hx-u(21), hy-u(30), hx+u(21), hy+u(12)], fill=T(sp["piel_s"])); d.ellipse([hx-u(16), hy-u(27), hx+u(16), hy+u(5)], fill=tuple(min(255, c+14) for c in T(sp["piel"])))  # el dedo, hacia ti
    f = ease((k-q-0.02)/0.08)
    if f < 1: _gafas_manos(img, t, 1320-a*760-f*1300)
    img = zoom(img, 1.04+0.2*ease(k)+0.05*golpe, 0.5, 0.6, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*8)
    return rojo(img, e, k, q+0.1, 0.14)

def _gafas_manos(img, t, oy):
    """Las gafas 3D vistas por dentro, con tus dos manos (oy = altura)."""
    sp = prota(); piel, ps = T(sp["piel"]), T(sp["piel_s"]); ox = math.sin(t*1.7)*8
    def vidrios(d_):
        for sx, c in ((-1, (240, 40, 60, 70)), (1, (30, 140, 250, 70))): d_.rounded_rectangle([540+ox+sx*260-200, oy-170, 540+ox+sx*260+200, oy+170], radius=50, fill=c)
    capa(img, vidrios); d = ImageDraw.Draw(img)
    for sx in (-1, 1):
        x = 540+ox+sx*260
        d.rounded_rectangle([x-236, oy-206, x+236, oy+206], radius=70, outline=(250, 250, 252), width=44)
        d.rounded_rectangle([x-200, oy-170, x+200, oy+170], radius=50, outline=(206, 40, 56) if sx < 0 else (40, 130, 220), width=10)
    d.rounded_rectangle([540+ox-34, oy-60, 540+ox+34, oy+10], radius=16, fill=(250, 250, 252))
    for sx in (-1, 1):
        hx = 540+ox+sx*490
        d.line([(hx+sx*60, oy+2400), (hx, oy+150)], fill=piel, width=170); d.ellipse([hx-96, oy+20, hx+96, oy+230], fill=piel)
        d.line([(hx, oy+110), (hx-sx*76, oy+70)], fill=ps, width=58); d.ellipse([hx-sx*76-29, oy+41, hx-sx*76+29, oy+99], fill=ps)

def esc_creditos(e, t, k):
    """Los créditos: protagonista, tú; escrita y dirigida por la chica de la fila 5 (y ella se gira a mirarte)."""
    q = e.get("cuando", 0.62); a = ease((k-q)/0.06); golpe = max(0, 1-abs(k-q-0.04)/0.05)
    v = Image.new("RGB", (860, 500)); degradado(v, (46, 34, 84), (22, 18, 48), 0, 500); d = ImageDraw.Draw(v); rg = rnd(5)
    for _ in range(26): x, y = rg.uniform(0, 860), (rg.uniform(0, 500)-t*26) % 500; d.ellipse([x-3, y-3, x+3, y+3], fill=(110, 96, 170))
    def bloque(y, l1, l2, n=74):
        if -120 < y < 620: d.text((430, y-52), l1, font=F(FB, 36), fill=(190, 190, 225), anchor="mm"); d.text((430, y+16), l2, font=F(FX, n), fill=(255, 214, 60), anchor="mm")
    if a < 0.5:
        y = 250+(1-ease(k/0.12))*330-ease((k-0.38)/0.06)*400
        bloque(y, "PROTAGONISTA", "", 74); (d.text((430, y+40), "TÚ", font=F(FX, 130), fill=(255, 214, 60), anchor="mm") if -120 < y < 620 else None); bloque(y+400, "PÚBLICO", "TODOS LOS QUE", 64)
        if -120 < y+470 < 620: d.text((430, y+488), "LA CREYERON", font=F(FX, 64), fill=(255, 214, 60), anchor="mm")
    else:
        d.text((430, 130), "ESCRITA Y DIRIGIDA POR", font=F(FB, 44), fill=(220, 220, 245), anchor="mm")
        d.text((430, 240), "LA CHICA DE", font=F(FX, 96), fill=(255, 90, 90), anchor="mm"); d.text((430, 350), "LA FILA 5", font=F(FX, 116), fill=(255, 90, 90), anchor="mm")
    img = _cine_pov(t, lleno=0.0, pantalla=v); _pie_fila5(img, t, junta=1.0, mira_ella=1.0 if k > q+0.16 else 0.0)
    return rojo(zoom(img, 1.03+0.1*ease(k)+0.04*golpe, 0.5, 0.3, dx=math.sin(t*42)*8*golpe), e, k, q, 0.12)

def _pantalla_grande(t):
    """La pantalla de cerca, brillando como una puerta."""
    img = Image.new("RGB", (W, H)); _paredes_cine(img, t); d = ImageDraw.Draw(img); d.rectangle([0, 1010, W, H], fill=(96, 60, 110)); d.rectangle([0, 1010, W, 1050], fill=(250, 206, 90))
    d.rounded_rectangle([130, 330, 950, 1010], radius=20, fill=(40, 44, 60)); img.paste(_peli(t).resize((790, 650)), (145, 345))
    for j in range(3): r = 90+((t*120+j*90) % 270); capa(img, lambda d_: d_.ellipse([540-r, 690-r, 540+r, 690+r], outline=(255, 255, 255, int(200*(1-r/360))), width=12))
    return img

def esc_salta5(e, t, k):
    """Saltáis los dos hacia la pantalla, de la mano (opción A)."""
    img = _pantalla_grande(t); hop = abs(math.sin(t*2.4+0.6))*40; hy = 640-hop; d = ImageDraw.Draw(img)
    for x, q_ in ((456, prota()), (624, _chica5())): espaldas(img, x, hy, 0.82, q_, fase=t*8, anda=1.6)
    return img

def esc_empuja5(e, t, k):
    """La empujas a ella hacia la pantalla (opción B)."""
    img = _pantalla_grande(t); v = math.sin(t*3)*8; ch = _chica5(); sp = prota()
    cuerpo(img, 690+v, 700-95, 0.95, ch, t=t, mira=(-1, 0.1), miedo=1.0, pose="saluda")
    cuerpo(img, 350, 700-95, 0.95, dict(sp, mano=(595+v, 880), lado=1), t=t, mira=(1, 0.1), miedo=0.6, pose="mano"); ImageDraw.Draw(img).ellipse([570+v, 852, 626+v, 908], fill=T(sp["piel"]))
    return img

# ---- cine P3: la empujas, entra en la película; el acomodador te da su gorra; ella pide que la saques
def _sala_ella(t, risa=True):
    """Lo que sale en la pantalla: el público riéndose con gafas y, en el centro de la primera fila, la chica de la fila 5."""
    v = _cine_frente(t, rie=True, prota_=False); ch = _chica5(); s = 1.22; x = 540; b = -abs(math.sin(t*9+0.4))*13*s; hy = 1330-215*s+b
    d = ImageDraw.Draw(v); d.rounded_rectangle([x-98, hy+120, x+98, 1420], radius=56, fill=T(ch["camiseta"]))
    cabeza(v, x, hy, 98, ch, t=t, sonrisa=1.0); _boca_risa(v, x, hy, 98, abs(math.sin(t*9+0.4)) if risa else 0.3); gafas3d(v, x, hy, 98)
    r = 150+10*math.sin(t*6); ImageDraw.Draw(v).ellipse([x-r, hy-r, x+r, hy+r], outline=(240, 50, 60), width=12)
    w = 900; h = w*650/790; return v.crop((int(x-w/2), int(1060-h/2), int(x+w/2), int(1060+h/2))).resize((790, 650))

def esc_atraviesa(e, t, k):
    """La empujas: ella atraviesa la pantalla como si fuera agua y aparece dentro de la película, riéndose con gafas."""
    q = e.get("cuando", 0.35); sp = prota(); ch = _chica5(); golpe = max(0, 1-abs(k-q-0.02)/0.05)
    img = _pantalla_grande(t)
    if k >= q:
        img.paste(_sala_ella(t), (145, 345))
    else:
        a = ease(k/q); lay = img.copy(); s = 0.95-0.45*a; x = 690-150*a; pie = 1322-330*a
        cuerpo(lay, x, pie-755*s, s, ch, t=t, mira=(-1, 0.1), miedo=1.0, pose="saluda")
        img = Image.blend(img, lay, 1-ease((a-0.55)/0.45))
    for j in range(4):  # ondas de agua en la pantalla
        r = 40+((k-q*0.6)*900+j*70) % 360
        if k > q*0.6: capa(img, lambda d_, r=r: d_.ellipse([540-r*1.3, 690-r*0.8, 540+r*1.3, 690+r*0.8], outline=(255, 255, 255, int(170*(1-r/400))), width=10))
    v = math.sin(t*3)*6; cuerpo(img, 300, 1500-755*1.0, 1.0, dict(sp, mano=(470+v, 1080), lado=1), t=t, mira=(1, -0.1), miedo=0.3+0.6*ease((k-q)/0.1), pose="mano", cierre=parpadeo(t, 2.6))
    return rojo(zoom(img, 1.02+0.12*ease(k)+0.05*golpe, 0.5, 0.4, dx=math.sin(t*42)*9*golpe), e, k, q, 0.12)

def esc_gorra(e, t, k):
    """El acomodador te pone su gorra y su linterna; él se queda sin gorra, feliz."""
    q = e.get("cuando", 0.35); a = ease((k-q)/0.12); m = malo(); sp = prota()
    img = _cine_frente(t, lleno=0.0, prota_=False).filter(ImageFilter.GaussianBlur(5)); brillo(img, 540, 600, 700, (255, 250, 220), 0.35)
    gc = m.get("gorra", (30, 60, 130))
    yo = dict(sp, gorra=gc, chaleco=m.get("chaleco")) if a > 0.5 else sp; el = dict(m, gorra=None) if a > 0.5 else m
    cuerpo(img, 770, 1450-755*1.12, 1.12, el, t=t, mira=(-1, 0.1), sonrisa=0.4+0.6*a, cierre=parpadeo(t, 3.1))
    cuerpo(img, 330, 1460-755*1.15, 1.15, yo, t=t, mira=(math.sin(t*1.5)*0.6, 0.1), miedo=0.8, cierre=parpadeo(t, 2.4), pose="linterna" if a > 0.5 else "de_pie")
    if 0 < a < 1:  # la gorra vuela de su cabeza a la tuya
        gx = 770-440*a; gy = 1450-755*1.12-20-math.sin(a*math.pi)*160
        d = ImageDraw.Draw(img); d.chord([gx-90, gy-60, gx+90, gy+60], 180, 360, fill=T(gc)); d.rounded_rectangle([gx-10, gy-6, gx+130, gy+14], radius=8, fill=T(gc))
    if a > 0.5:
        hx, hy = 330+144*1.15, 1460-445*1.15; _linterna(img, hx, hy+34*1.15, 0.55, t)
    golpe = max(0, 1-abs(k-q-0.12)/0.05)
    return zoom(img, 1.02+0.12*ease(k)+0.03*golpe, 0.4, 0.45, dx=math.sin(t*40)*6*golpe)

def _mano_dentro(v, t, x, y, s=1.0):
    """Una mano apretada contra la pantalla desde dentro (palma de frente)."""
    ch = _chica5(); p = T(ch["piel"]); ps = T(ch["piel_s"]); d = ImageDraw.Draw(v); u = lambda q: q*s; y += math.sin(t*5)*u(4)
    d.rounded_rectangle([x-u(70), y-u(20), x+u(70), y+u(150)], radius=int(u(50)), fill=p)
    for j, (dx, L) in enumerate(((-54, 120), (-18, 150), (18, 145), (52, 115))): d.rounded_rectangle([x+u(dx)-u(17), y-u(L), x+u(dx)+u(17), y+u(10)], radius=int(u(17)), fill=p)
    d.rounded_rectangle([x+u(60), y+u(10), x+u(130), y+u(50)], radius=int(u(20)), fill=p)
    d.arc([x-u(40), y+u(30), x+u(40), y+u(100)], 200, 340, fill=ps, width=max(2, int(u(6))))
    d.rectangle([x-u(60), y+u(150), x+u(60), y+u(260)], fill=T(ch["camiseta"]))

def esc_creditos2(e, t, k):
    """Créditos otra vez: ACOMODADOR: TÚ. Detrás de las letras, la mano de ella aprieta la pantalla desde dentro."""
    q = e.get("cuando", 0.45); a = ease((k-q)/0.08); golpe = max(0, 1-abs(k-q-0.04)/0.05)
    v = Image.new("RGB", (860, 500)); degradado(v, (46, 34, 84), (22, 18, 48), 0, 500); d = ImageDraw.Draw(v); rg = rnd(7)
    for _ in range(26): x, y = rg.uniform(0, 860), (rg.uniform(0, 500)-t*26) % 500; d.ellipse([x-3, y-3, x+3, y+3], fill=(110, 96, 170))
    if a > 0: _mano_dentro(v, t, 650, 330, 0.9*(0.6+0.4*a)); d = ImageDraw.Draw(v)
    y = 150+(1-ease(k/0.12))*300
    d.text((330, y), "ACOMODADOR", font=F(FB, 50), fill=(220, 220, 245), anchor="mm"); d.text((330, y+130), "TÚ", font=F(FX, 170), fill=(255, 214, 60), anchor="mm")
    img = _cine_pov(t, lleno=0.0, pantalla=v); sp = dict(prota(), gorra=malo().get("gorra", (30, 60, 130)))
    hy = 1230+math.sin(t*2)*4; d = ImageDraw.Draw(img); d.rounded_rectangle([320, hy+190, 760, H+200], radius=130, fill=T(malo().get("chaleco") or sp["camiseta"])); nuca(img, 540, hy, 165, sp)
    gc = T(sp["gorra"]); d = ImageDraw.Draw(img); d.chord([540-178, hy-190, 540+178, hy+50], 180, 360, fill=gc); d.rectangle([540-178, hy-72, 540+178, hy-50], fill=tuple(max(0, c-25) for c in gc))
    return rojo(zoom(img, 1.03+0.1*ease(k)+0.04*golpe, 0.5, 0.25, dx=math.sin(t*42)*8*golpe), e, k, q, 0.14)

def esc_saca5(e, t, k):
    """Opción A: con la linterna, alumbras la mano de dentro de la pantalla para sacarla."""
    img = _pantalla_grande(t); v = _sala_ella(t, risa=False); _mano_dentro(v, t, 395, 300, 1.3); img.paste(v, (145, 345))
    sp = dict(prota(), gorra=malo().get("gorra", (30, 60, 130))); espaldas(img, 300, 1000, 1.05, sp, fase=0, anda=0.0)
    capa(img, lambda d_: d_.polygon([(420, 1330), (460, 1310), (640, 600), (400, 600)], fill=(255, 246, 170, 110)))
    return img

def esc_gorra_tu(e, t, k): return esc_gorra(dict(e, cuando=0.0), t, 1.0)

# ---- cine P4 (FINAL): te quedas de acomodador; un niño con tus rizos no se lo cree; le das la gorra; sales y tienes el pelo blanco
def esc_nino5(e, t, k):
    """El niño de la fila 5 se quita las gafas y te mira, sin miedo."""
    q = e.get("cuando", 0.35); g = ease((k-q)/0.1); golpe = max(0, 1-abs(k-q-0.08)/0.05)
    img = _cine_frente(t, lleno=0.0, prota_=False); hy = 900+math.sin(t*3)*6; ch = _nino5(); r = 112
    d = ImageDraw.Draw(img); d.rounded_rectangle([430, hy+110, 650, 1250], radius=80, fill=T(ch["camiseta"]))
    cabeza(img, 540, hy, r, ch, t=t, miedo=0.1, mira=(0.0, 0.1) if g > 0.5 else (math.sin(t*2), 0), cierre=parpadeo(t, 2.8), sonrisa=0.2)
    gy = hy-(r*0.02)+g*(r*0.25); gx = 540+g*250
    d = ImageDraw.Draw(img)
    for x in (320, 540, 760): _butaca_atras(d, x, 1060, 0.88)
    if g > 0.05: d.line([(600, 1100), (gx+20, gy+90)], fill=T(ch["camiseta"]), width=46); d.ellipse([gx-10, gy+60, gx+50, gy+120], fill=T(ch["piel"]))
    gafas3d(img, gx, gy, r*(1-0.25*g)); d = ImageDraw.Draw(img)
    d.rounded_rectangle([700, 760, 860, 840], radius=14, fill=(250, 206, 90)); d.text((780, 800), "FILA 5", font=F(FX, 40), fill=(60, 40, 50), anchor="mm")
    hx, hy2 = 120, 1500; _linterna(img, hx+60, hy2, 0.9, t)
    capa(img, lambda d_: d_.polygon([(hx+40, hy2-40), (hx+90, hy2-60), (700, hy-160), (380, hy+260)], fill=(255, 246, 170, 70)))
    return zoom(img, 1.02+0.16*ease(k)+0.04*golpe, 0.5, 0.45, dx=math.sin(t*40)*6*golpe)

def esc_gorra_nino(e, t, k):
    """Le pones tu gorra y tu linterna al niño; él sonríe como sonreías tú."""
    q = e.get("cuando", 0.3); a = ease((k-q)/0.12); yo = _yo_acomodador(); ch = _nino5(); gc = yo["gorra"]
    img = _cine_frente(t, lleno=0.0, prota_=False).filter(ImageFilter.GaussianBlur(5)); brillo(img, 540, 600, 700, (255, 250, 220), 0.35)
    el = dict(ch, gorra=gc, malo=k > 0.75) if a > 0.5 else ch; mi = dict(yo, gorra=None) if a > 0.5 else yo
    cuerpo(img, 330, 1450-755*1.12, 1.12, mi, t=t, mira=(1, 0.1), miedo=0.2, sonrisa=0.3+0.5*a, cierre=parpadeo(t, 2.6))
    cuerpo(img, 760, 1460-755*0.82, 0.82, el, t=t, mira=(-0.8, 0.1), miedo=0.1, sonrisa=0.4+0.6*a, cierre=parpadeo(t, 3.0), pose="linterna" if a > 0.5 else "de_pie")
    if 0 < a < 1:
        gx = 330+430*a; gy = 1450-755*1.12-20-math.sin(a*math.pi)*170+a*200
        d = ImageDraw.Draw(img); d.chord([gx-90, gy-60, gx+90, gy+60], 180, 360, fill=T(gc)); d.rounded_rectangle([gx-10, gy-6, gx+130, gy+14], radius=8, fill=T(gc))
    if a > 0.5: hx, hy = 760+144*0.82, 1460-445*0.82; _linterna(img, hx, hy+34*0.82, 0.45, t)
    golpe = max(0, 1-abs(k-q-0.12)/0.05)
    return rojo(zoom(img, 1.02+0.12*ease(k)+0.03*golpe, 0.6, 0.45, dx=math.sin(t*40)*6*golpe), e, k, 0.75, 0.1)

def esc_reflejo_cine(e, t, k):
    """Sales a la calle; en el cristal de la puerta del cine, tu reflejo: pelo blanco y la cara del acomodador."""
    q = e.get("cuando", 0.4); a = ease((k-q)/0.14); golpe = max(0, 1-abs(k-q-0.05)/0.05)
    img = Image.new("RGB", (W, H)); degradado(img, (110, 196, 248), (220, 244, 255), 0, 700); d = ImageDraw.Draw(img)
    d.rectangle([0, 160, W, 1560], fill=(250, 214, 150)); d.rectangle([0, 160, W, 330], fill=(206, 40, 56)); d.rectangle([0, 320, W, 340], fill=(250, 206, 90))
    for i in range(10):
        on = (int(t*5)+i) % 2 == 0; x = 50+i*109; d.ellipse([x-16, 230, x+16, 262], fill=(255, 240, 160) if on else (226, 176, 90))
    d.text((540, 205), "CINE", font=F(FX, 70), fill=(255, 255, 255), anchor="mm")
    d.rectangle([0, 1560, W, H], fill=(200, 200, 192))
    x0, y0, x1, y1 = 150, 420, 930, 1560
    d.rectangle([x0-26, y0-26, x1+26, y1], fill=(180, 150, 90))
    vid = Image.new("RGB", (x1-x0, y1-y0)); degradado(vid, (150, 196, 220), (90, 130, 160), 0, y1-y0)
    sp = prota(); viejo = dict(malo(), gorra=None, chaleco=None, camiseta=sp.get("camiseta"), malo=a > 0.5)
    cur = dict(sp, pelo=tuple(int(c1+(c2-c1)*a) for c1, c2 in zip(T(sp["pelo"]), (235, 235, 240))), peinado="rizos" if a < 0.5 else "corto")
    if a > 0.5: cur = viejo
    vd = ImageDraw.Draw(vid); cx = (x1-x0)//2; vd.rounded_rectangle([cx-240, 820, cx+240, 1300], radius=160, fill=T(sp.get("camiseta", (50, 170, 120))))
    vd.rounded_rectangle([cx-60, 720, cx+60, 860], radius=40, fill=T(cur.get("piel_s", sp["piel_s"])))
    cara(vid, cx, 560, 230, cur, miedo=0.9 if a < 0.5 else 0.0, mira=(0, 0.05), cierre=parpadeo(t, 2.4) if a < 0.5 else 0.0, sonrisa=0.85 if a > 0.5 else None, t=t)
    lay = img.copy(); lay.paste(vid, (x0, y0)); img = Image.blend(img, lay, 0.55+0.25*a)
    d = ImageDraw.Draw(img); d.line([(540, y0), (540, y1)], fill=(180, 150, 90), width=18)
    for j in range(3): capa(img, lambda d_, j=j: d_.polygon([(x0+80+j*230, y0), (x0+150+j*230, y0), (x0+40+j*230, y1), (x0-30+j*230, y1)], fill=(255, 255, 255, 40)))
    return rojo(zoom(img, 1.02+0.25*ease(k)+0.05*golpe, 0.5, 0.42, dx=math.sin(t*42)*8*golpe), e, k, q, 0.14)

# ======================================================================== La biblioteca (23-dic)
FL = "/usr/share/fonts/truetype/google-fonts/Lora-Variable.ttf"
FLI = "/usr/share/fonts/truetype/google-fonts/Lora-Italic-Variable.ttf"
BIB_VERDE, BIB_VERDE_O = (46, 120, 92), (30, 86, 66)
BIB_MADERA, BIB_MADERA_O = (176, 112, 60), (130, 78, 40)
BIB_ROJO = (200, 40, 50)
MINI_Y = {"biblio": 640, "bibliotecaria": 420, "libro": 300, "arranca": 700, "mesa9": 700}

def _estanteria(d, x0, y0, x1, y1, seed=3):
    rg = rnd(seed); d.rectangle([x0, y0, x1, y1], fill=BIB_MADERA_O)
    cols = [(220, 70, 60), (60, 120, 200), (240, 190, 60), (90, 170, 110), (160, 90, 180), (240, 130, 50), (250, 240, 220), (60, 60, 80)]
    hb = (y1-y0)/5
    for f in range(5):
        yb = y0+(f+1)*hb-14; x = x0+16
        while x < x1-30:
            w = rg.randint(22, 44); h = rg.randint(int(hb*0.55), int(hb*0.82))
            d.rectangle([x, yb-h, x+w, yb], fill=rg.choice(cols)); d.line([(x+4, yb-h+16), (x+w-4, yb-h+16)], fill=(255, 255, 255), width=3)
            x += w+rg.randint(2, 6)
        d.rectangle([x0, yb, x1, yb+14], fill=BIB_MADERA)
    d.rectangle([x0-14, y0-20, x1+14, y0+6], fill=BIB_MADERA); d.rectangle([x0-14, y0, x0, y1], fill=BIB_MADERA); d.rectangle([x1, y0, x1+14, y1], fill=BIB_MADERA)

def _pared_biblio(img, t):
    degradado(img, (66, 150, 116), (40, 108, 84), 0, 1000); d = ImageDraw.Draw(img)
    for i, x in enumerate((30, 390, 750)): _estanteria(d, x, 170, x+300, 900, seed=11+i)
    for x in (210, 570, 930):  # lámparas de techo
        d.line([(x, 0), (x, 70)], fill=(40, 40, 40), width=6); d.chord([x-70, 50, x+70, 150], 180, 360, fill=(240, 196, 70))
        brillo(img, x, 130, 160, (255, 240, 180), 0.35); d = ImageDraw.Draw(img)
    d.rounded_rectangle([380, 60, 700, 130], radius=20, fill=(250, 244, 226), outline=BIB_MADERA_O, width=6)
    d.text((540, 96), "SILENCIO", font=F(FX, 48), fill=BIB_VERDE_O, anchor="mm")
    d.rectangle([0, 1000, W, H], fill=(196, 140, 90))
    for j in range(8): d.line([(0, 1010+j*j*16), (W, 1010+j*j*16)], fill=(178, 124, 78), width=4)
    return d

def _libro_rojo(d, x, y, s, pasa=0.0, abierto=True):
    """Libro rojo abierto sobre la mesa (visto de frente, algo inclinado). pasa: 0..1 hoja que gira."""
    u = lambda v: v*s
    if not abierto:
        d.rounded_rectangle([x-u(60), y-u(80), x+u(60), y], radius=int(u(8)), fill=BIB_ROJO); return
    d.polygon([(x-u(120), y-u(70)), (x, y-u(60)), (x, y), (x-u(124), y-u(8))], fill=BIB_ROJO)
    d.polygon([(x+u(120), y-u(70)), (x, y-u(60)), (x, y), (x+u(124), y-u(8))], fill=BIB_ROJO)
    d.polygon([(x-u(108), y-u(66)), (x, y-u(56)), (x, y-u(8)), (x-u(110), y-u(14))], fill=(252, 246, 230))
    d.polygon([(x+u(108), y-u(66)), (x, y-u(56)), (x, y-u(8)), (x+u(110), y-u(14))], fill=(252, 246, 230))
    for j in range(4):
        yy = y-u(48)+j*u(9)
        d.line([(x-u(96), yy-u(2)), (x-u(14), yy+u(1))], fill=(170, 160, 150), width=max(1, int(u(3))))
        d.line([(x+u(14), yy+u(1)), (x+u(96), yy-u(2))], fill=(170, 160, 150), width=max(1, int(u(3))))
    if 0 < pasa < 1:  # la hoja que gira (de derecha a izquierda)
        xe = x+u(108)*math.cos(pasa*math.pi); ye = y-u(66)-u(40)*math.sin(pasa*math.pi)
        d.polygon([(x, y-u(56)), (xe, ye), (xe, ye+u(54)), (x, y-u(8))], fill=(236, 228, 208))

def _lector(img, x, ymesa, s, sp, t, n, levanta=0.0, malo_=False, miedo=0.1):
    d = ImageDraw.Draw(img); u = lambda v: v*s
    cami = T(sp.get("camiseta", (120, 120, 160)))
    d.rounded_rectangle([x-u(80), ymesa-u(190), x+u(80), ymesa+u(40)], radius=int(u(46)), fill=cami)
    d.rounded_rectangle([x-u(18), ymesa-u(226), x+u(18), ymesa-u(180)], radius=int(u(8)), fill=T(sp["piel_s"]))
    hy = ymesa-u(290)+u(26)*(1-levanta)
    mira = (0, 0.95) if levanta < 0.5 else ((540-x)/1400, 0.05)
    spc = dict(sp, malo=True) if malo_ else sp
    cabeza(img, x, hy, u(74), spc, mira=mira, cierre=(0.45 if levanta < 0.5 else 0.0) if not malo_ else 0.0,
           sonrisa=0.3+0.6*levanta if malo_ else None, miedo=miedo, ang=0 if levanta > 0.5 else math.sin(n)*4)

def _biblio(t, k=0.5, levanta=0.0, excepto=-1, pasa=True, sola9=False):
    img = Image.new("RGB", (W, H)); d = _pared_biblio(img, t)
    ciclo = (t % 4.0)/4.0; p = ease((ciclo-0.75)/0.2) if pasa else 0.0
    for fila, (xs, ym, s, n0) in enumerate((((180, 540, 900), 1120, 0.62, 1), ((260, 820), 1430, 0.95, 8))):
        d = ImageDraw.Draw(img)
        for i, x in enumerate(xs):
            n = n0+i; sp = gente(23, n)
            if sola9 and n != 9: continue
            if n == excepto:
                _lector(img, x, ym, s, _aliado9(), t, n, levanta=0.0, miedo=0.9)
            else:
                _lector(img, x, ym, s, sp, t, n, levanta=levanta, malo_=levanta > 0.5)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([20, ym-10*s, W-20, ym+60*s], radius=int(16*s), fill=BIB_MADERA)
        d.rectangle([40, ym+60*s, W-40, ym+120*s], fill=BIB_MADERA_O)
        for i, x in enumerate(xs):
            n = n0+i
            if sola9 and n != 9: continue
            _libro_rojo(d, x, ym+20*s, s*1.25, pasa=p if n != excepto else 0.0)
            for sx in (-1, 1): d.ellipse([x+sx*130*s-24*s, ym-14*s, x+sx*130*s+24*s, ym+30*s], fill=T((gente(23, n) if n != excepto else _aliado9())["piel"]))
            if n == 9: d.rounded_rectangle([x+150*s, ym-50*s, x+250*s, ym-4*s], radius=8, fill=(250, 240, 210)); d.text((x+200*s, ym-27*s), "9", font=F(FX, int(44*s)), fill=BIB_VERDE_O, anchor="mm")
    return img

def _aliado9():
    return {"sexo": "hombre", "piel": (236, 200, 170), "piel_s": (206, 166, 136), "pelo": (230, 230, 236), "peinado": "corto", "camiseta": (240, 200, 80), "pantalon": (60, 60, 80)}

def esc_biblio(e, t, k):
    """modo normal: todos leen el libro rojo y pasan la página a la vez. modo 'giro': levantan la cabeza a la vez y te miran."""
    if e.get("modo") == "giro":
        q = e.get("cuando", 0.3); a = ease((k-q)/0.05); golpe = max(0, 1-abs(k-q-0.03)/0.05)
        img = _biblio(t, k, levanta=a, excepto=9, pasa=a < 0.5)
        return rojo(zoom(img, 1.05+0.2*ease(k)+0.05*golpe, 0.5, 0.5, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*10), e, k, q, 0.14)
    img = _biblio(t, k, excepto=e.get("excepto", -1))
    return zoom(img, 1.02+0.14*ease(k), 0.5, 0.5, dx=math.sin(t*0.7)*14)

def _gafas_finas(img, cx, cy, r):
    d = ImageDraw.Draw(img); w = max(2, int(r*0.06))
    for sx in (-1, 1):
        ex = cx+sx*r*0.36; d.ellipse([ex-r*0.27, cy-r*0.2, ex+r*0.27, cy+r*0.24], outline=(40, 30, 30), width=w)
    d.line([(cx-r*0.09, cy), (cx+r*0.09, cy)], fill=(40, 30, 30), width=w)

def esc_bibliotecaria(e, t, k):
    """La bibliotecaria se acerca por el pasillo con un libro rojo, sonriendo (cara de mala, gafas)."""
    img = Image.new("RGB", (W, H)); _pared_biblio(img, t); img = img.filter(ImageFilter.GaussianBlur(5))
    a = ease(k/0.55); s = 0.9+0.75*a; pie = 1230+520*a; m = malo(); top = pie-755*s
    cuerpo(img, 540, top, s, m, fase=t*5.5, anda=1.0 if k < 0.55 else 0.0, mira=(0, 0.1), sonrisa=0.4+0.55*ease((k-0.3)/0.3), cierre=parpadeo(t, 3.4), t=t)
    hy = top+95*s; _gafas_finas(img, 540, hy+82*s*0.02, 82*s)
    d = ImageDraw.Draw(img); bx, by = 540-150*s, top+(95+300)*s
    d.rounded_rectangle([bx-60*s, by-90*s, bx+60*s, by+20*s], radius=int(8*s), fill=BIB_ROJO); d.line([(bx-40*s, by-70*s), (bx+40*s, by-70*s)], fill=(250, 210, 90), width=max(2, int(5*s)))
    d.ellipse([bx+20*s, by-50*s, bx+70*s, by], fill=T(m["piel"]))
    return rojo(zoom(img, 1.0+0.18*ease((k-0.4)/0.6), 0.5, 0.36), e, k, 0.5)

def _envuelve(d, txt, f, ancho):
    out = []; cur = ""
    for w in txt.split():
        if d.textlength((cur+" "+w).strip(), font=f) > ancho: out.append(cur); cur = w
        else: cur = (cur+" "+w).strip()
    return out+[cur]

def esc_libro(e, t, k, solo_img=False):
    """Primer plano del libro abierto: las frases aparecen escritas solas. letra: True = con tu letra (azul, a mano).
    cierra: momento en que el libro empieza a cerrarse solo. arranca: True = la página arrancada en tu mano."""
    img = Image.new("RGB", (W, H)); degradado(img, (196, 140, 90), (150, 100, 60)); d = ImageDraw.Draw(img); sp = prota()
    q = e.get("cierra"); c = ease((k-q)/0.25)*0.55 if q is not None else 0.0
    oy = math.sin(t*1.5)*6; tiem = (math.sin(t*38)*5)*(0.3+0.7*ease(k/0.5)) if e.get("tiembla", True) else 0
    x0, x1, y0, y1 = 90, 990, 250+oy, 1180+oy
    d.rounded_rectangle([x0-30, y0-26, x1+30, y1+30], radius=30, fill=BIB_ROJO)
    xm = 540
    d.rounded_rectangle([x0, y0, xm-6, y1], radius=16, fill=(252, 246, 230))
    d.rounded_rectangle([xm+6, y0, x1, y1], radius=16, fill=(252, 246, 230))
    d.line([(xm, y0), (xm, y1)], fill=(200, 186, 160), width=10)
    lin = e.get("lineas", []); n = len(lin)
    letra = e.get("letra", False); f = F(FLI if letra else FL, 64 if letra else 58); col = (30, 60, 160) if letra else (40, 30, 30)
    tiempos = [0.06+0.8*i/max(1, n) for i in range(n)]
    yy = y0+70
    for i, (a0, txt) in enumerate(zip(tiempos, lin)):
        if k < a0: break
        rows = _envuelve(d, txt, f, 380); fr = min(1.0, (k-a0)/0.12); tot = sum(len(r) for r in rows); vis = int(tot*fr)
        for r in rows:
            seg = r[:max(0, vis)]; vis -= len(r)
            px = x0+50 if i % 2 == 0 or n <= 2 else x0+50
            if yy > y1-80: px = xm+50
            d.text((px, yy), seg, font=f, fill=col if i < n-1 or not e.get("ultima_roja") else (200, 30, 40), anchor="lm"); yy += 80
        yy += 30
        if yy > y1-80 and xm+50 > x0+50: pass
    # página derecha: más frases (si sobran) o líneas grises de texto todavía sin escribir
    for j in range(9):
        ly = y0+80+j*96
        d.line([(xm+50, ly), (x1-50, ly)], fill=(220, 212, 196), width=8)
    if e.get("arranca"):
        d.polygon([(xm+6, y0), (x1, y0), (x1-60, y0+90), (x1-10, y0+200), (x1-80, y0+340), (xm+6, y0+340)], fill=(150, 100, 60))
    if c > 0:  # la tapa derecha se levanta y empieza a cerrar el libro
        xe = xm+(x1-xm)*math.cos(c*math.pi)
        d.polygon([(xm, y0-26), (xe, y0-26-60*math.sin(c*math.pi)), (xe, y1+30+60*math.sin(c*math.pi)), (xm, y1+30)], fill=(170, 30, 40))
    # tus manos a los lados, temblando
    piel, ps = T(sp.get("piel", (176, 118, 84))), T(sp.get("piel_s", (140, 88, 62))); manga = T(sp.get("camiseta", (88, 70, 118)))
    for sx in (-1, 1):
        hx = 540+sx*440+tiem*sx; hy = 1150+oy
        d.line([(hx+sx*120, H+40), (hx+sx*20, hy+60)], fill=manga, width=170)
        d.rounded_rectangle([hx-80, hy-40, hx+80, hy+120], radius=60, fill=piel)
        d.rounded_rectangle([hx-sx*70-26, hy-90, hx-sx*70+26, hy+10], radius=24, fill=piel); d.line([(hx-sx*60, hy-70), (hx-sx*60, hy-20)], fill=ps, width=6)
    if e.get("arranca"):
        hx = 540+430+tiem; hy = 1300+oy
        d.polygon([(hx-120, hy-330), (hx+60, hy-360), (hx+40, hy-140), (hx-100, hy-120)], fill=(252, 246, 230))
        for j in range(4): d.line([(hx-90, hy-300+j*40), (hx+30, hy-320+j*40)], fill=(30, 60, 160), width=6)
    golpe = max(0, 1-abs(k-(q or 9)-0.05)/0.05)
    return rojo(zoom(img, 1.02+0.14*ease(k)+0.04*golpe, 0.5, 0.45, dx=math.sin(t*40)*6*golpe), e, k, 0.6, 0.12)

def esc_arranca(e, t, k):
    return esc_libro(dict(e, lineas=["Ahora cierras el libro."], letra=True, arranca=True), t, max(k, 0.7))

def esc_mesa9(e, t, k):
    """El aliado de la mesa 9, solo, con la cabeza agachada y un bolígrafo (imagen de la opción B)."""
    img = _biblio(t, k, excepto=9, sola9=True, pasa=False)
    d = ImageDraw.Draw(img); x, ym, s = 820, 1430, 0.95
    d.line([(x+40, ym-10), (x+120, ym-90)], fill=(30, 60, 160), width=14)
    return zoom(img, 1.12, 0.62, 0.62)

ESC = {"tira": esc_tira, "portal23": esc_portal23, "bajan": esc_bajan, "reinicio": esc_reinicio, "cubierta": esc_cubierta, "cubierta_prota": esc_cubierta_prota, "piscina": esc_piscina, "piscina_doble": esc_piscina_doble,
       "noria": esc_noria, "cabina": esc_cabina, "trepa": esc_trepa, "trepa_movil": esc_trepa_movil,
       "movil": esc_movil, "cara": esc_cara, "eleccion": esc_eleccion,
       "comedor": esc_comedor, "comedor_prota": esc_comedor_prota, "capitan": esc_capitan, "foto": esc_foto,
       "bus_carretera": esc_bus_carretera, "bus_interior": esc_bus_interior, "retrovisor": esc_retrovisor,
       "ventana_cabina": esc_ventana_cabina, "reflejo": esc_reflejo, "asiento14": esc_asiento14,
       "puente": esc_puente, "pasajeros": esc_pasajeros, "bajo_agua": esc_bajo_agua,
       "super": esc_super, "caja": esc_caja, "tarta": esc_tarta, "parada": esc_parada,
       "almacen": esc_almacen, "chaleco": esc_chaleco,
       "metro_anden": esc_metro_anden, "portal": esc_portal, "metro_vagon": esc_metro_vagon, "revisor": esc_revisor, "pantalla": esc_pantalla,
       "playa": esc_playa, "dunas": esc_dunas, "playa_orilla": esc_playa_orilla, "socorrista": esc_socorrista, "ola": esc_ola,
       "pelu": esc_pelu, "pelu_prota": esc_pelu_prota, "peluquero": esc_peluquero,
       "casa": esc_casa, "caseta": esc_caseta, "espejo": esc_espejo, "bano": esc_bano, "carnet": esc_carnet,
       "regalo": esc_regalo, "puerta_sale": esc_puerta_sale, "puerta_tu": esc_puerta_tu, "puerta_entra": esc_puerta_entra, "noticia": esc_noticia,
       "gym": esc_gym, "consola": esc_consola, "pulsera": esc_pulsera, "monitora": esc_monitora, "salta": esc_salta,
       "mano7": esc_mano7, "marcos": esc_marcos, "pulsera_yo": esc_pulsera_yo, "pulsera_siete": esc_pulsera_siete, "palanca": esc_palanca, "palanca_baja": esc_palanca_baja, "monitor_tu": esc_monitor_tu,
       "sala": esc_sala, "turno": esc_turno, "enfermera": esc_enfermera, "consulta": esc_consulta, "cambia": esc_cambia, "gracias": esc_gracias, "vuelve": esc_vuelve, "suena": esc_suena, "salida": esc_salida,
       "gafas": esc_gafas, "cine": esc_cine, "acomodador": esc_acomodador, "pantalla_cine": esc_pantalla_cine, "fila5": esc_fila5, "delata": esc_delata,
       "mano5": esc_mano5, "busca5": esc_busca5, "senalan": esc_senalan, "creditos": esc_creditos, "salta5": esc_salta5, "empuja5": esc_empuja5, "calle": esc_calle, "placa": esc_placa,
       "atraviesa": esc_atraviesa, "gorra": esc_gorra, "gorra_tu": esc_gorra_tu, "creditos2": esc_creditos2, "saca5": esc_saca5,
       "nino5": esc_nino5, "gorra_nino": esc_gorra_nino, "reflejo_cine": esc_reflejo_cine}
ESC.update({"biblio": esc_biblio, "bibliotecaria": esc_bibliotecaria, "libro": esc_libro, "arranca": esc_arranca, "mesa9": esc_mesa9})

def esc_sale9(e, t, k):
    """El señor de la mesa 9 en la puerta de SALIDA, sonriendo con cara de malo y diciendo adiós.
    modo 'cierra': las dos hojas de la puerta se van cerrando y tu mano llega por abajo (imagen de la opción A)."""
    img = Image.new("RGB", (W, H)); _pared_biblio(img, t); img = img.filter(ImageFilter.GaussianBlur(6)); d = ImageDraw.Draw(img)
    x0, x1, y0, y1 = 250, 830, 380, 1560
    d.rectangle([x0-40, y0-40, x1+40, y1], fill=BIB_MADERA_O)
    d.rectangle([x0, y0, x1, y1], fill=(255, 250, 225)); brillo(img, 540, 900, 520, (255, 255, 230), 0.55); d = ImageDraw.Draw(img)
    d.rounded_rectangle([400, y0-150, 680, y0-60], radius=18, fill=(40, 160, 90)); d.text((540, y0-105), "SALIDA", font=F(FX, 56), fill=(255, 255, 255), anchor="mm")
    cierra = e.get("modo") == "cierra"; vuelve = e.get("modo") == "vuelve"  # vuelve: se le borra la sonrisa y la puerta se le cierra en la cara
    a = ease(k/0.5)
    esmalo = e.get("quien") == "malo"
    sp = malo() if esmalo else dict(_aliado9(), malo=True); s = 1.05; top = 470
    son = 0.95*(1-ease(k/0.4)) if vuelve else 0.3+0.65*a
    cuerpo(img, 540, top, s, sp, fase=t*3, anda=0.0, mira=(0, 0.1), sonrisa=son, cierre=parpadeo(t, 3.1), pose="de_pie" if vuelve else "saluda", t=t)
    if esmalo: _gafas_finas(img, 540, top+95*s, 82*s)
    d = ImageDraw.Draw(img)
    ab = 1.0-0.78*ease(k/0.9) if cierra else (1.0-ease((k-0.35)/0.45) if vuelve else 1.0)
    hw = (x1-x0)/2*(1-ab)
    if hw > 1:
        d.rectangle([x0, y0, x0+hw, y1], fill=BIB_MADERA); d.rectangle([x1-hw, y0, x1, y1], fill=BIB_MADERA)
        d.line([(x0+hw-30, 900), (x0+hw-30, 1000)], fill=(240, 200, 80), width=12); d.line([(x1-hw+30, 900), (x1-hw+30, 1000)], fill=(240, 200, 80), width=12)
    if cierra:  # tu mano estirada hacia el hueco
        pr = prota(); piel = T(pr.get("piel", (176, 118, 84))); manga = T(pr.get("camiseta", (240, 120, 110)))
        hx, hy = 540+math.sin(t*9)*10, 1500-80*ease(k/0.6)
        d.line([(hx+60, H+60), (hx, hy+60)], fill=manga, width=170); d.rounded_rectangle([hx-80, hy-80, hx+80, hy+90], radius=60, fill=piel)
        for j in range(4): d.rounded_rectangle([hx-74+j*40, hy-150, hx-44+j*40, hy-40], radius=15, fill=piel)
    return rojo(zoom(img, 1.02+0.12*ease(k), 0.5, 0.42, dx=math.sin(t*0.8)*10), e, k, 0.55)

def esc_corre9(e, t, k):
    return esc_sale9(dict(e, modo="cierra"), t, max(k, 0.75))

ESC.update({"sale9": esc_sale9, "corre9": esc_corre9})
MINI_Y.update({"sale9": 400, "corre9": 400})

# ======================================================================== escenas: el hotel (23-dic)
HOT_PARED, HOT_PARED_O = (240, 200, 120), (214, 170, 92)
HOT_MOQ, HOT_MOQ_O = (140, 40, 62), (110, 28, 46)
HOT_PUERTA, HOT_PUERTA_O = (120, 70, 44), (92, 50, 30)
HOT_ORO = (236, 186, 70)
MINI_Y.update({"hotel": 560, "recepcionista": 380, "tarjeta": 400, "mirilla": 560, "puertas": 520, "llama409": 400})

def _pijama(seed, i):
    sp = gente(seed, i); c = random.Random(seed*7+i).choice([(170, 200, 240), (240, 190, 200), (200, 230, 190), (240, 230, 170), (210, 190, 240)])
    sp["camiseta"] = c; sp["pantalon"] = tuple(int(v*0.85) for v in c); return sp

def _puerta_hotel(img, x, num, ab=0.0, quien=None, t=0.0, mira_cam=True, malo_=False, luz=None, led=None, colgador=False, idx=0):
    """Puerta de hotel de frente (x = centro). ab: 0..1 abierta. quien: spec de la persona en el hueco."""
    d = ImageDraw.Draw(img); y0, y1, w = 560, 1262, 270
    d.rectangle([x-w/2-22, y0-22, x+w/2+22, y1], fill=(250, 240, 214))
    d.rectangle([x-w/2, y0, x+w/2, y1], fill=(36, 26, 34))
    if ab > 0:
        brillo(img, x, y1-200, 200, (255, 220, 150), 0.25*ab); d = ImageDraw.Draw(img)
        if quien is not None:
            s = 0.78; top = y1+10-755*s
            cuerpo(img, x, top, s, dict(quien, malo=True) if malo_ else quien, mira=(0, 0.1), cierre=0.0 if malo_ else parpadeo(t, 3.1, idx*0.7),
                   sonrisa=0.85 if malo_ else None, t=t, miedo=0.2)
            d = ImageDraw.Draw(img)
        wv = w*(1-0.82*ab)  # la hoja girada hacia dentro, pegada a la izquierda
        d.polygon([(x-w/2, y0), (x-w/2+wv, y0+40*ab), (x-w/2+wv, y1-40*ab), (x-w/2, y1)], fill=HOT_PUERTA_O)
    else:
        d.rectangle([x-w/2, y0, x+w/2, y1], fill=HOT_PUERTA)
        for yy in (y0+40, y0+380): d.rounded_rectangle([x-w/2+36, yy, x+w/2-36, yy+280], radius=10, outline=HOT_PUERTA_O, width=8)
        d.ellipse([x+w/2-56, 900, x+w/2-30, 926], fill=HOT_ORO); d.rounded_rectangle([x+w/2-90, 904, x+w/2-40, 922], radius=8, fill=HOT_ORO)
        d.ellipse([x-10, y0+110, x+10, y0+130], fill=(30, 26, 30))  # mirilla
        if luz: d.rectangle([x-w/2+10, y1-10, x+w/2-10, y1], fill=(255, 236, 160))
        if colgador:
            d.rounded_rectangle([x+w/2-110, 830, x+w/2-58, 980], radius=10, fill=(230, 60, 60)); d.ellipse([x+w/2-98, 840, x+w/2-70, 868], fill=HOT_PUERTA)
    d.rounded_rectangle([x-62, y0-120, x+62, y0-50], radius=12, fill=HOT_ORO, outline=(150, 100, 30), width=4)
    d.text((x, y0-85), str(num), font=F(FX, 50), fill=(70, 40, 20), anchor="mm")
    # lector de tarjetas
    rx = x+w/2+60; d.rounded_rectangle([rx-26, 840, rx+26, 960], radius=10, fill=(60, 60, 70)); d.rectangle([rx-16, 870, rx+16, 876], fill=(20, 20, 24))
    lc = {"rojo": (240, 40, 40), "verde": (60, 230, 90)}.get(led, (120, 120, 120))
    d.ellipse([rx-9, 920, rx+9, 938], fill=lc)

def _hotel(t, off=0.0, abiertas=0.0, numeros=(409, 410, 411, 412, 413, 414, 415), excepto=409, malos=False, luz409=False):
    img = Image.new("RGB", (W, H)); degradado(img, HOT_PARED, HOT_PARED_O, 0, 1262); d = ImageDraw.Draw(img)
    for x in range(-40, W+60, 60):  # papel pintado a rayas
        xx = (x-off*0.999) % (W+120)-60; d.rectangle([xx, 0, xx+14, 1262], fill=(232, 188, 106))
    d.rectangle([0, 0, W, 90], fill=(250, 240, 214)); d.rectangle([0, 86, W, 100], fill=HOT_ORO)
    d.rectangle([0, 1080, W, 1262], fill=(196, 140, 80)); d.rectangle([0, 1072, W, 1084], fill=HOT_ORO)
    d.rectangle([0, 1262, W, H], fill=HOT_MOQ)
    for j in range(7):
        yy = 1290+j*j*18
        for x in range(-200, W+200, 140):
            xx = (x-off*(1+j*0.15)) % (W+280)-140
            d.polygon([(xx, yy-14-j*2), (xx+24+j*3, yy), (xx, yy+14+j*2), (xx-24-j*3, yy)], fill=HOT_ORO if j % 2 == 0 else HOT_MOQ_O)
    for i, n in enumerate(numeros):
        x = 200+i*420-off
        if -260 < x+210 < W+260:  # aplique de pared entre puertas
            ax = x+210; d.rounded_rectangle([ax-30, 420, ax+30, 500], radius=14, fill=(255, 236, 170)); brillo(img, ax, 450, 120, (255, 240, 190), 0.3); d = ImageDraw.Draw(img)
        if -200 < x < W+200:
            ab = 0.0 if n == excepto else abiertas
            _puerta_hotel(img, x, n, ab=ab, quien=_pijama(5, i) if ab > 0 else None, t=t, malo_=malos, luz=luz409 and n == 409, idx=i, colgador=(n == 410))
            d = ImageDraw.Draw(img)
    return img

def esc_hotel(e, t, k):
    """modo normal: tú andas por el pasillo (00:01). modo 'giro': todas las puertas se abren a la vez, gente en pijama con tu cara de malo; la 409 no."""
    if e.get("modo") == "giro":
        q = e.get("cuando", 0.25); a = ease((k-q)/0.06); golpe = max(0, 1-abs(k-q-0.03)/0.05)
        off = 250-310*ease(k)
        img = _hotel(t, off=off, abiertas=a, malos=a > 0.6, luz409=True)
        return rojo(zoom(img, 1.04+0.1*ease(k)+0.05*golpe, 0.5, 0.5, dx=math.sin(t*40)*10*golpe), e, k, q, 0.14)
    off = 60+520*ease(k)
    img = _hotel(t, off=off)
    sp = prota(); s = 0.95; top = 1700-755*s
    cuerpo(img, 540, top, s, sp, fase=t*5.5, anda=1.0, mira=(math.sin(t*0.9)*0.8, 0.1), cierre=parpadeo(t, 2.9), miedo=0.6, t=t)
    d = ImageDraw.Draw(img)  # reloj digital en la pared
    d.rounded_rectangle([400, 130, 680, 230], radius=16, fill=(30, 26, 30)); d.text((540, 180), "00:01", font=F(FX, 70), fill=(255, 70, 60), anchor="mm")
    return zoom(img, 1.03+0.06*ease(k), 0.5, 0.5, dy=math.sin(t*5.5)*4)

def esc_tarjeta(e, t, k):
    """Primer plano: pasas la tarjeta por tres puertas seguidas. puertas: [[num, rojo|verde], ...]."""
    ps = e.get("puertas", [["412", "rojo"], ["413", "verde"], ["414", "verde"]]); n = len(ps)
    sp_ = e.get("span", 0.55); kp = min(k/sp_, 0.999); j = min(n-1, int(kp*n)); kk = kp*n-j if k < sp_ else 1.0
    img = Image.new("RGB", (W, H)); degradado(img, HOT_PARED, HOT_PARED_O); d = ImageDraw.Draw(img)
    sl = (1-ease(kk/0.18))*700 if j > 0 else 0
    x = 360+sl
    d.rectangle([x-470, 0, x+300, H], fill=(250, 240, 214)); d.rectangle([x-440, 0, x+270, H], fill=HOT_PUERTA)
    d.rounded_rectangle([x-380, 640, x+210, 1500], radius=16, outline=HOT_PUERTA_O, width=14)
    d.rounded_rectangle([x-250, 230, x+90, 420], radius=24, fill=HOT_ORO, outline=(150, 100, 30), width=8)
    d.text((x-80, 325), ps[j][0], font=F(FX, 130), fill=(70, 40, 20), anchor="mm")
    rx, ry = x+470, 760  # lector grande
    d.rounded_rectangle([rx-90, ry, rx+90, ry+400], radius=30, fill=(60, 60, 70)); d.rectangle([rx-60, ry+90, rx+60, ry+108], fill=(16, 16, 20))
    on = kk > 0.42; lc = {"rojo": (250, 40, 40), "verde": (60, 240, 90)}[ps[j][1]] if on else (110, 110, 110)
    if on: brillo(img, rx, ry+300, 120, lc, 0.6); d = ImageDraw.Draw(img)
    d.ellipse([rx-30, ry+270, rx+30, ry+330], fill=lc)
    # mano con la tarjeta: baja por la ranura
    b = ease((kk-0.18)/0.24); hy = ry-260+260*b+math.sin(t*30)*4*ease(k/0.3)
    sp = prota(); piel = T(sp.get("piel", (200, 150, 110))); manga = T(sp.get("camiseta", (80, 120, 200)))
    d.rounded_rectangle([rx-70, hy-30, rx+70, hy+190], radius=10, fill=(250, 250, 252), outline=(200, 200, 210), width=4)
    d.rectangle([rx-70, hy+20, rx+70, hy+50], fill=(140, 40, 62))
    d.line([(rx+160, hy+120), (W+200, hy+700)], fill=manga, width=170)
    d.rounded_rectangle([rx+20, hy+60, rx+200, hy+230], radius=70, fill=piel)
    d.rounded_rectangle([rx-10, hy+80, rx+60, hy+150], radius=30, fill=piel)
    golpe = max(0, 1-abs(kk-0.45)/0.08) if ps[j][1] == "rojo" else 0
    return rojo(zoom(img, 1.02+0.05*kk, 0.5, 0.45, dx=math.sin(t*40)*8*golpe), e, k, 0.7, 0.1)

def esc_recepcionista(e, t, k):
    """El recepcionista viene por el pasillo hacia ti, sonriendo (cara de malo, chaqueta burdeos, placa dorada)."""
    img = _hotel(t, off=260).filter(ImageFilter.GaussianBlur(5))
    a = ease(k/0.55); s = 0.85+0.8*a; pie = 1250+540*a; m = malo(); top = pie-755*s
    cuerpo(img, 540, top, s, m, fase=t*5.0, anda=1.0 if k < 0.55 else 0.0, mira=(0, 0.1), sonrisa=0.45+0.5*ease((k-0.3)/0.3), cierre=parpadeo(t, 3.6), t=t)
    d = ImageDraw.Draw(img); hy = top+95*s
    d.rounded_rectangle([540+20*s, hy+180*s, 540+70*s, hy+200*s], radius=4, fill=HOT_ORO)
    d.polygon([(540-18*s, hy+118*s), (540+18*s, hy+118*s), (540, hy+140*s)], fill=(30, 30, 40))  # pajarita
    d.polygon([(540-18*s, hy+118*s), (540-40*s, hy+104*s), (540-40*s, hy+134*s)], fill=(30, 30, 40)); d.polygon([(540+18*s, hy+118*s), (540+40*s, hy+104*s), (540+40*s, hy+134*s)], fill=(30, 30, 40))
    bx, by = 540+112*s, hy+345*s  # tarjeta en la mano
    d.rounded_rectangle([bx-34*s, by-60*s, bx+34*s, by-4*s], radius=int(6*s), fill=(250, 250, 252)); d.rectangle([bx-34*s, by-46*s, bx+34*s, by-36*s], fill=HOT_MOQ)
    return rojo(zoom(img, 1.0+0.16*ease((k-0.4)/0.6), 0.5, 0.36), e, k, 0.5)

def esc_mirilla(e, t, k):
    """Miras por la mirilla de tu puerta: dentro, tú sentado en tu cama con tu maleta, y te saludas."""
    room = Image.new("RGB", (W, H)); degradado(room, (190, 210, 200), (150, 176, 166), 0, 1150); d = ImageDraw.Draw(room)
    d.rectangle([0, 1150, W, H], fill=HOT_MOQ)
    d.rectangle([700, 300, 1000, 700], fill=(150, 200, 240)); d.rectangle([700, 300, 1000, 700], outline=(250, 250, 250), width=16); d.line([(850, 300), (850, 700)], fill=(250, 250, 250), width=10)
    d.rounded_rectangle([120, 720, 960, 900], radius=30, fill=(130, 80, 50))  # cabecero
    d.rounded_rectangle([90, 960, 990, 1260], radius=30, fill=(250, 250, 250)); d.rectangle([90, 1100, 990, 1260], fill=(200, 60, 80))
    sp = prota(); cv = ease((k-0.45)/0.2)  # se gira hacia la puerta y saluda
    s = 0.9; top = 1180-755*s
    cuerpo(room, 470, top, s, dict(sp, malo=True) if cv > 0.5 else sp, pose="saluda" if cv > 0.5 else "de_pie", mira=(0.0, 0.1) if cv > 0.5 else (0.9, 0.6),
           sonrisa=0.8 if cv > 0.5 else None, cierre=0.0, t=t, miedo=0.1)
    d = ImageDraw.Draw(room)
    d.rounded_rectangle([620, 1040, 900, 1220], radius=20, fill=(60, 120, 200)); d.rounded_rectangle([700, 1010, 820, 1050], radius=12, outline=(40, 80, 150), width=10)  # tu maleta abierta
    for i, c in enumerate([(240, 240, 240), (240, 190, 60), (230, 90, 90)]): d.rounded_rectangle([650+i*80, 1060, 720+i*80, 1110], radius=10, fill=c)
    room = zoom(room, 1.0+0.25*ease(k), 0.45, 0.45)
    # lente: círculo con distorsión suave + negro alrededor
    img = Image.new("RGB", (W, H), (8, 8, 10)); r = 470+math.sin(t*2)*6
    mask = Image.new("L", (W, H), 0); ImageDraw.Draw(mask).ellipse([540-r, 880-r, 540+r, 880+r], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(18)); img.paste(room, (0, -60), mask)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    for i in range(14): ld.ellipse([540-r+i*4, 880-r+i*4, 540+r-i*4, 880+r-i*4], outline=(0, 0, 0, 120-i*8), width=6)
    img.paste(lay, (0, 0), lay)
    golpe = max(0, 1-abs(k-0.5)/0.05)
    return rojo(zoom(img, 1.0+0.03*golpe, 0.5, 0.46, dx=math.sin(t*40)*8*golpe), e, k, 0.5, 0.12)

def esc_puertas(e, t, k): return esc_hotel(dict(e, modo="giro", cuando=0.0), t, 1.0)

def esc_llama409(e, t, k):
    """Tu puño llama a la puerta 409, con luz por debajo (imagen de la opción B)."""
    img = _hotel(t, off=-140, numeros=(409, 410), luz409=True); d = ImageDraw.Draw(img)
    sp = prota(); piel = T(sp.get("piel", (200, 150, 110))); manga = T(sp.get("camiseta", (80, 120, 200)))
    x, y = 200+40+math.sin(t*12)*14, 760
    d.line([(x+80, y+60), (x+520, y+700)], fill=manga, width=130); d.rounded_rectangle([x-60, y-50, x+90, y+90], radius=46, fill=piel)
    for i in range(3): d.line([(x-50, y-20+i*34), (x+40, y-20+i*34)], fill=T(sp.get("piel_s", (160, 110, 80))), width=5)
    return img

ESC.update({"hotel": esc_hotel, "tarjeta": esc_tarjeta, "recepcionista": esc_recepcionista, "mirilla": esc_mirilla, "puertas": esc_puertas, "llama409": esc_llama409})

# ======================================================================== escenas: el hotel P2 (24-dic)
MINI_Y.update({"dentro409": 380, "tarjetas": 500, "cornisa": 700, "llama412": 400})

def _chica409():
    return {"sexo": "mujer", "piel": (236, 196, 168), "piel_s": (206, 162, 136), "pelo": (30, 34, 56), "peinado": "largo", "camiseta": (190, 170, 230), "pantalon": (160, 142, 206)}

_CARDS = {}
def _muro_tarjetas(w, h, seed=3, n=110):
    """Capa RGBA con cientos de tarjetas de hotel pegadas (todas «412»)."""
    key = (w, h, seed, n)
    if key in _CARDS: return _CARDS[key]
    r = random.Random(seed); lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for i in range(n):
        c = Image.new("RGBA", (150, 96), (0, 0, 0, 0)); cd = ImageDraw.Draw(c)
        cd.rounded_rectangle([0, 0, 149, 95], radius=10, fill=(250, 250, 252), outline=(190, 190, 200), width=3)
        cd.rectangle([0, 18, 149, 34], fill=HOT_MOQ); cd.text((75, 66), "412", font=F(FX, 40), fill=(70, 40, 20), anchor="mm")
        c = c.rotate(r.uniform(-28, 28), expand=True, resample=Image.BICUBIC)
        lay.paste(c, (r.randint(-60, w-60), r.randint(-40, h-50)), c)
    _CARDS[key] = lay; return lay

def _cuarto409(t, chica=True, k=0.0, cerca=False):
    img = Image.new("RGB", (W, H)); degradado(img, (190, 210, 200), (150, 176, 166), 0, 1150); d = ImageDraw.Draw(img)
    d.rectangle([0, 1150, W, H], fill=HOT_MOQ)
    img.paste(_muro_tarjetas(W, 1150), (0, 0), _muro_tarjetas(W, 1150)); d = ImageDraw.Draw(img)
    brillo(img, 540, 500, 420, (255, 240, 200), 0.25); d = ImageDraw.Draw(img)
    d.rounded_rectangle([100, 1120, 520, 1300], radius=24, fill=(250, 250, 250)); d.rectangle([100, 1220, 520, 1300], fill=(200, 60, 80))  # cama
    if chica:
        s = 1.25 if cerca else 0.95; top = (1880 if cerca else 1560)-755*s
        cuerpo(img, 560, top, s, _chica409(), mira=(math.sin(t*0.7)*0.15, 0.1), cierre=parpadeo(t, 3.3), miedo=0.7, t=t)
        d = ImageDraw.Draw(img); hy = top+95*s
        # dedo en los labios
        sp = _chica409(); piel = T(sp["piel"])
        d.line([(560+70*s, hy+260*s), (560+10*s, hy+70*s)], fill=T(sp["camiseta"]), width=int(46*s))
        d.rounded_rectangle([560-6*s, hy+30*s, 560+12*s, hy+78*s], radius=int(8*s), fill=piel)
    return img

def esc_dentro409(e, t, k):
    """Dentro de la 409: las paredes llenas de tarjetas «412» y la chica en pijama con el dedo en los labios. modo 'habla': más cerca."""
    cerca = e.get("modo") == "habla"
    img = _cuarto409(t, k=k, cerca=cerca)
    return rojo(zoom(img, 1.03+(0.06 if cerca else 0.12)*ease(k), 0.5, 0.4, dx=math.sin(t*0.9)*8), e, k, 0.6)

def esc_tarjetas(e, t, k):
    """Primer plano de la pared: cientos de tarjetas, todas de la 412; la cámara las recorre."""
    img = Image.new("RGB", (W, H)); degradado(img, (190, 210, 200), (150, 176, 166)); lay = _muro_tarjetas(W+600, H+400, seed=9, n=420)
    img.paste(lay, (int(-300*ease(k)), int(-200+120*ease(k))), lay)
    brillo(img, 540, 900, 600, (255, 240, 200), 0.2)
    return rojo(zoom(img, 1.05+0.25*ease(k), 0.5, 0.5), e, k, 0.55)

def esc_cornisa(e, t, k):
    """Fachada del hotel de día: tú por la cornisa de la cuarta planta hacia la ventana de la 412 (imagen de la opción A)."""
    img = Image.new("RGB", (W, H)); degradado(img, (140, 200, 250), (200, 230, 250), 0, 300); d = ImageDraw.Draw(img)
    d.rectangle([0, 220, W, H], fill=HOT_PARED)
    for x in range(-40, W+60, 60): d.rectangle([x, 220, x+14, H], fill=(232, 188, 106))
    for row, y in enumerate((300, 980, 1660)):
        for i, x in enumerate((60, 430, 800)):
            d.rectangle([x, y, x+240, y+380], fill=(250, 240, 214)); d.rectangle([x+16, y+16, x+224, y+364], fill=(150, 200, 240))
            d.line([(x+120, y+16), (x+120, y+364)], fill=(250, 240, 214), width=8)
            if row == 1:
                d.rounded_rectangle([x+60, y-90, x+180, y-30], radius=10, fill=HOT_ORO); d.text((x+120, y-60), str(410+i), font=F(FX, 40), fill=(70, 40, 20), anchor="mm")
    d.rectangle([0, 1380, W, 1420], fill=(250, 240, 214)); d.rectangle([0, 1420, W, 1440], fill=(196, 150, 90))  # cornisa
    sp = prota(); s = 0.75; cx = 330+260*ease(k)+math.sin(t*3)*6
    cuerpo(img, cx, 1390-755*s, s, sp, fase=t*2, anda=0.4, mira=(0.8, 0.5), cierre=parpadeo(t, 2.7), miedo=1.0, pose="trepa", t=t)
    return zoom(img, 1.03+0.05*ease(k), 0.5, 0.62, dx=math.sin(t*0.7)*8)

def esc_llama412(e, t, k):
    """Tu puño llama a tu propia puerta, la 412 (imagen de la opción B)."""
    img = _hotel(t, off=-140, numeros=(412, 413)); d = ImageDraw.Draw(img)
    sp = prota(); piel = T(sp.get("piel", (200, 150, 110))); manga = T(sp.get("camiseta", (80, 120, 200)))
    x, y = 240+math.sin(t*12)*14, 760
    d.line([(x+80, y+60), (x+520, y+700)], fill=manga, width=130); d.rounded_rectangle([x-60, y-50, x+90, y+90], radius=46, fill=piel)
    for i in range(3): d.line([(x-50, y-20+i*34), (x+40, y-20+i*34)], fill=T(sp.get("piel_s", (160, 110, 80))), width=5)
    return img

_mirilla_orig = esc_mirilla
def esc_mirilla(e, t, k):
    """pasillo: True → por la mirilla de la 409 se ve el pasillo con la gente en pijama (cara de malo) delante de la puerta, llamando."""
    if not e.get("pasillo"): return _mirilla_orig(e, t, k)
    room = _hotel(t, off=200, abiertas=1.0, malos=True).filter(ImageFilter.GaussianBlur(3))
    toc = int(k*3/0.5) if k < 0.5 else 3
    for i, (x, s) in enumerate(((300, 1.0), (780, 1.0), (540, 1.15))):
        top = 1900-755*s; gol = max(0, math.sin(t*9+i))*(k > 0.15)
        cuerpo(room, x, top-gol*6, s, dict(_pijama(11, i), malo=True), mira=(0, 0.1), sonrisa=0.85, cierre=0.0, t=t, miedo=0.0)
    room = zoom(room, 1.0+0.12*ease(k), 0.5, 0.5)
    img = Image.new("RGB", (W, H), (8, 8, 10)); r = 470+math.sin(t*2)*6
    mask = Image.new("L", (W, H), 0); ImageDraw.Draw(mask).ellipse([540-r, 880-r, 540+r, 880+r], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(18)); img.paste(room, (0, -60), mask)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    for i in range(14): ld.ellipse([540-r+i*4, 880-r+i*4, 540+r-i*4, 880+r-i*4], outline=(0, 0, 0, 120-i*8), width=6)
    img.paste(lay, (0, 0), lay)
    golpe = max(0, math.sin(t*9))*(0.15 < k < 0.75)
    return rojo(zoom(img, 1.0+0.02*golpe, 0.5, 0.46, dx=math.sin(t*40)*6*golpe), e, k, 0.3, 0.14)

ESC.update({"dentro409": esc_dentro409, "tarjetas": esc_tarjetas, "cornisa": esc_cornisa, "llama412": esc_llama412, "mirilla": esc_mirilla})

# ======================================================================== escenas: el hotel P3 (25-dic)
MINI_Y.update({"ventana412": 420})

def _cuarto412(t, k, modo):
    """Interior de la 412 visto por la ventana: cama con tu doble (dormido o despierto, cara de malo)."""
    room = Image.new("RGB", (W, H)); degradado(room, (190, 210, 200), (150, 176, 166), 0, 1200); d = ImageDraw.Draw(room)
    d.rectangle([0, 1200, W, H], fill=HOT_MOQ)
    d.rounded_rectangle([700, 360, 940, 700], radius=10, fill=(250, 240, 214)); d.rectangle([730, 390, 910, 670], fill=(236, 186, 70))  # cuadro
    d.rounded_rectangle([140, 640, 940, 860], radius=30, fill=(130, 80, 50))  # cabecero
    d.rounded_rectangle([80, 1120, 300, 1200], radius=10, fill=(60, 120, 200))  # tu maleta
    sp = prota()
    if modo == "duerme" or (modo == "despierta" and k < 0.3):
        d = ImageDraw.Draw(room); d.rounded_rectangle([250, 860, 560, 950], radius=30, fill=(250, 250, 250))  # almohada
        cabeza(room, 400, 880, 70, sp, ang=-12, mira=(0, 0), cierre=1.0, miedo=0.0)
        d = ImageDraw.Draw(room)
        y = 960+math.sin(t*1.6)*6  # respira
        d.rounded_rectangle([110, y, 970, 1250], radius=30, fill=(200, 60, 80)); d.rectangle([110, y, 970, y+40], fill=(250, 250, 250))
    else:
        a = ease((k-0.3)/0.15) if modo == "despierta" else 1.0
        s = 0.92; top = 1330-755*s-140*a
        cuerpo(room, 470, top, s, dict(sp, malo=True), mira=(0.0, 0.1), cierre=0.0, sonrisa=0.85, t=t, miedo=0.0,
               pose="saluda" if k > 0.6 else "de_pie")
        d = ImageDraw.Draw(room)
        d.rounded_rectangle([110, 990, 970, 1250], radius=30, fill=(200, 60, 80)); d.rectangle([110, 990, 970, 1030], fill=(250, 250, 250))
    return room

def _marco_ventana(img, x0, y0, x1, y1, sash=0.0):
    d = ImageDraw.Draw(img)
    d.rectangle([x0-40, y0-40, x1+40, y1+40], outline=(250, 240, 214), width=40)
    d.rectangle([x0-60, y1+40, x1+60, y1+90], fill=(250, 240, 214)); d.rectangle([x0-60, y1+90, x1+60, y1+110], fill=(196, 150, 90))
    if sash > 0:  # hoja de cristal que baja
        h = (y1-y0)*sash; lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        ld.rectangle([x0, y0, x1, y0+h], fill=(180, 220, 250, 90)); ld.rectangle([x0, y0+h-24, x1, y0+h], fill=(250, 240, 214, 255))
        ld.line([(x0+60, y0+40), (x0+200, y0+min(h, 300))], fill=(255, 255, 255, 140), width=14)
        img.paste(lay, (0, 0), lay)

def esc_ventana412(e, t, k):
    """La ventana de la 412 desde la cornisa. modo 'duerme': tú dormido en tu cama · 'despierta': abre los ojos y se incorpora con cara de malo
    · 'fuera': vista desde dentro, la chica de la 409 en la cornisa cierra la ventana y dice adiós."""
    modo = e.get("modo", "duerme"); x0, y0, x1, y1 = 140, 380, 940, 1380
    if modo == "fuera":
        img = Image.new("RGB", (W, H)); degradado(img, (190, 210, 200), (150, 176, 166), 0, 1500); d = ImageDraw.Draw(img)
        d.rectangle([0, 1500, W, H], fill=HOT_MOQ)
        sky = Image.new("RGB", (W, H)); degradado(sky, (140, 200, 250), (210, 236, 252), y0, y1); sd = ImageDraw.Draw(sky)
        for i, xx in enumerate((160, 420, 700)): sd.rectangle([xx, y1-380-i*60, xx+200, y1], fill=(220, 200, 170)); [sd.rectangle([xx+30+c*60, y1-340-i*60+r*90, xx+70+c*60, y1-290-i*60+r*90], fill=(150, 200, 240)) for c in range(3) for r in range(3)]
        s = 0.95; top = y1+40-755*s
        cuerpo(sky, 560, top, s, _chica409(), mira=(0, 0.1), cierre=parpadeo(t, 3.3), sonrisa=0.6, t=t, miedo=0.0, pose="saluda" if k > 0.45 else "trepa")
        img.paste(sky.crop((x0, y0, x1, y1)), (x0, y0))
        _marco_ventana(img, x0, y0, x1, y1, sash=ease((k-0.1)/0.3))
        golpe = max(0, 1-abs(k-0.4)/0.05)
        return rojo(zoom(img, 1.04+0.06*ease(k)+0.04*golpe, 0.5, 0.45, dx=math.sin(t*40)*8*golpe), e, k, 0.4)
    img = Image.new("RGB", (W, H)); degradado(img, HOT_PARED, HOT_PARED_O); d = ImageDraw.Draw(img)
    for x in range(-40, W+60, 60): d.rectangle([x, 0, x+14, H], fill=(232, 188, 106))
    room = _cuarto412(t, k, modo)
    img.paste(room.crop((x0, y0, x1, y1)), (x0, y0))
    _marco_ventana(img, x0, y0, x1, y1)
    d = ImageDraw.Draw(img); d.rounded_rectangle([420, 230, 660, 300], radius=12, fill=HOT_ORO); d.text((540, 265), "412", font=F(FX, 50), fill=(70, 40, 20), anchor="mm")
    # tus manos en el alféizar
    sp = prota(); piel = T(sp.get("piel", (200, 150, 110))); manga = T(sp.get("camiseta", (80, 120, 200)))
    for hx in (300, 780):
        d.line([(hx, H+40), (hx+(0 if hx < 540 else 0), y1+120)], fill=manga, width=150)
        d.rounded_rectangle([hx-70, y1+60, hx+70, y1+170], radius=50, fill=piel)
    zz = 1.03+0.1*ease(k)
    if modo == "despierta":
        golpe = max(0, 1-abs(k-0.32)/0.05)
        return rojo(zoom(img, zz+0.05*golpe, 0.5, 0.45, dx=math.sin(t*40)*10*golpe), e, k, 0.3)
    return rojo(zoom(img, zz, 0.5, 0.5, dx=math.sin(t*0.8)*6), e, k, 0.6)

ESC.update({"ventana412": esc_ventana412})

# ======================================================================== escenas: el colegio (23-dic)
COL_PARED, COL_PARED_O = (150, 206, 236), (112, 172, 214)
COL_PIZ, COL_PIZ_O = (44, 74, 66), (120, 80, 44)
COL_MESA, COL_MESA_O = (246, 176, 60), (200, 132, 36)
COL_SUELO = (236, 214, 170)
MINI_Y.update({"clase": 900, "directora": 380, "fotoclase": 520, "rompe": 520, "vuelta": 520})

def _sobra():
    """El alumno que sobra: piel muy pálida, pelo negro, jersey gris antiguo."""
    return {"piel": (226, 228, 222), "piel_s": (196, 198, 194), "pelo": (16, 16, 20), "peinado": "corto", "camiseta": (120, 124, 130), "pantalon": (50, 50, 60)}

def _pared_clase(img, t, hora="11:58"):
    degradado(img, COL_PARED, COL_PARED_O, 0, 1000); d = ImageDraw.Draw(img)
    d.rectangle([90, 170, 990, 600], fill=COL_PIZ_O); d.rectangle([110, 190, 970, 580], fill=COL_PIZ)
    d.text((540, 290), "FOTO DE CLASE", font=F(FX, 64), fill=(236, 240, 232), anchor="mm")
    d.text((540, 390), "HOY 12:00", font=F(FX, 56), fill=(250, 230, 120), anchor="mm")
    d.text((540, 490), "Que nadie cuente a nadie", font=F(FX, 44), fill=(236, 240, 232), anchor="mm")
    d.rectangle([110, 580, 970, 600], fill=COL_PIZ_O)
    d.ellipse([60, 40, 180, 160], fill=(250, 250, 250), outline=(60, 60, 70), width=8)  # reloj
    d.line([(120, 100), (120, 58)], fill=(30, 30, 30), width=6); d.line([(120, 100), (150, 104)], fill=(200, 40, 40), width=5)
    for i, c in enumerate([(240, 90, 90), (90, 170, 120), (240, 190, 60), (130, 110, 210)]):  # dibujos en la pared
        x = 760+i*76; d.rectangle([x, 50, x+60, 130], fill=(250, 250, 250)); d.ellipse([x+12, 66, x+48, 112], fill=c)
    d.rectangle([0, 1000, W, H], fill=COL_SUELO)
    for j in range(9): d.line([(0, 1010+j*j*14), (W, 1010+j*j*14)], fill=(214, 190, 146), width=4)
    return d

def _alumno(img, x, ym, s, sp, t, n, levanta=0.0, malo_=False, miedo=0.1, mira=None):
    d = ImageDraw.Draw(img); u = lambda v: v*s; up = u(130)*levanta
    d.rounded_rectangle([x-u(80), ym-u(190)-up, x+u(80), ym+u(40)], radius=int(u(46)), fill=T(sp.get("camiseta", (120, 120, 160))))
    d.rounded_rectangle([x-u(18), ym-u(226)-up, x+u(18), ym-u(180)-up], radius=int(u(8)), fill=T(sp["piel_s"]))
    hy = ym-u(290)-up
    spc = dict(sp, malo=True) if malo_ else sp
    if mira is None: mira = (math.sin(t*0.6+n)*0.5, 0.6) if levanta < 0.5 else ((540-x)/1200, 0.15)
    cabeza(img, x, hy, u(74), spc, mira=mira, cierre=0.0 if malo_ else parpadeo(t, 2.6+n*0.13, n*0.37),
           sonrisa=0.85 if malo_ else None, miedo=miedo)
    return hy

def _clase(t, levanta=0.0, cuenta=0.0, tu=True):
    img = Image.new("RGB", (W, H)); d = _pared_clase(img, t)
    filas = (((150, 400, 680, 930), 1150, 0.6, 24), ((210, 540, 870), 1500, 0.95, 28))
    num = []
    for fila, (xs, ym, s, n0) in enumerate(filas):
        for i, x in enumerate(xs):
            es_tu = tu and fila == 1 and i == 1
            if es_tu:
                hy = _alumno(img, x, ym, s, prota(), t, 99, miedo=0.5+0.5*levanta, mira=(math.sin(t*1.3)*0.9, 0.1) if levanta > 0.5 else None)
                num.append((x, hy-110*s, None, s))
            else:
                hy = _alumno(img, x, ym, s, gente(41, fila*10+i), t, fila*10+i, levanta=levanta, malo_=levanta > 0.5)
                num.append((x, hy-110*s-130*s*levanta, n0+i - (1 if fila == 1 and i == 2 else 0), s))
        d = ImageDraw.Draw(img)
        for i, x in enumerate(xs):  # pupitres
            d.rounded_rectangle([x-150*s, ym-10*s, x+150*s, ym+50*s], radius=int(12*s), fill=COL_MESA)
            for sx in (-1, 1): d.rectangle([x+sx*120*s-8*s, ym+50*s, x+sx*120*s+8*s, ym+260*s], fill=COL_MESA_O)
            d.rounded_rectangle([x-60*s, ym-4*s, x+40*s, ym+20*s], radius=int(4*s), fill=(250, 250, 250))
    if cuenta > 0:  # números que aparecen encima de cada cabeza; a ti te saltan
        d = ImageDraw.Draw(img)
        orden = [0, 1, 2, 3, 4, 5, 6]
        for j, idx in enumerate(orden):
            a = ease((cuenta-j/7)/0.1)
            if a <= 0: continue
            x, y, n, s = num[idx]
            if n is None:
                d.text((x, y), "?", font=F(FX, int(150*s)), fill=(255, 70, 60), anchor="mm"); continue
            r = 70*s*a
            d.ellipse([x-r, y-r, x+r, y+r], fill=(255, 220, 60), outline=(40, 30, 20), width=max(2, int(6*s)))
            d.text((x, y), str(n), font=F(FX, int(76*s*a)+1), fill=(40, 30, 20), anchor="mm")
    return img

def esc_clase(e, t, k):
    """modo normal: la clase antes de la foto (tú delante, en el centro). modo 'giro': se levantan a la vez y cuentan; a ti te saltan."""
    if e.get("modo") == "giro":
        q = e.get("cuando", 0.2); a = ease((k-q)/0.06); golpe = max(0, 1-abs(k-q-0.03)/0.05)
        img = _clase(t, levanta=a, cuenta=max(0.0, (k-q-0.08)/0.6))
        return rojo(zoom(img, 1.03+0.12*ease(k)+0.05*golpe, 0.5, 0.6, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*8), e, k, q, 0.14)
    img = _clase(t)
    return zoom(img, 1.02+0.14*ease(k), 0.5, 0.62, dx=math.sin(t*0.7)*14)

def esc_directora(e, t, k):
    """La directora entra en clase sonriendo (cara de mala, gafas, chaqueta morada, carpeta con la foto)."""
    if e.get("fondo") == "sotano":
        img = _sotano(t, linterna=False, luz=ease((k-0.05)/0.08)).filter(ImageFilter.GaussianBlur(4)); _escalera(img)
    else:
        img = Image.new("RGB", (W, H)); _pared_clase(img, t); img = img.filter(ImageFilter.GaussianBlur(5))
    a = ease(k/0.55); s = 0.9+0.75*a; pie = 1230+520*a; m = malo(); top = pie-755*s
    cuerpo(img, 540, top, s, m, fase=t*5.5, anda=1.0 if k < 0.55 else 0.0, mira=(0, 0.1), sonrisa=0.4+0.55*ease((k-0.3)/0.3), cierre=parpadeo(t, 3.4), t=t)
    hy = top+95*s; _gafas_finas(img, 540, hy+82*s*0.02, 82*s)
    d = ImageDraw.Draw(img); bx, by = 540-150*s, top+(95+300)*s
    if e.get("movil"):  # en vez de la carpeta, el móvil encendido en la mano
        bx = 540+150*s
        d.rounded_rectangle([bx-34*s, by-110*s, bx+34*s, by+10*s], radius=int(10*s), fill=(30, 30, 36))
        d.rounded_rectangle([bx-26*s, by-100*s, bx+26*s, by], radius=int(6*s), fill=(160, 220, 255))
        d.ellipse([bx-30*s, by-20*s, bx+30*s, by+40*s], fill=T(m["piel"]))
        return rojo(zoom(img, 1.0+0.18*ease((k-0.4)/0.6), 0.5, 0.36), e, k, 0.5)
    d.rounded_rectangle([bx-70*s, by-100*s, bx+70*s, by+10*s], radius=int(8*s), fill=(250, 250, 250), outline=(60, 60, 70), width=max(2, int(4*s)))
    d.rectangle([bx-56*s, by-86*s, bx+56*s, by-10*s], fill=(120, 180, 230))
    for i in range(3):
        for j in range(4): d.ellipse([bx-50*s+j*28*s, by-80*s+i*24*s, bx-36*s+j*28*s, by-66*s+i*24*s], fill=(240, 210, 180))
    d.ellipse([bx+20*s, by-50*s, bx+70*s, by], fill=T(m["piel"]))
    return rojo(zoom(img, 1.0+0.18*ease((k-0.4)/0.6), 0.5, 0.36), e, k, 0.5)

def _foto(t, k, final=False, roto=0.0, cambio=False, celo=False, mano=True, nueva=None):
    """Tus manos sujetan la foto de clase: 3 filas de 10. El que sobra, detrás de ti, con la mano en tu hombro."""
    img = Image.new("RGB", (W, H)); degradado(img, COL_MESA, COL_MESA_O); d = ImageDraw.Draw(img)
    oy = math.sin(t*1.5)*6; x0, y0, x1, y1 = 70, 330+oy, 1010, 1260+oy
    ph = Image.new("RGB", (int(x1-x0-60), int(y1-y0-60))); pw, phh = ph.size
    degradado(ph, (150, 200, 240), (110, 170, 220), 0, phh); pd = ImageDraw.Draw(ph)
    pd.rectangle([0, int(phh*0.42), pw, phh], fill=(206, 120, 90))  # pared de ladrillo del patio
    for j in range(12):
        for i in range(12): pd.rectangle([i*80+(j % 2)*40, int(phh*0.42)+j*40, i*80+(j % 2)*40+74, int(phh*0.42)+j*40+34], fill=(222, 140, 104))
    pd.rectangle([0, int(phh*0.86), pw, phh], fill=(120, 120, 130))
    sob = _sobra(); tu_i = 4
    for fila, (yy, r) in enumerate(((150, 30), (265, 33), (385, 37))):
        for i in range(10):
            x = 50+i*(pw-100)/9
            es_tu = fila == 2 and i == tu_i
            es_sobra = fila == 1 and i == tu_i
            if es_sobra:
                x = 50+tu_i*(pw-100)/9+18
            if es_tu and final:
                pd.rounded_rectangle([x-r*1.3, yy+r*0.8, x+r*1.3, yy+r*4], radius=int(r), outline=(250, 250, 250), width=3)
                continue
            sp = prota() if es_tu else sob if es_sobra else gente(17, fila*10+i)
            malo_f = es_sobra
            if cambio and es_tu: sp, malo_f = (nueva, False) if nueva else (sob, True)  # él (o una niña nueva) en tu sitio
            elif cambio and es_sobra: sp, malo_f = dict(prota(), piel=(226, 228, 222), piel_s=(196, 198, 194), camiseta=(120, 124, 130)), bool(nueva)  # tú, pálida, detrás
            pd.rounded_rectangle([x-r*1.3, yy+r*0.8, x+r*1.3, yy+r*4.2], radius=int(r), fill=T(sp.get("camiseta", (120, 120, 160))))
            mir = (0.0, 0.2)
            if es_sobra and final: mir = (0.0, 0.9)
            if cambio and es_sobra: mir = (0.0, 0.2) if nueva else (0.0, 0.9)
            cabeza(ph, x, yy, r, dict(sp, malo=True) if malo_f else sp, mira=mir, cierre=0.0, sonrisa=(0.95 if (final or cambio) else 0.6) if malo_f else 0.5, miedo=1.0 if (cambio and es_sobra and not nueva) else 0.0)
            pd = ImageDraw.Draw(ph)
    # la mano del que sobra en tu hombro
    hx = 50+tu_i*(pw-100)/9+10
    if mano: pd.rounded_rectangle([hx-4, 385+37*0.9, hx+30, 385+37*1.6], radius=10, fill=(226, 228, 222) if cambio else sob["piel"])
    if roto > 0:  # rasgadura vertical
        g = int(40*roto); xs = int(pw*0.62)
        pts = [(xs+((-1)**j)*14, j*phh/16) for j in range(17)]
        pd.line(pts, fill=(250, 250, 250), width=g+6)
        if celo:  # tiras de celo cruzando la rotura
            for j in range(5):
                yc = int(phh*(0.12+j*0.19)); cel = Image.new("RGBA", (220, 60), (250, 246, 210, 150))
                ph.paste(cel, (xs-110, yc), cel)
            pd = ImageDraw.Draw(ph)
    d.rounded_rectangle([x0, y0, x1, y1], radius=10, fill=(252, 252, 248))
    img.paste(ph, (int(x0+30), int(y0+30)))
    d = ImageDraw.Draw(img)
    sp = prota(); piel, ps = T(sp.get("piel", (176, 118, 84))), T(sp.get("piel_s", (140, 88, 62))); manga = T(sp.get("camiseta", (88, 70, 118)))
    tiem = math.sin(t*36)*5*(0.3+0.7*ease(k/0.5))
    for sx in (-1, 1):
        hx = 540+sx*(430+roto*60)+tiem*sx; hy = 1200+oy
        d.line([(hx+sx*120, H+40), (hx+sx*20, hy+60)], fill=manga, width=170)
        d.rounded_rectangle([hx-80, hy-40, hx+80, hy+120], radius=60, fill=piel)
        d.rounded_rectangle([hx-sx*70-26, hy-90, hx-sx*70+26, hy+10], radius=24, fill=piel); d.line([(hx-sx*60, hy-70), (hx-sx*60, hy-20)], fill=ps, width=6)
    return img, (x0+30+50+tu_i*(pw-100)/9, y0+30+330)

def esc_fotoclase(e, t, k):
    """Primer plano de la foto. Contador 1..30 encima (pastilla). modo 'final': el que sobra te mira y tu sitio está vacío."""
    fin = e.get("modo") == "final"
    img, (fx, fy) = _foto(t, k, final=fin and k > e.get("cuando", 0.45))
    d = ImageDraw.Draw(img)
    if not fin:
        n = min(30, int(30*ease(k/0.45))+1)
        d.rounded_rectangle([340, 140, 740, 280], radius=40, fill=(255, 70, 60) if n == 30 else (30, 30, 36))
        d.text((540, 210), f"{n} / 29", font=F(FX, 90), fill=(255, 255, 255), anchor="mm")
        if k > 0.5:
            a = ease((k-0.5)/0.12); sx_, sy_ = fx+18, fy-65; r = 52+8*math.sin(t*8)
            d.ellipse([sx_-r, sy_-r, sx_+r, sy_+r], outline=(255, 50, 50), width=int(9*a)+1)
            d.line([(sx_+r*0.7, sy_-r*0.7), (sx_+r*0.7+120*a, sy_-r*0.7-160*a)], fill=(255, 50, 50), width=int(9*a)+1)
        zx, zy = (fx/W, fy/H) if k > 0.55 else (0.5, 0.45)
        return rojo(zoom(img, 1.02+1.0*ease((k-0.55)/0.35), zx, zy), e, k, 0.6, 0.12)
    q = e.get("cuando", 0.45); golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.4+0.6*ease(k), fx/W, fy/H, dx=math.sin(t*40)*8*golpe), e, k, q, 0.14)

def esc_rompe(e, t, k):
    """Opción A: rompes la foto por la mitad. Con "anima": la rasgadura avanza y la mano del hombro desaparece."""
    if e.get("anima"):
        q = e.get("cuando", 0.3); a = ease((k-q)/0.25); golpe = max(0, 1-abs(k-q-0.12)/0.06)
        img, _ = _foto(t, k, roto=a, mano=a < 0.6)
        return rojo(zoom(img, 1.05+0.1*ease(k), 0.5, 0.45, dx=math.sin(t*40)*10*golpe), e, k, q+0.2, 0.1)
    img, _ = _foto(t, 1.0, roto=1.0); return zoom(img, 1.05, 0.5, 0.45)

def esc_mitad(e, t, k):
    """Los dos trozos: en tu sitio está él (sonriendo) y detrás, pálida y con jersey gris, estás tú."""
    q = e.get("cuando", 0.35); c = k > q; golpe = max(0, 1-abs(k-q)/0.05)
    img, (fx, fy) = _foto(t, k, roto=1.0, cambio=c)
    return rojo(zoom(img, 1.5+0.9*ease((k-q)/0.6), fx/W, (fy-60)/H, dx=math.sin(t*40)*8*golpe), e, k, q, 0.14)

def esc_celo(e, t, k):
    """Opción A (P2): pegas los trozos con celo."""
    img, _ = _foto(t, 1.0, roto=1.0, celo=True, mano=False); return zoom(img, 1.05, 0.5, 0.45)

def _sotano(t, linterna=True, luz=0.0):
    """Fondo del sótano: estanterías con cajas por años. Sin linterna y con luz=1, la bombilla del techo encendida."""
    img = Image.new("RGB", (W, H)); degradado(img, (120, 110, 100), (70, 62, 58)); d = ImageDraw.Draw(img)
    for f in range(4):
        y = 260+f*330; d.rectangle([40, y+200, 1040, y+222], fill=(110, 76, 44))
        for i in range(6):
            x = 60+i*165; hh = 150+(i*37+f*53) % 40
            d.rectangle([x, y+200-hh, x+140, y+200], fill=(214, 178, 120), outline=(150, 116, 70), width=4)
            d.text((x+70, y+200-hh/2), str(1990+((i+f*6) % 12)), font=F(FX, 34), fill=(90, 60, 30), anchor="mm")
    if not linterna:
        osc = 0.75*(1-luz)
        img = Image.blend(img, Image.new("RGB", (W, H), (10, 8, 8)), osc); d = ImageDraw.Draw(img)
        d.line([(540, 0), (540, 90)], fill=(40, 40, 40), width=6)
        d.ellipse([505, 80, 575, 160], fill=(255, 240, 170) if luz > 0.5 else (90, 90, 80))
    return img

def _escalera(img):
    d = ImageDraw.Draw(img)
    for j in range(9):  # escalera que baja desde arriba a la izquierda
        x = 20+j*40; y = 300+j*120
        d.polygon([(x, y), (x+300, y), (x+300, y+40), (x, y+40)], fill=(150, 140, 128))
        d.rectangle([x, y+40, x+300, y+120], fill=(96, 88, 80))

def esc_sotano(e, t, k):
    """Opción B (P2): el sótano del colegio, cajas de fotos viejas y una foto en sepia «1996 · 30 ALUMNOS» bajo tu linterna."""
    img = Image.new("RGB", (W, H)); degradado(img, (120, 110, 100), (70, 62, 58)); d = ImageDraw.Draw(img)
    for f in range(4):  # estanterías con cajas
        y = 260+f*330; d.rectangle([40, y+200, 1040, y+222], fill=(110, 76, 44))
        for i in range(6):
            x = 60+i*165; hh = 150+(i*37+f*53) % 40
            d.rectangle([x, y+200-hh, x+140, y+200], fill=(214, 178, 120), outline=(150, 116, 70), width=4)
            d.text((x+70, y+200-hh/2), str(1990+((i+f*6) % 12)), font=F(FX, 34), fill=(90, 60, 30), anchor="mm")
    dark = Image.new("L", (W, H), 150); dd = ImageDraw.Draw(dark)
    lx, ly = 540+math.sin(t*0.9)*60, 900+math.cos(t*0.7)*40
    dd.ellipse([lx-360, ly-360, lx+360, ly+360], fill=0); dark = dark.filter(ImageFilter.GaussianBlur(60))
    img = Image.composite(Image.new("RGB", (W, H), (10, 8, 8)), img, dark); d = ImageDraw.Draw(img)
    x0, y0 = lx-260, ly-200
    d.rectangle([x0, y0, x0+520, y0+380], fill=(236, 222, 190), outline=(120, 90, 60), width=6)
    d.rectangle([x0+20, y0+20, x0+500, y0+300], fill=(170, 130, 90))
    for fila in range(3):
        for i in range(10):
            cx, cy = x0+44+i*48, y0+70+fila*80
            col = (226, 228, 222) if (fila == 1 and i == 4) else (120, 86, 60)
            d.ellipse([cx-16, cy-16, cx+16, cy+16], fill=col); d.rounded_rectangle([cx-20, cy+16, cx+20, cy+56], radius=10, fill=(90, 66, 50))
    d.text((x0+260, y0+340), "1996 · 30 ALUMNOS", font=F(FX, 40), fill=(90, 60, 30), anchor="mm")
    return zoom(img, 1.04+0.08*ease(k), 0.5, 0.5)

def esc_vuelta(e, t, k):
    """Opción B: te das la vuelta; el que sobra asoma por encima de tu hombro."""
    img = Image.new("RGB", (W, H)); _pared_clase(img, t); img = img.filter(ImageFilter.GaussianBlur(8))
    sob = dict(_sobra(), malo=True)
    cuerpo(img, 700, 330, 1.25, sob, mira=(-0.3, 0.1), sonrisa=0.9, cierre=0.0, t=t)
    cuerpo(img, 430, 560, 1.35, prota(), mira=(0.9, 0.0), miedo=1.0, cierre=0.0, t=t)
    d = ImageDraw.Draw(img); d.rounded_rectangle([430+70, 560+95*1.35+150, 430+150, 560+95*1.35+200], radius=20, fill=sob["piel"])
    return img

ESC.update({"clase": esc_clase, "directora": esc_directora, "fotoclase": esc_fotoclase, "rompe": esc_rompe, "vuelta": esc_vuelta,
            "mitad": esc_mitad, "celo": esc_celo, "sotano": esc_sotano})
MINI_Y.update({"mitad": 520, "celo": 520, "sotano": 560})

def esc_foto1996(e, t, k):
    """La foto de 1996 en sepia, en tus manos. modo normal: círculo en la niña de gafas (en tu sitio) y en él, detrás.
    modo 'dorso': le das la vuelta (en "cuando") y se lee «La que sobra se queda» con la firma de la directora."""
    img = _sotano(t, linterna=False, luz=0.0).filter(ImageFilter.GaussianBlur(8)); d = ImageDraw.Draw(img)
    oy = math.sin(t*1.5)*6; x0, y0, x1, y1 = 80, 380+oy, 1000, 1240+oy
    q = e.get("cuando", 0.25); dorso = e.get("modo") == "dorso" and k > q
    golpe = max(0, 1-abs(k-q)/0.05) if e.get("modo") == "dorso" else 0
    d.rectangle([x0, y0, x1, y1], fill=(236, 222, 190), outline=(120, 90, 60), width=8)
    if not dorso:
        ph = Image.new("RGB", (int(x1-x0-60), int(y1-y0-160))); pw, phh = ph.size
        degradado(ph, (190, 160, 120), (150, 116, 80), 0, phh)
        pos = {}
        for fila, (yy, r) in enumerate(((120, 28), (240, 31), (370, 35))):
            for i in range(10):
                x = 46+i*(pw-92)/9
                if fila == 1 and i == 4: x += 18
                if fila == 2 and i == 4: sp = {"piel": (240, 205, 180), "piel_s": (210, 172, 148), "pelo": (60, 40, 30), "peinado": "largo", "camiseta": (200, 200, 200)}
                elif fila == 1 and i == 4: sp = dict(_sobra(), malo=True)
                else: sp = gente(96, fila*10+i)
                ImageDraw.Draw(ph).rounded_rectangle([x-r*1.3, yy+r*0.8, x+r*1.3, yy+r*4.2], radius=int(r), fill=T(sp.get("camiseta", (120, 120, 160))))
                cabeza(ph, x, yy, r, sp, mira=(0, 0.2), cierre=0.0, sonrisa=0.95 if sp.get("malo") else 0.5, miedo=0.0)
                pos[(fila, i)] = (x, yy, r)
        x, yy, r = pos[(2, 4)]; _gafas_finas(ph, x, yy+r*0.05, r)
        hx = pos[(1, 4)][0]-8; ImageDraw.Draw(ph).rounded_rectangle([hx-4, 370+35*0.9, hx+30, 370+35*1.6], radius=10, fill=_sobra()["piel"])
        ph = ImageOps.colorize(ph.convert("L"), (60, 36, 20), (246, 226, 190))
        img.paste(ph, (int(x0+30), int(y0+30))); d = ImageDraw.Draw(img)
        d.text((540, y1-62), "1996 · 30 ALUMNOS", font=F(FX, 52), fill=(90, 60, 30), anchor="mm")
        a = ease((k-0.35)/0.1)
        for (fi, ii), col in (((2, 4), (255, 214, 40)), ((1, 4), (255, 50, 50))):
            if a <= 0: break
            x, yy, r = pos[(fi, ii)]; cx, cy = x0+30+x, y0+30+yy+r; rr = (r*2.2+6*math.sin(t*8))
            d.ellipse([cx-rr, cy-rr*1.2, cx+rr, cy+rr*1.2], outline=col, width=int(8*a)+1)
        fx, fy = (x0+30+pos[(2, 4)][0])/W, (y0+30+pos[(2, 4)][1])/H
        z = 1.04+0.9*ease((k-0.5)/0.4)
    else:
        f = F(FB, 54)
        for j, l in enumerate(("La que sobra", "se queda en el colegio", "para siempre.")):
            d.text((540, y0+240+j*90), l, font=f, fill=(50, 40, 90), anchor="mm")
        a = ease((k-q-0.25)/0.2)
        if a > 0:
            d.text((540, y0+600), "— M. Sanz, 1996", font=F(FX, 50), fill=(50, 40, 90), anchor="mm")
            d.line([(330, y0+650), (330+420*a, y0+650+math.sin(t)*4)], fill=(50, 40, 90), width=5)
        fx, fy, z = 0.5, 0.45, 1.04+0.2*ease((k-q)/0.6)
    sp = prota(); piel = T(sp.get("piel", (176, 118, 84))); manga = T(sp.get("camiseta", (88, 70, 118)))
    for sx in (-1, 1):
        hx = 540+sx*440+math.sin(t*36)*4*sx; hy = 1180+oy
        d.line([(hx+sx*120, H+40), (hx+sx*20, hy+60)], fill=manga, width=170)
        d.rounded_rectangle([hx-80, hy-40, hx+80, hy+120], radius=60, fill=piel)
    return rojo(zoom(img, z, fx, fy, dx=math.sin(t*40)*10*golpe), e, k, q, 0.14)

def esc_bajan_clase(e, t, k):
    """Giro de grupo: tus compañeros bajan la escalera del sótano en fila, a la vez, con cara de malo, y cuentan: a ti te dicen «30»."""
    img = _sotano(t, linterna=False, luz=1.0).filter(ImageFilter.GaussianBlur(3)); _escalera(img)
    q = e.get("cuando", 0.15); n = 6
    for j in range(n):
        a = ease((k-q-j*0.05)/0.35)
        x = 120+j*40+a*(140+j*95); y = 300+j*120*(1-a*0.2)+a*(700-j*40)
        s = 0.55+0.25*a
        cuerpo(img, x, y, s, dict(gente(41, j), malo=True), fase=t*6+j, anda=1.0 if a < 1 else 0.0, mira=(0.3, 0.3), sonrisa=0.9, cierre=0.0, t=t)
    d = ImageDraw.Draw(img); c = (k-q-0.25)/0.45
    for j in range(n):
        if c*n > j:
            x = 120+j*40+(140+j*95); y = 300+j*120*0.8+(700-j*40)-60
            d.ellipse([x-50, y-50, x+50, y+50], fill=(255, 220, 60), outline=(40, 30, 20), width=5)
            d.text((x, y), str(24+j), font=F(FX, 54), fill=(40, 30, 20), anchor="mm")
    if c > 1.0:  # el treinta eres tú: señalan a cámara
        a = ease((c-1.0)/0.15)
        d.text((540, 560), "30", font=F(FX, int(260*a)+1), fill=(255, 70, 60), anchor="mm", stroke_width=10, stroke_fill=(30, 10, 10))
    golpe = max(0, 1-abs(c-1.05)/0.08)
    return rojo(zoom(img, 1.03+0.12*ease(k)+0.05*golpe, 0.5, 0.55, dx=math.sin(t*40)*10*golpe), e, k, q+0.3, 0.14)

def esc_foto2026(e, t, k):
    """Al día siguiente: la foto nueva. En tu sitio, una niña nueva; detrás, pálida, con jersey gris y la mano en su hombro, tú, sonriendo."""
    nueva = {"piel": (200, 150, 110), "piel_s": (170, 122, 88), "pelo": (200, 90, 40), "peinado": "largo", "camiseta": (90, 170, 120)}
    q = e.get("cuando", 0.4)
    img, (fx, fy) = _foto(t, k, cambio=k > q, nueva=nueva)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([340, 140, 740, 280], radius=40, fill=(255, 70, 60))
    d.text((540, 210), "30 / 30", font=F(FX, 90), fill=(255, 255, 255), anchor="mm")
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.05+1.2*ease((k-q)/0.5), fx/W, (fy-60)/H, dx=math.sin(t*40)*8*golpe), e, k, q, 0.14)

ESC.update({"foto1996": esc_foto1996, "bajan_clase": esc_bajan_clase, "foto2026": esc_foto2026})
MINI_Y.update({"foto1996": 520, "bajan_clase": 700, "foto2026": 520})

# ======================================================================== escenas: Nochebuena (25-dic)
NB_PARED, NB_PARED_O = (250, 226, 196), (236, 196, 160)
NB_MANTEL, NB_MANTEL_O = (214, 40, 52), (176, 26, 40)
NB_SUELO = (176, 112, 70)
MINI_Y.update({"mesa_nb": 820, "plato_mas": 600, "abuela_nb": 380, "tarjeta_nb": 560, "cocina_nb": 520, "puerta_nb": 300})

def _abuela(): return malo()

def _pared_nb(img, t, hora="23:40"):
    degradado(img, NB_PARED, NB_PARED_O, 0, 900); d = ImageDraw.Draw(img)
    # ventana de noche con nieve
    d.rounded_rectangle([90, 180, 400, 640], radius=20, fill=(250, 250, 250))
    d.rectangle([110, 200, 380, 620], fill=(40, 60, 130))
    rg = rnd(77)
    for _ in range(34):
        x = 110+rg.random()*270; y = 200+((rg.random()*420+t*(30+rg.random()*30)) % 420)
        r_ = 3+rg.random()*4; d.ellipse([x-r_, y-r_, x+r_, y+r_], fill=(250, 250, 255))
    d.line([(245, 200), (245, 620)], fill=(250, 250, 250), width=10); d.line([(110, 410), (380, 410)], fill=(250, 250, 250), width=10)
    # reloj
    d.ellipse([480, 120, 620, 260], fill=(250, 250, 250), outline=(120, 70, 40), width=10)
    d.line([(550, 190), (550, 142)], fill=(30, 30, 30), width=7); d.line([(550, 190), (528, 214)], fill=(200, 40, 40), width=5)
    d.rounded_rectangle([470, 280, 630, 340], radius=16, fill=(40, 30, 30)); d.text((550, 310), hora, font=F(FX, 40), fill=(255, 220, 90), anchor="mm")
    # árbol de Navidad con luces que parpadean
    for i, (w, y) in enumerate(((120, 330), (170, 470), (220, 620), (260, 780))):
        d.polygon([(860, y-150), (860-w, y), (860+w, y)], fill=(40, 150, 80) if i % 2 == 0 else (30, 130, 70))
    d.rectangle([840, 780, 880, 860], fill=(120, 70, 40))
    d.polygon([(860, 150), (875, 190), (915, 190), (882, 214), (895, 254), (860, 230), (825, 254), (838, 214), (805, 190), (845, 190)], fill=(255, 210, 40))
    luces = [(255, 80, 80), (255, 220, 60), (80, 170, 255), (250, 250, 250)]
    for j in range(26):
        rj = rnd(j*7+3); yy = 230+rj.random()*540; ww = 30+(yy-180)/600*230
        xx = 860+(rj.random()*2-1)*ww*0.8; on = (math.sin(t*3+j*1.7) > -0.2)
        d.ellipse([xx-9, yy-9, xx+9, yy+9], fill=luces[j % 4] if on else (90, 90, 90))
    # guirnalda de luces en la pared
    for j in range(18):
        x = 40+j*60; y = 70+math.sin(j*0.7)*14; on = (math.sin(t*4+j*2.1) > -0.3)
        d.ellipse([x-10, y-10, x+10, y+10], fill=luces[j % 4] if on else (110, 100, 90))
    d.line([(40+j*60, 70+math.sin(j*0.7)*14) for j in range(18)], fill=(60, 90, 50), width=4)
    d.rectangle([0, 900, W, H], fill=NB_SUELO)
    for j in range(10): d.line([(0, 910+j*j*12), (W, 910+j*j*12)], fill=(150, 92, 56), width=4)
    return d

def _plato(d, x, y, s, comida=True, falta=False, tarjeta=None, copa=1.0, t=0.0):
    d.ellipse([x-95*s, y-40*s, x+95*s, y+40*s], fill=(246, 246, 246), outline=(200, 200, 206), width=max(2, int(4*s)))
    d.ellipse([x-60*s, y-24*s, x+60*s, y+24*s], fill=(236, 236, 240))
    if comida:
        for i in range(3):
            if falta and i == 1:
                d.arc([x-30*s+i*24*s, y-16*s, x-2*s+i*24*s, y+12*s], 200, 520, fill=(200, 180, 170), width=max(1, int(3*s)))
                continue
            d.arc([x-34*s+i*24*s, y-16*s, x-4*s+i*24*s, y+14*s], 200, 520, fill=(244, 120, 70), width=max(3, int(9*s)))
    # copa
    cx, cy = x+120*s, y-40*s
    d.polygon([(cx-22*s, cy-60*s), (cx+22*s, cy-60*s), (cx+12*s, cy-10*s), (cx-12*s, cy-10*s)], fill=(230, 236, 246))
    lv = cy-10*s-(50*s)*copa
    d.polygon([(cx-12*s-10*s*copa, lv), (cx+12*s+10*s*copa, lv), (cx+12*s, cy-10*s), (cx-12*s, cy-10*s)], fill=(170, 30, 50))
    d.line([(cx, cy-10*s), (cx, cy+14*s)], fill=(220, 226, 236), width=max(2, int(4*s)))
    if tarjeta is not None:
        d.rounded_rectangle([x-46*s, y-92*s, x+46*s, y-50*s], radius=int(6*s), fill=(255, 250, 236), outline=(200, 160, 60), width=max(1, int(3*s)))
        if tarjeta: d.text((x, y-71*s), tarjeta, font=F(FX, max(8, int(22*s))), fill=(170, 20, 30), anchor="mm")

def _asientos():
    """Asientos: (lado, i, x, y, s). lado -1 izquierda, 1 derecha, 0 cabecera del fondo."""
    out = [(0, 0, 540, 930, 0.42)]
    for lado in (-1, 1):
        for i in range(5):
            f = (i+0.5)/5; y = 920+(1780-920)*f; s = 0.45+0.55*f
            edge = 540+lado*(120+300*f)
            out.append((lado, i, edge+lado*60*s, y, s))
    return out

def _mesa_nb(t, k, giro=0.0, cuenta=0.0, vacia_ocupada=False):
    img = Image.new("RGB", (W, H)); _pared_nb(img, t)
    asi = _asientos(); tu_pos = None
    orden = sorted(asi, key=lambda a: a[3])
    for lado, i, x, y, s in orden:
        ym = y+30*s
        if lado == -1 and i == 4:  # la silla de más: vacía
            d = ImageDraw.Draw(img)
            d.rounded_rectangle([x-70*s, ym-300*s, x+70*s, ym+40*s], radius=int(30*s), fill=(130, 74, 40))
            d.rounded_rectangle([x-50*s, ym-280*s, x+50*s, ym-40*s], radius=int(24*s), fill=(160, 96, 56))
            continue
        if lado == 0:
            sp = _abuela(); n = 50
            _alumno(img, x, ym, s, sp, t, n, malo_=True, miedo=0.0, mira=(-0.5, 0.5) if giro > 0.5 else (0, 0.2))
            hy = ym-290*s; _gafas_finas(img, x, hy+2, 74*s)
            continue
        if lado == -1 and i == 3:
            tu_pos = (x, ym-290*s)
            _alumno(img, x, ym, s, prota(), t, 99, miedo=0.3+0.7*giro, mira=(math.sin(t*1.4)*0.9, 0.1) if giro > 0.5 else (0.7, 0.5))
            continue
        nino = (lado == 1 and i == 2)
        sp = gente(25, (lado+2)*10+i)
        if nino:
            sp = dict(sp, camiseta=(250, 200, 60), pelo=(200, 120, 50), peinado="rizos")
            hy = _alumno(img, x, ym, s*0.72, sp, t, 7, miedo=0.9*giro, mira=(0, 1) if giro > 0.5 else (-0.4, 0.3))
            if giro > 0.5:  # lágrimas
                d = ImageDraw.Draw(img); r = 74*s*0.72
                for sx in (-1, 1):
                    gy = hy+r*0.3+((t*0.9+sx*0.3) % 1)*r*0.8
                    d.ellipse([x+sx*r*0.36-r*0.07, gy-r*0.1, x+sx*r*0.36+r*0.07, gy+r*0.1], fill=(120, 190, 255))
            continue
        tgt = (-0.9 if lado == 1 else 0.6, 0.5)
        _alumno(img, x, ym, s, sp, t, (lado+2)*10+i, levanta=0.25*giro, malo_=giro > 0.5,
                miedo=0.0 if giro > 0.5 else 0.1, mira=tgt if giro > 0.5 else (math.sin(t*0.5+i)*0.5, 0.4))
    d = ImageDraw.Draw(img)
    d.polygon([(420, 880), (660, 880), (960, 1800), (120, 1800)], fill=NB_MANTEL)
    d.polygon([(120, 1800), (960, 1800), (970, 1860), (110, 1860)], fill=NB_MANTEL_O)
    for f in (0.3, 0.6):  # centro de mesa: velas
        y = 880+920*f; s = 0.5+0.5*f
        d.rounded_rectangle([540-16*s, y-90*s, 540+16*s, y], radius=int(6*s), fill=(250, 246, 230))
        fl = 1+0.15*math.sin(t*13+f*9)
        d.ellipse([540-12*s, y-90*s-34*s*fl, 540+12*s, y-90*s], fill=(255, 200, 60))
        brillo(img, 540, y-110*s, int(80*s), (255, 220, 140), 0.25); d = ImageDraw.Draw(img)
    platos = []
    for lado, i, x, y, s in sorted(asi, key=lambda a: a[3]):
        if lado == 0: px, py, ss = 540, 925, 0.4
        else:
            f = (i+0.5)/5; edge = 540+lado*(120+300*f); px, py, ss = edge-lado*85*s, y+20*s, s*0.85
        extra = (lado == -1 and i == 4)
        _plato(d, px, py, ss, falta=extra, tarjeta=("" if extra else None), copa=0.45 if extra else 0.9, t=t)
        platos.append((px, py, ss, extra))
    if cuenta > 0:
        ordn = sorted(platos, key=lambda p: (p[1], p[0]))
        ordn = [p for p in ordn if not p[3]]+[p for p in ordn if p[3]]
        for j, (px, py, ss, extra) in enumerate(ordn):
            a = ease((cuenta-j/11)/0.08)
            if a <= 0: continue
            r = 44*max(0.6, ss)*a; by = py-70*ss
            d.ellipse([px-r, by-r, px+r, by+r], fill=(230, 40, 50) if extra else (255, 220, 60), outline=(40, 30, 20), width=4)
            d.text((px, by), str(j+1), font=F(FX, int(52*max(0.6, ss)*a)+1), fill=(255, 255, 255) if extra else (40, 30, 20), anchor="mm")
    if giro > 0.5 and tu_pos:  # bocadillo de toda la familia
        a = ease((giro-0.5)/0.3)
        capa(img, lambda d_: d_.rounded_rectangle([170, 400-30*(1-a), 910, 560-30*(1-a)], radius=50, fill=(255, 255, 255, int(235*a))))
        d = ImageDraw.Draw(img)
        d.text((540, 480-30*(1-a)), "«YA HA LLEGADO»", font=F(FX, 64), fill=(200, 20, 30), anchor="mm")
    return img

def esc_mesa_nb(e, t, k):
    """La cena: 11 platos y 10 personas. modo 'giro': todos dejan los cubiertos, se giran hacia ti y dicen «Ya ha llegado» (menos el primo pequeño)."""
    if e.get("modo") == "giro":
        q = e.get("cuando", 0.2); a = ease((k-q)/0.06); golpe = max(0, 1-abs(k-q-0.03)/0.05)
        img = _mesa_nb(t, k, giro=0.5+0.5*a if k > q else 0.0)
        if k > q: img = _mesa_nb(t, k, giro=min(1.0, 0.5+0.5*ease((k-q)/0.3)))
        return rojo(zoom(img, 1.04+0.12*ease(k)+0.05*golpe, 0.35, 0.6, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*8), e, k, q, 0.14)
    img = _mesa_nb(t, k, cuenta=max(0.0, (k-0.05)/0.4))
    return zoom(img, 1.02+0.1*ease(k), 0.4, 0.55, dx=math.sin(t*0.7)*12)

def esc_plato_mas(e, t, k):
    """Primer plano del plato de más: tarjeta en blanco, copa medio vacía, falta una gamba… y tu mano con la cola."""
    img = Image.new("RGB", (W, H)); degradado(img, NB_MANTEL, NB_MANTEL_O); d = ImageDraw.Draw(img)
    oy = math.sin(t*1.3)*6
    _plato(d, 470, 920+oy, 3.3, falta=True, tarjeta="", copa=0.45, t=t)
    for sx in (-1, 1):  # cubiertos
        d.rounded_rectangle([470+sx*390-14, 760+oy, 470+sx*390+14, 1120+oy], radius=12, fill=(210, 214, 222))
    sp = prota(); piel = T(sp.get("piel", (230, 180, 150))); manga = T(sp.get("camiseta", (40, 140, 80)))
    a = ease(k/0.25); hx, hy = 860-200*a, 1650-260*a
    d.line([(1150, 2000), (hx+60, hy+70)], fill=manga, width=170)
    d.ellipse([hx-75, hy-75, hx+75, hy+75], fill=piel)
    d.arc([hx-70, hy-110, hx-10, hy-50], 200, 500, fill=(244, 120, 70), width=16)  # cola de gamba entre los dedos
    if e.get("tension"):
        pass
    return rojo(zoom(img, 1.0+0.15*ease(k), 0.5, 0.5), e, k, 0.6)

def esc_abuela_nb(e, t, k):
    """La abuela entra desde la cocina con la bandeja (cara de mala, gafas, rebeca roja)."""
    img = _mesa_nb(t, 0.0).filter(ImageFilter.GaussianBlur(6))
    a = ease(k/0.55); s = 0.9+0.75*a; pie = 1230+520*a; m = _abuela(); top = pie-755*s
    cuerpo(img, 540, top, s, m, fase=t*5, anda=1.0 if k < 0.55 else 0.0, mira=(0, 0.1), sonrisa=0.4+0.55*ease((k-0.3)/0.3), cierre=parpadeo(t, 3.4), t=t)
    hy = top+95*s; _gafas_finas(img, 540, hy+2, 82*s)
    d = ImageDraw.Draw(img); by = top+(95+330)*s
    d.ellipse([540-200*s, by-40*s, 540+200*s, by+40*s], fill=(210, 214, 222), outline=(150, 150, 160), width=max(2, int(5*s)))
    d.ellipse([540-130*s, by-110*s, 540+130*s, by+10*s], fill=(200, 120, 50))  # el pavo
    d.ellipse([540-90*s, by-100*s, 540+20*s, by-50*s], fill=(230, 160, 80))
    for sx in (-1, 1): d.ellipse([540+sx*180*s-26*s, by-20*s, 540+sx*180*s+26*s, by+26*s], fill=T(m["piel"]))
    return rojo(zoom(img, 1.0+0.18*ease((k-0.4)/0.6), 0.5, 0.36), e, k, 0.5)

def esc_tarjeta_nb(e, t, k):
    """La tarjeta del plato de más, que estaba en blanco, se escribe sola: «Para ti». Y suena el timbre."""
    img = Image.new("RGB", (W, H)); degradado(img, NB_MANTEL, NB_MANTEL_O); d = ImageDraw.Draw(img)
    q = e.get("cuando", 0.62)
    golpe = max(0, 1-abs(k-q)/0.06)
    oy = math.sin(t*1.5)*5; x0, y0, x1, y1 = 140, 560+oy, 940, 1060+oy
    d.rounded_rectangle([x0+16, y0+20, x1+16, y1+20], radius=30, fill=(120, 16, 26))
    d.rounded_rectangle([x0, y0, x1, y1], radius=30, fill=(255, 250, 236), outline=(200, 160, 60), width=12)
    d.text((540, y0+80), "· NOCHEBUENA ·", font=F(FX, 44), fill=(200, 160, 60), anchor="mm")
    txt = "Para ti"; n = int(len(txt)*ease((k-0.3)/0.25)+0.001)
    if n > 0: d.text((540, y0+280), txt[:n], font=F(FX, 150), fill=(180, 16, 30), anchor="mm")
    if k > q:
        a = ease((k-q)/0.08)
        for j in range(3):
            rr = 80+((t*200+j*70) % 220)
            d.arc([540-rr, 1500-rr, 540+rr, 1500+rr], 200, 340, fill=(255, 230, 120), width=8)
        d.text((540, 1380), "DING DONG", font=F(FX, int(110*(0.6+0.4*a))), fill=(255, 230, 80), anchor="mm", stroke_width=8, stroke_fill=(40, 10, 10))
    return rojo(zoom(img, 1.0+0.1*ease(k)+0.04*golpe, 0.5, 0.45, dx=math.sin(t*45)*12*golpe), e, k, q, 0.16)

def esc_cocina_nb(e, t, k):
    """Opción A: la ventana de la cocina abierta, de noche, con nieve (y el reloj a las 23:58)."""
    img = Image.new("RGB", (W, H)); degradado(img, (220, 236, 240), (180, 206, 214)); d = ImageDraw.Draw(img)
    d.rounded_rectangle([200, 260, 880, 900], radius=20, fill=(250, 250, 250)); d.rectangle([230, 290, 850, 870], fill=(30, 50, 110))
    rg = rnd(5)
    for _ in range(40):
        x = 230+rg.random()*620; y = 290+((rg.random()*580+t*40) % 580); r_ = 4+rg.random()*5
        d.ellipse([x-r_, y-r_, x+r_, y+r_], fill=(250, 250, 255))
    d.polygon([(850, 290), (1020, 220), (1020, 940), (850, 870)], fill=(200, 230, 250))  # hoja abierta
    d.rectangle([0, 900, W, 1100], fill=(240, 240, 236)); d.rectangle([0, 1100, W, H], fill=(90, 150, 170))
    for i in range(4): d.ellipse([300+i*130, 960, 380+i*130, 1040], fill=(60, 60, 66))  # fogones
    d.text((540, 200), "23:58", font=F(FX, 70), fill=(200, 30, 40), anchor="mm")
    return zoom(img, 1.02+0.06*k, 0.5, 0.4)

def esc_puerta_nb(e, t, k):
    """Opción B: la puerta de casa con corona; detrás del cristal, una silueta que espera."""
    img = Image.new("RGB", (W, H)); degradado(img, NB_PARED, NB_PARED_O); d = ImageDraw.Draw(img)
    d.rectangle([0, 1250, W, H], fill=NB_SUELO)
    d.rounded_rectangle([300, 240, 780, 1260], radius=20, fill=(120, 60, 34)); d.rounded_rectangle([340, 280, 740, 1260], radius=16, fill=(150, 80, 44))
    d.rounded_rectangle([400, 320, 680, 640], radius=14, fill=(230, 236, 210))
    capa(img, lambda d_: [d_.ellipse([490, 380, 590, 480], fill=(20, 20, 26, 200)), d_.rounded_rectangle([450, 460, 630, 640], radius=40, fill=(20, 20, 26, 200))], blur=10)
    d = ImageDraw.Draw(img)
    d.ellipse([440, 680, 640, 880], outline=(40, 140, 70), width=36)
    d.ellipse([520, 840, 560, 880], fill=(220, 30, 40))
    d.ellipse([690, 760, 726, 796], fill=(230, 190, 60))
    return zoom(img, 1.02+0.06*k, 0.5, 0.35)

ESC.update({"mesa_nb": esc_mesa_nb, "plato_mas": esc_plato_mas, "abuela_nb": esc_abuela_nb, "tarjeta_nb": esc_tarjeta_nb,
            "cocina_nb": esc_cocina_nb, "puerta_nb": esc_puerta_nb})
_fondo_antes_nb = fondo
def fondo(nom, t):
    if nom == "nochebuena": return _mesa_nb(t, 0.0)
    return _fondo_antes_nb(nom, t)


# ======================================================================== escenas: El dentista (26-dic)
DT_PARED, DT_PARED_O = (232, 220, 250), (206, 190, 238)
DT_TURQ, DT_TURQ_O = (60, 196, 192), (40, 160, 158)
DT_SUELO = (210, 240, 238)
MINI_Y.update({"radiografia": 560, "sala_dent": 700, "dentista": 380, "espejo_dent": 560, "pinzas_dent": 600, "puerta3_dent": 380})

def _diente(d, x, y, w, h, col=(250, 250, 246), raiz=False, abajo=False):
    d.rounded_rectangle([x-w/2, y-h/2, x+w/2, y+h/2], radius=int(w*0.4), fill=col)
    if raiz:
        sg = -1 if not abajo else 1
        d.polygon([(x-w*0.35, y-sg*h*0.3), (x+w*0.35, y-sg*h*0.3), (x, y-sg*h*1.05)], fill=col)

def _pared_dent(img, t, ventana=True):
    degradado(img, DT_PARED, DT_PARED_O, 0, 1150); d = ImageDraw.Draw(img)
    if ventana:
        d.rounded_rectangle([90, 200, 420, 640], radius=20, fill=(255, 255, 255))
        degradado_ = [(150, 210, 250), (200, 236, 255)]
        for j in range(20):
            c = tuple(int(degradado_[0][i]+(degradado_[1][i]-degradado_[0][i])*j/19) for i in range(3))
            d.rectangle([110, 220+j*20, 400, 240+j*20], fill=c)
        for i, cx in enumerate((180, 330)):
            xx = cx+math.sin(t*0.3+i)*20
            d.ellipse([xx-50, 300+i*60, xx+50, 340+i*60], fill=(255, 255, 255))
        d.line([(255, 220), (255, 620)], fill=(255, 255, 255), width=10); d.line([(110, 420), (400, 420)], fill=(255, 255, 255), width=10)
    # cartel del diente sonriente
    d.rounded_rectangle([500, 170, 760, 470], radius=24, fill=(255, 255, 255), outline=DT_TURQ, width=10)
    bob = math.sin(t*2)*6
    _diente(d, 630, 300+bob, 140, 150, raiz=True)
    for sx in (-1, 1): d.ellipse([630+sx*30-9, 280+bob-9, 630+sx*30+9, 280+bob+9], fill=(40, 40, 50))
    d.arc([595, 290+bob, 665, 340+bob], 20, 160, fill=(40, 40, 50), width=7)
    d.text((630, 430), "¡SONRÍE!", font=F(FX, 34), fill=DT_TURQ_O, anchor="mm")
    # reloj
    d.ellipse([830, 180, 990, 340], fill=(255, 255, 255), outline=(120, 100, 170), width=10)
    d.line([(910, 260), (910, 208)], fill=(30, 30, 30), width=7)
    a = t*1.2; d.line([(910, 260), (910+math.sin(a)*60, 260-math.cos(a)*60)], fill=(220, 50, 50), width=4)
    d.rectangle([0, 1150, W, H], fill=DT_SUELO)
    for j in range(1, 9): d.line([(0, 1150+j*j*12), (W, 1150+j*j*12)], fill=(176, 220, 218), width=4)
    for j in range(-6, 7): d.line([(540+j*90, 1150), (540+j*300, H)], fill=(176, 220, 218), width=4)
    return d

def _maceta(d, x, y, t, mancha=0.0):
    for i in range(6):
        a = -1.3+i*0.52+math.sin(t*1.5+i)*0.05
        d.ellipse([x+math.cos(a-1.57)*0-40+math.sin(a)*90, y-260+abs(math.cos(a))*60, x+40+math.sin(a)*90, y-150+abs(math.cos(a))*60], fill=(60, 160, 80) if i % 2 else (40, 140, 70))
    d.polygon([(x-90, y-140), (x+90, y-140), (x+70, y), (x-70, y)], fill=(220, 120, 80))
    d.rectangle([x-96, y-160, x+96, y-130], fill=(200, 100, 64))
    if mancha > 0:
        d.ellipse([x-60, y-162, x+60*mancha, y-136], fill=(250, 140, 190))
        for j in range(3):
            gy = y-130+((t*0.8+j*0.33) % 1)*120
            d.ellipse([x-50+j*40-7, gy-10, x-50+j*40+7, gy+10], fill=(250, 140, 190))

def _boca_abierta(img, x, hy, r, t, brilla=True):
    d = ImageDraw.Draw(img)
    d.ellipse([x-r*0.44, hy+r*0.32, x+r*0.44, hy+r*1.0], fill=(110, 24, 36))
    d.chord([x-r*0.42, hy+r*0.3, x+r*0.42, hy+r*0.62], 180, 360, fill=(250, 250, 246))
    if brilla:
        gx, gy = x+r*0.04, hy+r*0.46
        brillo(img, gx, gy, int(r*0.7), (255, 220, 120), 0.7+0.3*math.sin(t*8))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([gx-r*0.07, gy-r*0.1, gx+r*0.07, gy+r*0.12], radius=int(r*0.05), fill=(255, 236, 140))

def _sala_dent(t, k=0.5, giro=0.0, tu=True):
    img = Image.new("RGB", (W, H)); _pared_dent(img, t); d = ImageDraw.Draw(img)
    _maceta(d, 960, 1200, t, mancha=1.0 if tu else 0.0)
    filas = (((170, 400, 640), 1050, 0.62), ((230, 560, 860), 1480, 0.95))
    for fila, (xs, ym, s) in enumerate(filas):
        d = ImageDraw.Draw(img)
        for x in xs:  # respaldos de las sillas turquesa
            d.rounded_rectangle([x-115*s, ym-330*s, x+115*s, ym+30*s], radius=int(40*s), fill=DT_TURQ)
            d.rounded_rectangle([x-95*s, ym-310*s, x+95*s, ym-60*s], radius=int(30*s), fill=DT_TURQ_O)
        for i, x in enumerate(xs):
            n = fila*10+i
            es_tu = tu and fila == 1 and i == 2
            nina = fila == 1 and i == 0
            if es_tu:
                hy = _alumno(img, x, ym, s, prota(), t, 99, miedo=0.4, mira=(0.6, 0.3))
                continue
            if nina:
                sp = {"piel": (236, 200, 176), "piel_s": (210, 168, 146), "pelo": (230, 180, 60), "peinado": "largo", "camiseta": (240, 110, 160)}
                hy = _alumno(img, x, ym+30*s, s*0.72, sp, t, 7, miedo=0.9*giro+0.2, mira=(0.9, 0.2) if giro > 0.5 else None)
                r = 74*s*0.72
                if giro > 0.5:  # se tapa la boca
                    d = ImageDraw.Draw(img)
                    for sx in (-1, 1): d.ellipse([x+sx*r*0.22-r*0.3, hy+r*0.35, x+sx*r*0.22+r*0.3, hy+r*0.95], fill=sp["piel"])
                continue
            sp = gente(52, n)
            hy = _alumno(img, x, ym, s, sp, t, n, levanta=0.15*giro, malo_=giro > 0.5, miedo=0.1,
                         mira=((540-x)/900, 0.3) if giro > 0.5 else None)
            r = 74*s
            if giro > 0.5:
                _boca_abierta(img, x, hy-130*s*0.15, r, t+n)
            else:  # vasito de enjuague rosa
                d = ImageDraw.Draw(img)
                cx, cy = x+r*0.9, hy+r*1.7+math.sin(t*1.2+n)*6
                d.polygon([(cx-r*0.22, cy-r*0.3), (cx+r*0.22, cy-r*0.3), (cx+r*0.16, cy+r*0.3), (cx-r*0.16, cy+r*0.3)], fill=(255, 255, 255))
                d.polygon([(cx-r*0.2, cy-r*0.1), (cx+r*0.2, cy-r*0.1), (cx+r*0.16, cy+r*0.3), (cx-r*0.16, cy+r*0.3)], fill=(250, 140, 190))
                d.ellipse([cx-r*0.16, cy+r*0.2, cx+r*0.16, cy+r*0.4], fill=sp["piel"])
    return img

def esc_sala_dent(e, t, k):
    """Sala de espera: todos con su vasito de enjuague rosa; tú lo has escupido en la maceta. modo 'giro': todos abren la boca a la vez y brilla el mismo diente de más (menos la niña, que se tapa la boca)."""
    if e.get("modo") == "giro":
        q = e.get("cuando", 0.2); golpe = max(0, 1-abs(k-q-0.03)/0.05)
        img = _sala_dent(t, k, giro=min(1.0, 0.5+0.5*ease((k-q)/0.3)) if k > q else 0.0, tu=False)
        return rojo(zoom(img, 1.04+0.12*ease(k)+0.05*golpe, 0.45, 0.55, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*8), e, k, q, 0.14)
    img = _sala_dent(t, k)
    return zoom(img, 1.02+0.1*ease(k), 0.6, 0.6, dx=math.sin(t*0.7)*12)

def _radiografia(img, t, cuenta=1.0, marca=1.0):
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([60, 360, 1020, 1060], radius=30, fill=(236, 240, 246))
    d.rounded_rectangle([90, 390, 990, 1030], radius=20, fill=(14, 22, 40))
    capa(img, lambda d_: d_.ellipse([180, 470, 900, 990], fill=(120, 150, 190, 60)), blur=40)
    d = ImageDraw.Draw(img)
    pos = []
    for fila, (yc, sg) in enumerate(((640, -1), (820, 1))):
        for i in range(16):
            f = (i-7.5)/7.5; x = 540+f*370; y = yc+sg*(-abs(f)**2*70)
            w = 40 if abs(f) < 0.3 else 44
            pos.append((x, y, w, 96 if abs(f) < 0.6 else 84, sg))
    for x, y, w, h, sg in pos:
        _diente(d, x, y, w, h, col=(214, 224, 236), raiz=True, abajo=sg > 0)
    ex, ey = 552, 540  # el diente de más, metido en el hueso por encima de los incisivos
    _diente(d, ex, ey, 38, 70, col=(240, 246, 255), raiz=True)
    n = int(33*cuenta)
    orden = sorted(range(32), key=lambda j: (j // 16, j % 16))
    for j in range(min(n, 32)):
        x, y, w, h, sg = pos[orden[j]]
        d.ellipse([x-12, y-12, x+12, y+12], fill=(80, 200, 255))
    if n >= 33:
        a = ease(marca)
        rr = 70+10*math.sin(t*6)
        d.ellipse([ex-rr, ey-rr, ex+rr, ey+rr], outline=(255, 60, 60), width=10)
        brillo(img, ex, ey, 120, (255, 80, 80), 0.3*a); d = ImageDraw.Draw(img)
    d.rounded_rectangle([300, 220, 780, 330], radius=50, fill=(30, 30, 44))
    d.text((540, 275), f"DIENTES: {n}", font=F(FX, 64), fill=(255, 80, 80) if n >= 33 else (255, 255, 255), anchor="mm")
    d.text((540, 1100), "PACIENTE: TÚ", font=F(FX, 44), fill=(80, 60, 130), anchor="mm")

def esc_radiografia(e, t, k):
    """La radiografía en el negatoscopio: se cuentan los dientes uno a uno… y salen 33. El de más, en rojo."""
    img = Image.new("RGB", (W, H)); _pared_dent(img, t, ventana=False)
    img = img.filter(ImageFilter.GaussianBlur(6))
    c = 1.0 if not e.get("cuenta") else min(1.0, 0.03+k/0.55)
    _radiografia(img, t, cuenta=c, marca=(k-0.55)/0.2)
    golpe = max(0, 1-abs(k-0.58)/0.05)
    return rojo(zoom(img, 1.0+0.25*ease((k-0.5)/0.5)+0.03*golpe, 0.51, 0.3, dx=math.sin(t*40)*8*golpe), dict(e, tension=True), k, 0.55, 0.1)

def _consulta_dent(img, t):
    _pared_dent(img, t, ventana=True); d = ImageDraw.Draw(img)
    # sillón de dentista y lámpara
    d.rounded_rectangle([620, 760, 1060, 900], radius=50, fill=DT_TURQ)
    d.rounded_rectangle([900, 560, 1040, 860], radius=50, fill=DT_TURQ_O)
    d.rectangle([800, 900, 860, 1150], fill=(200, 200, 210))
    d.line([(160, 0), (160, 300), (380, 420)], fill=(200, 200, 210), width=18)
    d.ellipse([320, 380, 460, 480], fill=(250, 250, 250), outline=(180, 180, 190), width=8)
    brillo(img, 390, 440, 140, (255, 250, 220), 0.4)

def esc_dentista(e, t, k):
    """El dentista (bata blanca, cara de malo) se acerca con la radiografía y sonríe con la boca cerrada."""
    img = Image.new("RGB", (W, H)); _consulta_dent(img, t); img = img.filter(ImageFilter.GaussianBlur(5))
    a = ease(k/0.5); s = 0.9+0.75*a; anda = 1.0 if k < 0.5 else 0.0; fase = t*5
    m = malo(); top = 1230+520*a-755*s
    cuerpo(img, 540, top, s, m, fase=fase, anda=anda, mira=(0, 0.1), sonrisa=0.1, cierre=parpadeo(t, 3.4), t=t)
    bob = abs(math.sin(fase))*10*s*anda; hy = top+95*s-bob; r = 82*s; cx = 540+0.1*6*s
    d = ImageDraw.Draw(img)
    d.ellipse([cx-r*0.36, hy+r*0.47, cx+r*0.36, hy+r*0.86], fill=T(m["piel"]))
    sw = 0.3+0.15*ease((k-0.35)/0.3)
    d.arc([cx-r*sw*1.4, hy+r*0.25, cx+r*sw*1.4, hy+r*0.72], 15, 165, fill=(90, 30, 34), width=max(3, int(r*0.08)))
    # mascarilla bajada al cuello
    d.rounded_rectangle([cx-r*0.55, hy+r*1.05, cx+r*0.55, hy+r*1.4], radius=int(r*0.15), fill=(150, 220, 230))
    # radiografía en la mano
    hx, hyy = 540-98*s, hy+345*s
    d.rounded_rectangle([hx-120*s, hyy-200*s, hx+40*s, hyy-20*s], radius=int(10*s), fill=(20, 28, 48))
    for i in range(8):
        d.rounded_rectangle([hx-105*s+i*18*s, hyy-140*s, hx-93*s+i*18*s, hyy-110*s], radius=int(4*s), fill=(214, 224, 236))
    d.ellipse([hx-48*s, hyy-178*s, hx-28*s, hyy-158*s], outline=(255, 60, 60), width=max(2, int(4*s)))
    return rojo(zoom(img, 1.0+0.18*ease((k-0.4)/0.6), 0.5, 0.36), e, k, 0.5)

def esc_espejo_dent(e, t, k):
    """Primer plano de tu boca en el espejo: el diente de más… abre un ojo."""
    img = Image.new("RGB", (W, H)); degradado(img, DT_PARED, DT_PARED_O); d = ImageDraw.Draw(img)
    for j in range(0, W, 120):
        for i in range(0, H, 120): d.rectangle([j+3, i+3, j+117, i+117], outline=(214, 200, 240), width=3)
    q = e.get("cuando", 0.62); golpe = max(0, 1-abs(k-q)/0.06)
    d.rounded_rectangle([90, 260, 990, 1300], radius=40, fill=(200, 210, 220))
    d.rounded_rectangle([120, 290, 960, 1270], radius=30, fill=(226, 236, 244))
    sp = prota(); piel, piel_s = T(sp["piel"]), T(sp["piel_s"])
    oy = math.sin(t*1.4)*6; ab = 0.5+0.5*ease(k/0.3)
    d.ellipse([140, 330+oy, 940, 1250+oy], fill=piel)
    d.ellipse([260, 520+oy, 820, 1080+oy], fill=piel_s)
    cy = 790+oy; hb = 150*ab
    d.ellipse([300, cy-hb-40, 780, cy+hb+40], fill=(190, 70, 80))  # labios
    d.ellipse([330, cy-hb, 750, cy+hb], fill=(80, 16, 28))
    for i in range(6):
        x = 380+i*64
        if i in (2, 3): x += (-1 if i == 2 else 1)*20
        _diente(d, x+16, cy-hb+40, 56, 72)
        _diente(d, x+16, cy+hb-34, 52, 60)
    ex, ey = 540, cy-hb+60
    _diente(d, ex, ey, 60, 96, col=(255, 252, 236))
    if k > q:
        a = ease((k-q)/0.12)
        d.ellipse([ex-27, ey-18*a, ex+27, ey+18*a], fill=(255, 255, 255))
        if a > 0.3:
            pr = 14*a
            px = ex+math.sin(t*3)*6
            d.ellipse([px-pr, ey-pr, px+pr, ey+pr], fill=(200, 30, 40))
            d.ellipse([px-pr*0.5, ey-pr*0.5, px+pr*0.5, ey+pr*0.5], fill=(10, 10, 10))
    else:
        d.arc([ex-22, ey-6, ex+22, ey+10], 10, 170, fill=(150, 140, 120), width=4)
    return rojo(zoom(img, 1.0+0.12*ease(k)+0.25*ease((k-q)/0.2)+0.04*golpe, 0.5, (ey-0)/H, dx=math.sin(t*45)*12*golpe), e, k, q, 0.16)

def esc_pinzas_dent(e, t, k):
    """Opción A: la bandeja del dentista con las pinzas de extraer, bajo la lámpara."""
    img = Image.new("RGB", (W, H)); degradado(img, DT_PARED, DT_PARED_O); d = ImageDraw.Draw(img)
    brillo(img, 540, 300, 400, (255, 250, 220), 0.4); d = ImageDraw.Draw(img)
    d.rounded_rectangle([120, 640, 960, 1100], radius=30, fill=(200, 206, 216))
    d.rounded_rectangle([150, 670, 930, 1070], radius=24, fill=DT_TURQ)
    ang = math.sin(t*2)*0.04
    for sg in (-1, 1):
        a = ang+sg*0.12
        x0, y0 = 540, 1000
        x1, y1 = x0+math.sin(a)*360, y0-math.cos(a)*300
        d.line([(x0+sg*40, y0), (x1, y1)], fill=(220, 224, 232), width=34)
        d.line([(x1, y1), (x1-sg*30, y1-80)], fill=(200, 204, 214), width=30)
    d.ellipse([500, 780, 580, 860], fill=(160, 164, 176))
    for i, x in enumerate((240, 840)):
        d.line([(x, 700), (x, 1040)], fill=(210, 214, 222), width=16)
        d.ellipse([x-26, 690, x+26, 742], fill=(210, 214, 222))
    return zoom(img, 1.02+0.06*k, 0.5, 0.45)

def esc_puerta3_dent(e, t, k):
    """Opción B: el pasillo y la puerta 3 de rayos X, con la luz amarilla encendida."""
    img = Image.new("RGB", (W, H)); degradado(img, DT_PARED, DT_PARED_O); d = ImageDraw.Draw(img)
    d.rectangle([0, 1250, W, H], fill=DT_SUELO)
    d.rounded_rectangle([300, 300, 780, 1260], radius=16, fill=(250, 250, 252), outline=(150, 140, 180), width=12)
    d.rounded_rectangle([360, 420, 720, 620], radius=20, fill=(250, 210, 40))
    d.ellipse([480, 450, 600, 570], fill=(30, 30, 30)); d.ellipse([522, 492, 558, 528], fill=(250, 210, 40))
    for a0 in (0, 120, 240): d.pieslice([480, 450, 600, 570], a0+30, a0+90, fill=(250, 210, 40))
    d.ellipse([528, 498, 552, 522], fill=(30, 30, 30))
    d.text((540, 760), "3", font=F(FX, 220), fill=(80, 60, 130), anchor="mm")
    d.text((540, 920), "RAYOS X", font=F(FX, 70), fill=(80, 60, 130), anchor="mm")
    on = math.sin(t*6) > 0
    d.ellipse([500, 190, 580, 270], fill=(255, 200, 40) if on else (120, 100, 60))
    if on: brillo(img, 540, 230, 120, (255, 220, 80), 0.4)
    d = ImageDraw.Draw(img)
    d.ellipse([700, 820, 740, 860], fill=(180, 180, 190))
    return zoom(img, 1.02+0.06*k, 0.5, 0.35)

ESC.update({"sala_dent": esc_sala_dent, "radiografia": esc_radiografia, "dentista": esc_dentista, "espejo_dent": esc_espejo_dent,
            "pinzas_dent": esc_pinzas_dent, "puerta3_dent": esc_puerta3_dent})
_fondo_antes_dt = fondo
def fondo(nom, t):
    if nom == "dentista": return _sala_dent(t, 0.5)
    return _fondo_antes_dt(nom, t)

# ======================================================================== escenas: La lavandería (26-dic)
LV_PARED, LV_PARED_O = (250, 236, 120), (236, 210, 80)
LV_AZUL, LV_AZUL_O = (40, 70, 200), (26, 48, 150)
LV_SUELO = (236, 240, 250)
MINI_Y.update({"secadora": 520, "lavanderia": 700, "encargada": 380, "tambor_mano": 520, "abre_lav": 520, "maquina7": 420})

def _pared_lav(img, t):
    degradado(img, LV_PARED, LV_PARED_O, 0, 1150); d = ImageDraw.Draw(img)
    d.rounded_rectangle([170, 150, 910, 420], radius=24, fill=LV_AZUL)
    d.text((540, 235), "LAVANDERÍA", font=F(FX, 74), fill=(255, 255, 255), anchor="mm")
    d.text((540, 340), "No abras hasta que pare", font=F(FX, 44), fill=(255, 230, 90), anchor="mm")
    d.ellipse([940, 170, 1050, 280], fill=(255, 255, 255), outline=LV_AZUL_O, width=8)
    a = t*1.1; d.line([(995, 225), (995+math.sin(a)*40, 225-math.cos(a)*40)], fill=(220, 50, 50), width=4)
    for i in range(3):  # burbujas que suben
        bx = 80+i*30+math.sin(t+i)*14; by = 700-((t*60+i*120) % 500)
        d.ellipse([bx-14, by-14, bx+14, by+14], outline=(255, 255, 255), width=4)
    d.rectangle([0, 1150, W, H], fill=LV_SUELO)
    for j in range(-6, 7): d.line([(540+j*90, 1150), (540+j*300, H)], fill=(206, 214, 236), width=4)
    for j in range(1, 9): d.line([(0, 1150+j*j*12), (W, 1150+j*j*12)], fill=(206, 214, 236), width=4)
    return d

def _lavadora(img, x, y, s, t, n=0, gira=1.0, num=None, mano=False, puerta=0.0, vacia=False, ropa=(236, 90, 70)):
    d = ImageDraw.Draw(img); u = lambda v: v*s
    d.rounded_rectangle([x-u(140), y-u(320), x+u(140), y], radius=int(u(22)), fill=(250, 250, 252), outline=(200, 206, 220), width=max(2, int(u(5))))
    d.rectangle([x-u(140), y-u(320), x+u(140), y-u(260)], fill=(226, 232, 244))
    d.ellipse([x+u(70), y-u(305), x+u(110), y-u(270)], fill=LV_AZUL)
    if num is not None: d.text((x-u(80), y-u(290)), str(num), font=F(FX, max(10, int(u(40)))), fill=LV_AZUL_O, anchor="mm")
    cy = y-u(140); R = u(100)
    d.ellipse([x-R-u(14), cy-R-u(14), x+R+u(14), cy+R+u(14)], fill=(180, 188, 204))
    d.ellipse([x-R, cy-R, x+R, cy+R], fill=(70, 120, 200) if not vacia else (40, 44, 56))
    if not vacia:
        a = t*7*gira+n
        for j in range(5):  # ropa dando vueltas
            aa = a+j*1.25; rr = R*0.55
            c = ropa if j == 0 else [(250, 250, 250), (90, 200, 120), (250, 200, 60), (200, 120, 220)][j % 4]
            d.ellipse([x+math.cos(aa)*rr-R*0.28, cy+math.sin(aa)*rr-R*0.2, x+math.cos(aa)*rr+R*0.28, cy+math.sin(aa)*rr+R*0.2], fill=c)
        for j in range(6):  # espuma
            aa = j*1.05+t*0.5; fy = cy+R*0.45+math.sin(aa)*R*0.1
            d.ellipse([x-R*0.9+j*R*0.32-R*0.2, fy-R*0.2, x-R*0.9+j*R*0.32+R*0.2, fy+R*0.2], fill=(240, 246, 255))
    if mano:
        sp = prota(); piel = T(sp.get("piel", (120, 80, 56)))
        hx = x+math.sin(t*9)*u(6); hy = cy-u(10)
        d.rounded_rectangle([hx-u(42), hy-u(50), hx+u(42), hy+u(60)], radius=int(u(26)), fill=piel)
        for i in range(4): d.rounded_rectangle([hx-u(40)+i*u(21), hy-u(100), hx-u(22)+i*u(21), hy-u(40)], radius=int(u(9)), fill=piel)
        d.rounded_rectangle([hx-u(50), hy+u(50), hx+u(50), hy+u(80)], radius=int(u(8)), fill=(30, 30, 36))
        d.ellipse([hx-u(26), hy+u(40), hx+u(26), hy+u(92)], fill=(220, 190, 80), outline=(30, 30, 36), width=max(2, int(u(5))))
    d.ellipse([x-R, cy-R, x+R, cy+R], outline=(255, 255, 255), width=max(2, int(u(6))))
    if puerta > 0:  # puerta abierta hacia la izquierda
        w = R*2*(1-puerta*0.8)
        d.ellipse([x-R-u(14)-w*0.1-R*puerta*1.6, cy-R-u(14), x-R-u(14)-w*0.1-R*puerta*1.6+w+u(28), cy+R+u(14)], fill=(180, 188, 204))
    return cy

def _lavanderia(t, k=0.5, giro=0.0, tu=True):
    img = Image.new("RGB", (W, H)); _pared_lav(img, t)
    for i, x in enumerate((150, 400, 650, 900)):  # fila de lavadoras al fondo
        _lavadora(img, x, 1120, 0.78, t, n=i, gira=0.0 if giro > 0.5 else 1.0, num=4+i)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([60, 1260, 1020, 1330], radius=20, fill=LV_AZUL_O)  # banco
    gente_ = ((160, 1520, 0.9), (420, 1520, 0.9), (690, 1520, 0.9))
    for i, (x, ym, s) in enumerate(gente_):
        sp = gente(63, i)
        if i == 2:
            sp = {"piel": (226, 190, 160), "piel_s": (196, 158, 130), "pelo": (230, 230, 236), "peinado": "corto", "camiseta": (120, 90, 60), "pantalon": (60, 60, 70)}
            _alumno(img, x, ym, s, sp, t, 40+i, miedo=0.7, mira=(0.0, -0.9) if giro > 0.5 else None)
            continue
        _alumno(img, x, ym, s, sp, t, 40+i, levanta=0.15*giro, malo_=giro > 0.5, mira=((940-x)/900, 0.25) if giro > 0.5 else None)
    if tu:
        sp = prota()
        cuerpo(img, 930, 1880-650*0.95, 0.95, sp, mira=(-0.4, 0.2), miedo=0.5+0.4*giro, cierre=parpadeo(t, 3.1), t=t)
        d = ImageDraw.Draw(img)  # cesta con la ropa con tu nombre
        d.rounded_rectangle([780, 1610, 1000, 1760], radius=20, fill=(250, 250, 250), outline=(200, 206, 220), width=6)
        d.text((890, 1680), "TU NOMBRE", font=F(FX, 30), fill=(220, 50, 50), anchor="mm")
    return img

def esc_lavanderia(e, t, k):
    """La lavandería: fila de lavadoras girando, gente esperando, el cartel «No abras hasta que pare». modo 'giro': las lavadoras se paran a la vez y todos se giran hacia ti (menos el señor mayor)."""
    if e.get("modo") == "giro":
        q = e.get("cuando", 0.2); golpe = max(0, 1-abs(k-q-0.03)/0.05)
        img = _lavanderia(t, k, giro=1.0 if k > q else 0.0)
        return rojo(zoom(img, 1.04+0.12*ease(k)+0.05*golpe, 0.45, 0.6, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*8), e, k, q, 0.14)
    img = _lavanderia(t, k)
    return zoom(img, 1.02+0.1*ease(k), 0.5, 0.45, dx=math.sin(t*0.7)*12)

def esc_secadora(e, t, k):
    """Primer plano: sacas la ropa de la secadora y cada prenda lleva tu nombre bordado."""
    img = Image.new("RGB", (W, H)); _pared_lav(img, t); img = img.filter(ImageFilter.GaussianBlur(6))
    cy = _lavadora(img, 540, 1300, 2.4, t, gira=max(0.0, 1-k*3), vacia=False)
    d = ImageDraw.Draw(img)
    for i, (col, dx) in enumerate((((236, 90, 70), -200), ((90, 200, 120), 40), ((250, 250, 250), 240))):
        a = ease((k-0.12-i*0.12)/0.25)
        if a <= 0: continue
        x = 540+dx*a*1.1; y = cy-60-a*330+math.sin(t*2+i)*10
        d.polygon([(x-170, y-120), (x-60, y-160), (x+60, y-160), (x+170, y-120), (x+140, y-40), (x+100, y-60), (x+100, y+180), (x-100, y+180), (x-100, y-60), (x-140, y-40)], fill=col, outline=(40, 40, 50))
        d.rounded_rectangle([x-90, y+40, x+90, y+100], radius=12, fill=(255, 255, 255))
        d.text((x, y+70), "TU NOMBRE", font=F(FX, 26), fill=(220, 40, 40), anchor="mm")
    golpe = max(0, 1-abs(k-0.7)/0.05)
    return rojo(zoom(img, 1.0+0.12*ease(k)+0.03*golpe, 0.5, 0.4, dx=math.sin(t*40)*8*golpe), dict(e, tension=True), k, 0.65, 0.1)

def esc_encargada(e, t, k):
    """La encargada (bata azul, cara de mala) deja de doblar toallas y se acerca sonriendo."""
    img = Image.new("RGB", (W, H)); _pared_lav(img, t)
    for i, x in enumerate((150, 400, 650, 900)): _lavadora(img, x, 1120, 0.78, t, n=i, num=4+i)
    img = img.filter(ImageFilter.GaussianBlur(5))
    a = ease(k/0.5); s = 0.9+0.75*a; anda = 1.0 if k < 0.5 else 0.0; fase = t*5
    m = malo(); top = 1230+520*a-755*s
    cuerpo(img, 540, top, s, m, fase=fase, anda=anda, mira=(0, 0.1), sonrisa=0.9, cierre=parpadeo(t, 3.4), t=t)
    d = ImageDraw.Draw(img)
    bx, by = 540, top+430*s  # toalla doblada en las manos
    d.rounded_rectangle([bx-130*s, by-30*s, bx+130*s, by+50*s], radius=int(12*s), fill=(250, 200, 60))
    d.line([(bx-130*s, by+10*s), (bx+130*s, by+10*s)], fill=(230, 170, 40), width=max(2, int(5*s)))
    return rojo(zoom(img, 1.0+0.18*ease((k-0.4)/0.6), 0.5, 0.36), e, k, 0.5)

def esc_tambor_mano(e, t, k):
    """Primer plano de la lavadora del señor: entre la espuma, una mano golpea el cristal… y lleva tu reloj."""
    img = Image.new("RGB", (W, H)); _pared_lav(img, t); img = img.filter(ImageFilter.GaussianBlur(8))
    q = e.get("cuando", 0.55); golpe = max(0, 1-abs(k-q)/0.06)
    _lavadora(img, 540+math.sin(t*30)*6*golpe, 1460, 2.6, t, gira=0.25, mano=k > q*0.6)
    return rojo(zoom(img, 1.0+0.1*ease(k)+0.2*ease((k-q)/0.25)+0.04*golpe, 0.5, 0.5, dx=math.sin(t*45)*12*golpe), e, k, q, 0.16)

def esc_abre_lav(e, t, k):
    """Opción A: la puerta de la lavadora abierta, la mano asomando."""
    img = Image.new("RGB", (W, H)); _pared_lav(img, t)
    _lavadora(img, 540, 1280, 2.0, t, gira=0.1, mano=True, puerta=1.0)
    return zoom(img, 1.02+0.06*k, 0.5, 0.45)

def esc_maquina7(e, t, k):
    """Opción B: la máquina 7, vacía y con la puerta abierta, con una luz verde parpadeando."""
    img = Image.new("RGB", (W, H)); _pared_lav(img, t)
    _lavadora(img, 540, 1300, 2.0, t, vacia=True, num=7, puerta=0.6)
    d = ImageDraw.Draw(img)
    d.text((540, 540), "7", font=F(FX, 180), fill=LV_AZUL_O, anchor="mm")
    on = math.sin(t*6) > 0
    d.ellipse([700, 560, 780, 640], fill=(60, 220, 100) if on else (40, 100, 60))
    if on: brillo(img, 740, 600, 120, (80, 255, 120), 0.4)
    return zoom(img, 1.02+0.06*k, 0.5, 0.4)

ESC.update({"lavanderia": esc_lavanderia, "secadora": esc_secadora, "encargada": esc_encargada, "tambor_mano": esc_tambor_mano,
            "abre_lav": esc_abre_lav, "maquina7": esc_maquina7})
_fondo_antes_lv = fondo
def fondo(nom, t):
    if nom == "lavanderia": return _lavanderia(t, 0.5)
    return _fondo_antes_lv(nom, t)

# ======================================================================== textos (ABAJO)
TAG = re.compile(r"\[[^\]]*\]")
def limpia(s): return re.sub(r"\s+", " ", TAG.sub("", s)).strip()
Y_SUB = 1400

def subtitulo(img, text, s0, s1, t):
    if not text or t < s0-0.05 or t > s1+0.6: return
    words = text.split()
    wts = [len(w)+2 for w in words]; tot = sum(wts)
    kk = min(1, max(0, (t-s0)/max(0.01, s1-s0)))*tot
    cum = np.cumsum(wts); cur = min(int(np.searchsorted(cum, kk, side="right")), len(words)-1)
    pages, pg = [], []
    for i, w in enumerate(words):
        pg.append(i)
        if len(pg) >= 4 or (w[-1] in ".,?!…:»" and len(pg) >= 2): pages.append(pg); pg = []
    if pg: pages.append(pg)
    page = next((p for p in pages if cur in p), pages[-1])
    d = ImageDraw.Draw(img)
    fr, fb = F(FB, 66), F(FX, 70)
    sp = d.textlength(" ", font=fr)
    lines, ln = [], []
    for i in page:
        if ln and d.textlength(" ".join(words[j] for j in ln+[i]), font=fb) > 940: lines.append(ln); ln = [i]
        else: ln.append(i)
    lines.append(ln)
    y = Y_SUB
    for ln in lines:
        fonts = [fb if i == cur else fr for i in ln]
        lw = sum(d.textlength(words[i], font=f) for i, f in zip(ln, fonts))+sp*(len(ln)-1)
        x = W/2-lw/2
        for i, f in zip(ln, fonts):
            d.text((x, y), words[i], font=f, fill=(255, 214, 40) if i == cur else (255, 255, 255), stroke_width=7, stroke_fill=(16, 18, 28))
            x += d.textlength(words[i], font=f)+sp
        y += 88

def pastillas(img, pills, lt):
    d = ImageDraw.Draw(img); f = F(FX, 32)
    for j, (txt, col) in enumerate(pills or []):
        a = ease((lt-0.2-j*0.15)/0.25)
        if a <= 0: continue
        w = d.textlength(txt, font=f)+60; y = Y_SUB-110-j*80+(1-a)*20
        d.rounded_rectangle([W/2-w/2, y, W/2+w/2, y+64], radius=32, fill=COL.get(col, (205, 60, 60)) if isinstance(col, str) else T(col))
        d.text((W/2, y+32), txt, font=f, fill=(255, 255, 255), anchor="mm")

# ======================================================================== render
TM, FIN = [], 0.0
def _init(g, tm, fin):
    global G, TM, FIN
    G.clear(); G.update(g); TM[:] = tm; FIN = fin

def _con(e, fn):
    """Una escena puede cambiar a quién dibujan prota() y malo(): "protagonista" / "malo" en la propia escena."""
    cambia = {c: e[c] for c in ("protagonista", "malo") if c in e}
    if not cambia: return fn()
    viejo = {c: G.get(c) for c in cambia}
    G.update(cambia)
    try: return fn()
    finally: G.update(viejo)

def frame(t):
    for i, (t0, t1, s0, s1) in enumerate(TM):
        if t1 is None or t < t1: break
    e = G["escenas"][i]
    t1 = TM[i][1] if TM[i][1] is not None else FIN
    k = min(1.0, max(0.0, (t-t0)/max(0.01, t1-t0)))
    img = esc_eleccion(e, t, k, FIN) if e["tipo"] == "eleccion" else _con(e, lambda: ESC[e["tipo"]](e, t, k))
    lt = t-t0
    if i > 0 and lt < 0.22:
        img = Image.blend(Image.new("RGB", (W, H), (0, 0, 0)), img, lt/0.22)
    if e["tipo"] != "eleccion": pastillas(img, e.get("pills"), lt)
    if not (e["tipo"] == "eleccion" and t > FIN-2.2):
        subtitulo(img, limpia(e["voz"]), s0, s0+(s1-s0)*0.95, t)
    return img.tobytes()

def render(gpath, audio, out, muestras=None):
    import motor as M  # tiempos (cortes según los silencios de la voz), pausas y música del motor principal
    g = json.load(open(gpath))
    M.G = g
    tm, end = M.tiempos(g, audio)
    audio2, tm, end = M.alargar(g, audio, tm, end, out+".voz.wav")
    _init(g, tm, end)
    for i, (r, e) in enumerate(zip(tm, g["escenas"])):
        print(f"  escena {i+1} {e['tipo']:14s} {r[0]:6.2f}-{(r[1] or end):6.2f}  {limpia(e['voz'])[:46]}")
    print(f"  duración {end:.1f}s")
    if muestras:
        for ts in muestras:
            Image.frombytes("RGB", (W, H), frame(ts)).save(f"{os.path.splitext(out)[0]}_{ts:05.2f}.png")
        return
    wav = out+".musica.wav"
    M.musica(wav, tm, end)
    nf = int(end*FPS); tmpv = out+".v.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", tmpv], stdin=subprocess.PIPE)
    with Pool(os.cpu_count(), initializer=_init, initargs=(g, tm, end)) as pool:
        for n, buf in enumerate(pool.imap(frame, [i/FPS for i in range(nf)], chunksize=6)):
            ff.stdin.write(buf)
            if n % 300 == 0: print(f"  fotograma {n}/{nf}", flush=True)
    ff.stdin.close(); ff.wait()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmpv, "-i", audio2, "-i", wav, "-filter_complex",
                    "[1:a]volume=1.0,apad[v];[2:a]volume=0.32[m];[v][m]amix=inputs=2:duration=shortest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{end:.2f}", "-movflags", "+faststart", out], check=True)
    for f_ in (tmpv, wav, out+".voz.wav"):
        if os.path.exists(f_): os.remove(f_)
    print("  listo:", out)

def miniatura(g, out):
    """Portada 1080x1920: fotograma de la escena g['miniatura'] y el título GRANDE en amarillo, ABAJO y centrado."""
    _init(g, [], 0)
    m = g.get("miniatura", {})
    e = g["escenas"][m["escena"]] if "escena" in m else next((x for x in g["escenas"] if x["tipo"] == m.get("tipo")), g["escenas"][0])
    img = _con(e, lambda: ESC[e["tipo"]](e, 2.0, m.get("momento", 0.7)))
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
    for y in range(900, H, 4):
        ld.rectangle([0, y, W, y+4], fill=(6, 6, 14, int(225*((y-900)/(H-900))**0.9)))
    img.paste(lay, (0, 0), lay)
    d = ImageDraw.Draw(img)
    titulo = g["serie"].upper()
    f = F(FK, 150)
    while d.textlength(titulo, font=f) > 980: f = F(FK, f.size-6)
    y = 1330  # dentro del recorte 3:4 del perfil (y 240-1680)
    d.text((W/2+8, y+10), titulo, font=f, fill=(0, 0, 0), anchor="mm", stroke_width=14, stroke_fill=(0, 0, 0))
    d.text((W/2, y), titulo, font=f, fill=(255, 214, 40), anchor="mm", stroke_width=12, stroke_fill=(14, 14, 22))
    fp = F(FX, 64); txt = f"PARTE {g['parte']}"; tw = d.textlength(txt, font=fp)
    d.rounded_rectangle([W/2-tw/2-44, y+105, W/2+tw/2+44, y+205], radius=50, fill=(220, 40, 50))
    d.text((W/2, y+155), txt, font=fp, fill=(255, 255, 255), anchor="mm")
    d.text((W/2, y+265), "TÚ ELIGES · A o B", font=F(FX, 44), fill=(255, 255, 255), anchor="mm", stroke_width=5, stroke_fill=(14, 14, 22))
    img.save(out, "JPEG", quality=92)

# ======================================================================== escenas: Nochebuena P2 (27-dic)
MINI_Y.update({"fuera_nb": 380, "calle_nb": 760, "abre_nb": 360})
NB_CIELO, NB_CIELO_O = (60, 92, 170), (120, 150, 210)
NB_NIEVE = (246, 248, 255)

def _nieve(img, t, seed=11, n=60, y0=0, y1=None):
    d = ImageDraw.Draw(img); y1 = y1 or H; rg = rnd(seed)
    for _ in range(n):
        x = rg.random()*W; v = 40+rg.random()*50
        y = y0+((rg.random()*(y1-y0)+t*v) % (y1-y0)); r_ = 4+rg.random()*6
        x += math.sin(t*1.3+y*0.01)*12
        d.ellipse([x-r_, y-r_, x+r_, y+r_], fill=NB_NIEVE)

def _casa(img, x0, x1, ytecho, ysuelo, color, t, ventana=None, puerta=True):
    d = ImageDraw.Draw(img)
    d.polygon([(x0-30, ytecho), ((x0+x1)/2, ytecho-200), (x1+30, ytecho)], fill=(170, 60, 50))
    d.polygon([(x0-30, ytecho), ((x0+x1)/2, ytecho-200), (x1+30, ytecho), (x1+30, ytecho+18), (x0-30, ytecho+18)], outline=NB_NIEVE, width=14)
    d.rectangle([x0, ytecho, x1, ysuelo], fill=color)
    return d

def esc_fuera_nb(e, t, k):
    """Desde la calle nevada miras el comedor por la ventana: tu familia cena y en tu silla estás TÚ. Tú, en la nieve, abajo a la izquierda."""
    img = Image.new("RGB", (W, H)); degradado(img, NB_CIELO, NB_CIELO_O, 0, H)
    d = _casa(img, 60, 1020, 420, 1500, (250, 232, 200), t)
    # ventana grande con el comedor dentro
    wx0, wy0, wx1, wy1 = 150, 560, 930, 1300
    d.rounded_rectangle([wx0-24, wy0-24, wx1+24, wy1+24], radius=20, fill=(250, 250, 250))
    dentro = _mesa_nb(t, 0.0).resize((W//2, H//2)).crop((0, 300, 540, 960))
    dentro = dentro.resize((wx1-wx0, wy1-wy0))
    img.paste(dentro, (wx0, wy0)); brillo(img, 540, 930, 420, (255, 220, 150), 0.18); d = ImageDraw.Draw(img)
    d.line([((wx0+wx1)//2, wy0), ((wx0+wx1)//2, wy1)], fill=(250, 250, 250), width=14)
    d.line([(wx0, (wy0+wy1)//2), (wx1, (wy0+wy1)//2)], fill=(250, 250, 250), width=14)
    d.rectangle([wx0-40, wy1+24, wx1+40, wy1+60], fill=NB_NIEVE)
    # flecha que señala tu silla (el doble)
    if e.get("modo") == "doble":
        a = ease((k-e.get("cuando", 0.45))/0.1)
        if a > 0:
            px, py = wx0+int((wx1-wx0)*0.14), wy0+int((wy1-wy0)*0.58)
            d.ellipse([px-90*a, py-90*a, px+90*a, py+90*a], outline=(230, 30, 40), width=12)
            d.text((px+150, py-130), "¿TÚ?", font=F(FX, int(80*a)+1), fill=(255, 230, 80), anchor="mm", stroke_width=8, stroke_fill=(40, 10, 10))
    # suelo de nieve
    d.rectangle([0, 1500, W, H], fill=NB_NIEVE)
    for j in range(6): d.ellipse([-100+j*240, 1460+(j % 2)*30, 200+j*240, 1560+(j % 2)*30], fill=NB_NIEVE)
    # tú, en la nieve, mirando la ventana
    s = 0.62; top = 1980-755*s
    cuerpo(img, 230, top, s, prota(), fase=t*3, mira=(0.6, -0.8), cierre=parpadeo(t, 2.9), miedo=0.7, t=t)
    _nieve(img, t)
    return rojo(zoom(img, 1.02+0.14*ease(k), 0.42, 0.5, dx=math.sin(t*0.6)*10), e, k, 0.55)

def esc_calle_nb(e, t, k):
    """La calle: delante de cada casa hay alguien de pie en la nieve mirando su ventana. modo 'giro': a las 12 se giran a la vez y dicen «Bienvenido»; una niña no, te hace señas."""
    img = Image.new("RGB", (W, H)); degradado(img, NB_CIELO, NB_CIELO_O, 0, H)
    colores = [(250, 220, 190), (200, 226, 240), (240, 200, 210), (220, 236, 200)]
    for i, (x0, x1) in enumerate(((-60, 300), (330, 700), (730, 1140))):
        d = _casa(img, x0, x1, 560, 1150, colores[i], t)
        d.rounded_rectangle([x0+70, 680, x1-70, 900], radius=14, fill=(255, 214, 120), outline=(250, 250, 250), width=12)
        d.ellipse([(x0+x1)/2-30, 780-30, (x0+x1)/2+30, 780+30], fill=(200, 60, 50))  # silueta de plato en la ventana
        d.rounded_rectangle([(x0+x1)/2-50, 950, (x0+x1)/2+50, 1150], radius=10, fill=(120, 60, 34))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1150, W, H], fill=NB_NIEVE)
    q = e.get("cuando", 0.35); giro = e.get("modo") == "giro" and k > q
    reloj = "00:00" if giro else "23:59"
    d.rounded_rectangle([390, 120, 690, 220], radius=24, fill=(40, 30, 30)); d.text((540, 170), reloj, font=F(FX, 66), fill=(255, 220, 90), anchor="mm")
    gente_ = [(130, 1500, 0.55), (420, 1450, 0.5), (700, 1480, 0.53), (950, 1520, 0.57), (270, 1760, 0.7), (820, 1790, 0.72)]
    for j, (x, pie, s) in enumerate(sorted(gente_, key=lambda g: g[1])):
        sp = gente(31, j)
        nina = (j == 2)
        if nina: sp = dict(sp, camiseta=(250, 200, 60), pelo=(80, 50, 30), peinado="coleta")
        if giro and not nina: sp = dict(sp, malo=True)
        ss = s*(0.75 if nina else 1.0); top = pie-755*ss
        if giro:
            m = (0, 0.2) if not nina else (math.sin(t*6)*0.6, 0.2)
        else:
            m = (math.sin(t*0.4+j)*0.3, -0.9)
        cuerpo(img, x, top, ss, sp, fase=t*3+j, mira=m, cierre=0.0 if (giro and not nina) else parpadeo(t, 3+j*0.2, j*0.3),
               miedo=0.8 if nina else 0.2, t=t, sonrisa=0.85 if (giro and not nina) else None,
               pose="saluda" if (giro and nina) else "de_pie")
    if giro:
        a = ease((k-q)/0.12)
        capa(img, lambda d_: d_.rounded_rectangle([150, 300-30*(1-a), 930, 450-30*(1-a)], radius=50, fill=(255, 255, 255, int(235*a))))
        d = ImageDraw.Draw(img); d.text((540, 375-30*(1-a)), "«BIENVENIDO»", font=F(FX, 70), fill=(200, 20, 30), anchor="mm")
    _nieve(img, t, seed=23)
    golpe = max(0, 1-abs(k-q-0.02)/0.05) if e.get("modo") == "giro" else 0
    return rojo(zoom(img, 1.02+0.1*ease(k)+0.05*golpe, 0.5, 0.62, dx=math.sin(t*40)*10*golpe+math.sin(t*0.7)*10), e, k, q, 0.14)

def esc_abre_nb(e, t, k):
    """La puerta de casa se abre: la abuela, con cara de mala, te ofrece el plato de más: «Pasa. Te hemos guardado el sitio»."""
    img = Image.new("RGB", (W, H)); degradado(img, NB_CIELO, NB_CIELO_O, 0, H)
    d = _casa(img, 40, 1040, 160, 1450, (250, 232, 200), t)
    d.rounded_rectangle([250, 300, 830, 1450], radius=24, fill=(120, 60, 34))
    a = ease(k/0.25); hx = 290+int(500*a)
    d.rectangle([290, 340, 790, 1450], fill=(255, 214, 140))  # luz de dentro
    brillo(img, 540, 900, 500, (255, 230, 160), 0.3); d = ImageDraw.Draw(img)
    m = _abuela(); s = 1.15; top = 1500-755*s
    cuerpo(img, 540, top, s, m, fase=t*2, mira=(0, 0.2), sonrisa=0.9, cierre=parpadeo(t, 3.6), t=t)
    _gafas_finas(img, 540, top+95*s+2, 82*s)
    d = ImageDraw.Draw(img); by = top+430*s
    _plato(d, 540, by, 1.4, falta=True, tarjeta="Para ti", copa=0.45, t=t)
    # hoja de la puerta que se abre
    if hx < 790: d.rectangle([hx, 340, 790, 1450], fill=(150, 80, 44))
    d.rectangle([0, 1450, W, H], fill=NB_NIEVE)
    _nieve(img, t, seed=41)
    return rojo(zoom(img, 1.0+0.16*ease((k-0.3)/0.7), 0.5, 0.42), e, k, 0.4)

ESC.update({"fuera_nb": esc_fuera_nb, "calle_nb": esc_calle_nb, "abre_nb": esc_abre_nb})
_fondo_antes_nb2 = fondo
def fondo(nom, t):
    if nom == "nochebuena_fuera": return esc_fuera_nb({}, t, 0.0)
    return _fondo_antes_nb2(nom, t)

# ======================================================================== escenas: El dentista P2 (27-dic)
MINI_Y.update({"rayosx_dent": 520, "golpes_dent": 600, "hilo_dent": 520})
DT_NINA = {"piel": (236, 200, 176), "piel_s": (210, 168, 146), "pelo": (230, 180, 60), "peinado": "largo", "camiseta": (240, 110, 160), "pantalon": (60, 70, 120)}

def _sonrisa_hueco(img, cx, cy, r):
    d = ImageDraw.Draw(img)
    d.rectangle([cx-r*0.3, cy+r*0.48, cx+r*0.3, cy+r*0.78], fill=T(DT_NINA["piel"]))
    d.chord([cx-r*0.4, cy+r*0.3, cx+r*0.4, cy+r*0.8], 0, 180, fill=(90, 24, 34))
    d.chord([cx-r*0.36, cy+r*0.3, cx+r*0.36, cy+r*0.62], 0, 180, fill=(250, 250, 246))
    d.rectangle([cx+r*0.02, cy+r*0.52, cx+r*0.14, cy+r*0.66], fill=(30, 10, 14))  # el hueco

def esc_rayosx_dent(e, t, k):
    """Sala de rayos X: en la pantalla, tu calavera; el diente de más tiene una raíz larguísima que sube hasta detrás del ojo y se mueve.
    modo 'nina': la niña, al lado, sonríe por primera vez: le falta un diente."""
    img = Image.new("RGB", (W, H)); degradado(img, (200, 190, 236), (170, 156, 220), 0, H); d = ImageDraw.Draw(img)
    d.rectangle([0, 1300, W, H], fill=DT_SUELO)
    x0, y0, x1, y1 = 120, 220, 960, 1080
    d.rounded_rectangle([x0-26, y0-26, x1+26, y1+26], radius=30, fill=(60, 60, 80))
    d.rounded_rectangle([x0, y0, x1, y1], radius=20, fill=(10, 18, 34))
    cx, cy = 540, 600
    capa(img, lambda d_: [d_.ellipse([cx-260, cy-320, cx+260, cy+200], fill=(200, 220, 240, 110)),
                          d_.rounded_rectangle([cx-170, cy+120, cx+170, cy+380], radius=80, fill=(200, 220, 240, 110))], blur=6)
    d = ImageDraw.Draw(img)
    for sx in (-1, 1): d.ellipse([cx+sx*110-70, cy-120, cx+sx*110+70, cy+10], fill=(10, 18, 34))  # cuencas
    d.polygon([(cx, cy+40), (cx-30, cy+110), (cx+30, cy+110)], fill=(10, 18, 34))
    for i in range(10):
        _diente(d, cx-180+i*40, cy+180, 30, 50, col=(220, 232, 244))
    # raíz del diente de más: sube serpenteando hasta detrás del ojo derecho
    ex, ey = cx+20, cy+150; pts = []
    for j in range(24):
        f = j/23; ang = math.sin(t*3+f*6)*20*f
        pts.append((ex+f*90+ang, ey-f*230))
    d.line(pts, fill=(255, 80, 80), width=10, joint="curve")
    _diente(d, ex, ey, 34, 56, col=(255, 90, 90))
    brillo(img, pts[-1][0], pts[-1][1], 70, (255, 80, 80), 0.5+0.3*math.sin(t*6)); d = ImageDraw.Draw(img)
    d.text((x0+30, y0+20), "RX · 15:42", font=F(FX, 38), fill=(140, 220, 255))
    if math.sin(t*4) > 0: d.ellipse([x1-70, y0+26, x1-40, y0+56], fill=(255, 60, 60))
    if e.get("modo") == "nina":
        a = ease(k/0.3); s = 0.7; top = 1880-755*s
        nx = 1150-330*a
        cuerpo(img, nx, top, s, DT_NINA, fase=t*5, anda=1.0 if k < 0.3 else 0.0, mira=(0, 0.2), miedo=0.0, cierre=parpadeo(t, 3.1), t=t)
        if k > e.get("cuando", 0.5):
            _sonrisa_hueco(img, nx, top+95*s, 82*s)
        sp = prota(); st = 0.8; tt = 2000-755*st
        cuerpo(img, 240, tt, st, sp, mira=(0.8, -0.3), miedo=0.8, cierre=parpadeo(t, 2.7), t=t)
        return rojo(zoom(img, 1.02+0.08*ease(k), 0.5, 0.6), e, k, 0.6)
    return rojo(zoom(img, 1.0+0.25*ease(k), 0.55, 0.28), e, k, 0.5)

def esc_golpes_dent(e, t, k):
    """La puerta 3 por dentro: detrás del cristal se agolpan los pacientes. modo giro: pegan la cara al cristal a la vez, con la boca abierta y el diente brillando: «ABRE LA BOCA»."""
    img = Image.new("RGB", (W, H)); degradado(img, (200, 190, 236), (170, 156, 220), 0, H); d = ImageDraw.Draw(img)
    d.rectangle([0, 1500, W, H], fill=DT_SUELO)
    q = e.get("cuando", 0.3); g = ease((k-q)/0.08) if k > q else 0.0; golpe = max(0, 1-abs(k-q-0.02)/0.05)
    d.rounded_rectangle([160, 140, 920, 1520], radius=20, fill=(250, 250, 252), outline=(150, 140, 180), width=14)
    wx0, wy0, wx1, wy1 = 230, 220, 850, 1000
    d.rectangle([wx0, wy0, wx1, wy1], fill=(220, 210, 240))
    cab = [(330, 400), (540, 360), (750, 410), (400, 680), (680, 700), (540, 860)]
    capa_img = img; img = img.copy()
    for n, (x, y) in enumerate(cab):
        r = 100+25*g; yy = y+math.sin(t*2+n)*8*(1-g)
        sp = gente(52, n+3)
        if g > 0.5:
            cara(img, x, yy, r, dict(sp, malo=True), mira=(0, 0.2), sonrisa=0.0)
            _boca_abierta(img, x, yy-r*0.15, r, t+n)
        else:
            capa(img, lambda d_, x=x, yy=yy, r=r: d_.ellipse([x-r, yy-r, x+r, yy+r], fill=(60, 50, 90, 150)), blur=14)
    capa_img.paste(img.crop((wx0, wy0, wx1, wy1)), (wx0, wy0)); img = capa_img
    # cristal esmerilado
    capa(img, lambda d_: d_.rectangle([wx0, wy0, wx1, wy1], fill=(240, 236, 255, int(140-90*g))))
    d = ImageDraw.Draw(img)
    for j in range(5): d.line([(wx0+40+j*130, wy0+20), (wx0+j*130, wy0+140)], fill=(255, 255, 255), width=6)
    d.rectangle([wx0, wy0, wx1, wy1], outline=(150, 140, 180), width=12)
    d.ellipse([780, 1080, 840, 1140], fill=(190, 190, 200))
    d.text((540, 1250), "3", font=F(FX, 160), fill=(80, 60, 130), anchor="mm")
    if g > 0.5:
        a = ease((k-q-0.05)/0.1)
        capa(img, lambda d_: d_.rounded_rectangle([140, 1560-20*(1-a), 940, 1700-20*(1-a)], radius=50, fill=(255, 255, 255, int(235*a))))
        d = ImageDraw.Draw(img); d.text((540, 1630-20*(1-a)), e.get("grito", "«ABRE LA BOCA»"), font=F(FX, 66), fill=(200, 20, 30), anchor="mm")
    return rojo(zoom(img, 1.02+0.08*ease(k)+0.06*golpe, 0.5, 0.4, dx=math.sin(t*45)*14*golpe), e, k, q, 0.16)

def esc_hilo_dent(e, t, k):
    """Opción A: un hilo rojo atado al pomo de la puerta 3, tenso, que va hasta tu boca."""
    img = Image.new("RGB", (W, H)); degradado(img, (200, 190, 236), (170, 156, 220), 0, H); d = ImageDraw.Draw(img)
    d.rectangle([0, 1500, W, H], fill=DT_SUELO)
    d.rounded_rectangle([560, 140, 1080, 1520], radius=20, fill=(250, 250, 252), outline=(150, 140, 180), width=14)
    d.text((820, 600), "3", font=F(FX, 200), fill=(80, 60, 130), anchor="mm")
    px, py = 640, 900; d.ellipse([px-36, py-36, px+36, py+36], fill=(190, 190, 200))
    sp = prota(); s = 0.95; top = 1900-755*s
    cuerpo(img, 260, top, s, sp, mira=(0.8, 0.0), miedo=0.9, cierre=0.0, t=t)
    hy = top+95*s; r = 82*s
    d = ImageDraw.Draw(img)
    d.ellipse([262-r*0.2, hy+r*0.48, 262+r*0.2, hy+r*0.78], fill=(70, 20, 26))
    tens = math.sin(t*5)*4
    d.line([(262, hy+r*0.62), ((262+px)/2, (hy+r*0.62+py)/2+tens), (px, py)], fill=(220, 30, 40), width=6, joint="curve")
    return zoom(img, 1.02+0.06*k, 0.4, 0.45)

ESC.update({"rayosx_dent": esc_rayosx_dent, "golpes_dent": esc_golpes_dent, "hilo_dent": esc_hilo_dent})

def esc_diente_mano(e, t, k):
    """El Dentista P3: en la palma de tu mano, el diente de más recién arrancado, con una raíz larguísima. En la punta de la raíz, un ojo que se abre y te mira."""
    img = Image.new("RGB", (W, H)); degradado(img, (200, 190, 236), (170, 156, 220), 0, H); d = ImageDraw.Draw(img)
    sp = prota(); piel, piel_s = T(sp["piel"]), T(sp["piel_s"])
    oy = math.sin(t*1.6)*8
    # la mano abierta (palma y dedos)
    d.rounded_rectangle([170, 900+oy, 910, 1800+oy], radius=220, fill=piel)
    for i, (x, l) in enumerate(((230, 380), (390, 470), (550, 490), (710, 440))):
        d.rounded_rectangle([x, 900+oy-l, x+130, 1000+oy], radius=65, fill=piel)
        d.line([(x+20, 900+oy-l*0.45), (x+110, 900+oy-l*0.45)], fill=piel_s, width=5)
    d.rounded_rectangle([820, 1150+oy, 1060, 1360+oy], radius=100, fill=piel)  # pulgar
    d.arc([300, 1150+oy, 800, 1650+oy], 200, 330, fill=piel_s, width=8)
    # la raíz, larga y curvada, con un poco de sangre
    q = e.get("cuando", 0.45)
    cx, cy = 540, 1020+oy
    pts = [(cx+math.sin(j*0.35+t*2)*30*(j/10), cy-40-j*48) for j in range(11)]
    d.line([(cx, cy)]+pts, fill=(236, 196, 186), width=44, joint="curve")
    d.line([(cx, cy)]+pts, fill=(200, 60, 70), width=10, joint="curve")
    _diente(d, cx, cy+40, 190, 240, col=(255, 252, 236))
    ex, ey = pts[-1]
    d.ellipse([ex-60, ey-60, ex+60, ey+60], fill=(236, 196, 186))
    a = ease((k-q)/0.12) if k > q else 0.0
    if a > 0:
        d.ellipse([ex-46, ey-30*a, ex+46, ey+30*a], fill=(255, 255, 255))
        if a > 0.3:
            pr = 22*a; px = ex+math.sin(t*2.5)*10
            d.ellipse([px-pr, ey-pr, px+pr, ey+pr], fill=(200, 30, 40))
            d.ellipse([px-pr*0.5, ey-pr*0.5, px+pr*0.5, ey+pr*0.5], fill=(10, 10, 10))
    else:
        d.arc([ex-40, ey-10, ex+40, ey+16], 10, 170, fill=(150, 110, 100), width=6)
    golpe = max(0, 1-abs(k-q)/0.06)
    return rojo(zoom(img, 1.0+0.1*ease(k)+0.2*ease((k-q)/0.25)+0.04*golpe, 0.5, 0.45, dx=math.sin(t*45)*12*golpe), e, k, q, 0.16)

ESC.update({"diente_mano": esc_diente_mano})
MINI_Y.update({"diente_mano": 1300})
_fondo_antes_dt2 = fondo
def fondo(nom, t):
    if nom == "rayosx": return esc_rayosx_dent({}, t, 0.0)
    return _fondo_antes_dt2(nom, t)


# ======================================================================== escenas: La lavandería P2 (27-dic)
MINI_Y.update({"tunel_lav": 420, "trastienda_lav": 560})
TR_PARED, TR_PARED_O = (120, 150, 230), (80, 104, 190)

def esc_tunel_lav(e, t, k):
    """Dentro de la máquina 7: no hay tambor, hay un pasillo redondo (anillos de goma) que avanza hacia una luz amarilla."""
    img = Image.new("RGB", (W, H)); degradado(img, (40, 54, 120), (20, 26, 60), 0, H); d = ImageDraw.Draw(img)
    cx, cy = 540+math.sin(t*1.3)*30, 820
    av = t*0.9
    for j in range(14, -1, -1):
        f = ((j - (av % 1.0)) / 14.0)
        if f <= 0: continue
        r = 60+1400*f*f
        col = (int(180-110*(1-f)), int(188-120*(1-f)), int(214-100*(1-f)))
        d.ellipse([cx-r, cy-r*1.05, cx+r, cy+r*1.05], outline=col, width=max(4, int(40*f)))
    brillo(img, cx, cy, 160, (255, 230, 90), 0.7+0.2*math.sin(t*3)); d = ImageDraw.Draw(img)
    d.ellipse([cx-60, cy-62, cx+60, cy+62], fill=(255, 236, 120))
    # el borde de la puerta de la lavadora, muy cerca, al principio
    a = 1-ease(k/0.35)
    if a > 0:
        R = 700+900*(1-a)
        d.ellipse([540-R, 960-R, 540+R, 960+R], outline=(250, 250, 252), width=int(60*a)+2)
    sp = prota(); s = 0.9; top = 1950-755*s+math.sin(t*6)*8
    espaldas(img, 540, top+95*s, s, sp, fase=t*6, anda=1.0)
    return zoom(img, 1.02+0.1*ease(k), 0.5, 0.45, dx=math.sin(t*0.9)*10)

def _bolsa(d, x, y, s, t, nom, fecha, tuya=False, resp=0.0, n=0):
    u = lambda v: v*s
    b = math.sin(t*3.2+n*0.7)*u(14)*resp
    col = (250, 250, 252) if not tuya else (255, 236, 120)
    d.rounded_rectangle([x-u(80)-b*0.5, y-u(150)-b, x+u(80)+b*0.5, y], radius=int(u(30)), fill=col, outline=(150, 160, 190), width=max(2, int(u(4))))
    d.polygon([(x-u(26), y-u(150)-b), (x+u(26), y-u(150)-b), (x+u(10), y-u(185)-b), (x-u(10), y-u(185)-b)], fill=col, outline=(150, 160, 190))
    d.rounded_rectangle([x-u(64), y-u(96), x+u(64), y-u(38)], radius=int(u(8)), fill=(255, 255, 255), outline=(220, 50, 50) if tuya else (180, 186, 204), width=max(2, int(u(3))))
    d.text((x, y-u(80)), nom, font=F(FX, max(10, int(u(20)))), fill=(220, 40, 40) if tuya else (60, 66, 90), anchor="mm")
    d.text((x, y-u(54)), fecha, font=F(FX, max(10, int(u(17)))), fill=(220, 40, 40) if tuya else (110, 116, 140), anchor="mm")

NOMBRES_TR = [("MARTA", "3 MAR"), ("LUIS", "12 ENE"), ("ANA", "9 JUL"), ("PEDRO", "30 SEP"), ("SOFÍA", "1 MAY"), ("JUAN", "22 OCT"),
              ("ELENA", "5 FEB"), ("RAÚL", "18 AGO"), ("CARMEN", "2 ABR"), ("DIEGO", "27 NOV"), ("LUCÍA", "14 JUN"), ("SEÑOR", "AYER")]

def _trastienda(t, resp=0.0, tu=True, vibra=0.0):
    img = Image.new("RGB", (W, H)); degradado(img, TR_PARED, TR_PARED_O, 0, 1250); d = ImageDraw.Draw(img)
    d.rectangle([0, 1250, W, H], fill=(214, 220, 236))
    for j in range(1, 9): d.line([(0, 1250+j*j*10), (W, 1250+j*j*10)], fill=(190, 198, 220), width=4)
    # bombilla colgando que se balancea
    bx = 540+math.sin(t*1.2)*40
    d.line([(540, 0), (bx, 120)], fill=(30, 30, 40), width=4); d.ellipse([bx-26, 110, bx+26, 162], fill=(255, 240, 150))
    brillo(img, bx, 136, 200, (255, 240, 150), 0.35); d = ImageDraw.Draw(img)
    i = 0
    for fila, y in enumerate((520, 860, 1200)):
        d.rectangle([40, y, 1040, y+26], fill=(140, 96, 60)); d.rectangle([40, y+26, 1040, y+36], fill=(110, 74, 46))
        for c in range(4):
            x = 170+c*246
            if fila == 2 and c == 1:
                _bolsa(d, x+math.sin(t*50)*10*vibra, y, 1.25, t, "TU NOMBRE", "HOY", tuya=True)
                if vibra > 0:
                    for r in (40, 70): d.arc([x-r-90, y-120-r, x-90+r, y-120+r], 120, 240, fill=(220, 40, 40), width=6)
            else:
                nom, f = NOMBRES_TR[i % len(NOMBRES_TR)]
                _bolsa(d, x, y, 1.25, t, nom, f, resp=resp, n=i)
            i += 1
    # la máquina 7 vista por detrás: el agujero redondo en la pared por el que entraste
    d.ellipse([820, 1260, 1060, 1500], fill=(30, 34, 50), outline=(250, 250, 252), width=12)
    d.text((940, 1380), "7", font=F(FX, 80), fill=(80, 90, 120), anchor="mm")
    if tu:
        sp = prota()
        cuerpo(img, 300, 1900-755*0.95, 0.95, sp, mira=(0.3, -0.5), miedo=0.6+0.4*resp, cierre=parpadeo(t, 3.3), t=t)
    return img

def esc_trastienda_lav(e, t, k):
    """Detrás de la pared: un cuarto con estanterías de bolsas de ropa doblada, cada una con nombre y fecha; la tuya (amarilla) pone HOY.
    modo 'vibra': tu bolsa vibra (hay un móvil dentro). modo 'giro': todas las bolsas respiran a la vez, menos la tuya."""
    m = e.get("modo"); q = e.get("cuando", 0.3)
    if m == "vibra":
        img = _trastienda(t, vibra=1.0 if k > q else 0.0)
        return rojo(zoom(img, 1.05+0.35*ease((k-q)/0.4), 0.37, 0.72), e, k, q, 0.1)
    if m == "giro":
        golpe = max(0, 1-abs(k-q-0.03)/0.05)
        img = _trastienda(t, resp=ease((k-q)/0.15))
        return rojo(zoom(img, 1.04+0.12*ease(k)+0.05*golpe, 0.5, 0.5, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*8), e, k, q, 0.14)
    img = _trastienda(t)
    return zoom(img, 1.02+0.14*ease(k), 0.4, 0.7, dx=math.sin(t*0.7)*10)

ESC.update({"tunel_lav": esc_tunel_lav, "trastienda_lav": esc_trastienda_lav})
_fondo_antes_lv2 = fondo
def fondo(nom, t):
    if nom == "trastienda": return _trastienda(t, tu=False)
    return _fondo_antes_lv2(nom, t)


# ======================================================================== escenas: La lavandería P3 (28-dic)
MINI_Y.update({"ponerse_lav": 520, "etiqueta_lav": 560})

def esc_ponerse_lav(e, t, k):
    """Te pones la camiseta con tu nombre (etiqueta en el pecho). modo 'aprieta': la camiseta encoge y te aprieta (líneas de tensión, tinte rojo)."""
    ap = e.get("modo") == "aprieta"; q = e.get("cuando", 0.35)
    rasga = e.get("modo") == "rasga"; ap = ap or rasga
    img = fondo(e.get("fondo", "trastienda"), t).filter(ImageFilter.GaussianBlur(7))
    sp = dict(prota()); s = 1.55
    top = 1960-755*s+60
    f = ease((k-q)/0.5) if ap else 0.0
    cuerpo(img, 540, top, s, sp, mira=(math.sin(t*1.3)*0.3, 0.6 if ap else 0.4), miedo=0.6+0.4*f, cierre=parpadeo(t, 2.9), t=t)
    d = ImageDraw.Draw(img); u = lambda v: v*s; hy = top+u(95)
    # etiqueta bordada en el pecho
    ex, ey = 540, hy+u(190)
    d.rounded_rectangle([ex-u(62), ey-u(22), ex+u(62), ey+u(22)], radius=int(u(6)), fill=(255, 255, 255), outline=(220, 50, 50), width=4)
    d.text((ex, ey), "TU NOMBRE", font=F(FX, int(u(19))), fill=(220, 40, 40), anchor="mm")
    if not ap and e.get("cae", True):  # la camiseta cae sobre ti al principio
        a = 1-ease(k/0.3)
        if a > 0:
            y = hy+u(110)-a*700
            d.rounded_rectangle([540-u(80), y, 540+u(80), y+u(250)], radius=int(u(48)), fill=T(sp.get("camiseta", (236, 90, 70))))
    if rasga and k > q:  # la camiseta se rasga por el medio: zigzag con piel debajo
        r_ = ease((k-q)/0.25); pts = []
        for i in range(9):
            yy = hy+u(120)+i*u(28)*r_; pts.append((540+(u(14) if i % 2 else -u(14))*r_*1.6, yy))
        if len(pts) > 2:
            d.polygon(pts+[(540+u(4), pts[-1][1]), (540-u(4), pts[0][1])], fill=T(sp.get("piel", (120, 80, 56))))
            d.line(pts, fill=(120, 30, 20), width=max(3, int(u(5))))
    if not ap: pass
    else:  # la tela aprieta: pliegues que se cierran hacia dentro
        for i in range(5):
            yy = hy+u(130)+i*u(45)
            w_ = u(78)*(1-0.12*f)+math.sin(t*9+i)*u(3)*f
            d.line([(540-w_, yy), (540-w_+u(26)*f, yy+u(14))], fill=(150, 40, 30), width=max(3, int(u(4))))
            d.line([(540+w_, yy), (540+w_-u(26)*f, yy+u(14))], fill=(150, 40, 30), width=max(3, int(u(4))))
    golpe = max(0, 1-abs(k-q)/0.05) if ap else 0.0
    out = zoom(img, 1.02+0.1*ease(k)+(0.12*f if ap else 0), 0.5, 0.42, dx=math.sin(t*0.8)*10+math.sin(t*40)*8*golpe)
    return rojo(out, e, k, q, 0.16) if ap else out

def esc_etiqueta_lav(e, t, k):
    """Primer plano de la bata azul de la encargada: la etiqueta cosida pone «SEÑOR · AYER» (la bolsa del señor mayor)."""
    img = Image.new("RGB", (W, H)); _pared_lav(img, t); img = img.filter(ImageFilter.GaussianBlur(8))
    m = malo(); s = 3.2; top = 960-(95+190)*s
    cuerpo(img, 540, top, s, m, mira=(0, 0.2), sonrisa=0.9, cierre=parpadeo(t, 3.4), t=t)
    d = ImageDraw.Draw(img)
    q = e.get("cuando", 0.35); a = ease((k-q)/0.2)
    ex, ey = 540+math.sin(t*1.1)*6, 960
    d.rounded_rectangle([ex-200, ey-80, ex+200, ey+80], radius=18, fill=(255, 255, 255), outline=(150, 160, 190), width=8)
    l1, l2 = e.get("texto", ["SEÑOR", "AYER"])
    d.text((ex, ey-28), l1, font=F(FX, 64), fill=(60, 66, 90) if a < 0.5 else (220, 40, 40), anchor="mm")
    d.text((ex, ey+36), l2, font=F(FX, 48), fill=(110, 116, 140) if a < 0.5 else (220, 40, 40), anchor="mm")
    for i in range(8):  # puntadas
        d.line([(ex-200+i*57, ey-92), (ex-180+i*57, ey-92)], fill=(250, 200, 60), width=6)
        d.line([(ex-200+i*57, ey+92), (ex-180+i*57, ey+92)], fill=(250, 200, 60), width=6)
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.0+0.25*ease(k)+0.05*golpe, 0.5, 0.5, dx=math.sin(t*40)*10*golpe), e, k, q, 0.14)

ESC.update({"ponerse_lav": esc_ponerse_lav, "etiqueta_lav": esc_etiqueta_lav})

# ======================================================================== escenas: Nochevieja (29-dic)
NV_CIELO, NV_CIELO_O = (96, 44, 190), (250, 120, 150)
NV_TORRE, NV_TORRE_O = (240, 200, 120), (214, 166, 90)
NV_SUELO, NV_SUELO_O = (246, 214, 150), (222, 184, 116)
MINI_Y.update({"uvas_nv": 520, "reloj_nv": 420, "vendedor_nv": 380, "plaza_nv": 760, "portal_nv": 420, "gorro_nv": 380})

def _reloj_nv(d, cx, cy, R, h=11, m=59.0, rojo_=False):
    d.ellipse([cx-R-14, cy-R-14, cx+R+14, cy+R+14], fill=(120, 70, 30))
    d.ellipse([cx-R, cy-R, cx+R, cy+R], fill=(255, 250, 236) if not rojo_ else (255, 214, 214))
    for i in range(12):
        a = i/12*2*math.pi; r0 = R*0.82
        d.line([(cx+math.sin(a)*r0, cy-math.cos(a)*r0), (cx+math.sin(a)*R*0.95, cy-math.cos(a)*R*0.95)], fill=(60, 40, 30), width=max(2, int(R*0.05)))
    am = m/60*2*math.pi; ah = ((h % 12)+m/60)/12*2*math.pi
    d.line([(cx, cy), (cx+math.sin(ah)*R*0.5, cy-math.cos(ah)*R*0.5)], fill=(30, 30, 30), width=max(3, int(R*0.08)))
    d.line([(cx, cy), (cx+math.sin(am)*R*0.8, cy-math.cos(am)*R*0.8)], fill=(200, 30, 40), width=max(2, int(R*0.05)))
    d.ellipse([cx-R*0.07, cy-R*0.07, cx+R*0.07, cy+R*0.07], fill=(30, 30, 30))

def _fuegos(img, t, n=5):
    d = ImageDraw.Draw(img)
    cols = [(255, 220, 60), (120, 230, 255), (255, 110, 200), (140, 255, 140), (255, 160, 60)]
    for j in range(n):
        per = 2.2+j*0.37; f = ((t+j*0.9) % per)/per
        rg = rnd(j*13+int((t+j*0.9)/per)); x = 80+rg.random()*920; y = 120+rg.random()*420
        if f < 0.7:
            r = 30+150*ease(f/0.7); al = 1-f/0.7
            c = tuple(int(cc*al+NV_CIELO[i]*(1-al)) for i, cc in enumerate(cols[j % 5]))
            for i in range(14):
                a = i/14*2*math.pi
                d.line([(x+math.cos(a)*r*0.55, y+math.sin(a)*r*0.55), (x+math.cos(a)*r, y+math.sin(a)*r)], fill=c, width=6)

def _plaza_fondo(img, t, h=11, m=59.0, luces=True, rojo_=False):
    degradado(img, NV_CIELO, NV_CIELO_O, 0, 1050)
    if luces: _fuegos(img, t)
    d = ImageDraw.Draw(img)
    # edificios a los lados
    for x0, x1, y0, c in ((0, 300, 520, (250, 150, 90)), (780, 1080, 560, (90, 190, 200))):
        d.rectangle([x0, y0, x1, 1060], fill=c)
        for i in range(3):
            for j in range(4):
                wx = x0+30+i*90; wy = y0+40+j*120
                on = luces and (math.sin(t*0.7+i*3+j*5) > -0.6)
                d.rounded_rectangle([wx, wy, wx+56, wy+80], radius=8, fill=(255, 236, 140) if on else (60, 60, 90))
    # portal azul (izquierda)
    d.rounded_rectangle([90, 860, 220, 1060], radius=40, fill=(40, 90, 230))
    d.ellipse([140, 950, 156, 966], fill=(255, 220, 60))
    # la torre del reloj
    d.rectangle([380, 220, 700, 1060], fill=NV_TORRE)
    d.rectangle([380, 220, 410, 1060], fill=NV_TORRE_O)
    d.polygon([(360, 230), (540, 60), (720, 230)], fill=(200, 60, 60))
    _reloj_nv(d, 540, 420, 120, h, m, rojo_)
    d.rounded_rectangle([420, 600, 660, 690], radius=20, fill=(60, 30, 90))
    d.text((540, 645), "%02d:%02d" % (23 if h == 11 else 0, int(m) % 60), font=F(FX, 56), fill=(255, 220, 90), anchor="mm")
    d.rounded_rectangle([450, 860, 630, 1060], radius=60, fill=(130, 80, 40))
    # guirnalda de bombillas
    luzc = [(255, 80, 80), (255, 220, 60), (80, 200, 255), (160, 255, 120)]
    for j in range(19):
        x = j*60; y = 100+math.sin(j*0.6)*22
        on = luces and (math.sin(t*4+j*2.1) > -0.3)
        d.ellipse([x-11, y-11, x+11, y+11], fill=luzc[j % 4] if on else (90, 80, 100))
    # suelo de la plaza
    d.rectangle([0, 1060, W, H], fill=NV_SUELO)
    for j in range(-6, 7): d.line([(540+j*90, 1060), (540+j*320, H)], fill=NV_SUELO_O, width=4)
    for j in range(1, 10): d.line([(0, 1060+j*j*11), (W, 1060+j*j*11)], fill=NV_SUELO_O, width=4)
    if not luces:
        img.paste(Image.blend(img, Image.new("RGB", (W, H), (10, 10, 30)), 0.6))
    return ImageDraw.Draw(img)

def _vaso_uvas(d, x, y, s, n=12, t=0.0):
    """Vasito de plástico con n uvas (y = base)."""
    u = lambda v: v*s
    d.polygon([(x-u(70), y-u(170)), (x+u(70), y-u(170)), (x+u(52), y), (x-u(52), y)], fill=(236, 244, 255), outline=(170, 190, 220))
    pos = []
    for i in range(n):
        fila = i // 4; col = i % 4
        gx = x-u(45)+col*u(30)+(u(15) if fila % 2 else 0)-(u(8) if fila % 2 and col == 3 else 0)
        gy = y-u(25)-fila*u(30)
        pos.append((gx, gy))
    for i, (gx, gy) in enumerate(pos):
        c = (130, 200, 70) if i < 12 else (170, 60, 150)
        d.ellipse([gx-u(17), gy-u(19), gx+u(17), gy+u(19)], fill=c, outline=(70, 120, 40) if i < 12 else (110, 30, 100), width=max(1, int(u(3))))
        d.ellipse([gx-u(8), gy-u(12), gx-u(2), gy-u(4)], fill=(230, 255, 210))
    d.line([(x-u(70), y-u(170)), (x+u(70), y-u(170))], fill=(170, 190, 220), width=max(2, int(u(5))))

def _gorro(d, x, hy, r):
    d.chord([x-r*1.05, hy-r*1.25, x+r*1.05, hy+r*0.55], 180, 360, fill=(220, 30, 40))
    d.rounded_rectangle([x-r*1.08, hy-r*0.5, x+r*1.08, hy-r*0.28], radius=int(r*0.1)+1, fill=(250, 250, 250))
    d.ellipse([x-r*0.28, hy-r*1.45, x+r*0.28, hy-r*0.9], fill=(250, 250, 250))

def _copa(d, x, y, s):
    u = lambda v: v*s
    d.polygon([(x-u(18), y-u(90)), (x+u(18), y-u(90)), (x+u(10), y-u(20)), (x-u(10), y-u(20))], fill=(255, 220, 90), outline=(230, 236, 246))
    d.line([(x, y-u(20)), (x, y+u(20))], fill=(230, 236, 246), width=max(2, int(u(5))))
    d.line([(x-u(16), y+u(20)), (x+u(16), y+u(20))], fill=(230, 236, 246), width=max(2, int(u(5))))

CHICA_NV = {"sexo": "mujer", "piel": (240, 205, 180), "piel_s": (210, 172, 148), "pelo": (230, 150, 60), "peinado": "largo", "camiseta": (40, 160, 120), "pantalon": (40, 40, 60)}

def _plaza_nv(t, k=0.5, giro=0.0, tu=True, luces=True):
    img = Image.new("RGB", (W, H)); _plaza_fondo(img, t, luces=luces)
    filas = (((110, 300, 490, 680, 870, 1010), 1240, 0.5, 70), ((170, 440, 720), 1500, 0.78, 80))
    for fila, (xs, ym, s, n0) in enumerate(filas):
        for i, x in enumerate(xs):
            chica = (fila == 1 and i == 1)
            if chica:
                hy = _alumno(img, x, ym, s, CHICA_NV, t, 7, miedo=0.6*giro, mira=(math.sin(t*6)*0.7, 0.4) if giro > 0.5 else (0.2, 0.4))
                _gorro(ImageDraw.Draw(img), x, hy, 74*s)
                continue
            sp = gente(29, n0+i)
            hy = _alumno(img, x, ym, s, sp, t, n0+i, levanta=0.2*giro, malo_=giro > 0.5,
                         mira=((930-x)/900, 0.3) if giro > 0.5 else (math.sin(t*0.5+i)*0.5, -0.3))
            d = ImageDraw.Draw(img)
            if giro > 0.5: _copa(d, x+95*s, hy-30*s-40*s*ease((giro-0.5)/0.3), s*1.2)
            else: _copa(d, x+95*s, ym-120*s, s)
    if tu:
        sp = prota()
        cuerpo(img, 930, 1880-650*0.95, 0.95, sp, mira=(-0.4, 0.2), miedo=0.4+0.5*giro, cierre=parpadeo(t, 3.1), t=t)
        _vaso_uvas(ImageDraw.Draw(img), 820, 1760, 0.9, 13, t)
    if giro > 0.5:
        a = ease((giro-0.5)/0.3)
        capa(img, lambda d_: d_.rounded_rectangle([120, 760-30*(1-a), 960, 920-30*(1-a)], radius=50, fill=(255, 255, 255, int(235*a))))
        ImageDraw.Draw(img).text((540, 840-30*(1-a)), "«POR EL QUE SE QUEDA»", font=F(FX, 58), fill=(200, 20, 30), anchor="mm")
    return img

def esc_plaza_nv(e, t, k):
    """La plaza en Nochevieja: torre del reloj, fuegos, gente con copas. modo 'giro': todos levantan la copa a la vez, se giran hacia ti y dicen «Por el que se queda» (menos la chica del gorro rojo, que niega)."""
    if e.get("modo") == "giro":
        q = e.get("cuando", 0.2); golpe = max(0, 1-abs(k-q-0.03)/0.05)
        img = _plaza_nv(t, k, giro=min(1.0, 0.5+0.5*ease((k-q)/0.3)) if k > q else 0.0)
        return rojo(zoom(img, 1.04+0.12*ease(k)+0.05*golpe, 0.5, 0.6, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*8), e, k, q, 0.14)
    img = _plaza_nv(t, k)
    return zoom(img, 1.02+0.1*ease(k), 0.5, 0.5, dx=math.sin(t*0.7)*12)

def esc_uvas_nv(e, t, k):
    """Primer plano: tu vasito tiene 13 uvas (la 13, morada); los de los demás, 12."""
    img = Image.new("RGB", (W, H)); _plaza_fondo(img, t); img = img.filter(ImageFilter.GaussianBlur(7))
    d = ImageDraw.Draw(img)
    for x, sc in ((170, 1.1), (910, 1.1)):
        _vaso_uvas(d, x, 1180, sc, 12, t)
        d.rounded_rectangle([x-60, 1210, x+60, 1280], radius=30, fill=(50, 160, 100)); d.text((x, 1245), "12", font=F(FX, 48), fill=(255, 255, 255), anchor="mm")
    sp = prota(); piel = T(sp.get("piel", (168, 112, 78)))
    by = 1500+math.sin(t*2)*8
    d.rounded_rectangle([370, by-60, 710, by+260], radius=120, fill=piel)  # la mano que sujeta el vaso
    _vaso_uvas(d, 540, by+40, 2.6, 13, t)
    for i in range(4): d.rounded_rectangle([395+i*78, by-20, 455+i*78, by+150], radius=28, fill=piel)
    a = ease((k-0.45)/0.12)
    if a > 0:
        r = 90*a; d.ellipse([820-r, 860-r, 820+r, 860+r], fill=(220, 40, 50), outline=(255, 255, 255), width=8)
        d.text((820, 860), "13", font=F(FX, int(100*a)+1), fill=(255, 255, 255), anchor="mm")
    golpe = max(0, 1-abs(k-0.5)/0.05)
    return zoom(img, 1.0+0.1*ease(k)+0.04*golpe, 0.5, 0.6, dx=math.sin(t*40)*8*golpe)

def esc_reloj_nv(e, t, k):
    """La torre del reloj. Normal: cuenta las campanadas 1..12 y una 13 en rojo. modo 'otra': las agujas vuelven atrás a las 23:59 y aparece tu vasito con 13 uvas."""
    img = Image.new("RGB", (W, H))
    if e.get("modo") == "otra":
        q = e.get("cuando", 0.3); a = ease((k-q)/0.15)
        m = 60.0-a*1.0 if k > q else 60.0
        _plaza_fondo(img, t, h=0 if k <= q else 11, m=0.0 if k <= q else 59.0, rojo_=k > q)
        d = ImageDraw.Draw(img)
        if k > q:
            d.rounded_rectangle([190, 900, 890, 1030], radius=40, fill=(220, 40, 50))
            d.text((540, 965), "OTRA VEZ 23:59", font=F(FX, 72), fill=(255, 255, 255), anchor="mm")
        b = ease((k-0.6)/0.15)
        if b > 0: _vaso_uvas(d, 540, 1600-330*b, 1.5, 13, t)
        golpe = max(0, 1-abs(k-q)/0.05)
        return rojo(zoom(img, 1.25-0.1*ease(k)+0.05*golpe, 0.5, 0.3, dx=math.sin(t*45)*12*golpe), e, k, q, 0.16)
    n = int(min(13, max(0, (k-0.08)/0.62*13)))
    m = 59.0+min(1.0, n/12.0)
    _plaza_fondo(img, t, h=11 if n < 12 else 0, m=59.0 if n < 12 else 0.0, rojo_=n >= 13)
    d = ImageDraw.Draw(img)
    if n > 0:
        trece = n >= 13
        fr = ((k-0.08)/0.62*13) % 1
        r = 110+20*(1-fr)
        d.ellipse([540-r, 900-r, 540+r, 900+r], fill=(220, 40, 50) if trece else (255, 220, 60), outline=(255, 255, 255), width=10)
        d.text((540, 900), str(n), font=F(FX, 130), fill=(255, 255, 255) if trece else (60, 30, 20), anchor="mm")
        d.text((540, 1070), "¡DONG!", font=F(FX, 70), fill=(255, 255, 255), anchor="mm")
        for i in range(min(n, 12)):  # uvas comidas
            x = 120+i*76; d.ellipse([x-24, 1170-26, x+24, 1170+26], fill=(130, 200, 70), outline=(70, 120, 40), width=4)
        if trece:
            d.ellipse([540-40, 1250-44, 540+40, 1250+44], fill=(170, 60, 150), outline=(110, 30, 100), width=5)
    golpe = max(0, 1-abs(k-0.72)/0.05)
    return rojo(zoom(img, 1.1+0.12*ease(k)+0.04*golpe, 0.5, 0.35, dx=math.sin(t*45)*10*golpe), dict(e, tension=True), k, 0.7, 0.14)

def esc_vendedor_nv(e, t, k):
    """El señor de las uvas (chaqueta roja, gorro de fiesta, cara de malo) se acerca entre la gente con la bandeja de vasitos."""
    img = _plaza_nv(t, 0.0, tu=False).filter(ImageFilter.GaussianBlur(6))
    a = ease(k/0.5); s = 0.9+0.75*a; m = malo(); top = 1230+520*a-755*s
    cuerpo(img, 540, top, s, m, fase=t*5, anda=1.0 if k < 0.5 else 0.0, mira=(0, 0.1), sonrisa=0.9, cierre=parpadeo(t, 3.4), t=t)
    d = ImageDraw.Draw(img); hy = top+95*s
    d.polygon([(540, hy-220*s), (540-62*s, hy-70*s), (540+62*s, hy-70*s)], fill=(250, 200, 40))  # gorro de fiesta
    for j in range(3): d.line([(540-50*s+j*8*s, hy-90*s-j*40*s), (540+50*s-j*8*s, hy-90*s-j*40*s)], fill=(200, 40, 160), width=max(2, int(8*s)))
    d.ellipse([540-16*s, hy-240*s, 540+16*s, hy-208*s], fill=(255, 255, 255))
    by = top+430*s
    d.rounded_rectangle([540-200*s, by-20*s, 540+200*s, by+30*s], radius=int(12*s), fill=(160, 110, 60))
    for i in range(4): _vaso_uvas(d, 540-150*s+i*100*s, by-20*s, 0.45*s, 12, t)
    return rojo(zoom(img, 1.0+0.18*ease((k-0.4)/0.6), 0.5, 0.36), e, k, 0.5)

def esc_portal_nv(e, t, k):
    """Opción A: las luces de la plaza apagadas y el portal azul con la puerta entreabierta y luz dentro."""
    img = Image.new("RGB", (W, H)); _plaza_fondo(img, t, luces=False)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([330, 700, 750, 1500], radius=200, fill=(40, 90, 230))
    d.rounded_rectangle([380, 760, 700, 1500], radius=170, fill=(255, 236, 150))
    brillo(img, 540, 1100, 360, (255, 230, 150), 0.35); d = ImageDraw.Draw(img)
    d.polygon([(540, 760), (700, 800), (700, 1500), (540, 1500)], fill=(30, 70, 200))
    return zoom(img, 1.02+0.06*k, 0.5, 0.5)

def esc_gorro_nv(e, t, k):
    """Opción B: la chica del gorro rojo, con la copa sin tocar, te hace un gesto para que la sigas."""
    img = _plaza_nv(t, 0.0, tu=False).filter(ImageFilter.GaussianBlur(6))
    s = 1.4; top = 1880-755*s
    cuerpo(img, 540, top, s, CHICA_NV, mira=(0.3, 0.1), miedo=0.5, cierre=parpadeo(t, 2.9), t=t)
    _gorro(ImageDraw.Draw(img), 540, top+95*s, 82*s)
    return zoom(img, 1.02+0.06*k, 0.5, 0.4)

ESC.update({"plaza_nv": esc_plaza_nv, "uvas_nv": esc_uvas_nv, "reloj_nv": esc_reloj_nv, "vendedor_nv": esc_vendedor_nv,
            "portal_nv": esc_portal_nv, "gorro_nv": esc_gorro_nv})
_fondo_antes_nv = fondo
def fondo(nom, t):
    if nom == "nochevieja": return _plaza_nv(t, 0.5, tu=False)
    return _fondo_antes_nv(nom, t)


# ======================================================================== escenas: La piscina (29-dic) — piscina municipal cubierta, coral y azul
MINI_Y.update({"calles_pm": 820, "salto_pm": 640, "socorrista_pm": 380, "piscina_pm": 820, "fondo_pm": 640, "escalera_pm": 900, "nino_pm": 700})
PM_PARED, PM_PARED_O = (250, 160, 130), (236, 128, 104)
PM_AGUA, PM_AGUA_L, PM_AGUA_O = (34, 150, 226), (120, 210, 250), (20, 96, 180)
PM_BORDE = (246, 240, 228)
PM_SUELO = (238, 214, 180)

def _pared_pm(img, t):
    degradado(img, PM_PARED, PM_PARED_O, 0, 900); d = ImageDraw.Draw(img)
    for j in range(0, 900, 60): d.line([(0, j), (W, j)], fill=(255, 186, 160), width=2)
    for i in range(0, W, 60): d.line([(i, 0), (i, 900)], fill=(255, 186, 160), width=2)
    for i, x in enumerate((40, 380, 720)):  # ventanales con sol
        d.rounded_rectangle([x, 60, x+320, 330], radius=18, fill=(150, 210, 250), outline=(255, 255, 255), width=10)
        d.line([(x+160, 60), (x+160, 330)], fill=(255, 255, 255), width=8)
        nx = x+40+(t*12+i*90) % 260
        d.ellipse([nx-40, 130, nx+40, 170], fill=(255, 255, 255))
    d.rounded_rectangle([250, 380, 830, 500], radius=24, fill=(30, 60, 140))
    d.text((540, 440), "PISCINA MUNICIPAL", font=F(FX, 52), fill=(255, 255, 255), anchor="mm")
    brillo(img, 540, 200, 420, (255, 240, 200), 0.25)
    return ImageDraw.Draw(img)

def _vaso_pm(img, t, giro=0.0, tu=True, nueve=1.0, cuenta=0.0, nino_seña=0.0):
    """Piscina en perspectiva (la ves desde un lado), 9 calles; la 9 a la derecha, más oscura."""
    d = ImageDraw.Draw(img)
    d.rectangle([0, 900, W, H], fill=PM_SUELO)
    yt, yb = 960, 1880
    xl_t, xr_t, xl_b, xr_b = 170, 910, -80, 1160
    d.polygon([(xl_t-30, yt-30), (xr_t+30, yt-30), (xr_b+60, yb+40), (xl_b-60, yb+40)], fill=PM_BORDE)
    d.polygon([(xl_t, yt), (xr_t, yt), (xr_b, yb), (xl_b, yb)], fill=PM_AGUA)
    n = 9
    def xat(f, y):
        a = (y-yt)/(yb-yt); return (xl_t+(xr_t-xl_t)*f)*(1-a)+(xl_b+(xr_b-xl_b)*f)*a
    # la calle 9, más oscura y verdosa
    f8 = 8/9
    d.polygon([(xat(f8, yt), yt), (xr_t, yt), (xr_b, yb), (xat(f8, yb), yb)], fill=tuple(int(c*(1-0.35*nueve)+o*0.35*nueve) for c, o in zip(PM_AGUA, (10, 70, 90))))
    for j in range(6):  # reflejos
        yy = yt+60+j*140+math.sin(t*1.5+j)*8
        d.line([(xat(0, yy)+20, yy), (xat(1, yy)-20, yy)], fill=PM_AGUA_L, width=3)
    for i in range(1, n):  # corcheras
        f = i/n; col = (220, 40, 40) if i == 8 else (250, 250, 250)
        for s in range(30):
            y = yt+(yb-yt)*s/30; r = 5+10*(y-yt)/(yb-yt)
            d.ellipse([xat(f, y)-r, y-r*0.7, xat(f, y)+r, y+r*0.7], fill=col if s % 2 else (240, 200, 40) if i != 8 else (250, 250, 250))
    for i in range(n):  # números en la pared de enfrente
        x = xat((i+0.5)/n, yt-60)
        c = (220, 40, 40) if i == 8 else (30, 60, 140)
        r = 26 if i < 8 else 26+10*math.sin(t*5)*nueve
        d.ellipse([x-r, yt-75-r, x+r, yt-75+r], fill=c)
        d.text((x, yt-75), str(i+1), font=F(FX, 34), fill=(255, 255, 255), anchor="mm")
    # nadadores (cabeza con gorro y gafas) en las calles 1..8
    rg = rnd(77)
    nadadores = []
    for i in range(8):
        y = yt+120+((t*(30+rg.random()*20)+rg.random()*700) % 700) if giro < 0.5 else yt+200+rg.random()*480
        nadadores.append((i, y))
    for i, y in sorted(nadadores, key=lambda z: z[1]):
        a = (y-yt)/(yb-yt); r = 28+52*a
        x = xat((i+0.5)/9, y)
        sp = gente(88, i)
        nino = (i == 7)
        if nino:
            sp = {"piel": (200, 150, 110), "piel_s": (170, 122, 88), "pelo": (40, 30, 26), "peinado": "corto"}
            r *= 0.8
        gorro = [(250, 200, 40), (230, 60, 140), (60, 120, 220), (250, 250, 250), (60, 180, 100), (250, 120, 40), (150, 90, 210), (250, 250, 250)][i]
        bob = math.sin(t*2+i)*4
        if giro < 0.5 and not nino:  # brazada
            br = math.sin(t*4+i)
            d.ellipse([x+br*r*1.4-r*0.35, y-r*0.9-abs(br)*r*0.6, x+br*r*1.4+r*0.35, y-r*0.2], fill=T(sp["piel"]))
        mal = giro > 0.5 and not nino
        cara(img, x, y+bob, r, dict(sp, malo=mal, gorra=None, peinado="calvo") if True else sp,
             mira=((xat(8.5/9, y)-x)/600, 0.2) if giro > 0.5 else (0.0, -0.5), cierre=0.0 if mal else parpadeo(t, 2.5+i*0.2),
             sonrisa=0.85 if mal else None, miedo=0.6 if nino else 0.2)
        d = ImageDraw.Draw(img)
        d.chord([x-r*1.06, y+bob-r*1.2, x+r*1.06, y+bob+r*0.2], 180, 360, fill=gorro)
        if not (giro > 0.5):  # gafas puestas
            for sx in (-1, 1):
                d.ellipse([x+sx*r*0.36-r*0.26, y+bob-r*0.2, x+sx*r*0.36+r*0.26, y+bob+r*0.22], fill=(40, 40, 60), outline=(250, 120, 40), width=max(2, int(r*0.08)))
        elif not nino:  # gafas en la frente
            for sx in (-1, 1):
                d.ellipse([x+sx*r*0.36-r*0.2, y+bob-r*0.75, x+sx*r*0.36+r*0.2, y+bob-r*0.45], fill=(40, 40, 60))
        if nino:  # manguitos naranjas y brazo que señala
            for sx in (-1, 1):
                d.ellipse([x+sx*r*1.2-r*0.4, y+bob+r*0.5, x+sx*r*1.2+r*0.4, y+bob+r*1.1], fill=(250, 130, 30), outline=(200, 90, 20), width=3)
            if nino_seña > 0:
                hx = x+r*1.8*nino_seña; hy = y+bob-r*0.3
                d.line([(x+r*0.8, y+bob+r*0.4), (hx, hy)], fill=T(sp["piel"]), width=int(r*0.3))
        d.rectangle([x-r*1.3, y+bob+r*0.9, x+r*1.3, y+bob+r*1.3], fill=PM_AGUA if i < 8 else PM_AGUA)
        d.line([(x-r*1.2, y+bob+r*0.9), (x+r*1.2, y+bob+r*0.9)], fill=PM_AGUA_L, width=3)
    if tu:  # tú, en la calle 9
        y = 1560; r = 80; x = min(960, xat(8.5/9, y))
        sp = prota()
        cara(img, x, y+math.sin(t*2)*5, r, sp, mira=(-0.7, 0.1) if giro > 0.5 else (-0.3, 0.3), miedo=0.4+0.5*giro, cierre=parpadeo(t, 3.0))
        d = ImageDraw.Draw(img)
        d.rectangle([x-r*1.4, y+r*0.9, x+r*1.4, y+r*1.4], fill=(20, 110, 140))
        d.line([(x-r*1.3, y+r*0.9), (x+r*1.3, y+r*0.9)], fill=PM_AGUA_L, width=4)
    return d

def _sala_pm(t, giro=0.0, tu=True, nino_seña=0.0, silla=True):
    img = Image.new("RGB", (W, H)); _pared_pm(img, t)
    d = ImageDraw.Draw(img)
    if silla:  # silla alta del socorrista, a la derecha
        d.line([(960, 520), (1000, 900)], fill=(250, 250, 250), width=14); d.line([(1060, 520), (1040, 900)], fill=(250, 250, 250), width=14)
        d.rounded_rectangle([930, 460, 1080, 530], radius=14, fill=(220, 40, 40))
    # escalera roja (izquierda, al fondo)
    for sx in (0, 40): d.arc([150+sx, 900, 230+sx, 1000], 180, 360, fill=(220, 40, 40), width=10)
    _vaso_pm(img, t, giro=giro, tu=tu, nino_seña=nino_seña)
    return img

def esc_calles_pm(e, t, k):
    """La piscina municipal: ocho calles con gente nadando… y una novena, más oscura, vacía. El 9 late en rojo."""
    img = _sala_pm(t, tu=False)
    d = ImageDraw.Draw(img)
    a = ease((k-0.45)/0.15)
    if a > 0:
        r = 110*a; d.ellipse([900-r, 1300-r, 900+r, 1300+r], fill=(220, 40, 50), outline=(255, 255, 255), width=10)
        d.text((900, 1300), "9", font=F(FX, int(150*a)+1), fill=(255, 255, 255), anchor="mm")
    golpe = max(0, 1-abs(k-0.5)/0.05)
    return zoom(img, 1.02+0.14*ease(k)+0.04*golpe, 0.62, 0.55, dx=math.sin(t*0.7)*12+math.sin(t*40)*8*golpe)

def esc_salto_pm(e, t, k):
    """Tú en el poyete 9, te tiras de cabeza (salpicón) y aparece el cartel «CALLE 9 · PROHIBIDO TIRARSE»."""
    img = Image.new("RGB", (W, H)); _pared_pm(img, t); _vaso_pm(img, t, tu=False)
    img = img.filter(ImageFilter.GaussianBlur(4))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([380, 1330, 700, 1480], radius=14, fill=(250, 250, 250), outline=(200, 200, 200), width=6)  # poyete
    d.text((540, 1405), "9", font=F(FX, 90), fill=(220, 40, 40), anchor="mm")
    q = 0.35
    if k < q:
        s = 0.9; top = 1340-760*s-60*ease(k/q)
        quien = malo() if e.get("quien") == "malo" else prota()
        cuerpo(img, 540, top+80*ease((k-0.2)/0.15), s, quien, mira=(0, 0.4), miedo=0.1, cierre=parpadeo(t, 2.4), t=t, sonrisa=0.9 if e.get("quien") == "malo" else 0.5)
    else:
        f = (k-q)/0.25
        if f < 1:
            for i in range(14):
                a = i/14*math.pi; rr = 60+260*ease(f)
                x = 540+math.cos(a)*rr; y = 1500-math.sin(a)*rr*1.3+300*f*f
                d.ellipse([x-26*(1-f)-6, y-26*(1-f)-6, x+26*(1-f)+6, y+26*(1-f)+6], fill=(200, 240, 255))
        for i in range(8):  # burbujas
            bx = 540+math.sin(i*2.1)*160; by = 1800-((t*160+i*90) % 500)
            d.ellipse([bx-16, by-16, bx+16, by+16], outline=(255, 255, 255), width=4)
    a = ease((k-0.6)/0.12)
    if a > 0:
        y0 = 560+(1-a)*60
        d.rounded_rectangle([140, y0, 940, y0+300], radius=30, fill=(255, 255, 255), outline=(220, 40, 40), width=14)
        d.text((540, y0+95), "CALLE 9", font=F(FX, 96), fill=(220, 40, 40), anchor="mm")
        d.text((540, y0+215), e.get("cartel", "PROHIBIDO TIRARSE"), font=F(FX, 62), fill=(30, 30, 40), anchor="mm")
    golpe = max(0, 1-abs(k-q)/0.05)
    return zoom(img, 1.0+0.1*ease(k)+0.05*golpe, 0.5, 0.5, dx=math.sin(t*40)*10*golpe)

def esc_socorrista_pm(e, t, k):
    """El socorrista (gorra amarilla, camiseta roja, cara de malo, silbato) baja de la silla y se acerca hasta el borde."""
    img = _sala_pm(t, tu=False, silla=False).filter(ImageFilter.GaussianBlur(6))
    a = ease(k/0.5); s = 0.9+0.75*a; m = dict(prota(), malo=True) if e.get("quien") == "doble" else malo(); top = 1230+520*a-755*s
    cuerpo(img, 540, top, s, m, fase=t*5, anda=1.0 if k < 0.5 else 0.0, mira=(0, 0.3), sonrisa=0.9, cierre=parpadeo(t, 3.4), t=t)
    d = ImageDraw.Draw(img)
    d.text((540, top+420*s), "SOCORRISTA", font=F(FX, max(10, int(34*s))), fill=(255, 255, 255), anchor="mm")
    hy = top+95*s  # silbato colgando
    d.line([(540-40*s, hy+120*s), (540, hy+200*s), (540+40*s, hy+120*s)], fill=(30, 30, 30), width=max(2, int(4*s)))
    d.rounded_rectangle([540-22*s, hy+195*s, 540+30*s, hy+225*s], radius=int(10*s), fill=(250, 250, 250))
    return rojo(zoom(img, 1.0+0.18*ease((k-0.4)/0.6), 0.5, 0.36), e, k, 0.5)

def esc_piscina_pm(e, t, k):
    """La piscina. modo 'giro': todos los nadadores se paran a la vez, se suben las gafas y se giran hacia ti: «Nada con nosotros». El niño de los manguitos señala la corchera."""
    if e.get("modo") == "giro":
        q = e.get("cuando", 0.2); golpe = max(0, 1-abs(k-q-0.03)/0.05)
        img = _sala_pm(t, giro=1.0 if k > q else 0.0, nino_seña=ease((k-0.7)/0.1))
        if k > q:
            a = ease((k-q-0.05)/0.15)
            capa(img, lambda d_: d_.rounded_rectangle([120, 640-30*(1-a), 960, 800-30*(1-a)], radius=50, fill=(255, 255, 255, int(235*a))))
            ImageDraw.Draw(img).text((540, 720-30*(1-a)), e.get("texto", "«NADA CON NOSOTROS»"), font=F(FX, 60), fill=(200, 20, 30), anchor="mm")
        return rojo(zoom(img, 1.04+0.1*ease(k)+0.05*golpe, 0.55, 0.62, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*8), e, k, q, 0.14)
    img = _sala_pm(t)
    return zoom(img, 1.02+0.1*ease(k), 0.55, 0.6, dx=math.sin(t*0.7)*12)

def esc_fondo_pm(e, t, k):
    """Bajo el agua, mirando al fondo de tu calle: alguien nada boca arriba a tu ritmo, con tu bañador… y tu cara."""
    img = Image.new("RGB", (W, H)); degradado(img, (40, 170, 230), (16, 80, 150), 0, H)
    d = ImageDraw.Draw(img)
    for j in range(-8, 9): d.line([(540+j*90, 0), (540+j*200, H)], fill=(60, 150, 210), width=3)  # azulejos del fondo
    for j in range(1, 14): d.line([(0, j*j*11), (W, j*j*11)], fill=(60, 150, 210), width=3)
    d.rounded_rectangle([500, 0, 580, H], radius=20, fill=(20, 40, 90))  # línea negra del fondo
    d.text((540, 300), "9", font=F(FX, 120), fill=(220, 40, 40), anchor="mm")
    for i in range(7):  # rayos de luz
        x = 100+i*150+math.sin(t*0.6+i)*40
        capa(img, lambda d_, x=x: d_.polygon([(x, 0), (x+70, 0), (x+200, H), (x+120, H)], fill=(255, 255, 255, 26)))
    q = e.get("cuando", 0.35); a = ease((k-0.05)/0.3)
    # el doble, tumbado boca arriba (de lado en pantalla), sube poco a poco
    tmp = Image.new("RGB", (W, H), (0, 255, 0))
    sp = dict(prota()); sp["malo"] = k > q+0.25
    cuerpo(tmp, 540, 960-0.5*755*1.4, 1.4, sp, fase=t*3, anda=0.6, mira=(0, 0) if k < q else (0, 0.0), miedo=0.0, cierre=0.0, t=t, sonrisa=0.6 if sp["malo"] else 0.2)
    rot = tmp.rotate(90, expand=False, center=(540, 960), fillcolor=(0, 255, 0))
    arr = np.array(rot).astype(int)
    m = ~((arr[..., 0] < 40) & (arr[..., 1] > 215) & (arr[..., 2] < 40))
    mask = Image.fromarray((m*255).astype(np.uint8))
    off = int(160-160*a+math.sin(t*1.5)*14)
    ov = Image.new("RGB", (W, H), (16, 80, 150)); ov.paste(rot, (130, off))
    mk = Image.new("L", (W, H), 0); mk.paste(mask, (130, off))
    tinte = Image.blend(ov, Image.new("RGB", (W, H), (30, 120, 190)), 0.35)
    img.paste(tinte, (0, 0), mk)
    d = ImageDraw.Draw(img)
    for i in range(10):
        bx = 300+math.sin(i*1.7)*300; by = H-((t*140+i*170) % H)
        d.ellipse([bx-12, by-12, bx+12, by+12], outline=(220, 245, 255), width=3)
    golpe = max(0, 1-abs(k-(q+0.25))/0.05)
    return rojo(zoom(img, 1.0+0.6*ease((k-0.2)/0.6)+0.05*golpe, 0.5-0.2*ease((k-0.2)/0.6), 0.5, dx=math.sin(t*40)*10*golpe), e, k, q+0.2, 0.18)

def esc_escalera_pm(e, t, k):
    """Opción A: la escalera roja al final de la calle 9."""
    img = Image.new("RGB", (W, H)); _pared_pm(img, t)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 900, W, H], fill=PM_BORDE); d.rectangle([0, 1100, W, H], fill=PM_AGUA)
    for i in range(5): d.line([(0, 1160+i*140+math.sin(t*1.5+i)*8), (W, 1160+i*140)], fill=PM_AGUA_L, width=4)
    for sx in (380, 700):
        d.arc([sx-120, 760, sx+40, 1000], 180, 360, fill=(220, 40, 40), width=34)
        d.rectangle([sx+6, 880, sx+40, 1700], fill=(220, 40, 40))
    for j in range(4): d.rounded_rectangle([400, 1200+j*130, 740, 1230+j*130], radius=10, fill=(200, 200, 210))
    d.text((540, 650), "9", font=F(FX, 150), fill=(220, 40, 40), anchor="mm")
    return zoom(img, 1.02+0.06*k, 0.5, 0.5)

def esc_nino_pm(e, t, k):
    """Opción B: el niño de los manguitos te espera al otro lado de la corchera roja y blanca."""
    img = Image.new("RGB", (W, H)); _pared_pm(img, t)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 900, W, H], fill=PM_AGUA)
    for s in range(24):
        x = s*48; d.ellipse([x-24, 1180, x+24, 1220], fill=(220, 40, 40) if s % 2 else (250, 250, 250))
    sp = {"piel": (200, 150, 110), "piel_s": (170, 122, 88), "pelo": (40, 30, 26), "peinado": "corto"}
    x, y = 540, 1000+math.sin(t*2)*8
    cara(img, x, y, 120, sp, mira=(0.3, 0.2), miedo=0.6, cierre=parpadeo(t, 2.8))
    d = ImageDraw.Draw(img)
    for sx in (-1, 1): d.ellipse([x+sx*170-60, y+80, x+sx*170+60, y+170], fill=(250, 130, 30), outline=(200, 90, 20), width=6)
    d.rectangle([x-200, y+120, x+200, y+200], fill=PM_AGUA)
    return zoom(img, 1.02+0.06*k, 0.5, 0.5)

ESC.update({"calles_pm": esc_calles_pm, "salto_pm": esc_salto_pm, "socorrista_pm": esc_socorrista_pm, "piscina_pm": esc_piscina_pm,
            "fondo_pm": esc_fondo_pm, "escalera_pm": esc_escalera_pm, "nino_pm": esc_nino_pm})
_fondo_antes_pm = fondo
def fondo(nom, t):
    if nom == "piscina_pm": return _sala_pm(t, tu=False)
    return _fondo_antes_pm(nom, t)

# ---------- Nochevieja P2: dentro del portal azul ----------
MINI_Y.update({"torre_nv": 420, "buzones_nv": 420, "cristal_nv": 420, "puerta13_nv": 380})
NV_PORTAL, NV_PORTAL_O = (60, 110, 220), (40, 84, 180)

def _portal_dentro(img, t):
    degradado(img, (70, 120, 230), (30, 60, 150), 0, H)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1500, W, H], fill=(230, 200, 140))
    for j in range(1, 8): d.line([(0, 1500+j*j*9), (W, 1500+j*j*9)], fill=(206, 172, 110), width=4)
    # bombilla del techo que parpadea
    on = math.sin(t*9) > -0.7
    d.line([(540, 0), (540, 90)], fill=(30, 30, 40), width=6)
    d.ellipse([500, 80, 580, 160], fill=(255, 240, 160) if on else (120, 120, 100))
    if on: brillo(img, 540, 120, 300, (255, 240, 170), 0.25)
    return ImageDraw.Draw(img)

def esc_buzones_nv(e, t, k):
    """Dentro del portal azul: 13 buzones con nombre y año (1999, 2004…); el último, tu nombre y 2026, que se ilumina en rojo."""
    img = Image.new("RGB", (W, H)); d = _portal_dentro(img, t)
    anos = ["1987", "1991", "1995", "1999", "2002", "2004", "2008", "2011", "2015", "2018", "2021", "2024", "2026"]
    nombres = ["MARTA", "LUIS", "ANA", "PEDRO", "SARA", "JOSÉ", "ELENA", "RAÚL", "CARLA", "TONI", "NURIA", "IVÁN", "TÚ"]
    d.rounded_rectangle([110, 230, 970, 1340], radius=30, fill=(150, 110, 60))
    for i in range(13):
        fila, col = (i // 3, i % 3) if i < 12 else (4, 1)
        x = 190+col*250; y = 280+fila*210
        ult = i == 12; on = ult and k > 0.55
        d.rounded_rectangle([x, y, x+200, y+170], radius=16, fill=(220, 40, 50) if on else (210, 170, 90), outline=(90, 60, 30), width=6)
        d.rectangle([x+30, y+110, x+170, y+124], fill=(60, 40, 20))
        d.text((x+100, y+40), nombres[i], font=F(FX, 40), fill=(255, 255, 255) if on else (60, 40, 20), anchor="mm")
        d.text((x+100, y+82), anos[i], font=F(FX, 34), fill=(255, 230, 230) if on else (90, 60, 30), anchor="mm")
    if k > 0.55: brillo(img, 540, 1205, 220, (255, 80, 80), 0.3*min(1, (k-0.55)/0.1))
    golpe = max(0, 1-abs(k-0.57)/0.05)
    # zoom hacia el último buzón al final
    z = 1.0+0.3*ease((k-0.5)/0.4)
    return rojo(zoom(img, z+0.04*golpe, 0.5, 0.2+0.4*ease((k-0.5)/0.4), dx=math.sin(t*40)*8*golpe), e, k, 0.55)

def esc_cristal_nv(e, t, k):
    """Desde dentro del portal: toda la plaza pegada al cristal de la puerta, con cara de malo, contando hacia atrás a la vez."""
    q = e.get("cuando", 0.2)
    img = Image.new("RGB", (W, H)); _plaza_fondo(img, t, luces=False)
    a = ease((k-q)/0.2) if k > q else 0.0
    for fila, (xs, ym, s) in enumerate((((170, 420, 670, 920), 1000, 0.9), ((300, 560, 820), 1380, 1.15))):
        for i, x in enumerate(xs):
            ym2 = ym+(1-a)*300
            _alumno(img, x, ym2, s, gente(31, fila*5+i), t, 90+fila*5+i, malo_=a > 0.3, mira=(0, 0.2))
    d = ImageDraw.Draw(img)
    # marco de la puerta (azul) y reflejo del cristal
    d.rectangle([0, 0, 90, H], fill=NV_PORTAL_O); d.rectangle([W-90, 0, W, H], fill=NV_PORTAL_O)
    d.rectangle([0, 0, W, 150], fill=NV_PORTAL); d.rectangle([0, 1640, W, H], fill=NV_PORTAL)
    d.rectangle([520, 150, 560, 1640], fill=NV_PORTAL_O)
    capa(img, lambda d_: d_.polygon([(150, 150), (330, 150), (90, 900), (90, 600)], fill=(255, 255, 255, 50)))
    d = ImageDraw.Draw(img)
    if k > q+0.1:
        n = max(10, 12-int((k-q-0.1)/0.12))
        d.rounded_rectangle([240, 1680, 840, 1860], radius=50, fill=(255, 255, 255))
        d.text((540, 1770), "«%s…»" % ["UNO", "DOS", "TRES", "CUATRO", "CINCO", "SEIS", "SIETE", "OCHO", "NUEVE", "DIEZ", "ONCE", "DOCE"][n-1], font=F(FX, 80), fill=(200, 20, 30), anchor="mm")
    golpe = max(0, 1-abs(k-q-0.04)/0.05)
    return rojo(zoom(img, 1.03+0.08*ease(k)+0.05*golpe, 0.5, 0.45, dx=math.sin(t*40)*10*golpe), e, k, q, 0.16)

def esc_puerta13_nv(e, t, k):
    """Piso 13: la puerta se abre sola y dentro está el señor de las uvas (cara de malo) con tu móvil en la mano."""
    img = Image.new("RGB", (W, H)); d = _portal_dentro(img, t)
    q = e.get("cuando", 0.25); a = ease((k-q)/0.25) if k > q else 0.0
    d.rounded_rectangle([250, 380, 830, 1520], radius=20, fill=(130, 80, 40))
    d.rectangle([290, 420, 790, 1520], fill=(255, 220, 140))  # luz de dentro
    d.rounded_rectangle([420, 250, 660, 350], radius=20, fill=(220, 40, 50)); d.text((540, 300), "13", font=F(FX, 80), fill=(255, 255, 255), anchor="mm")
    if a > 0:
        m = malo(); s = 1.05; top = 1520-755*s+40
        cuerpo(img, 540, top, s, m, mira=(0, 0.1), sonrisa=0.9, cierre=parpadeo(t, 3.4), t=t)
        d = ImageDraw.Draw(img); hy = top+95*s
        d.polygon([(540, hy-220*s), (540-62*s, hy-70*s), (540+62*s, hy-70*s)], fill=(250, 200, 40))
        d.ellipse([540-16*s, hy-240*s, 540+16*s, hy-208*s], fill=(255, 255, 255))
        mx, my = 700, top+420*s
        d.rounded_rectangle([mx-50, my-90, mx+50, my+90], radius=16, fill=(30, 30, 40))
        d.rounded_rectangle([mx-40, my-78, mx+40, my+70], radius=10, fill=(120, 220, 255))
        for j in range(3): d.rounded_rectangle([mx-32, my-66+j*44, mx+20, my-36+j*44], radius=8, fill=(255, 255, 255))
    # la hoja de la puerta que se abre
    w = int(500*(1-a)); 
    if w > 4:
        d = ImageDraw.Draw(img)
        d.rectangle([290, 420, 290+w, 1520], fill=(150, 96, 50), outline=(100, 60, 30), width=6)
        d.ellipse([290+w-60, 960, 290+w-30, 990], fill=(255, 220, 60))
    golpe = max(0, 1-abs(k-q-0.05)/0.05)
    return rojo(zoom(img, 1.0+0.15*ease(k)+0.04*golpe, 0.5, 0.4, dx=math.sin(t*40)*8*golpe), e, k, q)

def esc_torre_nv(e, t, k):
    """Por la ventana: el reloj de la torre vuelve a las 23:59 y la chica del gorro rojo está agarrada a las agujas, gritando «¡Salta!»."""
    q = e.get("cuando", 0.3)
    img = Image.new("RGB", (W, H)); _plaza_fondo(img, t, h=0 if k <= q else 11, m=0.0 if k <= q else 59.0, rojo_=k > q)
    sp = dict(CHICA_NV); s = 0.42; sw = math.sin(t*3)*6
    cuerpo(img, 600+sw, 300, s, sp, mira=(-0.3, 0.2), miedo=0.8, cierre=parpadeo(t, 2.5), t=t)
    d = ImageDraw.Draw(img); _gorro(d, 600+sw, 300+95*s, 74*s)
    if k > q+0.15:
        d.rounded_rectangle([640, 170, 1000, 290], radius=40, fill=(255, 255, 255))
        d.text((820, 230), "«¡SALTA!»", font=F(FX, 64), fill=(200, 20, 30), anchor="mm")
    # marco de la ventana
    d.rectangle([0, 0, W, 60], fill=(130, 80, 40)); d.rectangle([0, 0, 50, H], fill=(130, 80, 40)); d.rectangle([W-50, 0, W, H], fill=(130, 80, 40))
    d.rectangle([0, 1580, W, H], fill=(130, 80, 40)); d.rectangle([520, 0, 560, 1580], fill=(110, 66, 30))
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.05+0.1*ease(k)+0.05*golpe, 0.5, 0.25, dx=math.sin(t*45)*12*golpe), e, k, q, 0.16)

ESC.update({"torre_nv": esc_torre_nv, "buzones_nv": esc_buzones_nv, "cristal_nv": esc_cristal_nv, "puerta13_nv": esc_puerta13_nv})

# ---------- La piscina P2 ----------
MINI_Y.update({"subir_pm": 420})
def esc_subir_pm(e, t, k):
    """Llegas a la escalera roja de la calle 9 y subes peldaño a peldaño, chorreando (te ves de cintura para arriba saliendo del agua)."""
    img = Image.new("RGB", (W, H)); _pared_pm(img, t)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 900, W, H], fill=PM_BORDE); d.rectangle([0, 1150, W, H], fill=PM_AGUA)
    for i in range(5): d.line([(0, 1210+i*140+math.sin(t*1.5+i)*8), (W, 1210+i*140)], fill=PM_AGUA_L, width=4)
    d.text((540, 650), "9", font=F(FX, 150), fill=(220, 40, 40), anchor="mm")
    sube = ease((k-0.25)/0.6)
    s = 1.0; top = 1250-300*sube-95*s
    cuerpo(img, 540, top, s, prota(), mira=(0, 0.5), miedo=0.5, cierre=parpadeo(t, 2.6), t=t)
    d = ImageDraw.Draw(img)
    yagua = 1150+math.sin(t*2)*6
    d.rectangle([0, yagua+60, W, H], fill=PM_AGUA)
    for i in range(4): d.line([(0, yagua+120+i*150), (W, yagua+120+i*150)], fill=PM_AGUA_L, width=4)
    for sx in (330, 750):  # barras de la escalera, por delante
        d.arc([sx-120, 760, sx+40, 1000], 180, 360, fill=(220, 40, 40), width=34)
        d.rectangle([sx+6, 880, sx+40, 1750], fill=(220, 40, 40))
    for i in range(10):  # gotas que caen
        gx = 420+(i*53) % 240; gy = top+300+((t*500+i*97) % 500)
        d.ellipse([gx-7, gy-12, gx+7, gy+12], fill=(200, 240, 255))
    return zoom(img, 1.04+0.08*ease(k), 0.5, 0.5, dx=math.sin(t*0.7)*10)

ESC.update({"subir_pm": esc_subir_pm})


# ======================================================================== escenas: El zoo (30-dic) — zoo de día, selva verde y mostaza
MINI_Y.update({"cartel_zoo": 520, "cristal_zoo": 560, "cuidador_zoo": 380, "visitantes_zoo": 560, "dentro_zoo": 560, "piedra_zoo": 900, "quieta_zoo": 700})
ZOO_HOJA, ZOO_HOJA_O, ZOO_HOJA_L = (70, 160, 70), (40, 112, 50), (130, 200, 80)
ZOO_CAMINO, ZOO_CAMINO_O = (232, 190, 90), (206, 160, 66)
ZOO_MARCO = (40, 70, 50)
ZOO_ROCA, ZOO_ROCA_O = (176, 150, 120), (140, 116, 92)

def _arboles_zoo(d, t, y=900, n=7, seed=5):
    rg = rnd(seed)
    for i in range(n):
        x = -60+i*(W+120)/(n-1)+rg.uniform(-40, 40); r = rg.uniform(120, 190); yy = y-rg.uniform(0, 80)
        sw = math.sin(t*0.9+i)*6
        d.rectangle([x-16, yy, x+16, y+120], fill=(120, 80, 40))
        for dx, dy, rr in ((0, -r*0.6, 1.0), (-r*0.6, -r*0.2, 0.8), (r*0.6, -r*0.25, 0.8)):
            d.ellipse([x+dx+sw-r*rr, yy+dy-r*rr*0.8, x+dx+sw+r*rr, yy+dy+r*rr*0.8], fill=ZOO_HOJA if i % 2 else ZOO_HOJA_O)
        d.ellipse([x+sw-r*0.4, yy-r*1.1, x+sw+r*0.1, yy-r*0.7], fill=ZOO_HOJA_L)

def _jirafa(d, x, y, s, t):
    c, m = (240, 190, 70), (170, 100, 40)
    cab = math.sin(t*0.8)*10*s
    d.line([(x, y), (x+40*s, y-260*s)], fill=c, width=int(34*s))
    d.ellipse([x+10*s+cab, y-300*s, x+90*s+cab, y-250*s], fill=c)
    for j in range(4): d.ellipse([x+8*s+j*8*s, y-60*s-j*55*s, x+26*s+j*8*s, y-40*s-j*55*s], fill=m)
    d.line([(x+40*s+cab, y-300*s), (x+40*s+cab, y-325*s)], fill=m, width=int(8*s))

def _zoo_fondo(img, t, suelo=1450):
    cielo(img, t, sol=(880, 190)); d = ImageDraw.Draw(img)
    _jirafa(d, 900, 820, 1.0, t)
    _arboles_zoo(d, t, 880)
    d.rectangle([0, 960, W, H], fill=(120, 190, 80))
    d.polygon([(0, suelo), (W, suelo), (W, H), (0, H)], fill=ZOO_CAMINO)
    for j in range(6): d.line([(0, suelo+20+j*j*14), (W, suelo+20+j*j*14)], fill=ZOO_CAMINO_O, width=3)
    return ImageDraw.Draw(img)

def _cartel_zoo(d, x, y, w, h, titulo, sub=None, col=(250, 196, 40)):
    d.rounded_rectangle([x-w/2, y-h/2, x+w/2, y+h/2], radius=22, fill=(110, 70, 36), outline=(70, 44, 20), width=8)
    d.rounded_rectangle([x-w/2+16, y-h/2+16, x+w/2-16, y+h/2-16], radius=14, fill=col)
    if sub:
        d.text((x, y-h*0.16), titulo, font=F(FX, int(h*0.3)), fill=(40, 30, 20), anchor="mm")
        d.text((x, y+h*0.2), sub, font=F(FX, int(h*0.2)), fill=(40, 30, 20), anchor="mm")
    else:
        d.text((x, y), titulo, font=F(FX, int(h*0.42)), fill=(40, 30, 20), anchor="mm")

def _recinto(img, t, x0, y0, x1, y1, piedra=True):
    """Interior de la jaula: pared de roca, plantas de plástico, una piedra en el suelo."""
    d = ImageDraw.Draw(img)
    d.rectangle([x0, y0, x1, y1], fill=ZOO_ROCA)
    rg = rnd(3)
    for _ in range(14):
        cx, cy = rg.uniform(x0, x1), rg.uniform(y0, y1-200); r = rg.uniform(40, 110)
        d.ellipse([cx-r, cy-r*0.7, cx+r, cy+r*0.7], fill=ZOO_ROCA_O)
    d.rectangle([x0, y1-(y1-y0)*0.22, x1, y1], fill=(196, 170, 120))
    for i, px in enumerate((x0+60, x1-70)):
        for j in range(5):
            a = -2.4+j*0.45+math.sin(t*1.2+i+j)*0.05
            d.line([(px, y1-(y1-y0)*0.18), (px+math.cos(a)*170, y1-(y1-y0)*0.18+math.sin(a)*170)], fill=ZOO_HOJA, width=22)
    if piedra:
        d.ellipse([x1-330, y1-140, x1-160, y1-40], fill=(120, 110, 100), outline=(80, 74, 66), width=6)
    return d

def _cristal(img, x0, y0, x1, y1, t, grietas=0.0, golpe=None):
    capa(img, lambda d_: d_.rectangle([x0, y0, x1, y1], fill=(180, 230, 255, 46)))
    for j in range(3):
        xx = x0+120+j*260+math.sin(t*0.5)*20
        capa(img, lambda d_, xx=xx: d_.polygon([(xx, y0), (xx+70, y0), (xx-200, y1), (xx-270, y1)], fill=(255, 255, 255, 40)))
    d = ImageDraw.Draw(img)
    if golpe:
        gx, gy, f = golpe
        for r in (40, 90, 140):
            rr = r*(0.5+f); a = int(200*(1-f))
            if a > 0: capa(img, lambda d_, rr=rr, a=a: d_.ellipse([gx-rr, gy-rr*0.8, gx+rr, gy+rr*0.8], outline=(255, 255, 255, a), width=6))
    if grietas > 0:
        gx, gy = (x0+x1)/2, (y0+y1)/2
        rg = rnd(12)
        for i in range(9):
            a = i/9*2*math.pi+rg.uniform(-0.2, 0.2); L = (150+rg.uniform(0, 300))*grietas
            px, py = gx, gy
            for sgm in range(4):
                nx = px+math.cos(a+rg.uniform(-0.3, 0.3))*L/4; ny = py+math.sin(a+rg.uniform(-0.3, 0.3))*L/4
                d.line([(px, py), (nx, ny)], fill=(255, 255, 255), width=5); px, py = nx, ny
    d = ImageDraw.Draw(img)
    for xx in (x0, x1): d.rectangle([xx-20, y0-20, xx+20, y1+20], fill=ZOO_MARCO)
    d.rectangle([x0-20, y0-24, x1+20, y0+4], fill=ZOO_MARCO); d.rectangle([x0-20, y1-4, x1+20, y1+24], fill=ZOO_MARCO)
    return ImageDraw.Draw(img)

def _puno(d, x, y, s, piel):
    d.rounded_rectangle([x-60*s, y-50*s, x+60*s, y+60*s], radius=int(34*s), fill=piel)
    for j in range(3): d.line([(x-40*s+j*40*s, y-46*s), (x-40*s+j*40*s, y-14*s)], fill=tuple(max(0, c-35) for c in piel), width=max(2, int(5*s)))
    d.rounded_rectangle([x-50*s, y+40*s, x+50*s, y+400*s], radius=int(40*s), fill=T(prota().get("camiseta", (250, 196, 40))))

def _jaula31(t, k=0.5, cartel=1.0, doble_gira=0.0, piedra=True):
    img = Image.new("RGB", (W, H)); _zoo_fondo(img, t)
    x0, y0, x1, y1 = 110, 560, 970, 1500
    d = _recinto(img, t, x0, y0, x1, y1, piedra=piedra)
    s = 0.95; hy = 1460-650*s
    sp = dict(prota())
    if doble_gira < 0.5:
        espaldas(img, 520, hy, s, sp, fase=0, anda=0.0)
    else:
        sp["malo"] = True; cuerpo(img, 520, hy-95*s, s, sp, mira=(0, 0.2), sonrisa=0.8, cierre=parpadeo(t, 3.4), t=t)
    _cristal(img, x0, y0, x1, y1, t)
    d = ImageDraw.Draw(img)
    _cartel_zoo(d, 540, 470, 300, 130, "31", col=(250, 196, 40))
    if cartel > 0:
        yy = 1600+(1-cartel)*120
        _cartel_zoo(d, 540, yy, 640, 200, "SER HUMANO", "Homo sapiens · NO DAR DE COMER", col=(250, 240, 210))
    return img

def esc_cartel_zoo(e, t, k):
    """El zoo de día. La jaula 31 con un cartel nuevo: «SER HUMANO». Dentro, de espaldas, alguien con tu ropa."""
    a = ease((k-0.3)/0.12)
    img = _jaula31(t, k, cartel=a)
    golpe = max(0, 1-abs(k-0.32)/0.05)
    return zoom(img, 1.0+0.22*ease(k)+0.04*golpe, 0.5, 0.5+0.1*ease(k), dx=math.sin(t*0.7)*10+math.sin(t*40)*8*golpe)

def esc_cristal_zoo(e, t, k):
    """Primer plano del cristal: la de dentro, de espaldas. Tu puño golpea el cristal dos veces. Debajo: «NO GOLPEE EL CRISTAL · SE DA LA VUELTA»."""
    img = _jaula31(t, k, cartel=0.0)
    img = zoom(img, 1.55, 0.5, 0.58)
    d = ImageDraw.Draw(img)
    golpes = (0.18, 0.3)
    gf = None
    for g in golpes:
        if g <= k < g+0.1: gf = (560, 900, (k-g)/0.1)
    if gf: _cristal(img, -40, -40, -30, -30, t, golpe=gf)
    if 0.1 < k < 0.42:
        cerca = max([max(0, 1-abs(k-g)/0.03) for g in golpes])
        _puno(d, 600, 1000-cerca*40, 1.6-cerca*0.25, T(prota().get("piel", (120, 78, 54))))
    a = ease((k-0.55)/0.12)
    if a > 0:
        yy = 1500+(1-a)*150
        d.rounded_rectangle([90, yy, 990, yy+300], radius=30, fill=(255, 255, 255), outline=(220, 40, 40), width=14)
        d.text((540, yy+100), "NO GOLPEE EL CRISTAL", font=F(FX, 70), fill=(220, 40, 40), anchor="mm")
        d.text((540, yy+210), "SE DA LA VUELTA", font=F(FX, 64), fill=(30, 30, 40), anchor="mm")
    golpe = max([max(0, 1-abs(k-g)/0.04) for g in golpes])
    return zoom(img, 1.0+0.06*ease(k)+0.03*golpe, 0.5, 0.5, dx=math.sin(t*45)*10*golpe)

def esc_cuidador_zoo(e, t, k):
    """El cuidador (gorra verde, cara de malo) se acerca por el camino con un manojo de llaves que tintinea."""
    img = _jaula31(t, k, cartel=1.0).filter(ImageFilter.GaussianBlur(6))
    a = ease(k/0.5); s = 0.9+0.75*a; m = malo(); top = 1260+520*a-755*s
    cuerpo(img, 540, top, s, m, fase=t*5, anda=1.0 if k < 0.5 else 0.0, mira=(0, 0.3), sonrisa=0.9, cierre=parpadeo(t, 3.4), t=t, pose="saluda" if k > 0.55 else "de_pie")
    d = ImageDraw.Draw(img)
    hy = top+95*s
    kx, ky = 540+98*s+6*s, hy+345*s  # llaves en la mano izquierda (la del público)
    kx = 540-98*s-6*s
    d.ellipse([kx-34*s, ky-10*s, kx+34*s, ky+58*s], outline=(200, 170, 60), width=max(2, int(8*s)))
    for j in range(4):
        ang = -0.6+j*0.4+math.sin(t*8+j)*0.15
        ex, ey = kx+math.sin(ang)*90*s, ky+40*s+math.cos(ang)*90*s
        d.line([(kx, ky+50*s), (ex, ey)], fill=(210, 210, 200), width=max(2, int(12*s)))
        d.rectangle([ex-12*s, ey-6*s, ex+12*s, ey+8*s], fill=(210, 210, 200))
    return rojo(zoom(img, 1.0+0.18*ease((k-0.4)/0.6), 0.5, 0.36), e, k, 0.5)

def _nina_zoo(img, x, top, s, t, niega=0.0):
    sp = {"piel": (236, 196, 160), "piel_s": (206, 166, 132), "pelo": (230, 190, 90), "peinado": "largo", "camiseta": (240, 110, 170), "pantalon": (60, 60, 120)}
    mx = math.sin(t*7)*0.9*niega
    cuerpo(img, x, top, s, sp, mira=(mx, 0.1), miedo=0.8, cierre=parpadeo(t, 2.3), t=t)
    d = ImageDraw.Draw(img); hy = top+95*s
    hx, hyy = x+104*s, hy+345*s
    bx, by = hx+30*s+math.sin(t*1.3)*14, hy-330*s
    d.line([(hx, hyy), (bx, by+70*s)], fill=(250, 250, 250), width=3)
    d.ellipse([bx-62*s, by-80*s, bx+62*s, by+70*s], fill=(230, 30, 40)); d.ellipse([bx-30*s, by-56*s, bx-6*s, by-20*s], fill=(255, 140, 140))

def esc_visitantes_zoo(e, t, k):
    """Giro de grupo: todos los visitantes se paran a la vez, te apuntan con el móvil (cara de malo): «SONRÍE». Menos la niña del globo rojo, que niega."""
    q = e.get("cuando", 0.18)
    img = Image.new("RGB", (W, H)); _zoo_fondo(img, t, suelo=1180)
    giro = k > q
    filas = (((150, 400, 680, 930), 1000, 0.62), ((230, 540, 850), 1150, 0.9))
    for fila, (xs, top0, s) in enumerate(filas):
        for i, x in enumerate(xs):
            if fila == 1 and i == 1:
                _nina_zoo(img, x, top0+260*s, s*0.72, t, niega=1.0 if k > q+0.5 else 0.0); continue
            sp = dict(gente(52, fila*5+i))
            if giro: sp["malo"] = True
            fase = t*5+i
            xx = x+(0 if giro else math.sin(t*0.6+i)*40)
            cuerpo(img, xx, top0, s, sp, fase=fase, anda=0.0 if giro else 0.8, pose="movil" if giro else "de_pie",
                   mira=(0, 0.2) if giro else (math.sin(t*0.7+i)*0.8, 0.0), sonrisa=0.85 if giro else None,
                   cierre=0.0 if giro else parpadeo(t, 2.6+i*0.3), t=t)
            if giro:
                d = ImageDraw.Draw(img); hy = top0+95*s
                fx, fy = xx+40*s, hy+150*s-70*s
                fl = max(0, math.sin(t*9+i*1.7))
                if fl > 0.92: brillo(img, fx, fy, 120*s, (255, 255, 255), 0.8)
    d = ImageDraw.Draw(img)
    if giro:
        a = ease((k-q-0.05)/0.15)
        capa(img, lambda d_: d_.rounded_rectangle([220, 520-30*(1-a), 860, 680-30*(1-a)], radius=50, fill=(255, 255, 255, int(235*a))))
        ImageDraw.Draw(img).text((540, 600-30*(1-a)), e.get("texto", "«SONRÍE»"), font=F(FX, 76), fill=(200, 20, 30), anchor="mm")
    golpe = max(0, 1-abs(k-q-0.03)/0.05)
    return rojo(zoom(img, 1.04+0.12*ease(k)+0.05*golpe, 0.5, 0.62, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*8), e, k, q, 0.14)

def esc_dentro_zoo(e, t, k):
    """Parpadeas y estás DENTRO de la jaula, mirando a través del cristal: fuera, la otra (tu ropa, cara de malo) golpea el cristal; detrás, los visitantes con el móvil."""
    q = e.get("cuando", 0.3)
    img = Image.new("RGB", (W, H)); _zoo_fondo(img, t, suelo=1250)
    for i, x in enumerate((140, 330, 760, 950)):
        sp = dict(gente(52, i), malo=True)
        cuerpo(img, x, 1000, 0.55, sp, pose="movil", mira=(0, 0.2), sonrisa=0.85, t=t)
    gs = [q+0.2, q+0.32]
    cerca = max([max(0, 1-abs(k-g)/0.04) for g in gs])
    sp = dict(prota(), malo=True)
    cuerpo(img, 540, 760, 1.3, sp, pose="saluda" if k > q+0.45 else "de_pie", mira=(0, 0.3), sonrisa=0.9, cierre=parpadeo(t, 3.6), t=t)
    d = ImageDraw.Draw(img)
    if q+0.1 < k < q+0.42:
        _puno(d, 700, 1150+cerca*30, 1.1+cerca*0.2, T(prota().get("piel", (120, 78, 54))))
    gf = None
    for g in gs:
        if g <= k < g+0.1: gf = (640, 1080, (k-g)/0.1)
    _cristal(img, 60, 120, 1020, 1800, t, golpe=gf)
    d = ImageDraw.Draw(img)
    # cartel del revés visto desde dentro
    d.rounded_rectangle([300, 1830, 780, 1920], radius=16, fill=(250, 240, 210))
    d.text((540, 1875), "OMANUH RES", font=F(FX, 52), fill=(40, 30, 20), anchor="mm")
    # parpadeo: negro al principio
    if k < q:
        f = 1-abs((k/q)*2-1)
        img = Image.blend(img, Image.new("RGB", (W, H), (0, 0, 0)), min(1, 0.4+f*0.6) if k < q*0.8 else f)
    golpe = cerca
    return rojo(zoom(img, 1.02+0.08*ease(k)+0.04*golpe, 0.5, 0.45, dx=math.sin(t*45)*10*golpe), e, k, q+0.15, 0.16)

def esc_piedra_zoo(e, t, k):
    """Opción A: la piedra de la jaula y el cristal que empieza a rajarse."""
    img = Image.new("RGB", (W, H)); _zoo_fondo(img, t)
    _recinto(img, t, 0, 0, W, H, piedra=False)
    d = ImageDraw.Draw(img)
    d.ellipse([280, 980, 800, 1300], fill=(120, 110, 100), outline=(80, 74, 66), width=10)
    d.ellipse([360, 1020, 560, 1120], fill=(150, 140, 130))
    _cristal(img, 40, 40, 1040, 900, t, grietas=0.8)
    return zoom(img, 1.02+0.06*k, 0.5, 0.5)

def esc_quieta_zoo(e, t, k):
    """Opción B: tú dentro de la jaula, sentada en la roca, muy quieta, como un animal más."""
    img = Image.new("RGB", (W, H)); _zoo_fondo(img, t)
    x0, y0, x1, y1 = 110, 560, 970, 1500
    _recinto(img, t, x0, y0, x1, y1, piedra=False)
    d = ImageDraw.Draw(img)
    d.ellipse([340, 1260, 740, 1460], fill=(150, 130, 110))
    sentado(img, 540, 1300, 0.7, prota(), t, mira=(0, 0.3), miedo=0.7, cierre=0.0)
    _cristal(img, x0, y0, x1, y1, t)
    _cartel_zoo(ImageDraw.Draw(img), 540, 470, 300, 130, "31")
    return zoom(img, 1.02+0.06*k, 0.5, 0.55)

ESC.update({"cartel_zoo": esc_cartel_zoo, "cristal_zoo": esc_cristal_zoo, "cuidador_zoo": esc_cuidador_zoo, "visitantes_zoo": esc_visitantes_zoo,
            "dentro_zoo": esc_dentro_zoo, "piedra_zoo": esc_piedra_zoo, "quieta_zoo": esc_quieta_zoo})
_fondo_antes_zoo = fondo
def fondo(nom, t):
    if nom == "zoo": return _jaula31(t, cartel=1.0)
    return _fondo_antes_zoo(nom, t)


# ---------- Nochevieja P3 (final) ----------
MINI_Y.update({"agujas_nv": 1380})
def esc_agujas_nv(e, t, k):
    """Colgada del reloj de la torre (esfera enorme arriba), con la plaza muy abajo. Tú (izquierda) y la chica del gorro rojo (derecha) agarradas al borde.
    modo 'cara': en 'cuando' se le cae el gorro y tiene tu cara y tu pelo. modo 'solo': la chica ya no está; el reloj vuelve a 23:59 en rojo y abajo pone «POR EL QUE SE QUEDA»."""
    modo = e.get("modo", "normal"); q = e.get("cuando", 0.4)
    img = Image.new("RGB", (W, H)); degradado(img, NV_CIELO, NV_CIELO_O, 0, H); _fuegos(img, t, 6)
    d = ImageDraw.Draw(img)
    # la plaza, muy abajo (luces pequeñitas y gente diminuta)
    d.rectangle([0, 1640, W, H], fill=NV_SUELO)
    for i in range(40):
        rg = rnd(500+i); x = rg.random()*W; y = 1680+rg.random()*220
        d.ellipse([x-7, y-7, x+7, y+7], fill=(40, 30, 60))
        d.ellipse([x-5, y-22, x+5, y-10], fill=(230, 190, 160))
    # la torre y la esfera
    d.rectangle([140, 0, 940, 980], fill=NV_TORRE); d.rectangle([140, 0, 180, 980], fill=NV_TORRE_O)
    rojo_ = modo == "solo" or (modo == "cara" and k > q+0.3)
    _reloj_nv(d, 540, 470, 360, 11, 59.0, rojo_)
    d.rectangle([120, 960, 960, 1000], fill=(120, 70, 30))  # cornisa a la que te agarras
    sw = math.sin(t*2.4)*10
    sp = prota()
    cuerpo(img, 380+sw, 935, 0.82, sp, mira=(0.4, 0.3), miedo=0.9, cierre=parpadeo(t, 3.1), pose="trepa", t=t)
    if modo != "solo":
        a = ease((k-q)/0.1) if (modo == "cara" and k > q) else 0.0
        ch = dict(CHICA_NV)
        if a > 0.5:
            for c in ("piel", "piel_s", "pelo", "peinado"):
                if c in sp: ch[c] = sp[c]
        cuerpo(img, 720-sw, 935, 0.82, ch, mira=(-0.5, 0.3), miedo=0.3 if a > 0.5 else 0.7, cierre=parpadeo(t, 2.7), pose="trepa", t=t,
               sonrisa=0.6 if a > 0.5 else None)
        d = ImageDraw.Draw(img); hy = 935+95*0.82
        if a < 1: _gorro(d, 720-sw+a*260, hy+a*700, 74*0.82)  # el gorro se cae
        if a > 0.5 and k > q+0.15:
            d.rounded_rectangle([380, 1490, 980, 1610], radius=40, fill=(255, 255, 255))
            d.text((680, 1550), e.get("texto", "«ME TOCA BAJAR»"), font=F(FX, 50), fill=(200, 20, 30), anchor="mm")
    else:
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([170, 1450, 910, 1590], radius=50, fill=(255, 255, 255))
        d.text((540, 1520), e.get("texto", "«POR EL QUE SE QUEDA»"), font=F(FX, 58), fill=(200, 20, 30), anchor="mm")
    golpe = max(0, 1-abs(k-q)/0.05) if modo != "normal" else 0.0
    return rojo(zoom(img, 1.02+0.1*ease(k)+0.05*golpe, 0.5, 0.55, dx=math.sin(t*45)*10*golpe+math.sin(t*0.9)*8), e, k, q, 0.15)

ESC.update({"agujas_nv": esc_agujas_nv})


# ---------- La piscina P3 (final) ----------
MINI_Y.update({"silbato_pm": 380})
def esc_silbato_pm(e, t, k):
    """Tú, con el silbato del socorrista en la boca, soplando con todas tus fuerzas (ondas de sonido); detrás, la piscina desenfocada."""
    img = _sala_pm(t, tu=False, silla=False).filter(ImageFilter.GaussianBlur(7))
    s = 1.45; top = 1900-755*s
    cuerpo(img, 540, top, s, prota(), mira=(0, 0.2), miedo=0.6, cierre=0.35, t=t)
    d = ImageDraw.Draw(img); hy = top+95*s
    d.line([(540-46*s, hy+40*s), (540, hy+200*s), (540+46*s, hy+40*s)], fill=(30, 30, 30), width=max(2, int(4*s)))
    d.rounded_rectangle([540-26*s, hy+42*s, 540+48*s, hy+78*s], radius=int(12*s), fill=(250, 250, 250), outline=(160, 160, 170), width=4)
    a = ease((k-0.25)/0.1)
    if a > 0:
        for i in range(4):
            r = 60+((t*420+i*90) % 360)
            al = max(0, 1-(r-60)/360)
            c = (255, int(220*al+40*(1-al)), 60)
            d.arc([540+48*s-r, hy+60*s-r, 540+48*s+r, hy+60*s+r], -50, 50, fill=c, width=10)
            d.arc([540-26*s-r, hy+60*s-r, 540-26*s+r, hy+60*s+r], 130, 230, fill=c, width=10)
        d.text((540, 300), "¡PIIIII!", font=F(FX, 120), fill=(255, 255, 255), anchor="mm", stroke_width=8, stroke_fill=(220, 40, 40))
    golpe = max(0, 1-abs(k-0.27)/0.05)
    return zoom(img, 1.02+0.08*ease(k)+0.05*golpe, 0.5, 0.35, dx=math.sin(t*45)*12*golpe)

ESC.update({"silbato_pm": esc_silbato_pm})


# ---------- El zoo P2 (31-dic) ----------
MINI_Y.update({"rompe_zoo": 600, "vacio_zoo": 700, "jaulas_zoo": 620, "treinta_zoo": 640, "puerta_zoo": 760})
ZOO_CANAS = {"pelo": (236, 236, 240)}

def _piedra_mano(d, x, y, s, piel):
    d.rounded_rectangle([x-50*s, y+30*s, x+50*s, y+420*s], radius=int(40*s), fill=T(prota().get("camiseta", (250, 196, 40))))
    d.ellipse([x-70*s, y-40*s, x+70*s, y+60*s], fill=piel)
    d.ellipse([x-110*s, y-130*s, x+110*s, y+20*s], fill=(120, 110, 100), outline=(80, 74, 66), width=max(2, int(8*s)))
    d.ellipse([x-70*s, y-110*s, x-10*s, y-70*s], fill=(150, 140, 130))

def esc_rompe_zoo(e, t, k):
    """Desde DENTRO de la jaula: golpeas el cristal con la piedra tres veces; la otra (fuera, cara de malo) deja de sonreír y retrocede; a la tercera el cristal cae."""
    img = Image.new("RGB", (W, H)); _zoo_fondo(img, t, suelo=1250)
    golpes = (0.2, 0.4, 0.6)
    n = sum(1 for g in golpes if k >= g)
    atras = ease((k-0.42)/0.3)
    sp = dict(prota(), malo=True)
    cuerpo(img, 540+atras*120, 760+atras*120, 1.25-0.35*atras, sp, mira=(0, 0.3), sonrisa=0.9 if n < 2 else None,
           miedo=0.9 if n >= 2 else 0.2, cierre=parpadeo(t, 3.6), t=t, anda=1.0 if 0.42 < k < 0.72 else 0.0, fase=t*5)
    roto = ease((k-0.62)/0.12)
    gf = None
    for g in golpes:
        if g <= k < g+0.1: gf = (560, 1000, (k-g)/0.1)
    if roto < 1:
        im2 = img.copy()
        _cristal(im2, 60, 120, 1020, 1800, t, grietas=[0, 0.35, 0.7, 1.0][n], golpe=gf)
        img = Image.blend(img, im2, 1-roto*0.85) if roto > 0 else im2
    d = ImageDraw.Draw(img)
    if roto > 0:  # trozos de cristal que caen
        rg = rnd(77)
        for i in range(26):
            x = rg.uniform(80, 1000); y0 = rg.uniform(200, 1500); v = rg.uniform(900, 1700)
            y = y0+v*roto*roto
            if y > H: continue
            w = rg.uniform(30, 90); a = rg.uniform(0, 6.28)+roto*3
            pts = [(x+math.cos(a+j*2.1)*w, y+math.sin(a+j*2.1)*w*0.7) for j in range(3)]
            capa(img, lambda d_, pts=pts: d_.polygon(pts, fill=(210, 240, 255, 150), outline=(255, 255, 255, 220)))
        d = ImageDraw.Draw(img)
    cerca = max([max(0, 1-abs(k-g)/0.04) for g in golpes])
    if k < 0.66:
        _piedra_mano(d, 800, 1350-cerca*160, 1.0+cerca*0.25, T(prota().get("piel", (120, 78, 54))))
    golpe = max(cerca, max(0, 1-abs(k-0.64)/0.05))
    return rojo(zoom(img, 1.02+0.08*ease(k)+0.05*golpe, 0.5, 0.45, dx=math.sin(t*45)*12*golpe, dy=math.sin(t*38)*6*golpe), e, k, 0.6, 0.2)

def _poste_zoo(d, x, y, texto, flecha=1):
    d.rectangle([x-10, y, x+10, y+420], fill=(110, 70, 36))
    d.polygon([(x-200, y), (x+170, y), (x+200+0*flecha, y+45), (x+170, y+90), (x-200, y+90)] if flecha > 0 else
              [(x-170, y), (x+200, y), (x+200, y+90), (x-170, y+90), (x-200, y+45)], fill=(250, 196, 40), outline=(110, 70, 36))
    d.text((x, y+45), texto, font=F(FX, 40), fill=(40, 30, 20), anchor="mm")

def esc_vacio_zoo(e, t, k):
    """Sales de un salto: el zoo está VACÍO. Tú de espaldas en el camino, trozos de cristal en el suelo, poste «FLAMENCOS →»."""
    img = Image.new("RGB", (W, H)); _zoo_fondo(img, t, suelo=1200)
    d = ImageDraw.Draw(img)
    _poste_zoo(d, 800, 1000, "FLAMENCOS")
    for i, x in enumerate((90, 330)):
        d.rectangle([x-12, 1080, x+12, 1240], fill=(90, 90, 90))
        d.rectangle([x-60, 1060, x+60, 1090], fill=(110, 70, 36))
    rg = rnd(31)
    for i in range(18):
        x, y = rg.uniform(60, 1020), rg.uniform(1500, 1880); w = rg.uniform(14, 40)
        capa(img, lambda d_, x=x, y=y, w=w: d_.polygon([(x-w, y), (x+w, y-w*0.4), (x+w*0.3, y+w*0.5)], fill=(210, 240, 255, 170)))
    a = ease(k/0.7); s = 1.25-0.45*a
    espaldas(img, 540+math.sin(t*0.9)*20, 1450-260*a, s, prota(), fase=t*6, anda=1.0 if k < 0.7 else 0.0)
    d = ImageDraw.Draw(img)
    if k > 0.55:
        aa = ease((k-0.55)/0.12)
        capa(img, lambda d_: d_.rounded_rectangle([250, 380, 830, 520], radius=50, fill=(255, 255, 255, int(235*aa))))
        ImageDraw.Draw(img).text((540, 450), "NO HAY NADIE", font=F(FX, 64), fill=(200, 20, 30), anchor="mm")
    return zoom(img, 1.05+0.15*ease(k), 0.5, 0.6, dx=math.sin(t*0.7)*14)

def _jaula_peq(img, t, x0, y0, x1, y1, num, quien="doble", gira=0.0, s=0.5):
    _recinto(img, t, x0, y0, x1, y1, piedra=False)
    cx = (x0+x1)/2; sp = dict(prota())
    if quien == "canas":
        sp.update(ZOO_CANAS)
        cuerpo(img, cx, y1-760*s, s, sp, pose="movil", mira=(0, 0.3), miedo=0.6, cierre=parpadeo(t, 2.9), t=t)
    elif gira < 0.5:
        espaldas(img, cx, y1-660*s, s, sp, fase=0, anda=0.0)
    else:
        sp["malo"] = True
        cuerpo(img, cx, y1-760*s, s, sp, mira=(0, 0.3), sonrisa=0.85, cierre=0.0, t=t)
    _cristal(img, x0, y0, x1, y1, t)
    _cartel_zoo(ImageDraw.Draw(img), cx, y0-80, 200, 100, str(num))

def esc_jaulas_zoo(e, t, k):
    """Giro de grupo: jaulas 28, 29 y 30 en fila; en todas alguien con tu ropa, de espaldas; en 'cuando' se giran a la vez (cara de malo): «VUELVE A TU JAULA».
    La de la 30 (con 'excepcion': true) no se gira: pelo blanco y el móvil en la mano."""
    q = e.get("cuando", 0.35); exc = e.get("excepcion", False)
    img = Image.new("RGB", (W, H)); _zoo_fondo(img, t, suelo=1500)
    g = 1.0 if k > q else 0.0
    for i, (num, x0) in enumerate(((28, 30), (29, 380), (30, 730))):
        quien = "canas" if (exc and num == 30 and k > q) else "doble"
        _jaula_peq(img, t, x0, 700, x0+320, 1400, num, quien=quien, gira=g, s=0.62)
    d = ImageDraw.Draw(img)
    if k > q:
        a = ease((k-q-0.04)/0.14)
        capa(img, lambda d_: d_.rounded_rectangle([120, 1560-30*(1-a), 960, 1720-30*(1-a)], radius=50, fill=(255, 255, 255, int(235*a))))
        ImageDraw.Draw(img).text((540, 1640-30*(1-a)), e.get("texto", "«VUELVE A TU JAULA»"), font=F(FX, 64), fill=(200, 20, 30), anchor="mm")
    golpe = max(0, 1-abs(k-q-0.02)/0.05)
    return rojo(zoom(img, 1.02+0.1*ease(k)+0.05*golpe, 0.5, 0.5, dx=math.sin(t*40)*10*golpe+math.sin(t*0.8)*12), e, k, q, 0.14)

def esc_treinta_zoo(e, t, k):
    """Primer plano de la jaula 30: la única que no se gira. Tu cara, pero con el pelo blanco; tiene el móvil en la mano y te mira. Su pantalla se enciende."""
    img = Image.new("RGB", (W, H)); _zoo_fondo(img, t)
    x0, y0, x1, y1 = 60, 520, 1020, 1700
    _recinto(img, t, x0, y0, x1, y1, piedra=False)
    sp = dict(prota()); sp.update(ZOO_CANAS)
    s = 1.15; top = 1760-755*s
    cuerpo(img, 540, top, s, sp, pose="movil", mira=(0, 0.3), miedo=0.6, cierre=parpadeo(t, 2.9), t=t)
    hy = top+95*s
    fl = 0.5+0.5*math.sin(t*6)
    if k > 0.45: brillo(img, 540+60*s, hy+190*s, 160, (140, 220, 255), 0.5+0.3*fl)
    _cristal(img, x0, y0, x1, y1, t)
    d = ImageDraw.Draw(img)
    _cartel_zoo(d, 540, 430, 300, 130, "30")
    return rojo(zoom(img, 1.0+0.3*ease(k), 0.5, 0.42, dx=math.sin(t*0.9)*10), e, k, 0.5, 0.3)

def esc_puerta_zoo(e, t, k):
    """La puerta de los flamencos (arco rosa, flamencos en el estanque). El cuidador (cara de malo) te espera con un cartel nuevo bajo el brazo: «32»."""
    img = Image.new("RGB", (W, H)); _zoo_fondo(img, t, suelo=1350)
    d = ImageDraw.Draw(img)
    d.ellipse([-100, 1180, 1180, 1420], fill=(90, 170, 220))
    for i, x in enumerate((120, 260, 860, 980)):
        y = 1290+math.sin(t*1.3+i)*6; c = (250, 130, 170)
        d.line([(x, y), (x, y-110)], fill=(230, 100, 140), width=6)
        d.ellipse([x-50, y-170, x+40, y-110], fill=c)
        nx = x+20+math.sin(t*0.8+i)*10
        d.line([(x+30, y-150), (nx, y-250)], fill=c, width=12); d.ellipse([nx-18, y-275, nx+22, y-240], fill=c)
    d.rectangle([150, 560, 220, 1360], fill=(240, 120, 160)); d.rectangle([860, 560, 930, 1360], fill=(240, 120, 160))
    d.rounded_rectangle([110, 470, 970, 600], radius=40, fill=(240, 120, 160), outline=(180, 70, 110), width=8)
    d.text((540, 535), "FLAMENCOS · SALIDA", font=F(FX, 58), fill=(255, 255, 255), anchor="mm")
    a = ease(k/0.4); s = 1.0+0.45*a; m = malo(); top = 1880-755*s
    cuerpo(img, 540, top, s, m, mira=(0, 0.3), sonrisa=0.9, cierre=parpadeo(t, 3.4), t=t, pose="saluda" if k > 0.75 else "de_pie")
    d = ImageDraw.Draw(img); hy = top+95*s
    ca = ease((k-0.4)/0.15)
    if ca > 0:
        cx, cy = 540-210*s, hy+420*s
        _cartel_zoo(d, cx, cy+(1-ca)*60, 300*s*0.9, 150*s*0.9, e.get("cartel", "32"), col=(250, 240, 210))
    return rojo(zoom(img, 1.0+0.2*ease((k-0.3)/0.6), 0.5, 0.45, dx=math.sin(t*0.8)*10), e, k, 0.45, 0.2)

ESC.update({"rompe_zoo": esc_rompe_zoo, "vacio_zoo": esc_vacio_zoo, "jaulas_zoo": esc_jaulas_zoo, "treinta_zoo": esc_treinta_zoo, "puerta_zoo": esc_puerta_zoo})
_fondo_antes_zoo2 = fondo
def fondo(nom, t):
    if nom == "zoo_vacio":
        img = Image.new("RGB", (W, H)); _zoo_fondo(img, t, suelo=1200); _poste_zoo(ImageDraw.Draw(img), 800, 1000, "FLAMENCOS"); return img
    return _fondo_antes_zoo2(nom, t)

# ======================================================================== escenas: El aeropuerto (31-dic) — terminal de día, blanco, gris y turquesa
MINI_Y.update({"tarjeta_ae": 560, "panel_ae": 520, "azafata_ae": 380, "ventana_ae": 600, "tripulacion_ae": 520, "cinta_ae": 700, "avion_ae": 700})
AE_SUELO, AE_SUELO_O = (214, 218, 224), (190, 196, 204)
AE_TURQ, AE_TURQ_O = (30, 180, 190), (20, 130, 140)
AE_PARED = (244, 246, 250)

def _avion(d, x, y, s, t):
    """Avión de lado (morro a la derecha) en la pista."""
    b, so = (250, 250, 252), (200, 206, 216)
    d.rounded_rectangle([x-520*s, y-90*s, x+420*s, y+90*s], radius=int(90*s), fill=b)
    d.polygon([(x+400*s, y-90*s), (x+560*s, y+10*s), (x+400*s, y+90*s)], fill=b)
    d.polygon([(x+470*s, y-30*s), (x+540*s, y+5*s), (x+470*s, y+10*s)], fill=(40, 60, 90))
    d.polygon([(x-480*s, y-80*s), (x-560*s, y-280*s), (x-440*s, y-280*s), (x-360*s, y-80*s)], fill=AE_TURQ)
    d.polygon([(x-120*s, y+30*s), (x+80*s, y+30*s), (x-180*s, y+190*s), (x-300*s, y+190*s)], fill=so)
    d.rectangle([x-520*s, y+20*s, x+460*s, y+34*s], fill=AE_TURQ)
    for i in range(12): d.ellipse([x-400*s+i*66*s, y-40*s, x-372*s+i*66*s, y-10*s], fill=(60, 80, 110))

def _terminal(img, t, suelo=1380, avion=True, asientos=True):
    """Sala de embarque: ventanal enorme con la pista y el avión, suelo gris brillante, filas de asientos turquesa."""
    cielo(img, t, sol=(860, 260)); d = ImageDraw.Draw(img)
    d.rectangle([0, 820, W, suelo], fill=(150, 156, 160))
    for j in range(5): d.rectangle([60+j*240, 1000, 180+j*240, 1012], fill=(240, 240, 240))
    if avion: _avion(d, 560+math.sin(t*0.2)*20, 900, 0.9, t)
    for x in range(0, W+1, 270): d.rectangle([x-14, 0, x+14, suelo], fill=(70, 80, 92))
    d.rectangle([0, 0, W, 90], fill=AE_PARED); d.rectangle([0, 90, W, 110], fill=(70, 80, 92))
    d.rectangle([0, suelo, W, H], fill=AE_SUELO)
    for j in range(7): d.line([(0, suelo+18+j*j*12), (W, suelo+18+j*j*12)], fill=AE_SUELO_O, width=3)
    for i in range(-3, 4): d.line([(540+i*120, suelo), (540+i*420, H)], fill=AE_SUELO_O, width=3)
    if asientos:
        for fila, (y, s) in enumerate(((suelo+90, 0.8), (suelo+330, 1.0))):
            for i in range(-3, 4):
                x = 540+i*170*s
                d.rounded_rectangle([x-70*s, y-110*s, x+70*s, y], radius=int(24*s), fill=AE_TURQ)
                d.rounded_rectangle([x-74*s, y-10*s, x+74*s, y+40*s], radius=int(14*s), fill=AE_TURQ_O)
                d.rectangle([x-8*s, y+40*s, x+8*s, y+110*s], fill=(120, 126, 134))
    return ImageDraw.Draw(img)

def _cartel_ae(d, x, y, w, h, txt, col=AE_TURQ, tc=(255, 255, 255)):
    d.rounded_rectangle([x-w/2, y-h/2, x+w/2, y+h/2], radius=18, fill=col)
    d.text((x, y), txt, font=F(FX, int(h*0.5)), fill=tc, anchor="mm")

def _tarjeta(img, x, y, s, k, t, nombre="PASAJERO", aviso=1.0):
    d = ImageDraw.Draw(img)
    w, h = 820*s, 400*s
    d.rounded_rectangle([x-w/2+10, y-h/2+14, x+w/2+10, y+h/2+14], radius=int(30*s), fill=(60, 60, 70))
    d.rounded_rectangle([x-w/2, y-h/2, x+w/2, y+h/2], radius=int(30*s), fill=(255, 255, 255))
    d.rounded_rectangle([x-w/2, y-h/2, x+w/2, y-h/2+90*s], radius=int(30*s), fill=AE_TURQ)
    d.rectangle([x-w/2, y-h/2+60*s, x+w/2, y-h/2+90*s], fill=AE_TURQ)
    d.text((x-w/2+40*s, y-h/2+45*s), "TARJETA DE EMBARQUE", font=F(FX, int(40*s)), fill=(255, 255, 255), anchor="lm")
    rojo_ = nombre != "PASAJERO"
    d.text((x-w/2+40*s, y-h/2+130*s), nombre, font=F(FX, int(46*s)), fill=(210, 30, 40) if rojo_ else (40, 40, 50), anchor="lm")
    for i, (a, b) in enumerate((("PUERTA", "0"), ("ASIENTO", "0"), ("DESTINO", "CASA"))):
        xx = x-w/2+40*s+i*260*s
        d.text((xx, y-h/2+200*s), a, font=F(FB, int(28*s)), fill=(120, 126, 134), anchor="lm")
        d.text((xx, y-h/2+255*s), b, font=F(FX, int(66*s)), fill=(30, 30, 40), anchor="lm")
    if aviso > 0:
        d.text((x, y+h/2-38*s), "NO SE DUERMA EN LA PUERTA", font=F(FX, int(36*s)), fill=(210, 30, 40), anchor="mm")
    for j in range(22): d.rectangle([x+w/2-110*s+j*4*s, y-h/2+110*s, x+w/2-108*s+j*4*s+(j % 3)*2*s, y-h/2+170*s], fill=(30, 30, 40))

def esc_tarjeta_ae(e, t, k):
    """Te despiertas sentado en la puerta de embarque 0, solo. La tarjeta de embarque sube a primer plano: ASIENTO 0 y, en rojo, «NO SE DUERMA EN LA PUERTA»."""
    img = Image.new("RGB", (W, H)); _terminal(img, t)
    d = ImageDraw.Draw(img)
    _cartel_ae(d, 540, 250, 420, 130, "PUERTA 0")
    sentado(img, 540, 1640, 0.95, prota(), t, mira=(math.sin(t*1.4)*0.8, 0.2), miedo=0.6, cierre=max(0.0, 1-k/0.12))
    img = img.filter(ImageFilter.GaussianBlur(6*ease((k-0.25)/0.2)))
    a = ease((k-0.25)/0.18)
    if a > 0: _tarjeta(img, 540, 1000+(1-a)*900, 1.1, k, t, aviso=ease((k-0.6)/0.1))
    return zoom(img, 1.0+0.08*ease(k), 0.5, 0.5, dx=math.sin(t*0.7)*8)

def esc_panel_ae(e, t, k):
    """Panel de salidas: todos los vuelos «CANCELADO» en rojo; el último cambia a «CASA · EMBARCANDO» en verde y parpadea."""
    img = Image.new("RGB", (W, H)); _terminal(img, t, asientos=False)
    img = img.filter(ImageFilter.GaussianBlur(5)); d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = 70, 360, 1010, 1460
    d.rounded_rectangle([x0-20, y0-20, x1+20, y1+20], radius=30, fill=(60, 66, 76))
    d.rounded_rectangle([x0, y0, x1, y1], radius=20, fill=(20, 26, 40))
    d.text((x0+40, y0+60), "SALIDAS", font=F(FX, 64), fill=(250, 210, 60), anchor="lm")
    vuelos = [("MADRID", "CANCELADO"), ("LONDRES", "CANCELADO"), ("PARÍS", "CANCELADO"), ("ROMA", "CANCELADO"), ("BOGOTÁ", "CANCELADO"), ("MÉXICO", "CANCELADO"), ("CASA", "EMBARCANDO")]
    q = e.get("cuando", 0.55)
    for i, (dest, est) in enumerate(vuelos):
        y = y0+170+i*135
        ult = i == len(vuelos)-1
        if ult and k < q: dest, est = "--------", "----------"
        aparece = ease((k-i*0.06)/0.06)
        if aparece <= 0: continue
        if ult and k > q and math.sin(t*8) > 0:
            d.rounded_rectangle([x0+20, y-55, x1-20, y+55], radius=12, fill=(30, 120, 60))
        d.text((x0+40, y), f"{100+i*7:03d}", font=F(FX, 48), fill=(240, 240, 240), anchor="lm")
        d.text((x0+190, y), dest, font=F(FX, 52), fill=(240, 240, 240), anchor="lm")
        d.text((x1-40, y), est, font=F(FX, 46), fill=(120, 255, 140) if ult else (255, 80, 80), anchor="rm")
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.02+0.1*ease(k)+0.04*golpe, 0.5, 0.5+0.2*ease((k-q)/0.4), dx=math.sin(t*40)*8*golpe), e, k, q, 0.12)

def _mostrador(d, y=1300):
    d.rounded_rectangle([200, y, 880, y+300], radius=20, fill=(250, 250, 252), outline=(200, 206, 216), width=6)
    d.rectangle([200, y, 880, y+40], fill=AE_TURQ)

def esc_azafata_ae(e, t, k):
    """La azafata (cara de malo, uniforme azul marino) se acerca al mostrador de la PUERTA 0 sin parpadear y sonríe."""
    img = Image.new("RGB", (W, H)); _terminal(img, t, asientos=False)
    img = img.filter(ImageFilter.GaussianBlur(4)); d = ImageDraw.Draw(img)
    _cartel_ae(d, 540, 250, 420, 130, "PUERTA 0")
    a = ease(k/0.4); s = 0.95+0.45*a; m = dict(malo())
    if e.get("chaqueta"): m["chaqueta"] = prota().get("chaqueta")
    top = 1240-560*s+200*a
    cuerpo(img, 540, top, s, m, fase=t*5, anda=1.0 if k < 0.4 else 0.0, mira=(0, 0.3), sonrisa=0.9, cierre=0.0, t=t)
    d = ImageDraw.Draw(img)
    _mostrador(d, 1420)
    d.text((540, 1520), "EMBARQUE", font=F(FX, 70), fill=AE_TURQ_O, anchor="mm")
    return rojo(zoom(img, 1.0+0.16*ease((k-0.4)/0.6), 0.5, 0.34), e, k, 0.45)

def esc_ventana_ae(e, t, k):
    """Giro de grupo: por las ventanillas del avión, todos los pasajeros (de espaldas) giran la cabeza A LA VEZ hacia ti, con cara de malo. Menos la mujer de la ventanilla 1, que dice que no con la mano."""
    q = e.get("cuando", 0.25)
    img = Image.new("RGB", (W, H)); cielo(img, t, sol=(900, 200)); d = ImageDraw.Draw(img)
    d.rectangle([0, 1500, W, H], fill=(150, 156, 160))
    d.rounded_rectangle([-200, 520, W+200, 1500], radius=400, fill=(250, 250, 252))
    d.rectangle([-200, 1300, W+200, 1330], fill=AE_TURQ)
    giro = k > q
    vents = [(150, 900), (400, 900), (650, 900), (900, 900)]
    for i, (x, y) in enumerate(vents):
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([x-105, y-150, x+105, y+150], radius=90, fill=(200, 206, 216))
        d.rounded_rectangle([x-88, y-132, x+88, y+132], radius=80, fill=(180, 210, 235))
        sp = dict(gente(77, i))
        if i == 0:
            sp = {"piel": (236, 196, 160), "piel_s": (206, 166, 132), "pelo": (200, 200, 206), "peinado": "largo", "camiseta": (240, 130, 40)}
            cara(img, x, y-10, 62, sp, miedo=0.9, mira=(0.3, 0.1), cierre=parpadeo(t, 2.2), t=t)
            if k > q+0.2:
                hx = x+math.sin(t*9)*40
                ImageDraw.Draw(img).ellipse([hx-24, y+70, hx+24, y+118], fill=sp["piel"])
                ImageDraw.Draw(img).text((x, y-190), "1", font=F(FX, 56), fill=AE_TURQ_O, anchor="mm")
            continue
        if giro:
            sp["malo"] = True
            cara(img, x, y-10, 62, sp, mira=(0, 0.2), sonrisa=0.85, cierre=0.0, t=t)
        else:
            dd = ImageDraw.Draw(img)
            dd.ellipse([x-62, y-72, x+62, y+52], fill=T(sp["piel"]))
            pelo(dd, x, y-10, 62, sp, detras=True)
            dd.ellipse([x-66, y-80, x+66, y+40], fill=T(sp["pelo"]))
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.05+0.15*ease(k)+0.05*golpe, 0.5, 0.48, dx=math.sin(t*40)*10*golpe+math.sin(t*0.6)*8), e, k, q, 0.16)

def esc_tripulacion_ae(e, t, k):
    """Bajas la vista: en la tarjeta, «PASAJERO» se cambia por «TRIPULACIÓN» en rojo. Detrás, desenfocada, la azafata lleva puesta tu chaqueta naranja."""
    q = e.get("cuando", 0.3)
    img = Image.new("RGB", (W, H)); _terminal(img, t, asientos=False)
    m = dict(malo(), chaqueta=prota().get("chaqueta", (240, 130, 40)))
    a = ease((k-q-0.2)/0.3)
    cuerpo(img, 540, 200, 1.0, m, mira=(0, 0.3), sonrisa=0.9, pose="saluda" if a > 0.6 else "de_pie", t=t)
    img = img.filter(ImageFilter.GaussianBlur(10*(1-a)+2))
    nombre = "PASAJERO" if k < q else "TRIPULACIÓN"
    _tarjeta(img, 540, 1080-60*a, 1.15, k, t, nombre=nombre, aviso=0.0)
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.02+0.06*ease(k)+0.03*golpe, 0.5, 0.5, dx=math.sin(t*40)*8*golpe), e, k, q, 0.16)

def esc_cinta_ae(e, t, k):
    """Opción A: la cinta de las maletas, que gira, y al fondo el cartel verde de SALIDA."""
    img = Image.new("RGB", (W, H)); _terminal(img, t, asientos=False, avion=False); d = ImageDraw.Draw(img)
    _cartel_ae(d, 540, 300, 460, 140, "SALIDA →", col=(40, 160, 80))
    d.rounded_rectangle([-40, 1200, W+40, 1500], radius=60, fill=(60, 66, 76))
    d.rectangle([-40, 1250, W+40, 1450], fill=(36, 40, 48))
    cols = [(220, 60, 60), (60, 120, 220), (250, 196, 40), (60, 170, 110), (180, 80, 180)]
    for i in range(7):
        x = (i*220+t*160) % (W+300)-150
        d.rounded_rectangle([x-90, 1180, x+90, 1380], radius=26, fill=cols[i % 5])
        d.rounded_rectangle([x-30, 1150, x+30, 1185], radius=10, outline=(40, 40, 46), width=8)
    return zoom(img, 1.02+0.06*k, 0.5, 0.55)

def esc_avion_ae(e, t, k):
    """Opción B: la pasarela que entra en la puerta abierta del avión; dentro, oscuro, la ventanilla 1."""
    img = Image.new("RGB", (W, H)); cielo(img, t, sol=(900, 200)); d = ImageDraw.Draw(img)
    d.rectangle([0, 1500, W, H], fill=(150, 156, 160))
    d.rounded_rectangle([-200, 400, W+200, 1500], radius=400, fill=(250, 250, 252))
    d.rounded_rectangle([380, 640, 700, 1300], radius=60, fill=(30, 34, 44))
    d.polygon([(0, 1500), (380, 1300), (700, 1300), (W, 1500)], fill=(200, 206, 216))
    d.text((540, 580), "1", font=F(FX, 90), fill=AE_TURQ_O, anchor="mm")
    brillo(img, 540, 900, 160, (255, 220, 160), 0.3+0.2*math.sin(t*3))
    return zoom(img, 1.02+0.08*k, 0.5, 0.55)

ESC.update({"tarjeta_ae": esc_tarjeta_ae, "panel_ae": esc_panel_ae, "azafata_ae": esc_azafata_ae, "ventana_ae": esc_ventana_ae,
            "tripulacion_ae": esc_tripulacion_ae, "cinta_ae": esc_cinta_ae, "avion_ae": esc_avion_ae})
_fondo_antes_ae = fondo
def fondo(nom, t):
    if nom == "aeropuerto":
        img = Image.new("RGB", (W, H)); _terminal(img, t); _cartel_ae(ImageDraw.Draw(img), 540, 250, 420, 130, "PUERTA 0"); return img
    return _fondo_antes_ae(nom, t)

# ---------- El zoo P3 (FINAL, 1-ene) ----------
MINI_Y.update({"saca_zoo": 640, "juntas_zoo": 700, "encierra_zoo": 620, "gorra_zoo": 600})

def _canas():
    sp = dict(prota()); sp.update(ZOO_CANAS); return sp

def esc_saca_zoo(e, t, k):
    """Desde fuera de la jaula 30: golpeas el cristal con una piedra tres veces; se raja y cae; la del pelo blanco sale despacio hacia ti."""
    img = Image.new("RGB", (W, H)); _zoo_fondo(img, t)
    x0, y0, x1, y1 = 60, 520, 1020, 1700
    golpes = (0.15, 0.3, 0.45)
    n = sum(1 for g in golpes if k >= g)
    roto = ease((k-0.47)/0.12)
    sale = ease((k-0.6)/0.35)
    if sale < 0.3: _recinto(img, t, x0, y0, x1, y1, piedra=False)
    else:
        im2 = img.copy(); _recinto(im2, t, x0, y0, x1, y1, piedra=False)
        img = Image.blend(im2, img, min(1, (sale-0.3)/0.7*0.0))
    s = 1.05+0.35*sale; top = 1760+120*sale-755*s
    cuerpo(img, 540, top, s, _canas(), fase=t*4, anda=1.0 if 0.6 < k < 0.95 else 0.0, mira=(0, 0.3), miedo=0.5 if k < 0.6 else 0.2,
           sonrisa=0.5 if k > 0.7 else None, cierre=parpadeo(t, 2.9), t=t)
    gf = None
    for g in golpes:
        if g <= k < g+0.1: gf = (540, 1100, (k-g)/0.1)
    if roto < 1:
        im2 = img.copy()
        _cristal(im2, x0, y0, x1, y1, t, grietas=[0, 0.35, 0.7, 1.0][n], golpe=gf)
        img = Image.blend(img, im2, 1-roto) if roto > 0 else im2
    if roto > 0:
        rg = rnd(91)
        for i in range(24):
            x = rg.uniform(80, 1000); yy0 = rg.uniform(500, 1500); v = rg.uniform(900, 1700)
            y = yy0+v*roto*roto
            if y > H: continue
            w = rg.uniform(30, 90); a = rg.uniform(0, 6.28)+roto*3
            pts = [(x+math.cos(a+j*2.1)*w, y+math.sin(a+j*2.1)*w*0.7) for j in range(3)]
            capa(img, lambda d_, pts=pts: d_.polygon(pts, fill=(210, 240, 255, 150), outline=(255, 255, 255, 220)))
    d = ImageDraw.Draw(img)
    _cartel_zoo(d, 540, 430, 300, 130, "30")
    cerca = max([max(0, 1-abs(k-g)/0.04) for g in golpes])
    if k < 0.5:
        _piedra_mano(d, 820, 1420-cerca*180, 1.0+cerca*0.25, T(prota().get("piel", (120, 78, 54))))
    golpe = max(cerca, max(0, 1-abs(k-0.5)/0.05))
    return rojo(zoom(img, 1.02+0.1*ease(k)+0.05*golpe, 0.5, 0.5, dx=math.sin(t*45)*12*golpe), e, k, 0.1, 0.16)

def esc_juntas_zoo(e, t, k):
    """Las dos de la mano por el camino vacío, hacia la cámara: tú (izquierda) y la del pelo blanco (derecha), que te habla."""
    img = fondo("zoo_vacio", t)
    a = ease(k); s = 0.95+0.35*a; pie = 1500+300*a
    xa, xb = 360, 720
    hx, hy = (xa+xb)/2, pie-755*s+95*s+235*s
    cuerpo(img, xa, pie-755*s, s, dict(prota(), mano=(hx, hy), lado=1), fase=t*5, anda=1.0, pose="mano", mira=(0.6, 0.1), miedo=0.7, cierre=parpadeo(t, 2.6), t=t)
    cuerpo(img, xb, pie-755*s, s, dict(_canas(), mano=(hx, hy), lado=-1), fase=t*5+math.pi, anda=1.0, pose="mano", mira=(-0.6, 0.1), miedo=0.3, cierre=parpadeo(t, 3.1), t=t)
    if k > 0.35:
        aa = ease((k-0.35)/0.12)
        capa(img, lambda d_: d_.rounded_rectangle([170, 360, 910, 500], radius=50, fill=(255, 255, 255, int(235*aa))))
        ImageDraw.Draw(img).text((540, 430), e.get("texto", "«SIEMPRE SOMOS NOSOTRAS»"), font=F(FX, 50), fill=(200, 20, 30), anchor="mm")
    return rojo(zoom(img, 1.03+0.06*ease(k), 0.5, 0.55, dx=math.sin(t*0.9)*12, dy=math.sin(t*10)*4), e, k, 0.5, 0.12)

def esc_encierra_zoo(e, t, k):
    """La jaula 32: el cuidador (cara de malo, ahora con miedo) dentro, golpeando el cristal. Abajo se enciende el cartel «CUIDADOR · NO DAR DE COMER»."""
    img = Image.new("RGB", (W, H)); _zoo_fondo(img, t)
    x0, y0, x1, y1 = 60, 520, 1020, 1620
    _recinto(img, t, x0, y0, x1, y1, piedra=False)
    entra = ease(k/0.25)
    m = dict(malo()); s = 1.05; top = 1700-755*s-60*(1-entra)
    cuerpo(img, 540+math.sin(t*3)*30*(k > 0.3), top, s, m, pose="saluda" if k > 0.3 else "de_pie", mira=(0, 0.3), miedo=1.0, sonrisa=None, cierre=0.0, t=t)
    golpes = (0.35, 0.5, 0.65)
    gf = None
    for g in golpes:
        if g <= k < g+0.1: gf = (640, 900, (k-g)/0.1)
    _cristal(img, x0, y0, x1, y1, t, golpe=gf)
    d = ImageDraw.Draw(img)
    _cartel_zoo(d, 540, 430, 300, 130, "32")
    a = ease((k-0.4)/0.15)
    if a > 0:
        _cartel_zoo(d, 540, 1660+(1-a)*140, 760, 220, "CUIDADOR", "NO DAR DE COMER", col=(250, 240, 210))
    golpe = max([max(0, 1-abs(k-g)/0.04) for g in golpes])
    return rojo(zoom(img, 1.0+0.15*ease(k)+0.03*golpe, 0.5, 0.5, dx=math.sin(t*45)*8*golpe), e, k, 0.3, 0.12)

def esc_gorra_zoo(e, t, k):
    """Giro final: fuera del zoo. La del pelo blanco se aleja de espaldas; tú, con las llaves en la mano. En 'cuando' apareces con la gorra verde del cuidador y su sonrisa."""
    q = e.get("cuando", 0.55)
    img = fondo("zoo_vacio", t)
    a = ease(k/0.6)
    espaldas(img, 820, 1080-60*a, 0.7-0.2*a, _canas(), fase=t*5, anda=1.0)
    sp = dict(prota())
    g = k > q
    if g: sp.update(gorra=malo().get("gorra", (70, 110, 40)), camiseta=malo().get("camiseta", (110, 140, 60)), malo=True)
    s = 1.35; top = 1950-755*s
    cuerpo(img, 420, top, s, sp, mira=(0.4 if not g else 0, 0.2), miedo=0.6 if not g else 0.0, sonrisa=0.9 if g else None,
           cierre=parpadeo(t, 3.0) if not g else 0.0, t=t)
    d = ImageDraw.Draw(img); hy = top+95*s
    kx, ky = 420+98*s+10*s, hy+345*s
    d.ellipse([kx-34*s, ky-10*s, kx+34*s, ky+58*s], outline=(200, 170, 60), width=max(2, int(8*s)))
    for j in range(4):
        ang = -0.6+j*0.4+math.sin(t*8+j)*0.15
        ex, ey = kx+math.sin(ang)*90*s, ky+40*s+math.cos(ang)*90*s
        d.line([(kx, ky+50*s), (ex, ey)], fill=(210, 210, 200), width=max(2, int(12*s)))
    if g:
        aa = ease((k-q-0.05)/0.12)
        capa(img, lambda d_: d_.rounded_rectangle([230, 360, 850, 500], radius=50, fill=(255, 255, 255, int(235*aa))))
        ImageDraw.Draw(img).text((540, 430), "LA CUIDADORA", font=F(FX, 62), fill=(200, 20, 30), anchor="mm")
    golpe = max(0, 1-abs(k-q)/0.05)
    img = zoom(img, 1.02+0.12*ease(k)+0.06*golpe, 0.45, 0.5, dx=math.sin(t*40)*10*golpe)
    if abs(k-q) < 0.03: img = Image.blend(img, Image.new("RGB", (W, H), (255, 255, 255)), 0.6)
    return rojo(img, e, k, q, 0.16)

ESC.update({"saca_zoo": esc_saca_zoo, "juntas_zoo": esc_juntas_zoo, "encierra_zoo": esc_encierra_zoo, "gorra_zoo": esc_gorra_zoo})


# ======================================================================== escenas: La boda (1-ene-2027) — jardín de día, melocotón, verde oliva y crema
MINI_Y.update({"ramo_bd": 560, "tarjeta_bd": 600, "novio_bd": 380, "invitados_bd": 620, "velo_bd": 520, "corre_bd": 640, "lanza_bd": 520})
BD_CESPED, BD_CESPED_O = (120, 170, 70), (96, 146, 56)
BD_OLIVA = (92, 110, 50)
BD_MELO, BD_MELO_O = (250, 170, 130), (226, 130, 100)
BD_CREMA = (252, 244, 226)

def _flor(d, x, y, r, col=BD_MELO):
    for a in range(5):
        an = a*2*math.pi/5
        d.ellipse([x+math.cos(an)*r*0.6-r*0.55, y+math.sin(an)*r*0.6-r*0.55, x+math.cos(an)*r*0.6+r*0.55, y+math.sin(an)*r*0.6+r*0.55], fill=col)
    d.ellipse([x-r*0.35, y-r*0.35, x+r*0.35, y+r*0.35], fill=(250, 220, 120))

def _arco(d, t, cx=540, base=1240, w=560, h=760, nombre="CARMEN & LUIS", cambia=0.0):
    """Arco de flores del altar con el cartel de los novios (cambia = 0..1: el nombre se borra y pone el tuyo)."""
    for sx in (-1, 1): d.rounded_rectangle([cx+sx*w/2-22, base-h+200, cx+sx*w/2+22, base], radius=12, fill=(240, 236, 226))
    d.arc([cx-w/2-22, base-h-40, cx+w/2+22, base-h+440], 180, 360, fill=(240, 236, 226), width=44)
    for i in range(26):
        an = math.pi+i*math.pi/25
        x, y = cx+math.cos(an)*(w/2+4), base-h+200+math.sin(an)*240
        _flor(d, x, y, 34+4*math.sin(i*1.7+t*2), BD_MELO if i % 3 else (255, 240, 240))
        d.ellipse([x-46, y+10, x-10, y+40], fill=BD_OLIVA)
    for sx in (-1, 1):
        for j in range(6): _flor(d, cx+sx*w/2, base-h+260+j*90, 28, BD_MELO if j % 2 else (255, 240, 240))
    y = base-h+130
    d.rounded_rectangle([cx-250, y-50, cx+250, y+50], radius=24, fill=BD_CREMA, outline=BD_MELO_O, width=6)
    if cambia <= 0: txt, col = nombre, (120, 80, 60)
    elif cambia < 0.5: txt, col = nombre[:max(0, int(len(nombre)*(1-cambia*2)))], (120, 80, 60)
    else: txt, col = "TÚ & " + nombre.split("& ")[-1], (200, 30, 40)
    d.text((cx, y), txt, font=F(FX, 44), fill=col, anchor="mm")

def _jardin(img, t, suelo=1080, arco=True, sillas=True, nombre_cambia=0.0):
    cielo(img, t, sol=(860, 240)); d = ImageDraw.Draw(img)
    for i in range(9):  # setos y árboles oliva al fondo
        x = i*140-40+math.sin(i*3.1)*30
        d.ellipse([x-120, suelo-300-(i % 3)*40, x+120, suelo+20], fill=BD_OLIVA if i % 2 else (110, 130, 60))
    d.rectangle([0, suelo, W, H], fill=BD_CESPED)
    for j in range(8): d.line([(0, suelo+20+j*j*14), (W, suelo+20+j*j*14)], fill=BD_CESPED_O, width=3)
    d.polygon([(500, suelo), (580, suelo), (760, H), (320, H)], fill=BD_CREMA)  # pasillo
    for j in range(10):
        y = suelo+30+j*j*11; w_ = 40+j*24
        _flor(d, 540-w_-20, y, 8+j*1.6); _flor(d, 540+w_+20, y, 8+j*1.6)
    if arco: _arco(d, t, base=suelo+20, cambia=nombre_cambia)
    if sillas:
        for fila, (y, s) in enumerate(((suelo+230, 0.7), (suelo+470, 0.9), (suelo+760, 1.1))):
            for sx in (-1, 1):
                for i in range(3):
                    x = 540+sx*(150+i*150)*s
                    d.rounded_rectangle([x-50*s, y-120*s, x+50*s, y], radius=int(16*s), fill=(250, 250, 246), outline=(220, 210, 190), width=4)
                    d.rectangle([x-50*s, y-10*s, x+50*s, y+20*s], fill=(236, 230, 214))
                    for lx in (-40, 40): d.rectangle([x+lx*s-5, y+20*s, x+lx*s+5, y+100*s], fill=(230, 222, 204))
    return ImageDraw.Draw(img)

def _novia(img, cx, top, s, t, fase=0.0, anda=0.0, mira=(0, 0), sonrisa=None, velo=1.0, pose="de_pie", descalza=False, miedo=0.3, cierre=None):
    """Novia: vestido blanco con falda ancha y velo transparente."""
    sp = {"piel": (236, 196, 166), "piel_s": (208, 164, 136), "pelo": (120, 70, 40), "peinado": "largo", "camiseta": (255, 255, 255), "pantalon": (250, 250, 250)}
    u = lambda v: v*s; hy = top+u(95)-abs(math.sin(fase))*u(10)*anda
    if velo > 0:
        capa(img, lambda d_: d_.polygon([(cx-u(70), hy-u(60)), (cx+u(70), hy-u(60)), (cx+u(170), hy+u(520)), (cx-u(170), hy+u(520))], fill=(255, 255, 255, int(120*velo))))
    cuerpo(img, cx, top, s, sp, fase=fase, anda=anda, mira=mira, sonrisa=sonrisa, pose=pose, t=t, miedo=miedo,
           cierre=parpadeo(t, 3.1) if cierre is None else cierre)
    d = ImageDraw.Draw(img)
    sw = math.sin(fase)*u(20)*anda
    d.polygon([(cx-u(76), hy+u(290)), (cx+u(76), hy+u(290)), (cx+u(190)+sw, hy+u(640)), (cx-u(190)+sw, hy+u(640))], fill=(255, 255, 255), outline=(226, 226, 232))
    for j in range(3): d.line([(cx-u(40)+j*u(40), hy+u(310)), (cx-u(110)+j*u(110)+sw, hy+u(630))], fill=(232, 232, 238), width=max(2, int(u(5))))
    d.rounded_rectangle([cx-u(80), hy+u(280), cx+u(80), hy+u(310)], radius=int(u(10)), fill=BD_MELO)
    if velo > 0:
        d.rounded_rectangle([cx-u(64), hy-u(86), cx+u(64), hy-u(60)], radius=int(u(10)), fill=(255, 255, 255))

def _ramo(d, x, y, s, t, tarjeta=False):
    d.polygon([(x-30*s, y+40*s), (x+30*s, y+40*s), (x+12*s, y+200*s), (x-12*s, y+200*s)], fill=BD_OLIVA)
    d.ellipse([x-40*s, y+150*s, x+40*s, y+190*s], fill=(255, 255, 255))
    for i in range(9):
        an = i*2*math.pi/9; r = 70*s
        _flor(d, x+math.cos(an)*r, y+math.sin(an)*r*0.7, 40*s, BD_MELO if i % 2 else (255, 236, 236))
    _flor(d, x, y, 46*s, (255, 236, 236))
    if tarjeta:
        d.line([(x+20*s, y+160*s), (x+120*s, y+240*s)], fill=(200, 60, 60), width=max(2, int(5*s)))
        d.rounded_rectangle([x+80*s, y+230*s, x+300*s, y+330*s], radius=int(12*s), fill=BD_CREMA, outline=(200, 60, 60), width=max(2, int(4*s)))

def esc_ramo_bd(e, t, k):
    """El ramo vuela por el aire y cae en tus manos. Detrás, la novia (velo) deja de sonreír."""
    img = Image.new("RGB", (W, H)); _jardin(img, t, sillas=False)
    q = e.get("cuando", 0.35)
    _novia(img, 540, 620, 0.8, t, mira=(0, 0.2), sonrisa=0.9 if k < q else -0.4, pose="saluda" if k < q*0.5 else "de_pie")
    sp = dict(prota()); cuerpo(img, 540, 1140, 1.25, sp, mira=(0, -0.8) if k < q else (0, 0.2), miedo=0.3 if k < q else 0.8, t=t, pose="prismaticos" if k > q else "de_pie")
    d = ImageDraw.Draw(img)
    a = ease(k/q)
    rx = 540+math.sin(a*math.pi)*-180; ry = 700-math.sin(a*math.pi)*420+a*700
    _ramo(d, rx, ry, 0.9+0.2*a, t)
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.02+0.1*ease(k)+0.04*golpe, 0.5, 0.35+0.2*ease((k-q)/0.5), dx=math.sin(t*40)*8*golpe), e, k, q, 0.1)

def esc_tarjeta_bd(e, t, k):
    """Primer plano del ramo en tus manos con la tarjeta: «QUIEN LO COJA SE CASA HOY». Detrás, los invitados muy serios."""
    img = Image.new("RGB", (W, H)); _jardin(img, t)
    for i, x in enumerate((180, 400, 680, 900)):
        sp = dict(gente(91, i)); cuerpo(img, x, 760, 0.7, sp, mira=(0, 0.2), sonrisa=-0.3, cierre=parpadeo(t, 2.4+i*0.4), t=t)
    img = img.filter(ImageFilter.GaussianBlur(7)); d = ImageDraw.Draw(img)
    _ramo(d, 420, 880, 2.1, t, tarjeta=True)
    a = ease((k-0.15)/0.2)
    if a > 0:
        d.text((420+190*2.1, 880+255*2.1), "QUIEN LO COJA", font=F(FX, 40), fill=(200, 30, 40), anchor="mm")
        d.text((420+190*2.1, 880+300*2.1), "SE CASA HOY", font=F(FX, 48), fill=(200, 30, 40), anchor="mm")
    return rojo(zoom(img, 1.0+0.12*ease(k), 0.6, 0.6, dx=math.sin(t*0.8)*8), e, k, 0.55, 0.1)

def esc_novio_bd(e, t, k):
    """El novio (traje negro, cara de malo) deja el altar y viene hacia ti con la cajita del anillo abierta."""
    img = Image.new("RGB", (W, H)); _jardin(img, t, sillas=False)
    _novia(img, 540, 640, 0.6, t, mira=(0, 0.2), sonrisa=-0.4)
    img = img.filter(ImageFilter.GaussianBlur(4))
    a = ease(k/0.5); s = 0.8+0.7*a
    cuerpo(img, 540+math.sin(t*0.5)*20, 900-360*a, s, malo(), fase=t*5, anda=1.0 if k < 0.5 else 0.0, mira=(0, 0.3), sonrisa=0.9, cierre=0.0, t=t)
    d = ImageDraw.Draw(img)
    b = ease((k-0.45)/0.2)
    if b > 0:
        bx, by = 540, 1500-40*b
        d.rounded_rectangle([bx-110, by-40, bx+110, by+90], radius=20, fill=(150, 30, 50))
        d.rounded_rectangle([bx-100, by-40-110*b, bx+100, by-40], radius=20, fill=(170, 40, 60))
        d.ellipse([bx-44, by-44, bx+44, by+34], outline=(250, 210, 80), width=14)
        brillo(img, bx+20, by-30, 90, (255, 255, 220), 0.5+0.4*math.sin(t*6))
    return rojo(zoom(img, 1.0+0.14*ease((k-0.4)/0.6), 0.5, 0.42), e, k, 0.45)

def esc_invitados_bd(e, t, k):
    """Giro de grupo: los invitados se levantan A LA VEZ, se giran hacia ti y aplauden al mismo ritmo (cara de malo). Todas las invitadas llevan vestido de novia y velo. Menos una anciana de la última fila, que niega con la cabeza."""
    q = e.get("cuando", 0.2)
    img = Image.new("RGB", (W, H)); _jardin(img, t, suelo=900, sillas=False)
    giro = k > q; vest = ease((k-q-0.25)/0.15)
    filas = (((150, 390, 690, 930), 760, 0.6), ((120, 390, 690, 960), 980, 0.85))
    for fila, (xs, top0, s) in enumerate(filas):
        for i, x in enumerate(xs):
            sube = 0 if giro else 60*s
            if fila == 1 and i == 3:  # la anciana
                sp = {"piel": (232, 196, 170), "piel_s": (204, 166, 140), "pelo": (230, 230, 236), "peinado": "rizos", "camiseta": (150, 120, 190), "pantalon": (90, 70, 110)}
                cuerpo(img, x, top0+sube, s*0.9, sp, mira=(math.sin(t*7)*0.9 if k > q+0.5 else 0, 0.1), miedo=0.9, cierre=parpadeo(t, 2.2), t=t)
                continue
            mujer = (fila*4+i) % 2 == 0
            fase = 0.0
            if mujer and vest > 0:
                _novia(img, x, top0+sube, s, t, mira=(0, 0.2), sonrisa=0.85 if giro else None, velo=vest, pose="tapa" if (giro and math.sin(t*8) > 0) else "de_pie", cierre=0.0)
                continue
            sp = dict(gente(63, fila*5+i))
            if giro: sp["malo"] = True
            cuerpo(img, x, top0+sube, s, sp, mira=(0, 0.2) if giro else (math.sin(t*0.7+i)*0.8, -0.2), sonrisa=0.85 if giro else None,
                   pose="tapa" if (giro and math.sin(t*8) > 0) else "de_pie", cierre=0.0 if giro else parpadeo(t, 2.6+i*0.3), t=t)
    if giro and math.sin(t*8) > 0.9: brillo(img, 540, 900, 500, (255, 255, 255), 0.15)
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.04+0.12*ease(k)+0.05*golpe, 0.5+0.3*ease((k-0.7)/0.3), 0.6, dx=math.sin(t*40)*10*golpe), e, k, q, 0.14)

def esc_velo_bd(e, t, k):
    """La novia te pone su velo y se va corriendo por el pasillo, descalza, riéndose. En el arco, el nombre se borra y pone «TÚ & LUIS»."""
    q = e.get("cuando", 0.55)
    img = Image.new("RGB", (W, H)); _jardin(img, t, suelo=1000, nombre_cambia=ease((k-q)/0.2))
    a = ease((k-0.15)/0.5)
    _novia(img, 540+a*60, 840+a*500-a*a*200, 0.8+a*0.6, t, fase=t*9, anda=1.0 if k > 0.15 else 0.0, mira=(0.5, 0.1), sonrisa=1.0, velo=1.0 if k < 0.15 else 0.0, pose="saluda" if a > 0.5 else "de_pie", cierre=0.0)
    if k > 0.1:  # el velo cae sobre ti: borde transparente arriba de la pantalla
        b = ease((k-0.1)/0.2)
        capa(img, lambda d_: d_.polygon([(0, 0), (W, 0), (W, int(260*b)), (0, int(380*b))], fill=(255, 255, 255, int(110*b))))
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.02+0.08*ease(k)+0.03*golpe, 0.5, 0.2+0.0*k, dx=math.sin(t*40)*8*golpe), e, k, q, 0.14)

def esc_corre_bd(e, t, k):
    """Opción A: corres por el jardín detrás de la novia, que se aleja descalza hacia el seto."""
    img = Image.new("RGB", (W, H)); _jardin(img, t, suelo=1000, arco=False, sillas=False)
    _novia(img, 540+math.sin(t*1.5)*80, 760, 0.6, t, fase=t*9, anda=1.0, mira=(0.6, 0.1), sonrisa=1.0, velo=0.0, cierre=0.0)
    return zoom(img, 1.04+0.06*k, 0.5, 0.5, dy=math.sin(t*9)*8)

def esc_lanza_bd(e, t, k):
    """Opción B: el ramo vuela hacia las invitadas vestidas de novia."""
    img = Image.new("RGB", (W, H)); _jardin(img, t, suelo=900, arco=False, sillas=False)
    for i, x in enumerate((200, 540, 880)): _novia(img, x, 760, 0.7, t, mira=(0, -0.6), sonrisa=0.9, pose="tapa", cierre=0.0)
    d = ImageDraw.Draw(img); _ramo(d, 540+math.sin(t*2)*60, 560+math.cos(t*2)*20, 0.9, t)
    return zoom(img, 1.02+0.06*k, 0.5, 0.5)

ESC.update({"ramo_bd": esc_ramo_bd, "tarjeta_bd": esc_tarjeta_bd, "novio_bd": esc_novio_bd, "invitados_bd": esc_invitados_bd,
            "velo_bd": esc_velo_bd, "corre_bd": esc_corre_bd, "lanza_bd": esc_lanza_bd})
_fondo_antes_bd = fondo
def fondo(nom, t):
    if nom == "boda":
        img = Image.new("RGB", (W, H)); _jardin(img, t); return img
    return _fondo_antes_bd(nom, t)


# ---------- El aeropuerto P2 (2-ene) ----------
MINI_Y.update({"corre_cinta_ae": 640, "etiquetas_ae": 560, "salida_ae": 420, "naranjas_ae": 620, "dormido_ae": 1050})

def _maleta(d, x, y, s, col, etiqueta=None):
    d.rounded_rectangle([x-90*s, y-100*s, x+90*s, y+100*s], radius=int(26*s), fill=col)
    d.rounded_rectangle([x-30*s, y-130*s, x+30*s, y-95*s], radius=int(10*s), outline=(40, 40, 46), width=max(2, int(8*s)))
    if etiqueta:
        d.rounded_rectangle([x-70*s, y-20*s, x+70*s, y+40*s], radius=int(8*s), fill=(255, 255, 255))
        d.text((x, y+10*s), etiqueta, font=F(FX, int(26*s)), fill=(210, 30, 40), anchor="mm")

def esc_corre_cinta_ae(e, t, k):
    """Saltas a la cinta de las maletas y corres por encima entre maletas de colores; la cinta tira hacia atrás."""
    img = Image.new("RGB", (W, H)); _terminal(img, t, asientos=False, avion=False); d = ImageDraw.Draw(img)
    _cartel_ae(d, 540, 300, 460, 140, "SALIDA →", col=(40, 160, 80))
    d.rounded_rectangle([-40, 1300, W+40, 1620], radius=60, fill=(60, 66, 76)); d.rectangle([-40, 1350, W+40, 1570], fill=(36, 40, 48))
    for j in range(14):
        xx = (j*90-t*300) % (W+90)-45; d.line([(xx, 1350), (xx, 1570)], fill=(54, 58, 68), width=4)
    cols = [(220, 60, 60), (60, 120, 220), (250, 196, 40), (60, 170, 110), (180, 80, 180)]
    for i in range(6):
        x = (i*260-t*220) % (W+400)-200
        if abs(x-540) < 140: continue
        _maleta(d, x, 1290, 0.9, cols[i % 5], "TU NOMBRE" if k > 0.5 else None)
    cuerpo(img, 540, 760+math.sin(t*12)*10, 0.75, prota(), fase=t*12, anda=1.0, mira=(0.2, -0.1), miedo=0.9, pose="corre", t=t)
    return rojo(zoom(img, 1.04+0.06*k, 0.5, 0.55, dy=math.sin(t*12)*6), e, k, 0.6)

def esc_etiquetas_ae(e, t, k):
    """Primer plano de las maletas: todas llevan la misma etiqueta con tu nombre y «ASIENTO 0». Se van sumando una tras otra."""
    img = Image.new("RGB", (W, H)); _terminal(img, t, asientos=False, avion=False)
    img = img.filter(ImageFilter.GaussianBlur(6)); d = ImageDraw.Draw(img)
    cols = [(220, 60, 60), (60, 120, 220), (250, 196, 40), (60, 170, 110), (180, 80, 180), (240, 130, 40)]
    n = int(1+11*ease(k/0.8))
    for i in range(n):
        x, y = 200+(i % 3)*340, 560+(i//3)*300
        _maleta(d, x+math.sin(t*2+i)*6, y, 1.05, cols[i % 6], "ASIENTO 0")
    return rojo(zoom(img, 1.0+0.08*ease(k), 0.5, 0.5), e, k, 0.5)

def esc_salida_ae(e, t, k):
    """Empujas la puerta de SALIDA, se abre con luz blanca… y al otro lado vuelve a estar el cartel «PUERTA 0» y tu asiento."""
    q = e.get("cuando", 0.45)
    img = Image.new("RGB", (W, H))
    if k < q:
        _terminal(img, t, asientos=False, avion=False); d = ImageDraw.Draw(img)
        a = ease(k/q)
        d.rectangle([300, 500, 780, 1400], fill=(60, 66, 76))
        d.rectangle([320, 520, 760, 1400], fill=(250, 250, 240))
        d.rectangle([320+440*a*0.9, 520, 760, 1400], fill=(200, 206, 216))
        _cartel_ae(d, 540, 400, 460, 140, "SALIDA →", col=(40, 160, 80))
        brillo(img, 540, 900, 300*a+60, (255, 255, 240), 0.5*a)
        z = 1.0+0.5*ease(k/q)
    else:
        _terminal(img, t); d = ImageDraw.Draw(img)
        _cartel_ae(d, 540, 250, 420, 130, "PUERTA 0")
        cuerpo(img, 540, 820, 0.7, dict(prota(), chaqueta=None), mira=(math.sin(t*2)*0.8, 0.1), miedo=1.0, t=t)
        z = 1.02+0.05*ease((k-q)/0.5)
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, z, 0.5, 0.5, dx=math.sin(t*40)*10*golpe), e, k, q, 0.14)

def esc_naranjas_ae(e, t, k):
    """Giro de grupo: los asientos de la sala están llenos de gente con chaqueta naranja como la tuya; se levantan A LA VEZ con cara de malo. Todos menos uno, que sigue dormido en la fila de delante."""
    q = e.get("cuando", 0.35)
    img = Image.new("RGB", (W, H)); _terminal(img, t, asientos=False); d = ImageDraw.Draw(img)
    _cartel_ae(d, 540, 250, 420, 130, "PUERTA 0")
    arriba = ease((k-q)/0.08)
    for fila, (yb, s) in enumerate(((1380, 0.5), (1560, 0.62))):
        for i in range(-3, 4):
            if fila == 1 and i == 0: continue
            x = 540+i*150*(s/0.5)
            sp = dict(gente(91+fila, i+3), chaqueta=(240, 130, 40))
            if k > q: sp["malo"] = True
            top = yb-1240*s+ (1-arriba)*260*s
            cuerpo(img, x, top, s, sp, mira=(0, 0.1), sonrisa=0.85 if k > q else None, cierre=0.0 if k > q else 1.0, t=t)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([430, 1300, 650, 1480], radius=30, fill=AE_TURQ)
    d.rounded_rectangle([420, 1460, 660, 1530], radius=20, fill=AE_TURQ_O)
    sp = dict(prota()); sentado(img, 540, 1470, 0.62, sp, t, mira=(0, 0.3), cierre=1.0)
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.02+0.08*ease(k)+0.04*golpe, 0.5, 0.55, dx=math.sin(t*40)*10*golpe), e, k, q, 0.16)

def esc_dormido_ae(e, t, k):
    """Te acercas al único que sigue dormido: tiene tu cara. En la mano, su tarjeta: ASIENTO 0."""
    q = e.get("cuando", 0.4)
    img = Image.new("RGB", (W, H)); _terminal(img, t, asientos=False)
    img = img.filter(ImageFilter.GaussianBlur(5)); d = ImageDraw.Draw(img)
    d.rounded_rectangle([190, 1100, 890, 1500], radius=60, fill=AE_TURQ)
    d.rounded_rectangle([160, 1440, 920, 1620], radius=40, fill=AE_TURQ_O)
    sentado(img, 540, 1500, 1.15, prota(), t, mira=(0, 0.4), cierre=1.0 if k < 0.93 else 0.0)
    if k > q:
        a = ease((k-q)/0.2); _tarjeta(img, 540, 1750-120*a, 0.75, k, t, aviso=1.0)
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.0+0.22*ease(k/0.8), 0.5, 0.4, dx=math.sin(t*40)*8*golpe), e, k, q, 0.16)

ESC.update({"corre_cinta_ae": esc_corre_cinta_ae, "etiquetas_ae": esc_etiquetas_ae, "salida_ae": esc_salida_ae,
            "naranjas_ae": esc_naranjas_ae, "dormido_ae": esc_dormido_ae})


# ---------- La boda P2 (2-ene) ----------
MINI_Y.update({"lanza2_bd": 620, "joven_bd": 420, "aplauden_bd": 620, "manos_bd": 700, "novio2_bd": 420})
BD_ANCIANA = {"piel": (232, 196, 170), "piel_s": (204, 166, 140), "pelo": (230, 230, 236), "peinado": "rizos", "camiseta": (150, 120, 190), "pantalon": (90, 70, 110)}

def _mezcla(a, b, f): return tuple(int(x+(y-x)*f) for x, y in zip(a, b))

def esc_lanza2_bd(e, t, k):
    """Lanzas el ramo: vuela en arco por encima de las sillas hacia la última fila y lo coge la anciana de pelo blanco."""
    q = e.get("cuando", 0.55)
    img = Image.new("RGB", (W, H)); _jardin(img, t, suelo=900, arco=False)
    a = ease(k/q)
    sp = dict(BD_ANCIANA)
    cuerpo(img, 540, 640, 0.55, sp, mira=(0, -0.6) if k < q else (0, 0.2), miedo=0.2, pose="prismaticos" if k > q else "de_pie", t=t, sonrisa=0.6 if k > q else None)
    d = ImageDraw.Draw(img)
    rx = 540+math.sin(t*3)*20*(1-a); ry = 1700-a*1000-math.sin(a*math.pi)*350
    _ramo(d, rx, ry, 1.3-0.6*a, t)
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.0+0.25*ease((k-q)/0.4)+0.04*golpe, 0.5, 0.45-0.1*ease((k-q)/0.4), dx=math.sin(t*40)*8*golpe), e, k, q, 0.1)

def esc_joven_bd(e, t, k):
    """La anciana, con el ramo, rejuvenece: el pelo blanco se vuelve castaño, se endereza y sonríe con cara de malo."""
    q = e.get("cuando", 0.3)
    img = Image.new("RGB", (W, H)); _jardin(img, t, suelo=1000, arco=False, sillas=False)
    img = img.filter(ImageFilter.GaussianBlur(3))
    f = ease((k-q*0.5)/0.5)
    sp = dict(BD_ANCIANA); sp["pelo"] = _mezcla((230, 230, 236), (120, 70, 40), f); sp["peinado"] = "rizos" if f < 0.5 else "largo"
    if f > 0.6: sp["malo"] = True
    cuerpo(img, 540, 560-60*f, 1.15, sp, mira=(0, 0.2), miedo=0.2, sonrisa=0.9 if f > 0.6 else 0.2, cierre=0.0 if f > 0.6 else parpadeo(t, 2.0), t=t)
    d = ImageDraw.Draw(img); _ramo(d, 700, 1250-60*f, 0.9, t)
    for i in range(10):
        if f <= 0 or f >= 1: break
        an = i*0.63+t*2; brillo(img, 540+math.cos(an)*300, 800+math.sin(an)*300, 60, (255, 240, 200), 0.4*math.sin(f*math.pi))
    return rojo(zoom(img, 1.0+0.1*ease(k), 0.5, 0.35), e, k, 0.5)

def esc_aplauden_bd(e, t, k):
    """Giro de grupo: los invitados de pie se giran A LA VEZ hacia ti y aplauden (cara de malo); el novio, en medio, tiembla de miedo."""
    q = e.get("cuando", 0.3)
    img = Image.new("RGB", (W, H)); _jardin(img, t, suelo=900, sillas=False)
    giro = k > q
    for fila, (xs, top0, s) in enumerate((((150, 390, 690, 930), 760, 0.6), ((120, 340, 740, 960), 980, 0.85))):
        for i, x in enumerate(xs):
            sp = dict(gente(63, fila*5+i))
            if giro: sp["malo"] = True
            cuerpo(img, x, top0, s, sp, mira=(0, 0.2) if giro else (-0.8, -0.2), sonrisa=0.85 if giro else None,
                   pose="tapa" if (giro and math.sin(t*8) > 0) else "de_pie", cierre=0.0 if giro else parpadeo(t, 2.6+i*0.3), t=t)
    m = dict(malo()); m["malo"] = False
    cuerpo(img, 540+math.sin(t*30)*4*(1 if giro else 0), 1000, 0.95, m, mira=(math.sin(t*5)*0.6, 0.2), miedo=1.0, sonrisa=-0.5, t=t)
    if giro and math.sin(t*8) > 0.9: brillo(img, 540, 900, 500, (255, 255, 255), 0.15)
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.04+0.1*ease(k)+0.05*golpe, 0.5, 0.6, dx=math.sin(t*40)*10*golpe), e, k, q, 0.14)

def esc_manos_bd(e, t, k):
    """Primer plano de tus manos: se llenan de arrugas y manchas; un mechón blanco cae por delante."""
    q = e.get("cuando", 0.35)
    img = Image.new("RGB", (W, H)); _jardin(img, t, suelo=1000, sillas=False)
    img = img.filter(ImageFilter.GaussianBlur(8)); d = ImageDraw.Draw(img)
    f = ease((k-q*0.6)/0.4)
    pr = prota(); piel = _mezcla(T(pr["piel"]), (214, 190, 170), f*0.6)
    for sx in (-1, 1):
        x = 540+sx*230+math.sin(t*20)*4*f
        d.rounded_rectangle([x-40, 1350, x+40, H+50], radius=30, fill=T(pr.get("camiseta", (150, 100, 200))))
        d.rounded_rectangle([x-110, 980, x+110, 1380], radius=70, fill=piel)
        for j, lg in enumerate((60, 10, 0, 40)):
            jj = j if sx == 1 else 3-j
            lg = (60, 10, 0, 40)[jj] if sx == 1 else (40, 0, 10, 60)[j]
            d.rounded_rectangle([x-100+j*52, 770+lg, x-58+j*52, 1020], radius=21, fill=piel)
        a1, a2 = x-sx*60, x-sx*150
        d.polygon([(a1, 1060), (a1, 1160), (a2, 1010), (a2+sx*30, 980)], fill=piel)
        d.ellipse([a2-30, 960, a2+30, 1030], fill=piel)
        if f > 0:
            col = _mezcla(piel, (150, 110, 90), f)
            for j in range(6): d.arc([x-80, 1040+j*50, x+80, 1090+j*50], 200, 340, fill=col, width=4)
            for j in range(4):
                for r in range(3): d.line([(x-96+j*52, 830+r*60), (x-64+j*52, 835+r*60)], fill=col, width=4)
            for j in range(5):
                mx, my = x-60+((j*53) % 120), 1100+((j*71) % 200)
                d.ellipse([mx-10, my-8, mx+10, my+8], fill=_mezcla(piel, (170, 120, 80), f*0.7))
    g = ease((k-q-0.2)/0.3)
    if g > 0:
        for j in range(7):
            xx = 380+j*14
            pts = [(xx+math.sin(t*2+j+yy/200)*30, -20+yy*g) for yy in range(0, 901, 60)]
            d.line(pts, fill=(236, 236, 240), width=16, joint="curve")
    return rojo(zoom(img, 1.0+0.08*ease(k), 0.5, 0.5), e, k, q, 0.14)

def esc_novio2_bd(e, t, k):
    """Opción B: el novio, asustado, te tiende la mano."""
    img = Image.new("RGB", (W, H)); _jardin(img, t, suelo=1000, sillas=False)
    m = dict(malo()); m["malo"] = False
    cuerpo(img, 540, 560, 1.15, m, mira=(0, 0.2), miedo=1.0, sonrisa=-0.4, pose="saluda", t=t)
    return zoom(img, 1.02+0.06*k, 0.5, 0.4)

ESC.update({"lanza2_bd": esc_lanza2_bd, "joven_bd": esc_joven_bd, "aplauden_bd": esc_aplauden_bd, "manos_bd": esc_manos_bd, "novio2_bd": esc_novio2_bd})



# ======================================================================== escenas: El museo (2-ene-2027) — sala de museo de día, terracota, azul marino y dorado
MINI_Y.update({"toca_mu": 520, "cartel_mu": 560, "guardia_mu": 380, "retratos_mu": 480, "marco_mu": 420, "toca2_mu": 520, "corre_mu": 600})
MU_PARED, MU_PARED_O = (206, 112, 82), (184, 94, 68)
MU_SUELO, MU_SUELO_L = (44, 56, 92), (62, 76, 118)
MU_ORO, MU_ORO_O = (230, 184, 72), (170, 124, 40)
MU_CREMA = (246, 236, 214)
MU_DAMA = {"piel": (240, 206, 180), "piel_s": (214, 172, 146), "pelo": (150, 60, 30), "peinado": "largo", "camiseta": (40, 100, 80), "pantalon": (40, 60, 50)}
MU_FONDOS = [(70, 86, 60), (96, 70, 50), (60, 70, 96), (110, 90, 50), (80, 60, 80), (56, 80, 80)]

def _sala_mu(img, t, suelo=1250, cuadritos=True, puerta=False):
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, suelo], fill=MU_PARED)
    for j in range(7): d.line([(j*180+40, 0), (j*180+40, suelo)], fill=MU_PARED_O, width=3)
    d.rectangle([0, 0, W, 90], fill=MU_CREMA); d.rectangle([0, 90, W, 110], fill=MU_ORO_O)
    for x in (200, 540, 880):  # focos del techo
        d.polygon([(x-30, 110), (x+30, 110), (x+14, 150), (x-14, 150)], fill=(60, 60, 66))
        capa(img, lambda d_, x=x: d_.polygon([(x-14, 150), (x+14, 150), (x+200, suelo), (x-200, suelo)], fill=(255, 246, 220, 38)), blur=20)
    d = ImageDraw.Draw(img)
    d.rectangle([0, suelo-120, W, suelo], fill=MU_CREMA); d.rectangle([0, suelo-126, W, suelo-114], fill=MU_ORO_O)
    if puerta:
        d.rectangle([400, suelo-620, 680, suelo], fill=(120, 74, 46)); d.rectangle([420, suelo-600, 660, suelo], fill=(140, 88, 56))
        d.rectangle([530, suelo-600, 550, suelo], fill=(120, 74, 46)); d.ellipse([500, suelo-330, 520, suelo-310], fill=MU_ORO)
        d.rounded_rectangle([430, suelo-700, 650, suelo-640], radius=14, fill=(40, 150, 80)); d.text((540, suelo-670), "SALIDA", font=F(FX, 34), fill=(255, 255, 255), anchor="mm")
    elif cuadritos:
        for i, (x0, y0, w_, h_) in enumerate(((60, 330, 240, 300), (780, 300, 250, 340))):
            _marco_mu(d, x0, y0, x0+w_, y0+h_)
            d.rectangle([x0+24, y0+24, x0+w_-24, y0+h_-24], fill=(130, 190, 220))
            d.polygon([(x0+24, y0+h_-24), (x0+w_*0.45, y0+h_*0.45), (x0+w_-24, y0+h_-24)], fill=(80, 140, 80))
            d.ellipse([x0+w_-90, y0+50, x0+w_-50, y0+90], fill=(250, 220, 90))
    d.rectangle([0, suelo, W, H], fill=MU_SUELO)
    for j in range(9): d.line([(540+(j-4)*60, suelo), (540+(j-4)*300, H)], fill=MU_SUELO_L, width=3)
    for j in range(6): d.line([(0, suelo+j*j*22+10), (W, suelo+j*j*22+10)], fill=MU_SUELO_L, width=2)
    d.rectangle([180, suelo+220, 900, suelo+250], fill=(150, 30, 40))  # cordón rojo
    return ImageDraw.Draw(img)

def _marco_mu(d, x0, y0, x1, y1, g=22):
    d.rectangle([x0, y0, x1, y1], fill=MU_ORO); d.rectangle([x0+g*0.35, y0+g*0.35, x1-g*0.35, y1-g*0.35], outline=MU_ORO_O, width=max(2, int(g*0.2)))
    d.rectangle([x0+g, y0+g, x1-g, y1-g], fill=MU_ORO_O)

def _retrato(img, x0, y0, x1, y1, sp, t, fondo=(70, 86, 60), mira=(0, 0.3), cierre=0.0, sonrisa=None, miedo=0.2, gotas=0.0, vacio=False, g=None):
    d = ImageDraw.Draw(img); w_ = x1-x0; g = g or max(12, int(w_*0.07))
    _marco_mu(d, x0, y0, x1, y1, g)
    d.rectangle([x0+g+4, y0+g+4, x1-g-4, y1-g-4], fill=fondo)
    if vacio: return
    cx, r = (x0+x1)/2, w_*0.2; cy = y0+(y1-y0)*0.42
    d.chord([cx-r*2.1, cy+r*1.2, cx+r*2.1, y1-g+r*1.6], 180, 360, fill=T(sp.get("camiseta", (60, 60, 80))))
    d.rectangle([cx-r*0.32, cy+r*0.6, cx+r*0.32, cy+r*1.35], fill=T(sp.get("piel_s", (140, 88, 62))))
    cara(img, cx, cy, r, sp, miedo=miedo, mira=mira, cierre=cierre, sonrisa=sonrisa, gotas=gotas, t=t)
    d = ImageDraw.Draw(img)
    d.rectangle([x0, y1-g, x1, y1], fill=MU_ORO)  # el borde de abajo tapa el busto
    d.rectangle([x0+g*0.35, y1-g, x1-g*0.35, y1-g*0.35], outline=MU_ORO_O, width=max(2, int(g*0.2)))

def _mano_mu(d, tx, ty, s, manga):
    """Brazo que entra desde abajo a la derecha y toca con el índice en (tx, ty)."""
    pr = prota(); piel = T(pr.get("piel", (230, 190, 160)))
    bx, by = tx+260*s, ty+700*s
    d.line([(bx, by), (tx+60*s, ty+140*s)], fill=manga, width=int(110*s))
    d.ellipse([tx-10*s, ty+40*s, tx+130*s, ty+190*s], fill=piel)
    d.line([(tx+30*s, ty+80*s), (tx, ty)], fill=piel, width=int(34*s))
    d.ellipse([tx-17*s, ty-17*s, tx+17*s, ty+17*s], fill=piel)

def _ondas(img, x, y, k0, k):
    if k <= k0: return
    for j in range(3):
        f = ((k-k0)*2.2-j*0.18)
        if 0 < f < 1:
            r = 20+f*300
            capa(img, lambda d_, r=r, f=f: d_.ellipse([x-r, y-r*0.8, x+r, y+r*0.8], outline=(255, 250, 220, int(200*(1-f))), width=8))

def esc_toca_mu(e, t, k):
    """Tu dedo toca sin querer el retrato de una dama; el lienzo hace ondas como el agua y ella PARPADEA y te mira."""
    q = e.get("cuando", 0.45)
    img = Image.new("RGB", (W, H)); _sala_mu(img, t, cuadritos=False)
    parp = 1.0 if q < k < q+0.05 else 0.0
    vivo = k > q
    _retrato(img, 150, 240, 930, 1300, MU_DAMA, t, mira=(math.sin(t*1.3)*0.3, 0.5) if vivo else (-0.6, 0.0), cierre=parp, miedo=0.1)
    tx, ty = 640, 1080
    a = ease(k/0.3)
    _ondas(img, tx, ty, 0.3, k)
    d = ImageDraw.Draw(img)
    pr = prota(); manga = T(pr.get("chaqueta") or pr.get("camiseta", (200, 200, 60)))
    _mano_mu(d, tx+(1-a)*160, ty+(1-a)*600, 1.1, manga)
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.02+0.16*ease((k-0.3)/0.7)+0.04*golpe, 0.5, 0.42, dx=math.sin(t*40)*8*golpe), e, k, q, 0.1)

def esc_cartel_mu(e, t, k):
    """Primer plano de la placa: «NO TOCAR · La última persona que lo tocó sigue dentro». Detrás, desenfocado, el guardia serio."""
    img = Image.new("RGB", (W, H)); _sala_mu(img, t)
    cuerpo(img, 760, 560, 0.75, malo(), mira=(-0.4, 0.2), sonrisa=0.1, cierre=0.0, t=t)
    img = img.filter(ImageFilter.GaussianBlur(7)); d = ImageDraw.Draw(img)
    a = ease(k/0.15); y = 700+(1-a)*80
    d.rounded_rectangle([110, y, 970, y+560], radius=30, fill=MU_CREMA, outline=MU_ORO_O, width=10)
    d.text((540, y+110), "NO TOCAR", font=F(FX, 110), fill=(200, 30, 40), anchor="mm")
    d.line([(200, y+200), (880, y+200)], fill=MU_ORO_O, width=4)
    for j, lin in enumerate(("La última persona", "que lo tocó", "sigue dentro.")):
        b = ease((k-0.25-j*0.1)/0.08)
        if b > 0: d.text((540, y+290+j*80), lin, font=F(FB, 56), fill=tuple(int(40+(1-b)*200) for _ in range(3)), anchor="mm")
    return rojo(zoom(img, 1.0+0.1*ease(k), 0.5, 0.6, dx=math.sin(t*0.8)*8), e, k, 0.6, 0.1)

def esc_guardia_mu(e, t, k):
    """El guardia (cara de malo) cierra la puerta con llave y viene hacia ti despacio, haciendo sonar las llaves."""
    img = Image.new("RGB", (W, H)); _sala_mu(img, t, puerta=True)
    d = ImageDraw.Draw(img)
    if k < 0.22: brillo(img, 540, 920, 120, (255, 240, 180), 0.5*max(0, 1-abs(k-0.15)/0.05))
    a = ease((k-0.2)/0.6); s = 0.6+0.9*a
    top = 640-380*a
    cuerpo(img, 540+math.sin(t*0.6)*16, top, s, malo(), fase=t*4, anda=1.0 if 0.2 < k < 0.8 else 0.0, mira=(0, 0.3), sonrisa=0.9, cierre=0.0, t=t)
    d = ImageDraw.Draw(img)
    hx, hy = 540+98*s+6*s, top+95*s+345*s
    d.ellipse([hx-30*s, hy, hx+30*s, hy+60*s], outline=(200, 200, 206), width=max(2, int(8*s)))
    for j in range(4):
        an = 1.2+j*0.35+math.sin(t*10+j)*0.2
        d.line([(hx, hy+50*s), (hx+math.cos(an)*70*s, hy+50*s+math.sin(an)*70*s)], fill=MU_ORO, width=max(2, int(12*s)))
    return rojo(zoom(img, 1.0+0.12*ease((k-0.5)/0.5), 0.5, 0.4), e, k, 0.5)

def esc_retratos_mu(e, t, k):
    """Giro de grupo: los seis retratos de la pared giran los ojos hacia ti A LA VEZ (cara de malo) y dicen «SIÉNTATE». Todos menos la dama del cuadro que tocaste, que llora."""
    q = e.get("cuando", 0.25)
    img = Image.new("RGB", (W, H)); _sala_mu(img, t, suelo=1500, cuadritos=False)
    giro = k > q
    pos = [(70, 200), (390, 170), (710, 200), (70, 800), (390, 770), (710, 800)]
    for i, (x0, y0) in enumerate(pos):
        w_, h_ = 300, 420
        if i == 4:
            _retrato(img, x0, y0, x0+w_, y0+h_, MU_DAMA, t, fondo=MU_FONDOS[0], mira=(0, 0.4), miedo=1.0, gotas=1.0 if giro else 0.0, cierre=parpadeo(t, 2.0))
            continue
        sp = dict(gente(77, i))
        if giro: sp["malo"] = True
        mira0 = ((-0.8, 0), (0.8, -0.2), (-0.6, 0.3), (0.7, 0.2), (0, 0), (-0.8, -0.3))[i]
        _retrato(img, x0, y0, x0+w_, y0+h_, sp, t, fondo=MU_FONDOS[(i+1) % 6], mira=(0, 0.45) if giro else mira0, sonrisa=0.1, cierre=0.0)
    b = ease((k-q-0.08)/0.1)
    if b > 0 and k < 0.75:
        capa(img, lambda d_: d_.rounded_rectangle([200, 638, 880, 752], radius=50, fill=(255, 255, 255, int(235*b))))
        ImageDraw.Draw(img).text((540, 695), "«SIÉNTATE»", font=F(FX, 76), fill=(200, 20, 30), anchor="mm")
    golpe = max(0, 1-abs(k-q)/0.05)
    fy = 0.45+0.25*ease((k-0.75)/0.25)
    return rojo(zoom(img, 1.02+0.1*ease(k)+0.05*golpe+0.25*ease((k-0.75)/0.25), 0.5, fy, dx=math.sin(t*40)*10*golpe), e, k, q, 0.14)

def esc_marco_mu(e, t, k):
    """La dama ya no está en su cuadro: en el lienzo se pinta tu cara pincelada a pincelada. Y a tu lado aparece ella, con tu chaqueta puesta, sonriendo."""
    q = e.get("cuando", 0.6)
    vacio = Image.new("RGB", (W, H)); _sala_mu(vacio, t, cuadritos=False)
    lleno = vacio.copy()
    _retrato(vacio, 150, 240, 930, 1300, {}, t, vacio=True)
    pr = dict(prota())
    _retrato(lleno, 150, 240, 930, 1300, pr, t, mira=(0, 0.3), miedo=1.0, cierre=0.0)
    n = int(110*ease(k/(q*0.9)))
    mask = Image.new("L", (W, H), 0); md = ImageDraw.Draw(mask); rg = rnd(12)
    for i in range(110):
        x, y, an = rg.uniform(200, 880), rg.uniform(300, 1260), rg.uniform(-0.6, 0.6)
        if i < n: md.line([(x-170*math.cos(an), y-170*math.sin(an)), (x+170*math.cos(an), y+170*math.sin(an))], fill=255, width=120)
    if k >= q*0.9: md.rectangle([0, 0, W, H], fill=255)
    img = Image.composite(lleno, vacio, mask.filter(ImageFilter.GaussianBlur(6)))
    if k > 0.05:  # pincel invisible
        if k < q*0.9: brillo(img, 540+math.sin(t*9)*220, 760+math.cos(t*7)*300, 60, (255, 250, 220), 0.5)
    if k > q:
        a = ease((k-q)/0.25)
        dama = dict(MU_DAMA, chaqueta=T(pr.get("chaqueta") or (70, 110, 170)), malo=True)
        cuerpo(img, 1300-a*460, 900, 1.2, dama, mira=(-0.5, 0.2), sonrisa=0.9, cierre=0.0, t=t)
    golpe = max(0, 1-abs(k-q)/0.05)
    return rojo(zoom(img, 1.02+0.06*ease(k)+0.04*golpe, 0.5, 0.42, dx=math.sin(t*40)*10*golpe), e, k, q, 0.16)

def esc_toca2_mu(e, t, k):
    """Opción A: tu dedo se acerca al retrato de un señor mayor, que te mira esperando."""
    img = Image.new("RGB", (W, H)); _sala_mu(img, t, cuadritos=False)
    sp = {"piel": (226, 190, 160), "piel_s": (198, 158, 128), "pelo": (200, 200, 206), "peinado": "corto", "camiseta": (90, 40, 50)}
    _retrato(img, 150, 240, 930, 1300, sp, t, fondo=(60, 70, 96), mira=(0, 0.5), miedo=0.6)
    d = ImageDraw.Draw(img); pr = prota(); a = 0.6+0.4*math.sin(t*2)
    _mano_mu(d, 640+(1-a)*100, 1080+(1-a)*300, 1.1, T(pr.get("chaqueta") or pr.get("camiseta", (200, 200, 60))))
    return zoom(img, 1.04+0.04*k, 0.5, 0.45)

def esc_corre_mu(e, t, k):
    """Opción B: la dama, con tu chaqueta, corre hacia la puerta de SALIDA al fondo de la sala."""
    img = Image.new("RGB", (W, H)); _sala_mu(img, t, puerta=True)
    pr = prota(); dama = dict(MU_DAMA, chaqueta=T(pr.get("chaqueta") or (70, 110, 170)), malo=True)
    cuerpo(img, 540+math.sin(t*1.5)*60, 760, 0.55, dama, fase=t*9, anda=1.0, mira=(0.5, 0.1), sonrisa=0.9, cierre=0.0, pose="corre", t=t)
    return zoom(img, 1.04+0.06*k, 0.5, 0.5, dy=math.sin(t*9)*8)

ESC.update({"toca_mu": esc_toca_mu, "cartel_mu": esc_cartel_mu, "guardia_mu": esc_guardia_mu, "retratos_mu": esc_retratos_mu,
            "marco_mu": esc_marco_mu, "toca2_mu": esc_toca2_mu, "corre_mu": esc_corre_mu})
_fondo_antes_mu = fondo
def fondo(nom, t):
    if nom == "museo":
        img = Image.new("RGB", (W, H)); _sala_mu(img, t); return img
    return _fondo_antes_mu(nom, t)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "--miniatura":
        miniatura(json.load(open(a[1])), a[2]); print("  miniatura:", a[2]); sys.exit()
    ms = None
    if "--muestras" in a:
        i = a.index("--muestras"); ms = [float(x) for x in a[i+1].split(",")]; a = a[:i]+a[i+2:]
    render(a[0], a[1], a[2], ms)


