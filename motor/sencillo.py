"""Personajes SENCILLOS (estilo indie, formas redondeadas) con movimiento natural.

Prueba pedida por el dueño el 4-dic-2026: los personajes realistas (humano.py) le parecían raros y con
movimiento incoherente. Aquí:
  - El cuerpo es una jerarquía de articulaciones (vacíos de Blender) con piezas redondeadas encima.
  - El movimiento no lleva ruido aleatorio: todo tiene un motivo (respirar, cambiar el peso, mirar a un
    sitio y quedarse, dar pasos). Los pasos se calculan con la distancia recorrida, así los pies no patinan.
  - Arranques y paradas con aceleración, anticipación antes de los sustos, la cabeza va por delante del
    cuerpo al girarse, los ojos parpadean.

Misma interfaz que humano.personaje(spec, prota, nf, fps, nombre). Se activa con "muneco": "sencillo"
en el guion (o en la escena).
"""
import math
import bpy
from mathutils import Vector

_MAT = {}

def _c(c): return [v/255 for v in c] + [1]

def mat(nombre, color, rough=0.75):
    key = (nombre, tuple(color))
    if key in _MAT: return _MAT[key]
    m = bpy.data.materials.new(nombre)
    m.diffuse_color = _c(color); m.roughness = rough
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = _c(color)
    b.inputs["Roughness"].default_value = rough
    _MAT[key] = m
    return m

def _vacio(nombre, loc, parent=None):
    ob = bpy.data.objects.new(nombre, None)
    bpy.context.collection.objects.link(ob)
    ob.parent = parent; ob.location = loc
    ob.rotation_mode = "XYZ"
    return ob

def _esf(loc, r, m, parent, esc=(1, 1, 1), seg=28, nombre="p"):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(0, 0, 0), segments=seg, ring_count=seg//2)
    ob = bpy.context.object; ob.name = nombre
    ob.scale = esc
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.object.shade_smooth()
    ob.data.materials.append(m)
    ob.parent = parent; ob.location = loc
    return ob

def _capsula(a, b, r, m, parent, r2=None, nombre="cap", esc=None):
    """Cápsula entre los puntos a y b (coordenadas del padre), radio r (y r2 en el extremo b)."""
    r2 = r if r2 is None else r2
    a, b = Vector(a), Vector(b)
    L = (b-a).length
    bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=L, vertices=24, location=(0, 0, 0))
    cy = bpy.context.object
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=24, ring_count=12, location=(0, 0, -L/2))
    s1 = bpy.context.object
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r2, segments=24, ring_count=12, location=(0, 0, L/2))
    s2 = bpy.context.object
    for o in (cy, s1, s2): o.select_set(True)
    bpy.context.view_layer.objects.active = cy
    bpy.ops.object.join()
    ob = bpy.context.object; ob.name = nombre
    if esc:
        ob.scale = esc; bpy.ops.object.transform_apply(scale=True)
    bpy.ops.object.shade_smooth()
    ob.data.materials.append(m)
    d = (b-a).normalized()
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d)
    ob.parent = parent; ob.location = (a+b)/2
    return ob

def _caja(loc, size, m, parent, bevel=0.03, nombre="caja"):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
    ob = bpy.context.object; ob.name = nombre
    ob.scale = size
    bpy.ops.object.transform_apply(scale=True)
    md = ob.modifiers.new("b", "BEVEL"); md.width = bevel; md.segments = 3
    bpy.ops.object.shade_smooth()
    ob.data.materials.append(m)
    ob.parent = parent; ob.location = loc
    return ob


# ------------------------------------------------------------------ aspecto
PIELES = {"clara": (236, 194, 160), "media": (200, 146, 106), "morena": (170, 116, 80), "oscura": (112, 74, 52),
          "palida": (228, 212, 200)}

