#!/usr/bin/env python3
"""Render 3D (Blender, motor Workbench) de las escenas de tipo "3d" de @elotrolado.ia.

No se llama a mano: lo usa motor.py cuando una escena tiene "tipo": "3d".
  xvfb-run -a python3 motor/motor3d.py trabajo.json
trabajo.json = {"estilo": {...guion...}, "tomas": [{"escena": {...}, "frames": N, "salida": "dir/"}, ...]}
Escribe dir/0001.png ... dir/NNNN.png (720x1280).

Escena 3D (en el guion):
  "set": piscina | habitacion | pasillo | bunker | calle | bosque
  "props": lista de extras del set (cama, ventana, puerta, armario, mesa, silla, lampara, trampilla,
           escalera, radio, monitores, ascensor, telefono, cuna, espejo)
  "camara": {"desde":[x,y,z], "hacia":[x,y,z], "hasta":[x,y,z], "mira_fin":[x,y,z], "lente":28, "temblor":0.0}
           (coordenadas en metros; el suelo es z=0; la cámara mira por defecto hacia +Y)
  "personajes": [{"quien":"prota"|"sombra"|"anciano"|"nina"|"doble"|{...}, "pos":[x,y], "mira":grados,
                  "pose":"de_pie|sentado|brazo_arriba|senala|brazos_cruzados|tumbado|manos_cara",
                  "accion":"quieto|habla|andar|girar|temblar|acercarse", "hasta":[x,y]}]
  "luz": dia | tarde | noche | tenue  (lo usa motor.py para el color final)
"""
import json, math, os, sys, random
import numpy as np
import bpy, bmesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import humano
import sencillo
from mathutils import Vector

W, H = 720, 1280
NF = 1
FPS = int(os.environ.get("FPS3D", "15"))  # 15 por defecto (motor.py funde fotogramas); FPS3D=30 = movimiento más fluido
TEX_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "texturas")

# ---------------------------------------------------------------- texturas procedurales
def _noise(n, scale, seed):
    rng = np.random.default_rng(seed)
    out = np.zeros((n, n))
    amp = 1.0
    s = scale
    while s <= n:
        g = rng.random((s+1, s+1))
        xs = np.linspace(0, s, n, endpoint=False)
        i = xs.astype(int); f = xs-i; f = f*f*(3-2*f)
        a = g[i][:, i]; b = g[i+1][:, i]; c = g[i][:, i+1]; d = g[i+1][:, i+1]
        fy = f[:, None]; fx = f[None, :]
        out += amp*((a*(1-fx)+c*fx)*(1-fy)+(b*(1-fx)+d*fx)*fy)
        amp *= 0.5; s *= 2
    out -= out.min(); out /= out.max()
    return out

def _save(name, arr):
    from PIL import Image
    os.makedirs(TEX_DIR, exist_ok=True)
    p = os.path.join(TEX_DIR, name+".png")
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(p)
    return p