QUIEN = {
    "anciano": {"edad": "anciano", "pelo": (220, 220, 220), "peinado": "calvo", "camiseta": (70, 80, 110),
                "pantalon": (110, 110, 118), "piel": "clara"},
    "nina": {"edad": "nino", "piel": "palida", "pelo": (25, 20, 18), "peinado": "largo", "camiseta": (230, 230, 224),
             "pantalon": (230, 230, 224), "vestido": True},
    "sombra": {"piel": (14, 14, 16), "pelo": (14, 14, 16), "peinado": "calvo", "camiseta": (14, 14, 16),
               "pantalon": (14, 14, 16), "zapatos": (14, 14, 16), "_sombra": True, "_alto": 1.12},
}

def estilo_de(quien, prota):
    if quien in ("prota", "doble"): st = dict(prota)
    elif isinstance(quien, dict): st = dict(quien)
    else: st = dict(QUIEN.get(quien, QUIEN["anciano"]))
    st.setdefault("camiseta", st.get("jersey", (70, 80, 120)))
    st.setdefault("pantalon", (48, 50, 62)); st.setdefault("zapatos", (40, 38, 40))
    st.setdefault("pelo", (55, 40, 30)); st.setdefault("peinado", "corto"); st.setdefault("piel", "clara")
    if isinstance(st["piel"], str): st["piel"] = PIELES.get(st["piel"], PIELES["clara"])
    for k in ("camiseta", "pantalon", "zapatos", "pelo", "piel", "chaqueta"):
        if k in st and isinstance(st[k], list): st[k] = tuple(st[k])
    return st


class Muneco:
    pass

# medidas (metros) de un adulto; la escala general ajusta niños/sombra
CADERA = 0.90; MUSLO = 0.41; ESPINILLA = 0.41; TOBILLO = 0.08
BRAZO = 0.27; ANTEBRAZO = 0.25

def crear(st, nombre):
    sombra = st.get("_sombra", False)
    piel = mat("piel", st["piel"]); cam = mat("camiseta", st["camiseta"]); pan = mat("pantalon", st["pantalon"])
    zap = mat("zapatos", st["zapatos"]); pelo = mat("pelo", st["pelo"], 0.85)
    chaq = mat("chaqueta", st["chaqueta"]) if st.get("chaqueta") else None
    M = Muneco(); J = {}
    root = _vacio(nombre, (0, 0, 0)); J["root"] = root
    pel = _vacio("pelvis", (0, 0, CADERA), root); J["pelvis"] = pel
    # piernas
    for s, L in ((1, "L"), (-1, "R")):
        hip = _vacio("muslo"+L, (0.095*s, 0, -0.03), pel); J["muslo"+L] = hip
        _capsula((0, 0, 0.02), (0, 0, -MUSLO), 0.082, pan, hip, 0.066)
        kn = _vacio("rodilla"+L, (0, 0, -MUSLO), hip); J["rodilla"+L] = kn
        _capsula((0, 0, 0), (0, 0, -ESPINILLA+0.03), 0.064, pan if not st.get("pierna") == "corta" else piel, kn, 0.054)
        an = _vacio("tobillo"+L, (0, 0, -ESPINILLA), kn); J["tobillo"+L] = an
        _caja((0, -0.045, -0.035), (0.11, 0.25, 0.09), zap, an, 0.04)
    if st.get("vestido"):
        _capsula((0, 0, 0.05), (0, 0, -0.55), 0.15, cam, pel, 0.24, esc=(1, 0.85, 1))
    # tronco: pelvis -> pecho (dos piezas para que se doble)
    _capsula((0, 0, -0.05), (0, 0, 0.08), 0.14, pan, pel, 0.14, esc=(1.0, 0.7, 1.0))
    ch = _vacio("pecho", (0, 0, 0.17), pel); J["pecho"] = ch
    _capsula((0, 0, -0.13), (0, 0, 0.22), 0.148, cam, ch, 0.175, esc=(1.0, 0.68, 1.0))
    if chaq:
        for s in (1, -1):
            _capsula((0.07*s, -0.005, -0.1), (0.085*s, -0.005, 0.22), 0.1, chaq, ch, 0.11, esc=(1.0, 0.72, 1.0))
    cu = _vacio("cuello", (0, 0, 0.36), ch); J["cuello"] = cu
    _capsula((0, 0, -0.03), (0, 0, 0.07), 0.05, piel, cu)
    hd = _vacio("cabeza", (0, 0, 0.08), cu); J["cabeza"] = hd
    R = 0.158
    _esf((0, 0, R*0.95), R, piel, hd, (0.94, 0.98, 1.06), seg=36, nombre="craneo")
    # cara: ojos grandes y sencillos (óvalos oscuros con brillo), cejas, nariz pequeña
    ojos = []
    for s in (1, -1):
        e = _vacio("ojo", (0.05*s, -R*0.88, R*1.0), hd)
        col = (245, 245, 245) if sombra else (25, 22, 24)
        _esf((0, 0, 0), 0.024, mat("ojo" if not sombra else "ojo_s", col, 0.3), e, (0.85, 0.45, 1.15))
        if not sombra:
            _esf((0.007, -0.009, 0.009), 0.006, mat("brillo", (255, 255, 255), 0.2), e)
        ojos.append(e)
    J["ojos"] = ojos
    cejas = []
    if not sombra:
        for s in (1, -1):
            c_ = _vacio("ceja", (0.052*s, -R*0.93, R*1.33), hd)
            _caja((0, 0, 0), (0.045, 0.012, 0.011), mat("ceja", tuple(int(v*0.55) for v in st["pelo"])), c_, 0.005)
            cejas.append(c_)
        _esf((0, -R*0.99, R*0.78), 0.016, piel, hd, (1, 1, 1.1))
        boca = _vacio("boca", (0, -R*0.93, R*0.52), hd); J["boca"] = boca
        _caja((0, 0, 0), (0.038, 0.012, 0.008), mat("labios", tuple(int(v*0.62) for v in st["piel"])), boca, 0.004)
    J["cejas"] = cejas
    # pelo
    p = st["peinado"]
    if not sombra and p != "calvo":
        _esf((0, 0.012, R*1.12), R*1.04, pelo, hd, (0.97, 1.0, 0.86), nombre="pelo")
        if p in ("corto", "flequillo", "rizos"):
            _esf((0.02, -R*0.62, R*1.48), R*0.55, pelo, hd, (1.35, 0.6, 0.42))
        if p == "rizos":  # bultos repartidos por la superficie del pelo (casi hundidos)
            n_ = 22; ga = math.pi*(3-math.sqrt(5))
            for i in range(n_):
                zc = 1-(i+0.5)/n_*1.25          # solo la parte de arriba y los lados
                rr = math.sqrt(max(0.0, 1-zc*zc)); th = ga*i
                v = Vector((rr*math.cos(th)*0.97, rr*math.sin(th), zc*0.86))*R*1.0
                if v.y < -R*0.55 and v.z < R*0.35: continue   # no tapar la cara
                _esf((v.x, 0.012+v.y, R*1.12+v.z), 0.042, pelo, hd)
        if p in ("largo", "coleta"):
            _capsula((0, R*0.55, R*1.2), (0, R*0.7, -0.05 if p == "largo" else 0.2), R*0.85 if p == "largo" else 0.05, pelo, hd, R*0.7 if p == "largo" else 0.04)
            if p == "largo":
                for s in (1, -1):
                    _capsula((R*0.85*s, 0.0, R*1.2), (R*0.88*s, 0.05, R*0.1), 0.045, pelo, hd, 0.04)
    elif not sombra and p == "calvo" and st.get("edad") == "anciano":
        for s in (1, -1):
            _esf((R*0.9*s, 0.03, R*0.95), 0.05, pelo, hd, (0.6, 1, 1))
    # brazos
    for s, L in ((1, "L"), (-1, "R")):
        sh = _vacio("hombro"+L, (0.2*s, 0, 0.27), ch); J["hombro"+L] = sh
        _esf((0, 0, 0), 0.062, chaq or cam, sh)
        _capsula((0, 0, 0), (0, 0, -BRAZO), 0.055, chaq or cam, sh, 0.048)
        el = _vacio("codo"+L, (0, 0, -BRAZO), sh); J["codo"+L] = el
        larga = st.get("manga", "larga") == "larga"
        _capsula((0, 0, 0), (0, 0, -ANTEBRAZO), 0.047, (chaq or cam) if larga else piel, el, 0.04)
        mu = _vacio("muneca"+L, (0, 0, -ANTEBRAZO), el); J["muneca"+L] = mu
        _esf((0, -0.005, -0.055), 0.052, piel, mu, (0.75, 0.95, 1.15))
        _esf((-0.035*s, -0.03, -0.035), 0.02, piel, mu, (1, 1, 1.4))  # pulgar
    M.J = J; M.st = st
    return M