def textura(name):
    if name == "panel_ascensor": _panel_ascensor()
    p = os.path.join(TEX_DIR, name+".png")
    if os.path.exists(p): return p
    n = 512
    rng = np.random.default_rng(abs(hash(name)) % 1000)
    if name == "hormigon":
        base = np.array([205, 190, 165])
        nz = _noise(n, 4, 1)*0.6+_noise(n, 32, 2)*0.4
        img = base[None, None, :]*(0.78+0.3*nz[..., None])
        st = _noise(n, 3, 5)
        img[..., 0] += 30*(st > 0.62); img[..., 1] += 8*(st > 0.62)
        img *= (1-0.25*(_noise(n, 8, 9) > 0.7))[..., None]
        for _ in range(6):
            x = rng.integers(0, n); y0 = rng.integers(0, n//2); L = rng.integers(n//4, n)
            xs = (x+np.cumsum(rng.integers(-1, 2, L))) % n
            for k, xx in enumerate(xs): img[(y0+k) % n, xx] *= 0.55
        for x in range(0, n, n//4): img[:, x:x+2] *= 0.75
    elif name == "suelo_piscina":
        nz = _noise(n, 8, 3)*0.7+_noise(n, 64, 4)*0.3
        img = np.array([228, 220, 200])[None, None, :]*(0.82+0.22*nz[..., None])
        dots = rng.random((n, n)) > 0.997
        img[dots] *= 0.4
    elif name == "madera":
        y = np.arange(n)[:, None]; x = np.arange(n)[None, :]
        plank = (y//64)
        off = (plank*97) % n
        grain = np.sin((x+off)/7.0+_noise(n, 16, 6)*6)*0.5+0.5
        img = np.array([120, 82, 52])[None, None, :]*(0.8+0.25*grain[..., None])
        img *= (0.85+0.3*((plank*37 % 7)/7.0))[..., None] if False else 1
        img[(y % 64 < 2).repeat(n, 1)] *= 0.5
    elif name == "papel":
        x = np.arange(n)[None, :].repeat(n, 0)
        stripe = ((x//32) % 2).astype(float)
        nz = _noise(n, 8, 7)
        img = np.array([150, 140, 118])[None, None, :]*(0.85+0.08*stripe[..., None]+0.12*nz[..., None])
        img[..., 1] *= 1.02
    elif name == "azulejo":
        y = np.arange(n)[:, None]; x = np.arange(n)[None, :]
        grid = ((x % 64 < 3) | (y % 64 < 3))
        nz = _noise(n, 16, 8)
        img = np.array([196, 214, 206])[None, None, :]*(0.85+0.15*nz[..., None])
        img[grid] = [120, 128, 124]
        img *= (1-0.35*(_noise(n, 4, 11) > 0.72))[..., None]
    elif name == "metal_cepillado":
        x = np.arange(n)[None, :].repeat(n, 0)
        nz = _noise(n, 64, 21)
        img = np.array([128, 130, 136])[None, None, :]*(0.85+0.1*np.sin(x/1.3+nz*20)[..., None]*0.3+0.2*_noise(n, 4, 22)[..., None])
        img[:, (np.arange(n) % 170) < 3] *= 0.6
    elif name == "asfalto":
        nz = _noise(n, 64, 12)
        img = np.array([62, 62, 66])[None, None, :]*(0.8+0.4*nz[..., None])
    elif name == "acera":
        y = np.arange(n)[:, None]; x = np.arange(n)[None, :]
        grid = ((x % 128 < 3) | (y % 128 < 3))
        img = np.array([150, 146, 140])[None, None, :]*(0.85+0.2*_noise(n, 16, 13)[..., None])
        img[grid] = [90, 88, 85]
    elif name == "fachada":
        y = np.arange(n)[:, None]; x = np.arange(n)[None, :]
        img = np.array([120, 110, 100])[None, None, :]*(0.85+0.2*_noise(n, 8, 14)[..., None])
        win = ((x % 128 > 30) & (x % 128 < 98) & (y % 128 > 30) & (y % 128 < 100))
        lit = (((x//128)*7+(y//128)*13) % 5 == 0)
        img[win & ~lit] = [22, 26, 36]
        img[win & lit] = [245, 205, 120]
    elif name == "hierba":
        img = np.array([70, 92, 52])[None, None, :]*(0.7+0.5*_noise(n, 32, 15)[..., None])
    elif name == "corteza":
        x = np.arange(n)[None, :]
        img = np.array([78, 62, 48])[None, None, :]*(0.7+0.3*(np.sin(x/5.0+_noise(n, 8, 16)*8)*0.5+0.5)[..., None])
    else:
        img = np.full((n, n, 3), 128.0)
    return _save(name, img)

def texto_textura(texto, estilo="nota"):
    from PIL import Image, ImageDraw, ImageFont
    import hashlib
    name = "txt_"+hashlib.md5((estilo+texto).encode()).hexdigest()[:10]
    p = os.path.join(TEX_DIR, name+".png")
    if os.path.exists(p): return name
    os.makedirs(TEX_DIR, exist_ok=True)
    W_, H_ = 600, 450
    if estilo == "nota":
        im = Image.new("RGB", (W_, H_), (238, 232, 205)); d = ImageDraw.Draw(im)
        f = ImageFont.truetype("/usr/share/fonts/truetype/freefont/FreeMonoBoldOblique.ttf", 44)
    else:
        im = Image.new("RGB", (W_, H_), (20, 22, 26)); d = ImageDraw.Draw(im)
        f = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Bold.otf", 46)
    words = texto.split(); lines = []; cur = ""
    for w in words:
        if d.textlength(cur+" "+w, font=f) > W_-60 and cur: lines.append(cur); cur = w
        else: cur = (cur+" "+w).strip()
    lines.append(cur)
    y = H_/2-len(lines)*27
    for ln in lines:
        d.text((W_/2, y), ln, font=f, fill=(30, 30, 60) if estilo == "nota" else (235, 235, 240), anchor="ma"); y += 54
    im.save(p)
    return name

def _panel_ascensor():
    from PIL import Image, ImageDraw, ImageFont
    p = os.path.join(TEX_DIR, "panel_ascensor.png")
    if os.path.exists(p): return
    os.makedirs(TEX_DIR, exist_ok=True)
    im = Image.new("RGB", (280, 600), (120, 122, 128)); d = ImageDraw.Draw(im)
    f = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Bold.otf", 26)
    pisos = ["6", "5", "4", "3", "2", "1", "0", "-1", "-2", "-3", "-4"]
    for i, n in enumerate(pisos):
        cx = 90 if i % 2 == 0 else 190; cy = 40+i*50
        col = (60, 10, 10) if n == "-4" else (40, 42, 46)
        d.ellipse([cx-22, cy-22, cx+22, cy+22], fill=(200, 200, 205), outline=col, width=4)
        d.text((cx, cy), n, font=f, fill=(150, 20, 20) if n == "-4" else (30, 30, 34), anchor="mm")
    im.save(p)

# ---------------------------------------------------------------- utilidades de escena
MATS = {}
def mat(color, tex=None, rep=None):
    key = (tuple(color) if color else None, tex)
    if key in MATS: return MATS[key]
    m = bpy.data.materials.new(f"m{len(MATS)}")
    c = [v/255 for v in (color or (200, 200, 200))]
    m.diffuse_color = (*c, 1)
    m.roughness = 0.8
    if tex:
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        im = nt.nodes.new("ShaderNodeTexImage")
        im.image = bpy.data.images.load(textura(tex), check_existing=True)
        im.extension = "REPEAT"
        nt.links.new(im.outputs["Color"], bsdf.inputs["Base Color"])
    MATS[key] = m
    return m

def _uvscale(ob, su, sv):
    me = ob.data
    if not me.uv_layers: return
    for l in me.uv_layers.active.data:
        l.uv = (l.uv[0]*su, l.uv[1]*sv)

def caja(loc, size, color=(200, 200, 200), tex=None, rep=(1, 1), parent=None, bevel=0.0, name="caja"):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    ob = bpy.context.object; ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if tex:
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.cube_project(cube_size=1.0, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        _uvscale(ob, rep[0], rep[1])
    if bevel:
        md = ob.modifiers.new("b", "BEVEL"); md.width = bevel; md.segments = 2
    ob.data.materials.append(mat(color, tex))
    if parent: ob.parent = parent
    return ob

def plano(loc, size, rot=(0, 0, 0), color=(200, 200, 200), tex=None, rep=(1, 1)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    ob = bpy.context.object
    ob.scale = (size[0], size[1], 1)
    bpy.ops.object.transform_apply(scale=True)
    _uvscale(ob, rep[0], rep[1])
    ob.data.materials.append(mat(color, tex))
    return ob

def esfera(loc, r, color, scale=(1, 1, 1), parent=None, seg=24, name="esf"):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=seg, ring_count=seg//2)
    ob = bpy.context.object; ob.name = name
    ob.scale = scale
    bpy.ops.object.shade_smooth()
    ob.data.materials.append(mat(color))
    if parent: ob.parent = parent
    return ob

def cilindro(loc, r, h, color, rot=(0, 0, 0), parent=None, verts=16, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, rotation=rot, vertices=verts)
    ob = bpy.context.object
    ob.scale = scale
    bpy.ops.object.shade_smooth()
    ob.data.materials.append(mat(color))
    if parent: ob.parent = parent
    return ob

def vacio(loc, parent=None, name="piv"):
    ob = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(ob)
    ob.location = loc
    if parent: ob.parent = parent
    return ob

def cono(loc, r, h, color):
    bpy.ops.mesh.primitive_cone_add(radius1=r, depth=h, location=loc, vertices=10)
    ob = bpy.context.object
    ob.data.materials.append(mat(color))
    return ob

# ---------------------------------------------------------------- luces (EEVEE)
def luz(loc, energia, color=(255, 230, 190), tipo="POINT", radio=0.25, tam=None, rot=None, parent=None, sombra=True):
    L = bpy.data.lights.new("luz", tipo)
    L.energy = energia; L.color = [c/255 for c in color]
    if tipo in ("POINT", "SPOT"): L.shadow_soft_size = radio
    if tipo == "AREA":
        L.shape = "RECTANGLE"; L.size, L.size_y = (tam or (1, 1))
    if tipo == "SUN": L.angle = math.radians(3)
    L.use_shadow = sombra
    o = bpy.data.objects.new("luz", L); bpy.context.collection.objects.link(o)
    o.location = loc
    if rot: o.rotation_euler = [math.radians(a) for a in rot]
    if parent: o.parent = parent
    return o

# ---------------------------------------------------------------- personajes
PIELES = {"clara": (240, 196, 160), "media": (205, 150, 110), "oscura": (130, 88, 60), "palida": (232, 216, 205)}

def estilo_personaje(quien, prota):
    base = {"piel": "clara", "pelo": (60, 45, 35), "peinado": "corto", "camiseta": (240, 240, 240),
            "pantalon": (40, 70, 170), "corto": False, "zapatos": (30, 30, 34), "ojos": (60, 40, 30),
            "silueta": False, "altura": 1.0}
    if quien == "prota" or quien == "doble":
        pr = dict(prota)
        base.update({"piel": pr.get("piel", "clara"), "pelo": tuple(pr.get("pelo", base["pelo"])),
                     "peinado": pr.get("peinado", "corto"), "camiseta": tuple(pr.get("jersey", (60, 70, 110))),
                     "pantalon": tuple(pr.get("pantalon", (45, 48, 60))), "ojos": tuple(pr.get("ojos", (60, 40, 30)))})
        if "corto" in pr: base["corto"] = pr["corto"]
    elif quien == "sombra":
        base.update({"silueta": True, "altura": 1.12})
    elif quien == "anciano":
        base.update({"piel": "clara", "pelo": (225, 225, 225), "peinado": "calvo", "camiseta": (40, 55, 110),
                     "pantalon": (120, 120, 128)})
    elif quien == "nina":
        base.update({"piel": "palida", "pelo": (25, 20, 18), "peinado": "largo", "camiseta": (236, 236, 230),
                     "pantalon": (236, 236, 230), "altura": 0.68})
    elif isinstance(quien, dict):
        base.update({k: (tuple(v) if isinstance(v, list) else v) for k, v in quien.items()})
    if isinstance(base["piel"], str): base["piel"] = PIELES.get(base["piel"], PIELES["clara"])
    return base

def persona(spec, prota):
    st = estilo_personaje(spec.get("quien", "prota"), prota)
    sil = st["silueta"]
    BLK = (8, 8, 10)
    piel = BLK if sil else st["piel"]
    cam = BLK if sil else st["camiseta"]
    pan = BLK if sil else st["pantalon"]
    pelo = BLK if sil else st["pelo"]
    root = vacio((spec["pos"][0], spec["pos"][1], 0), name="persona")
    root.rotation_euler[2] = math.radians(spec.get("mira", 0))
    root.scale = (st["altura"],)*3
    J = {"root": root}
    if "z" in spec: root.location.z = spec["z"]; J["_z"] = spec["z"]
    hip = vacio((0, 0, 0.92), root, "cadera"); J["cadera"] = hip
    # piernas
    for s, nm in ((-1, "pd"), (1, "pi")):
        th = vacio((0.1*s, 0, 0), hip, nm); J[nm] = th
        cilindro((0, 0, -0.22), 0.078, 0.46, pan, parent=th)
        kn = vacio((0, 0, -0.45), th, nm+"_rod"); J[nm+"_rod"] = kn
        cilindro((0, 0, -0.22), 0.065, 0.46, piel if st["corto"] else pan, parent=kn)
        caja((0, -0.05, -0.47), (0.1, 0.2, 0.07), st["zapatos"] if not sil else BLK, parent=kn, bevel=0.02)
    # torso
    caja((0, 0, 0.05), (0.34, 0.2, 0.18), pan, parent=hip, bevel=0.05)
    torso = vacio((0, 0, 0.12), hip, "torso"); J["torso"] = torso
    caja((0, 0, 0.27), (0.42, 0.23, 0.52), cam, parent=torso, bevel=0.07)
    cilindro((0, 0, 0.58), 0.055, 0.12, piel, parent=torso)
    # brazos
    for s, nm in ((-1, "bd"), (1, "bi")):
        sh = vacio((0.25*s, 0, 0.47), torso, nm); J[nm] = sh
        esfera((0, 0, 0), 0.07, cam, parent=sh)
        cilindro((0, 0, -0.15), 0.058, 0.3, cam, parent=sh)
        el = vacio((0, 0, -0.3), sh, nm+"_codo"); J[nm+"_codo"] = el
        cilindro((0, 0, -0.13), 0.05, 0.27, piel, parent=el)
        esfera((0, 0, -0.29), 0.055, piel, scale=(0.9, 0.7, 1.2), parent=el)
    # cabeza
    head = vacio((0, 0, 0.66), torso, "cabeza"); J["cabeza"] = head
    head.scale = (1.18, 1.18, 1.18)
    esfera((0, 0, 0.12), 0.125, piel, scale=(0.92, 0.98, 1.12), parent=head)
    if sil:
        for s in (-1, 1):
            esfera((0.042*s, -0.112, 0.14), 0.018, (255, 255, 255), scale=(1.2, 0.5, 0.8), parent=head)
    else:
        for s in (-1, 1):
            esfera((0.042*s, -0.105, 0.14), 0.02, (250, 250, 250), scale=(1.15, 0.6, 0.85), parent=head)
            esfera((0.042*s, -0.117, 0.14), 0.011, st["ojos"], scale=(1, 0.5, 1), parent=head)
            caja((0.044*s, -0.112, 0.175), (0.035, 0.01, 0.008), tuple(int(c*0.6) for c in pelo) if st["peinado"] != "calvo" else (140, 120, 110), parent=head)
        esfera((0, -0.12, 0.1), 0.017, tuple(int(c*0.93) for c in piel), parent=head)
        boca = esfera((0, -0.112, 0.055), 0.022, (110, 50, 50), scale=(1.3, 0.4, 0.35), parent=head, name="boca")
        J["boca"] = boca
        # pelo
        p = st["peinado"]
        if p == "calvo":
            esfera((0, 0.01, 0.17), 0.118, pelo, scale=(0.97, 1.0, 0.55), parent=head)
        elif p in ("corto", "rizos", "flequillo"):
            esfera((0, 0.012, 0.165), 0.128, pelo, scale=(0.97, 1.0, 0.82), parent=head)
            if p == "flequillo": caja((0, -0.09, 0.22), (0.2, 0.06, 0.05), pelo, parent=head, bevel=0.02)
        elif p == "largo":
            esfera((0, 0.012, 0.165), 0.13, pelo, scale=(0.98, 1.0, 0.84), parent=head)
            caja((0, 0.06, 0.0), (0.27, 0.1, 0.38), pelo, parent=head, bevel=0.04)
    return J

def rot(ob, x=0, y=0, z=0):
    ob.rotation_euler = (math.radians(x), math.radians(y), math.radians(z))

def pose(J, nombre):
    if nombre == "sentado":
        rot(J["pd"], -90); rot(J["pi"], -90); rot(J["pd_rod"], 90); rot(J["pi_rod"], 90)
        rot(J["bd"], -25, 0, 0); rot(J["bi"], -25); rot(J["bd_codo"], -45); rot(J["bi_codo"], -45)
        J["root"].location.z += 0.0
        J["cadera"].location.z = 0.5
    elif nombre == "brazo_arriba":
        rot(J["bd"], 0, -165, 0); rot(J["bd_codo"], 0, 0, 0)
    elif nombre == "senala":
        rot(J["bd"], -85, 0, 0)
    elif nombre == "brazos_cruzados":
        rot(J["bd"], -25, 0, 0); rot(J["bi"], -25, 0, 0); rot(J["bd_codo"], -95, 0, -60); rot(J["bi_codo"], -95, 0, 60)
    elif nombre == "manos_cara":
        rot(J["bd"], -40, 0, 0); rot(J["bi"], -40, 0, 0); rot(J["bd_codo"], -125, 0, -25); rot(J["bi_codo"], -125, 0, 25)
    elif nombre == "tumbado":
        J["root"].rotation_euler[0] = math.radians(-90); J["root"].location.z = J.get("_z", 0.72)
    else:  # de_pie
        rot(J["bd"], 0, 8, 0); rot(J["bi"], 0, -8, 0)
    J["_base"] = {k: tuple(v.rotation_euler) for k, v in J.items() if hasattr(v, "rotation_euler")}
    J["_loc"] = tuple(J["root"].location)

def animar(J, spec, nf):
    acc = spec.get("accion", "quieto")
    base = J["_base"]; l0 = Vector(J["_loc"])
    hasta = spec.get("hasta")
    for f in range(1, nf+1):
        t = (f-1)/FPS; k = (f-1)/max(1, nf-1)
        e = 0.5-0.5*math.cos(math.pi*k)
        # respiración
        J["torso"].rotation_euler = (base["torso"][0]+0.015*math.sin(t*2.2), base["torso"][1], base["torso"][2])
        J["torso"].keyframe_insert("rotation_euler", frame=f)
        hb = J["cabeza"]
        hx, hy, hz = base["cabeza"]
        if acc == "habla":
            hx += 0.05*math.sin(t*5.0); hz += 0.04*math.sin(t*1.3)
        if acc == "girar":
            hz += math.radians(spec.get("giro", 70))*e
        if acc == "temblar":
            hz += 0.03*math.sin(t*37); hx += 0.02*math.sin(t*29)
        hb.rotation_euler = (hx, hy, hz); hb.keyframe_insert("rotation_euler", frame=f)
        if "boca" in J:
            b = J["boca"]
            open_ = (0.35+0.9*abs(math.sin(t*11))*(0.5+0.5*math.sin(t*3.1))) if acc == "habla" else 0.35
            b.scale = (1.3, 0.4, open_); b.keyframe_insert("scale", frame=f)
        if acc in ("andar", "acercarse") and hasta:
            p = l0.lerp(Vector((hasta[0], hasta[1], l0.z)), e if acc == "acercarse" else k)
            sw = math.sin(t*6.5)
            J["root"].location = (p.x, p.y, l0.z+0.02*abs(sw))
            J["root"].keyframe_insert("location", frame=f)
            for nm, sg in (("pd", 1), ("pi", -1)):
                J[nm].rotation_euler = (0.45*sw*sg, 0, 0); J[nm].keyframe_insert("rotation_euler", frame=f)
                J[nm+"_rod"].rotation_euler = (0.45*max(0, sw*sg), 0, 0); J[nm+"_rod"].keyframe_insert("rotation_euler", frame=f)
            for nm, sg in (("bd", -1), ("bi", 1)):
                bx, by, bz = base[nm]
                J[nm].rotation_euler = (bx+0.35*sw*sg, by, bz); J[nm].keyframe_insert("rotation_euler", frame=f)
        if spec.get("pose") == "brazo_arriba":
            bx, by, bz = base["bd"]
            J["bd"].rotation_euler = (bx+0.08*math.sin(t*2), by, bz); J["bd"].keyframe_insert("rotation_euler", frame=f)

# ---------------------------------------------------------------- escenarios
def set_piscina(props):
    plano((0, 8, 0), (14, 26), color=(230, 222, 205), tex="suelo_piscina", rep=(3, 5))
    for x in (-7, 7):
        caja((x, 8, 3), (0.4, 26, 6), tex="hormigon", rep=(0.2, 0.2))
    caja((0, 21, 3), (14.4, 0.4, 6), tex="hormigon", rep=(0.2, 0.2))
    for x in (-7.5, 7.5):
        caja((x, 8, 6.05), (1.2, 26, 0.12), color=(190, 182, 165))
    for y in (2, 10, 18): luz((0, y, 5.5), 300, (255, 245, 230), tipo="AREA", tam=(4, 4))
    return (95, 150, 230)

def set_habitacion(props):
    w, d, h = 5.0, 6.0, 2.7
    plano((0, 1.5, 0), (w, d), tex="madera", rep=(2.5, 3))
    plano((0, 1.5, h), (w, d), rot=(math.pi, 0, 0), color=(215, 210, 200))
    caja((-w/2, 1.5, h/2), (0.1, d, h), tex="papel", rep=(0.6, 0.6))
    caja((w/2, 1.5, h/2), (0.1, d, h), tex="papel", rep=(0.6, 0.6))
    caja((0, 1.5+d/2, h/2), (w, 0.1, h), tex="papel", rep=(0.6, 0.6))
    caja((0, 1.5-d/2, h/2), (w, 0.1, h), tex="papel", rep=(0.6, 0.6))
    caja((0, 1.5+d/2-0.06, 0.06), (w, 0.04, 0.12), color=(235, 230, 220))
    if not any((p if isinstance(p, str) else p.get("p")) == "lampara" for p in props):
        luz((0, 1.5, 2.45), 35, (255, 214, 170), radio=0.3)
    return (20, 22, 30)

def set_pasillo(props, L=22):
    w, h = 2.6, 2.6
    plano((0, L/2-2, 0), (w, L), tex="azulejo", rep=(1.5, 12))
    plano((0, L/2-2, h), (w, L), rot=(math.pi, 0, 0), color=(200, 205, 200))
    for s in (-1, 1):
        caja((s*w/2, L/2-2, h/2), (0.1, L, h), tex="papel", rep=(0.6, 0.6))
        caja((s*(w/2-0.06), L/2-2, 0.06), (0.04, L, 0.12), color=(90, 80, 70))
        for i, y in enumerate(range(1, int(L)-3, 4)):
            caja((s*(w/2-0.03), y, 1.0), (0.05, 0.95, 2.0), color=(110, 72, 48), bevel=0.01)
            esfera((s*(w/2-0.08), y-0.35, 1.0), 0.035, (200, 170, 80))
    for y in range(0, int(L)-2, 3):
        caja((0, y, h-0.03), (0.5, 1.2, 0.04), color=(255, 255, 245))
        if y % 6 == 0: luz((0, y, h-0.12), 32, (255, 226, 190), radio=0.35, sombra=y < 10)
    caja((0, L-2, h/2), (w, 0.1, h), tex="papel", rep=(0.6, 0.6))
    caja((0, -2, h/2), (w, 0.1, h), tex="papel", rep=(0.6, 0.6))
    caja((0, -1.96, 1.02), (0.95, 0.06, 2.04), (115, 78, 50), bevel=0.01)
    return (10, 10, 12)

def set_bunker(props):
    w, d, h = 4.0, 5.0, 2.4
    plano((0, 1.5, 0), (w, d), tex="hormigon", rep=(1.5, 2))
    plano((0, 1.5, h), (w, d), rot=(math.pi, 0, 0), tex="hormigon", rep=(1.5, 2))
    for s in (-1, 1): caja((s*w/2, 1.5, h/2), (0.15, d, h), tex="hormigon", rep=(0.4, 0.4))
    caja((0, 1.5+d/2, h/2), (w, 0.15, h), tex="hormigon", rep=(0.4, 0.4))
    caja((0, 1.5-d/2, h/2), (w, 0.15, h), tex="hormigon", rep=(0.4, 0.4))
    caja((0, 1.0, h-0.05), (0.3, 0.3, 0.05), color=(255, 230, 170))
    luz((0, 1.0, h-0.2), 45, (255, 220, 160), radio=0.2)
    return (10, 10, 12)

def set_calle(props):
    plano((0, 15, 0), (8, 60), tex="asfalto", rep=(2, 15))
    for s in (-1, 1):
        caja((s*5, 15, 0.08), (2, 60, 0.16), tex="acera", rep=(0.5, 0.5))
        for i in range(6):
            hh = 8+(i*37 % 5)*2
            caja((s*9, -5+i*10, hh/2), (6, 9.6, hh), tex="fachada", rep=(0.25, 0.25))
        for y in range(0, 50, 9):
            cilindro((s*4.3, y, 2.2), 0.06, 4.4, (40, 42, 46))
            caja((s*3.9, y, 4.4), (0.9, 0.25, 0.12), color=(255, 225, 150))
            if y < 30: luz((s*3.7, y, 4.2), 420, (255, 190, 120), radio=0.3, sombra=y < 20)
    for y in range(0, 50, 6):
        caja((0, y, 0.005), (0.15, 2.5, 0.01), color=(220, 220, 210))
    luz((0, 0, 30), 0.25, (150, 170, 255), tipo="SUN", rot=(50, 0, 30))
    return (12, 16, 30)

def set_bosque(props):
    plano((0, 20, 0), (60, 60), tex="hierba", rep=(15, 15))
    rng = random.Random(3)
    for _ in range(70):
        x = rng.uniform(-14, 14); y = rng.uniform(1, 40)
        if abs(x) < 2.8 and y < 16: continue
        hh = rng.uniform(6, 10)
        cilindro((x, y, hh/2), rng.uniform(0.15, 0.3), hh, (70, 56, 44), verts=10)
        cono((x, y, hh*0.75), rng.uniform(1.4, 2.2), hh*0.6, (30, 52, 34))
    luz((0, 0, 30), 0.6, (150, 170, 255), tipo="SUN", rot=(45, 0, 20))
    return (14, 18, 24)

def set_ascensor(props):
    """Cabina de ascensor 1.5 x 1.5 x 2.3. Puertas en y=-0.75 (delante), panel en la pared derecha (x=+0.75)."""
    w, d, h = 1.5, 1.5, 2.3
    plano((0, 0, 0), (w, d), color=(70, 66, 62), tex="asfalto", rep=(1, 1))
    caja((0, 0, h+0.02), (w, d, 0.04), color=(150, 150, 150))
    caja((0, 0, h-0.01), (0.9, 0.9, 0.02), color=(255, 250, 235))  # plafón de luz
    luz((0, 0, h-0.03), 16, (235, 240, 255), tipo="AREA", tam=(0.85, 0.85))
    for sx in (-1, 1): caja((sx*w/2, 0, h/2), (0.04, d, h), tex="metal_cepillado", rep=(1.2, 1.2))
    caja((0, d/2, h/2), (w, 0.04, h), tex="metal_cepillado", rep=(1.2, 1.2))
    caja((0, d/2-0.03, 1.0), (w-0.1, 0.02, 0.05), color=(90, 90, 95))  # pasamanos
    for sx in (-1, 1): caja((sx*0.55, -d/2, h/2), (0.4, 0.05, h), color=(150, 152, 156))
    caja((0, -d/2, 2.2), (w, 0.05, 0.2), color=(150, 152, 156))
    caja((0, -d/2+0.03, 2.2), (0.36, 0.02, 0.12), color=(12, 10, 10))  # pantalla del piso
    caja((w/2-0.025, -0.35, 1.25), (0.02, 0.3, 0.62), color=(120, 122, 128))  # panel
    plano((w/2-0.037, -0.35, 1.25), (0.28, 0.6), rot=(math.pi/2, 0, -math.pi/2), tex="panel_ascensor")
    for i in range(5): caja((w/2-0.03, 0.3, 1.9+i*0.03), (0.01, 0.18, 0.012), color=(40, 40, 44))  # altavoz
    return (8, 8, 10)

SETS = {"ascensor": set_ascensor, "piscina": set_piscina, "habitacion": set_habitacion, "pasillo": set_pasillo, "bunker": set_bunker,
        "calle": set_calle, "bosque": set_bosque}

def prop(nombre, spec):
    """Muebles y objetos. spec puede ser "cama" o {"p":"cama","pos":[x,y],"rot":grados}."""
    if isinstance(spec, str): spec = {"p": spec}
    pos = spec.get("pos"); r = math.radians(spec.get("rot", 0))
    root = vacio((0, 0, 0), name=nombre)
    defaults = {"cama": (1.2, 3.2), "ventana": (0, 4.45), "puerta": (2.45, 2.5), "armario": (-2.15, 3.5),
                "mesa": (0, 2.5), "silla": (0.8, 2.5), "lampara": (-1.6, 3.9), "trampilla": (0, 2.5),
                "escalera": (0, 2.9), "radio": (-1.4, 3.2), "monitores": (1.3, 3.6), "ascensor": (0, 19.9),
                "telefono": (-1.6, 3.9), "cuna": (-1.0, 3.3), "espejo": (-2.42, 2.0)}
    x, y = pos if pos else defaults.get(nombre, (0, 3))
    root.location = (x, y, 0); root.rotation_euler[2] = r
    P = root
    if nombre == "cama":
        caja((0, 0, 0.45), (1.5, 2.0, 0.18), (120, 85, 60), parent=P, bevel=0.03)
        caja((0, 0, 0.62), (1.45, 1.95, 0.16), (230, 230, 235), parent=P, bevel=0.06)
        caja((0, 0.15, 0.72), (1.49, 1.5, 0.08), spec.get("color", (70, 90, 150)), parent=P, bevel=0.03)
        caja((0, -0.78, 0.75), (0.9, 0.3, 0.13), (245, 245, 245), parent=P, bevel=0.05)
        caja((0, -1.0, 0.7), (1.5, 0.08, 1.1), (110, 75, 52), parent=P)
        for dx in (-0.68, 0.68):
            for dy in (-0.92, 0.92): caja((dx, dy, 0.18), (0.08, 0.08, 0.36), (100, 70, 48), parent=P)
        caja((0, 0, 0.02), (1.4, 1.9, 0.02), (6, 6, 8), parent=P)
        if spec.get("debajo"):  # algo escondido debajo: ojos y una mano
            for s_ in (-1, 1): esfera((-0.5, 0.2+0.06*s_, 0.16), 0.022, (255, 255, 255), parent=P)
            caja((-0.85, 0.5, 0.06), (0.5, 0.08, 0.06), (8, 8, 10), parent=P, bevel=0.02)
    elif nombre == "ventana":
        caja((0, 0, 1.5), (1.4, 0.06, 1.2), spec.get("vidrio", (14, 20, 36)), parent=P)
        for dx in (-0.72, 0, 0.72): caja((dx, -0.02, 1.5), (0.06, 0.08, 1.28), (235, 235, 230), parent=P)
        for dz in (0.88, 1.5, 2.12): caja((0, -0.02, dz), (1.5, 0.08, 0.06), (235, 235, 230), parent=P)
        if spec.get("ojos"):
            for s in (-1, 1): esfera((0.25+0.05*s, -0.05, 1.45), 0.018, (255, 255, 255), parent=P)
    elif nombre == "puerta":
        caja((0, 0, 1.02), (0.06, 0.95, 2.04), spec.get("color", (115, 78, 50)), parent=P, bevel=0.01)
        esfera((-0.06, -0.35, 1.0), 0.035, (210, 180, 90), parent=P)
    elif nombre == "armario":
        caja((0, 0, 1.0), (0.6, 1.4, 2.0), (95, 66, 45), parent=P, bevel=0.02)
        caja((0.31, 0, 1.0), (0.01, 0.02, 1.9), (30, 20, 15), parent=P)
    elif nombre == "mesa":
        caja((0, 0, 0.74), (1.4, 0.9, 0.05), (130, 90, 60), parent=P)
        for dx in (-0.6, 0.6):
            for dy in (-0.38, 0.38): caja((dx, dy, 0.37), (0.06, 0.06, 0.74), (100, 70, 48), parent=P)
    elif nombre == "silla":
        caja((0, 0, 0.45), (0.45, 0.45, 0.05), (110, 76, 52), parent=P)
        caja((0, 0.21, 0.72), (0.45, 0.04, 0.5), (110, 76, 52), parent=P)
        for dx in (-0.19, 0.19):
            for dy in (-0.19, 0.19): caja((dx, dy, 0.22), (0.04, 0.04, 0.45), (90, 62, 42), parent=P)
    elif nombre == "lampara":
        caja((0, 0, 0.3), (0.5, 0.4, 0.6), (120, 85, 60), parent=P)
        cilindro((0, 0, 0.75), 0.02, 0.3, (60, 60, 60), parent=P)
        cono((0, 0, 0.95), 0.15, 0.22, (250, 230, 180)).parent = P
        luz((0, 0, 0.85), 30, (255, 200, 140), radio=0.12, parent=P)
    elif nombre == "telefono":
        caja((0, 0, 0.62), (0.18, 0.1, 0.02), (20, 22, 28), parent=P)
        caja((0, 0, 0.63), (0.15, 0.08, 0.01), (150, 210, 255), parent=P)
    elif nombre == "trampilla":
        caja((0, 0, 2.38), (0.9, 0.9, 0.06), (70, 72, 70), parent=P)
        cilindro((0, 0, 2.33), 0.12, 0.04, (150, 60, 40), rot=(0, 0, 0), parent=P)
    elif nombre == "escalera":
        for s in (-1, 1): caja((0.25*s, 0, 1.2), (0.05, 0.05, 2.4), (150, 150, 155), parent=P)
        for z in np.arange(0.3, 2.4, 0.3): caja((0, 0, z), (0.5, 0.04, 0.04), (150, 150, 155), parent=P)
    elif nombre == "radio":
        caja((0, 0, 0.37), (0.8, 0.5, 0.74), (90, 80, 70), parent=P)
        caja((0, 0, 0.88), (0.5, 0.25, 0.28), (50, 52, 48), parent=P, bevel=0.02)
        caja((0, -0.13, 0.9), (0.3, 0.01, 0.1), (220, 170, 80), parent=P)
        cilindro((0.2, 0, 1.2), 0.008, 0.6, (160, 160, 160), parent=P)
    elif nombre == "monitores":
        caja((0, 0, 0.37), (1.0, 0.5, 0.74), (70, 70, 72), parent=P)
        for dx in (-0.26, 0.26):
            caja((dx, 0, 0.98), (0.48, 0.32, 0.4), (30, 32, 34), parent=P, bevel=0.02)
            caja((dx, -0.165, 0.98), (0.4, 0.01, 0.31), spec.get("pantalla", (90, 170, 110)), parent=P)
    elif nombre == "ascensor":
        caja((0, 0, 1.15), (1.6, 0.12, 2.3), (170, 172, 178), parent=P)
        caja((-0.4, -0.07, 1.05), (0.78, 0.03, 2.1), (200, 202, 208), parent=P)
        caja((0.4, -0.07, 1.05), (0.78, 0.03, 2.1), (200, 202, 208), parent=P)
        caja((0, -0.07, 2.25), (0.4, 0.03, 0.12), (230, 60, 50), parent=P)
    elif nombre == "cuna":
        caja((0, 0, 0.5), (0.7, 1.2, 0.05), (235, 235, 240), parent=P)
        for dx in np.linspace(-0.35, 0.35, 8):
            for dy in (-0.6, 0.6): caja((dx, dy, 0.7), (0.02, 0.02, 0.45), (240, 240, 240), parent=P)
    elif nombre == "puertas_ascensor":
        # dos hojas que se abren entre t0 y t1 (segundos)
        t0, t1 = spec.get("abrir", (None, None)) if isinstance(spec.get("abrir"), list) else (None, None)
        cerrar = spec.get("cerrar")
        for sx in (-1, 1):
            hoja = caja((sx*0.175, 0, 1.05), (0.35, 0.03, 2.1), (175, 178, 184), parent=P)
            hoja.location.x = sx*0.175
            if t0 is not None or cerrar:
                for f in range(1, NF+1):
                    t = (f-1)/FPS
                    k = 0.0
                    if t0 is not None: k = min(1, max(0, (t-t0)/max(0.01, t1-t0)))
                    if cerrar: k = 1-min(1, max(0, (t-cerrar[0])/max(0.01, cerrar[1]-cerrar[0])))
                    k = k*k*(3-2*k)
                    hoja.location.x = sx*(0.175+0.34*k)
                    hoja.keyframe_insert("location", frame=f)
            else:
                hoja.location.x = sx*(0.175+0.34*spec.get("abierta", 0))
    elif nombre == "tienda":
        # tienda de campaña tipo tipi; "luz_dentro": true la ilumina por dentro (linterna)
        c = cono((0, 0, 0.8), 1.25, 1.6, spec.get("color", (60, 95, 70))); c.parent = P
        ab = cono((0, -0.86, 0.3), 0.42, 0.6, (14, 14, 16)); ab.parent = P; ab.scale = (1, 0.35, 1)  # abertura
        if spec.get("luz_dentro"):
            luz((0, 0, 0.6), spec.get("energia", 25), (255, 225, 170), radio=0.2, parent=P)
    elif nombre == "hoguera":
        for k in range(5):
            a_ = k*math.pi/5
            cilindro((0, 0, 0.08), 0.05, 0.75, (75, 50, 32), rot=(math.pi/2, 0, a_), parent=P)
        for k in range(8):
            a_ = k*math.pi/4
            esfera((math.cos(a_)*0.45, math.sin(a_)*0.45, 0.06), 0.09, (95, 92, 88), parent=P)
        esfera((0, 0, 0.14), 0.16, (255, 120, 40), scale=(1, 1, 0.6), parent=P)
        luz((0, 0, 0.35), spec.get("energia", 60), (255, 130, 50), radio=0.3, parent=P)
    elif nombre == "trampilla_suelo":
        # trampilla metálica en el suelo (exterior del búnker); "abierta": true = hueco negro con luz cálida abajo
        caja((0, 0, 0.05), (1.3, 1.3, 0.1), (60, 62, 60), parent=P, bevel=0.02)
        if spec.get("abierta"):
            caja((0, 0, 0.101), (0.9, 0.9, 0.004), (6, 6, 8), parent=P)
            caja((0, 0.5, 0.55), (0.9, 0.06, 0.9), (75, 78, 75), parent=P)
            luz((0, 0, 0.05), spec.get("energia", 25), (255, 210, 150), radio=0.3, parent=P)
        else:
            caja((0, 0, 0.11), (0.9, 0.9, 0.03), (80, 82, 80), parent=P)
            cilindro((0, -0.3, 0.14), 0.1, 0.04, (150, 60, 40), parent=P)
    elif nombre == "felpudo":
        caja((0, 0, 0.01), (0.9, 0.55, 0.02), spec.get("color", (120, 70, 50)), parent=P)
    elif nombre == "planta":
        cilindro((0, 0, 0.2), 0.16, 0.4, (150, 90, 60), parent=P)
        for k in range(7):
            a_ = k*0.9
            cono((math.cos(a_)*0.08, math.sin(a_)*0.08, 0.55+0.05*(k % 3)), 0.07, 0.4, spec.get("hojas", (90, 80, 50))).parent = P
    elif nombre == "luz":
        # caja muy clara: fuente de luz (lámpara, puerta iluminada). Con halo en motor.py vía anclas.
        tam = spec.get("tam", (0.9, 0.05, 2.0))
        caja((0, 0, spec.get("z", tam[2]/2)), tam, spec.get("color", (255, 214, 150)), parent=P)
        luz((0, -0.4, spec.get("z", tam[2]/2)), spec.get("energia", 60), spec.get("color", (255, 214, 150)), radio=0.4, parent=P)
    elif nombre == "cartel":
        tam = spec.get("tam", (0.2, 0.15))
        pl = plano((0, 0, 0), tam, rot=(math.pi/2, 0, 0), tex=texto_textura(spec.get("texto", ""), spec.get("estilo_cartel", "nota")))
        pl.parent = P; pl.location = (0, 0, spec.get("z", 1.4))
    elif nombre == "farola":
        cilindro((0, 0, 2.4), 0.06, 4.8, (40, 42, 46), parent=P)
        caja((-0.35, 0, 4.8), (0.8, 0.22, 0.1), (60, 60, 64), parent=P)
        caja((-0.6, 0, 4.74), (0.32, 0.18, 0.03), (255, 226, 160), parent=P)
        if spec.get("encendida"):
            luz((-0.6, 0, 4.5), spec.get("energia", 300), (255, 200, 130), radio=0.3, parent=P)
    elif nombre == "coche":
        # turismo de 4,2 m a lo largo de Y, morro hacia -Y (hacia la cámara por defecto). "faros": true enciende los faros
        col = spec.get("color", (120, 30, 34))
        caja((0, 0, 0.55), (1.75, 4.2, 0.6), col, parent=P, bevel=0.12)
        caja((0, 0.25, 1.1), (1.55, 2.1, 0.55), col, parent=P, bevel=0.1)
        caja((0, -0.84, 1.08), (1.45, 0.04, 0.45), (18, 22, 30), parent=P)   # parabrisas
        caja((0, 1.32, 1.08), (1.45, 0.04, 0.42), (18, 22, 30), parent=P)    # luna trasera
        for sx in (-1, 1):
            caja((sx*0.785, 0.25, 1.1), (0.02, 1.9, 0.42), (18, 22, 30), parent=P)  # ventanillas
            for dy in (-1.35, 1.35):
                cilindro((sx*0.82, dy, 0.33), 0.33, 0.24, (18, 18, 20), rot=(0, math.pi/2, 0), parent=P, verts=20)
                cilindro((sx*0.84, dy, 0.33), 0.18, 0.22, (150, 150, 155), rot=(0, math.pi/2, 0), parent=P, verts=16)
            caja((sx*0.6, -2.1, 0.7), (0.38, 0.04, 0.14), (255, 245, 215) if spec.get("faros") else (200, 200, 190), parent=P)
            caja((sx*0.62, 2.1, 0.72), (0.32, 0.04, 0.12), (200, 30, 30), parent=P)
        if spec.get("faros"):
            for sx in (-1, 1):
                l_ = luz((sx*0.6, -2.3, 0.7), spec.get("energia", 400), (255, 240, 210), tipo="SPOT", radio=0.1, rot=(90, 0, 180), parent=P)
        if spec.get("luz_dentro"):
            luz((0, 0.1, 1.2), 6, (255, 220, 170), radio=0.15, parent=P)
    elif nombre == "portal":
        caja((0, 0, 1.3), (1.6, 0.12, 2.6), (60, 55, 50), parent=P)
        caja((0, -0.07, 1.15), (1.2, 0.02, 2.2), spec.get("color", (255, 214, 150)), parent=P)
        luz((0, -0.6, 1.6), 80, spec.get("color", (255, 214, 150)), radio=0.5, parent=P)
        for dx in (-0.3, 0.3): caja((dx, -0.09, 1.15), (0.04, 0.02, 2.2), (40, 40, 44), parent=P)
    elif nombre == "espejo":
        caja((0, 0, 1.4), (0.04, 0.8, 1.2), (180, 195, 205), parent=P)
    return root

# ---------------------------------------------------------------- cámara
def camara(spec, nf):
    c = spec.get("camara", {})
    d0 = Vector(c.get("desde", (0, -3, 1.6)))
    d1 = Vector(c.get("hasta", d0))
    m0 = Vector(c.get("hacia", (0, 3, 1.3)))
    m1 = Vector(c.get("mira_fin", m0))
    bpy.ops.object.camera_add(location=d0)
    cam = bpy.context.object
    cam.data.lens = c.get("lente", 26)
    cam.data.sensor_fit = "VERTICAL"; cam.data.sensor_height = 36
    cam.data.clip_end = 200
    tgt = vacio(m0, name="objetivo")
    tc = cam.constraints.new("TRACK_TO"); tc.target = tgt
    tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"
    temb = c.get("temblor", 0.012)
    for f in range(1, nf+1):
        k = (f-1)/max(1, nf-1); e = k*k*(3-2*k) if c.get("suave", True) else k
        t = (f-1)/FPS
        cam.location = d0.lerp(d1, e)+Vector((temb*math.sin(t*1.7), 0, temb*math.sin(t*2.3+1)))
        cam.keyframe_insert("location", frame=f)
        tgt.location = m0.lerp(m1, e)+Vector((temb*math.sin(t*1.1+2), 0, temb*0.7*math.sin(t*1.9)))
        tgt.keyframe_insert("location", frame=f)
    bpy.context.scene.camera = cam

# ---------------------------------------------------------------- render
def limpiar():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear(); humano._MAT.clear(); sencillo._MAT.clear()

MOTOR = os.environ.get("MOTOR3D", "eevee")
HUMANO_MATS = {"brillo", "ojo_s", "ojo", "piel", "camiseta", "pantalon", "zapatos", "labios", "ojo", "iris", "pupila", "ceja", "pelo", "chaqueta"}
MUESTRAS = int(os.environ.get("MUESTRAS3D", "3"))

def ajustes(fondo, nf, out, esc=None):
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y = W, H
    s.render.resolution_percentage = 100
    s.render.fps = FPS
    s.frame_start, s.frame_end = 1, nf
    s.frame_step = int(os.environ.get("PASO3D", "1"))
    s.render.image_settings.file_format = "PNG"
    s.render.filepath = os.path.join(out, "")
    # Reanudar: si un intento anterior murió (sin memoria), no repetir los fotogramas ya hechos.
    # Se borra el último PNG por si quedó a medio escribir.
    if os.path.isdir(out):
        ya = sorted(x for x in os.listdir(out) if x.endswith(".png"))
        if ya and len(ya) < nf:
            os.remove(os.path.join(out, ya[-1]))
    s.render.use_overwrite = False
    if MOTOR == "workbench":
        s.render.engine = "BLENDER_WORKBENCH"
        s.display.render_aa = "5"
        sh = s.display.shading
        sh.light = "STUDIO"; sh.color_type = "TEXTURE"
        sh.show_shadows = True; sh.shadow_intensity = 0.55
        sh.show_cavity = True; sh.cavity_type = "WORLD"
        sh.curvature_ridge_factor = 0.6; sh.curvature_valley_factor = 0.8
        sh.show_specular_highlight = False
        sh.background_type = "VIEWPORT"
        sh.background_color = [c/255 for c in fondo]
        s.display.light_direction = (0.45, -0.35, 0.82)
        s.display.shadow_shift = 0.05
        s.view_settings.view_transform = "Standard"
        return
    # EEVEE: luces de verdad, sombras suaves, ambiente nocturno
    s.render.engine = "BLENDER_EEVEE"
    ee = s.eevee
    ee.taa_render_samples = MUESTRAS
    for k, v in (("shadow_ray_count", int(os.environ.get("RAYOS3D", "1"))), ("shadow_step_count", int(os.environ.get("PASOS_SOMBRA", "6"))), ("use_raytracing", False),
                 ("use_shadows", True), ("shadow_resolution_scale", 0.75)):
        try: setattr(ee, k, v)
        except Exception: pass
    w = bpy.data.worlds.new("mundo"); s.world = w; w.use_nodes = True
    amb = (esc or {}).get("ambiente", 0.35)
    w.node_tree.nodes["Background"].inputs[0].default_value = (*[(c/255)*amb for c in fondo], 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    if (esc or {}).get("transform") == "Standard":
        s.view_settings.view_transform = "Standard"; s.view_settings.look = "None"
    s.view_settings.exposure = (esc or {}).get("exposicion", 0.0)
    for m in bpy.data.materials:
        if not m.use_nodes: m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if not bsdf: continue
        bsdf.inputs["Roughness"].default_value = 0.62
        if not bsdf.inputs["Base Color"].is_linked:
            bsdf.inputs["Base Color"].default_value = m.diffuse_color
            c = m.diffuse_color
            # colores casi blancos y cálidos = fuentes de luz (plafones, farolas, pantallas)
            if max(c[:3]) > 0.97 and sum(c[:3]) > 2.3 and m.name.split(".")[0] not in HUMANO_MATS:
                bsdf.inputs["Emission Color"].default_value = c
                bsdf.inputs["Emission Strength"].default_value = 2.5
    # objetos sin sombra que molesten: ninguno
    if not any(o.type == "LIGHT" for o in s.objects):
        luz((1.5, -1.0, 2.6), 60, (255, 225, 190), radio=0.5)
    if (esc or {}).get("toon"):
        toon(s, esc["toon"] if isinstance(esc["toon"], dict) else {})

def toon(s, cfg):
    """Acabado de dibujo (estilo ilustrado): color casi plano (emisión del propio color + un poco de luz)
    y contornos con Freestyle. cfg: plano (0..1, cuánto color plano), linea (grosor en px)."""
    k = cfg.get("plano", 0.55)
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        nt = m.node_tree; bsdf = nt.nodes.get("Principled BSDF")
        if not bsdf: continue
        if bsdf.inputs["Emission Strength"].default_value > 1.0: continue  # fuentes de luz
        bsdf.inputs["Roughness"].default_value = 1.0
        for nm in ("Specular IOR Level", "Specular"):
            if nm in bsdf.inputs: bsdf.inputs[nm].default_value = 0.0
        bc = bsdf.inputs["Base Color"]
        if bc.is_linked: nt.links.new(bc.links[0].from_socket, bsdf.inputs["Emission Color"])
        else: bsdf.inputs["Emission Color"].default_value = bc.default_value
        bsdf.inputs["Emission Strength"].default_value = k
    s.render.use_freestyle = True
    s.render.line_thickness_mode = "ABSOLUTE"; s.render.line_thickness = cfg.get("linea", 1.4)
    vl = s.view_layers[0]; vl.use_freestyle = True
    fs = vl.freestyle_settings
    ls = fs.linesets[0] if fs.linesets else fs.linesets.new("lineas")
    ls.select_by_visibility = True; ls.select_silhouette = True; ls.select_border = True
    ls.select_crease = True; fs.crease_angle = math.radians(cfg.get("pliegue", 120))
    if ls.linestyle is None: ls.linestyle = bpy.data.linestyles.new("trazo")
    ls.linestyle.color = [c/255 for c in cfg.get("color_linea", (40, 32, 30))]
    ls.linestyle.alpha = cfg.get("alfa_linea", 0.75)

def anclas(esc, nf, out):
    an = esc.get("anclas")
    if not an: return
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene; cam = sc.camera
    res = {k: [] for k in an}
    for f in range(1, nf+1):
        sc.frame_set(f)
        for k, pos in an.items():
            v = world_to_camera_view(sc, cam, Vector(pos))
            res[k].append([round(v.x, 4), round(1-v.y, 4), round(v.z, 3)])
    json.dump(res, open(os.path.join(out, "anclas.json"), "w"))

def toma(estilo, esc, nf, out):
    global NF
    NF = nf
    limpiar()
    os.makedirs(out, exist_ok=True)
    prota = estilo.get("protagonista", {})
    st = esc.get("set", "habitacion")
    fondo = SETS[st](esc.get("props", []), esc["largo"]) if st == "pasillo" and "largo" in esc else SETS[st](esc.get("props", []))
    if "fondo" in esc: fondo = esc["fondo"]
    if esc.get("sol"):  # luz de día extra (energía del sol)
        luz((0, 0, 30), esc["sol"], (255, 244, 225), tipo="SUN", rot=(48, 0, 35))
    for p in esc.get("props", []):
        prop(p if isinstance(p, str) else p["p"], p)
    for ps in esc.get("personajes", []):
        if (esc.get("muneco") or estilo.get("muneco")) == "sencillo":
            sencillo.personaje(ps, prota, nf, FPS, f"pj{len(bpy.data.objects)}")
        elif esc.get("munecos"):
            J = persona(ps, prota)
            pose(J, ps.get("pose", "de_pie"))
            animar(J, ps, nf)
        else:
            humano.personaje(ps, prota, nf, FPS, f"pj{len(bpy.data.objects)}")
    camara(esc, nf)
    ajustes(fondo, nf, out, esc)
    anclas(esc, nf, out)
    bpy.ops.render.render(animation=True)

if __name__ == "__main__":
    job = json.load(open(sys.argv[1]))
    for tk in job["tomas"]:
        toma(job["estilo"], tk["escena"], tk["frames"], tk["salida"])
        print("  toma 3D lista:", tk["salida"], tk["frames"], flush=True)