# ------------------------------------------------------------------ poses (grados, rotación XYZ local)
# Convenios (el personaje mira hacia -Y): X negativo en muslo/hombro = hacia delante; X positivo en
# rodilla = doblar; X negativo en codo = doblar; Y en hombros = abrir el brazo hacia fuera (s*Y).
ART = ["pelvis", "pecho", "cuello", "cabeza", "muslo", "rodilla", "tobillo", "hombro", "codo", "muneca"]

def _cero():
    P = {}
    for a in ("pelvis", "pecho", "cuello", "cabeza"): P[a] = [0.0, 0.0, 0.0]
    for L in "LR":
        for a in ("muslo", "rodilla", "tobillo", "hombro", "codo", "muneca"): P[a+L] = [0.0, 0.0, 0.0]
    P["_z"] = 0.0; P["_x"] = 0.0; P["_y"] = 0.0
    return P

def _brazo(P, L, adelante, fuera, codo, gira=0.0):
    s = 1 if L == "L" else -1
    P["hombro"+L] = [-adelante, fuera*s, gira*s]
    P["codo"+L] = [-codo, 0, 0]

def pose_base(nombre):
    P = _cero()
    for L in "LR": _brazo(P, L, 4, 7, 12)
    if nombre == "brazo_arriba":
        _brazo(P, "R", 20, 150, 25)
    elif nombre == "senala":
        _brazo(P, "R", 85, 8, 5); P["pecho"][2] = -8; P["muneca" + "R"] = [10, 0, 0]
    elif nombre == "brazos_cruzados":
        for L in "LR": _brazo(P, L, 18, 4, 92, -80)
    elif nombre == "manos_cara":
        for L in "LR": _brazo(P, L, 55, 18, 140, -30)
        P["cabeza"][0] = 14; P["pecho"][0] = 10
    elif nombre == "telefono":
        _brazo(P, "R", 25, 22, 145, -40); P["cabeza"][1] = -6
    elif nombre == "sentado":
        for L in "LR":
            s = 1 if L == "L" else -1
            P["muslo"+L] = [-90, 0, 4*s]; P["rodilla"+L] = [90, 0, 0]
            _brazo(P, L, 25, 6, 50)
        P["pecho"][0] = 4
    elif nombre == "tumbado":
        for L in "LR": _brazo(P, L, 0, 8, 8)
    return P

def _mezcla(A, B, w):
    if w <= 0: return A
    out = {}
    for k in A:
        a, b = A[k], B[k]
        out[k] = [x+(y-x)*w for x, y in zip(a, b)] if isinstance(a, list) else a+(b-a)*w
    return out

def _suma(A, B, w=1.0):
    out = {}
    for k in A:
        a, b = A[k], B.get(k)
        if b is None: out[k] = a
        else: out[k] = [x+y*w for x, y in zip(a, b)] if isinstance(a, list) else a+b*w
    return out

def ss(x):  # smoothstep
    x = min(1.0, max(0.0, x)); return x*x*(3-2*x)

def eio(x):  # ease in-out más marcado
    x = min(1.0, max(0.0, x)); return x*x*x*(x*(6*x-15)+10)

# ------------------------------------------------------------------ capas de movimiento
def capa_andar(fase, amp=1.0, atras=False):
    """Ciclo de andar (fase en radianes, 2π = dos pasos). amp 1 = andar, ~1.6 = correr."""
    P = _cero()
    sg = -1 if atras else 1
    for L, off in (("L", 0.0), ("R", math.pi)):
        ph = fase+off
        sw = math.sin(ph)*sg                 # >0: pierna por delante
        vuelo = max(0.0, math.cos(ph)*sg)    # la pierna avanza por el aire
        apoyo = max(0.0, -math.cos(ph)*sg)
        P["muslo"+L] = [-(24*amp)*sw - 10*amp*vuelo, 0, 0]
        P["rodilla"+L] = [6 + (48*amp)*vuelo**1.4 + 6*apoyo*max(0, sw), 0, 0]
        P["tobillo"+L] = [8*amp*sw*0.6 - 12*vuelo*amp + 10*max(0, -sw)*apoyo, 0, 0]
        # el brazo contrario acompaña a la pierna
        Lb = "R" if L == "L" else "L"
        P["hombro"+Lb] = [-(16*amp)*sw*(1.4 if amp > 1.3 else 1), 0, 0]
        P["codo"+Lb] = [-(12+10*max(0, sw))*(2.6 if amp > 1.3 else 1), 0, 0]
    P["pelvis"] = [-(3+6*(amp-1)), 0, 6*math.sin(fase)*sg]
    P["pecho"] = [-2*amp, 0, -8*math.sin(fase)*sg]
    P["cabeza"] = [2, 0, 2*math.sin(fase)*sg]       # la cabeza compensa: se queda mirando al frente
    P["_z"] = 0.022*amp*math.cos(2*fase) - 0.012*amp   # baja en el apoyo, sube al pasar la pierna
    P["_x"] = 0.018*math.sin(fase)                      # el peso pasa de un pie a otro
    return P

def personaje(spec, prota, nf, fps, nombre):
    st = estilo_de(spec.get("quien", "prota"), prota)
    M = crear(st, nombre)
    J = M.J
    if st.get("cabeza"):  # tamaño de la cabeza (1 = cabezón por defecto; 0.75 = proporciones de adulto)
        J["cabeza"].scale = (st["cabeza"],)*3
    alto = st.get("_alto", 1.0) * {"nino": 0.66, "anciano": 0.96}.get(st.get("edad"), 1.0) * spec.get("altura", 1.0)
    J["root"].scale = (alto,)*3
    po = spec.get("pose", "de_pie")
    acc = spec.get("accion", "quieto")
    seed = (sum(map(ord, nombre)) % 89)*0.61
    B = pose_base(po)
    x0, y0 = spec["pos"]; z0 = spec.get("z", 0.0)
    if po == "sentado": z0 += 0.47 - CADERA
    yaw0 = math.radians(spec.get("mira", 0))
    hasta = spec.get("hasta")
    andando = acc in ("andar", "acercarse", "correr", "retroceder") and hasta
    dur = nf/fps

    # --- trayecto: velocidad natural, arranque y parada suaves; los pasos salen de la distancia recorrida
    if andando:
        d = Vector((hasta[0]-x0, hasta[1]-y0)); dist = d.length
        vmax = {"correr": 3.0, "retroceder": 0.7}.get(acc, 1.15)
        t0 = spec.get("empieza", 0.15 if acc != "correr" else 0.0)
        disp = max(0.5, dur - t0 - 0.3)
        if dist/vmax > disp*0.85: vmax = dist/(disp*0.85)
        acel = 0.45 if acc != "correr" else 0.3
        T = dist/vmax + acel          # duración del trayecto con rampas
        yawc = math.atan2(d.x, -d.y) + (math.pi if acc == "retroceder" else 0)
        zancada = {"correr": 2.6, "retroceder": 0.9}.get(acc, 1.35)  # metros por ciclo (2 pasos)
        yawf = math.radians(spec["mira_fin"]) if "mira_fin" in spec else yawc
        if spec.get("mira") is None: yaw0 = yawc
        def s_de(t):  # distancia recorrida en t (perfil trapezoidal suavizado)
            u = t - t0
            if u <= 0: return 0.0
            if u >= T: return dist
            # velocidad: sube en 'acel' s, baja en 'acel' s
            def v(x):
                return vmax*min(ss(x/acel), ss((T-x)/acel))
            n = 24; h_ = u/n
            return min(dist, sum(v((i+0.5)*h_) for i in range(n))*h_)
        def v_de(t):
            u = t-t0
            if u <= 0 or u >= T: return 0.0
            return vmax*min(ss(u/acel), ss((T-u)/acel))

    # --- miradas: la cabeza va a un sitio, se queda, y vuelve (nada de vaivén continuo)
    miradas = []  # (t_inicio, yaw, pitch)
    if acc == "mirar":
        tt = 0.3; i = 0
        while tt < dur:
            yawm = [55, -50, 20, -65, 35][i % 5]*(1 if seed % 2 < 1 else -1)
            miradas.append((tt, yawm, [-5, 8, -10, 4, 0][i % 5])); i += 1
            tt += 1.1 + 0.5*abs(math.sin(seed+i*2.3))
    elif andando and spec.get("luego") == "mirar":
        tt = t0+T+0.25; i = 0
        while tt < dur:
            miradas.append((tt, [-50, 45, -20][i % 3], [-4, 6, 0][i % 3])); i += 1
            tt += 1.2 + 0.4*abs(math.sin(seed+i))
    elif acc in ("quieto", "habla", "temblar") and dur > 3.5:
        tt = 2.2 + (seed % 1.3); i = 0
        while tt < dur-0.8:
            miradas.append((tt, [12, -9, 4, -14][i % 4], [3, -2, 0, 4][i % 4])); i += 1
            tt += 2.6 + 1.2*abs(math.sin(seed*3+i))
    def mirada(t):
        y_, p_ = 0.0, 0.0; prev = (0.0, 0.0)
        for (ts, ym, pm) in miradas:
            if t < ts: break
            w = eio((t-ts)/0.38)
            y_ = prev[0]+(ym-prev[0])*w; p_ = prev[1]+(pm-prev[1])*w
            prev = (ym, pm) if w >= 1 else (y_, p_)
        return y_, p_

    # --- parpadeos y cambios de peso a momentos concretos
    parp = []; tb = 0.5 + (seed % 1.7)
    while tb < dur+1: parp.append(tb); tb += 2.4 + 2.2*abs(math.sin(tb*5.1+seed))
    pesos = []; tw = 1.6 + (seed % 2.0); lado = 1
    while tw < dur: pesos.append((tw, lado)); lado = -lado; tw += 3.2 + 1.5*abs(math.sin(seed+tw))
    def peso(t):
        v = 0.0; prev = 0.0
        for ts, l in pesos:
            if t < ts: break
            w = eio((t-ts)/0.9); v = prev+(l-prev)*w; prev = l if w >= 1 else v
        return v

    t_ev = spec.get("en", 0.25)*dur
    giro = spec.get("giro", 120)
    for f in range(1, nf+1):
        t = (f-1)/fps
        P = {k: (list(v) if isinstance(v, list) else v) for k, v in B.items()}
        x, y, yaw = x0, y0, yaw0
        wpaso = 0.0
        if andando:
            s_ = s_de(t); v_ = v_de(t)
            wpaso = min(1.0, v_/max(0.3, min(vmax, 1.15 if acc != "correr" else 3.0)))
            fase = 2*math.pi*s_/zancada
            amp = 1.6 if acc == "correr" else 1.0
            W_ = capa_andar(fase, amp, atras=(acc == "retroceder"))
            P = _suma(P, W_, wpaso)
            # mientras anda, los brazos van sueltos (quita la pose de brazos si la había)
            p_ = Vector((x0, y0)).lerp(Vector(hasta), s_/dist if dist > 0 else 1)
            x, y = p_.x, p_.y
            # girarse hacia el camino al principio y hacia mira_fin al llegar
            yi = math.radians(spec.get("mira", math.degrees(yawc))) if spec.get("mira") is not None else yawc
            k1 = ss((t-t0+0.25)/0.45); k2 = ss((t-(t0+T)+0.1)/0.6)
            yaw = yi+(yawc-yi)*k1; yaw = yaw+(yawf-yaw)*k2
        # respiración (lenta, siempre)
        r = math.sin(2*math.pi*t/3.8+seed)
        P["pecho"][0] += 1.4*r; P["cuello"][0] -= 0.8*r
        for L in "LR": P["hombro"+L][1] += (0.8*r)*(1 if L == "L" else -1)
        # cambio de peso de una pierna a otra (de pie y sin andar)
        if po in ("de_pie", "senala", "brazos_cruzados", "telefono", "brazo_arriba", "manos_cara") and not andando:
            w = peso(t)
            P["_x"] += 0.025*w; P["pelvis"][1] += 3*w; P["pecho"][1] -= 2.2*w
            for L, s in (("L", 1), ("R", -1)):
                dob = max(0.0, -w*s)   # la pierna que descansa se dobla un poco
                P["rodilla"+L][0] += 9*dob; P["muslo"+L][0] -= 4*dob; P["tobillo"+L][0] -= 3*dob
                P["muslo"+L][1] -= 3*w
        elif andando and wpaso < 1:
            pass
        # mirar
        ym, pm = mirada(t)
        P["cabeza"][2] += ym*0.65; P["cuello"][2] += ym*0.35; P["cabeza"][0] += pm
        if acc == "mirar" or andando: P["pecho"][2] += ym*0.18
        # acciones
        if acc == "habla":
            P["cabeza"][0] += 2.5*max(0, math.sin(t*4.2))*(0.6+0.4*math.sin(t*1.3))
            P["cabeza"][1] += 2*math.sin(t*1.7)
            if po == "de_pie":  # gesto con una mano de vez en cuando
                g = ss((math.sin(t*0.9+seed)-0.2)/0.5)
                P["hombroR"][0] -= 25*g; P["codoR"][0] -= 45*g; P["hombroR"][2] -= 15*g
        if acc == "girar":
            k = (t - spec.get("empieza", 0.4))
            kh = eio(k/0.5); kb = eio((k-0.18)/0.7)   # la cabeza va primero, el cuerpo después
            gr = giro
            P["cabeza"][2] += gr*0.25*(kh-kb*0.9); P["cuello"][2] += gr*0.15*(kh-kb*0.9)
            yaw += math.radians(gr)*kb
            # pasitos durante el giro
            if 0 < kb < 1:
                pas = math.sin(kb*2*math.pi)
                P["rodillaL"][0] += 22*max(0, pas); P["musloL"][0] -= 12*max(0, pas)
                P["rodillaR"][0] += 22*max(0, -pas); P["musloR"][0] -= 12*max(0, -pas)
                P["_z"] -= 0.01*abs(pas)
        if acc == "asustarse":
            u = t - t_ev
            ant = ss(u/0.12+1)*(1-ss(u/0.06))        # anticipación: se encoge un poco
            hit = eio(u/0.22)                            # el susto
            temb = (0.8+0.2*math.sin(t*3))*hit
            P["_z"] -= 0.03*ant + 0.04*hit
            P["pecho"][0] += 6*ant - 9*hit; P["cabeza"][0] += -10*hit
            for L in "LR":
                P["hombro"+L][0] -= 48*hit; P["hombro"+L][1] += (22*hit)*(1 if L == "L" else -1)
                P["hombro"+L][2] -= (35*hit)*(1 if L == "L" else -1)
                P["codo"+L][0] -= 105*hit
                P["rodilla"+L][0] += 14*hit; P["muslo"+L][0] -= 8*hit
            P["_y"] += 0.22*hit   # retrocede un paso
            if hit > 0.5:
                P["cabeza"][2] += 1.2*math.sin(t*31)*temb; P["pecho"][1] += 0.8*math.sin(t*27)*temb
            for c_ in J["cejas"]:
                c_.location.z = 0.158*1.33 + 0.012*hit
        if acc == "temblar":
            for k_, fr in (("pecho", 29), ("cabeza", 37), ("hombroL", 33), ("hombroR", 31)):
                P[k_][0] += 1.1*math.sin(t*fr+len(k_))
            for L in "LR":
                P["hombro"+L][0] -= 8; P["codo"+L][0] -= 25; P["hombro"+L][1] -= 4*(1 if L == "L" else -1)
            P["cabeza"][0] += 6; P["_z"] -= 0.02
        if acc == "pulsar":
            k = ss((t-0.2)/0.5)
            tap = (max(0.0, math.sin((t-0.7)*6.0))**4) if t > 0.7 else 0.0
            P["hombroR"][0] -= (70+8*tap)*k; P["codoR"][0] -= (40-25*tap)*k; P["hombroR"][2] += 8*k
            P["cabeza"][0] += 6*k
        if po == "brazo_arriba":
            P["codoR"][2] += 22*math.sin(t*6.0)   # saluda
        if po == "senala":
            P["hombroR"][0] += 2*math.sin(t*1.1)
        # aplicar
        root = J["root"]
        root.location = (x, y, z0)
        root.rotation_euler = (math.radians(-90) if po == "tumbado" else 0, 0, yaw)
        if po == "tumbado": root.location = (x, y, spec.get("z", 0.62))
        # desplazamientos del cuerpo en coordenadas del personaje
        off = Vector((P["_x"], P["_y"], 0))
        off.rotate(root.rotation_euler)
        root.location = Vector(root.location)+off
        root.keyframe_insert("location", frame=f); root.keyframe_insert("rotation_euler", frame=f)
        J["pelvis"].location = (0, 0, CADERA+P["_z"])
        J["pelvis"].keyframe_insert("location", frame=f)
        for k_, v in P.items():
            if k_.startswith("_"): continue
            ob = J[k_]
            ob.rotation_euler = [math.radians(a) for a in v]
            ob.keyframe_insert("rotation_euler", frame=f)
        # pies en el suelo: la cadera baja lo que suben los pies al doblar rodillas (solo de pie/andando)
        # parpadeo
        bl = 0.0
        for tb in parp:
            if abs(t-tb) < 0.09: bl = max(bl, 1-abs(t-tb)/0.09)
        for e in J["ojos"]:
            e.scale = (1, 1, max(0.08, 1-bl)); e.keyframe_insert("scale", frame=f)
        if "boca" in J:
            op = 1.0
            if acc == "habla": op = 1+2.2*max(0, math.sin(t*12))*(0.5+0.5*math.sin(t*3.3))
            if acc == "asustarse": op = 1+2.5*eio((t-t_ev)/0.2)
            J["boca"].scale = (1, 1, op); J["boca"].keyframe_insert("scale", frame=f)
        if J["cejas"]: [c_.keyframe_insert("location", frame=f) for c_ in J["cejas"]]
    # interpolación lineal entre fotogramas (ya vienen suavizados)
    for ob in bpy.data.objects:
        ad = ob.animation_data
        if ad and ad.action:
            try:
                for fc in ad.action.fcurves:
                    for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
            except Exception:
                pass
    return M
