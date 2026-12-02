"""Personajes 3D realistas (cuerpo humano de MakeHuman, CC0) para motor3d.py.

crear(spec, nombre) -> Humano  (malla con ropa pintada, ojos, pelo, esqueleto de 137 huesos con dedos y mandíbula)
Humano.pose(nombre) / Humano.animar(spec, nf, fps)

spec (además de lo de motor3d): sexo ("hombre"|"mujer"), edad ("nino"|"joven"|"adulto"|"anciano"),
peso (-1..1), musculo (0..1), raza ("caucasico"|"africano"|"asiatico"|mezcla), piel [r,g,b], pelo [r,g,b],
peinado (corto|largo|calvo|rizos|coleta), camiseta, pantalon, zapatos, manga ("larga"|"corta"),
pierna ("larga"|"corta"), vestido (true -> falda larga del color de la camiseta), ojos [r,g,b].
"""
import gzip, json, math, os
import numpy as np
import bpy
from mathutils import Vector, Quaternion, Matrix

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "humano")
_BASE = None
_RIG = None
_W = None
_TG = {}

def _base():
    global _BASE
    if _BASE is not None: return _BASE
    cache = os.path.join(DIR, "base_cache.npz")
    if os.path.exists(cache):
        z = np.load(cache, allow_pickle=True)
        _BASE = {k: z[k] for k in z.files}
        _BASE["groups"] = _BASE["groups"].item()
        return _BASE
    V, F, FG, groups = [], [], [], {}
    g = None
    for l in open(os.path.join(DIR, "base.obj")):
        if l.startswith("v "): V.append([float(x) for x in l.split()[1:4]])
        elif l.startswith("g "): g = l.split()[1]
        elif l.startswith("f "):
            idx = [int(p.split("/")[0])-1 for p in l.split()[1:]]
            if len(idx) == 3: idx.append(idx[2])
            F.append(idx[:4]); FG.append(g)
    names = sorted(set(FG))
    gid = {n: i for i, n in enumerate(names)}
    F = np.array(F, dtype=np.int32); FGi = np.array([gid[x] for x in FG], dtype=np.int32)
    for n in names:
        groups[n] = np.unique(F[FGi == gid[n]].ravel())
    _BASE = {"V": np.array(V, dtype=np.float64), "F": F, "FG": FGi, "names": np.array(names), "groups": groups}
    np.savez(cache, V=_BASE["V"], F=F, FG=FGi, names=_BASE["names"], groups=np.array(groups, dtype=object))
    return _BASE

def _target(name):
    if name in _TG: return _TG[name]
    p = os.path.join(DIR, "targets", name+".target.gz")
    idx, d = [], []
    if os.path.exists(p):
        for l in gzip.open(p, "rt"):
            if not l.strip() or l.startswith("#"): continue
            a = l.split(); idx.append(int(a[0])); d.append([float(x) for x in a[1:4]])
    _TG[name] = (np.array(idx, dtype=np.int64), np.array(d).reshape(-1, 3))
    return _TG[name]

def _rig():
    global _RIG, _W
    if _RIG is None:
        _RIG = json.load(open(os.path.join(DIR, "rig.default.json")))
        _W = json.load(open(os.path.join(DIR, "weights.default.json")))["weights"]
    return _RIG, _W

# ------------------------------------------------------------------ forma del cuerpo
EDADES = {"nino": {"child": 1.0}, "joven": {"young": 1.0}, "adulto": {"young": 0.75, "old": 0.25},
          "anciano": {"young": 0.15, "old": 0.85}}
RAZAS = {"caucasico": {"caucasian": 1.0}, "africano": {"african": 1.0}, "asiatico": {"asian": 1.0},
         "mezcla": {"caucasian": 0.5, "african": 0.25, "asian": 0.25}}

def forma(spec):
    b = _base()
    V = b["V"].copy()
    sexo = spec.get("sexo", "hombre")
    gw = {"male": 1.0, "female": 0.0} if sexo == "hombre" else {"male": 0.0, "female": 1.0}
    ages = EDADES.get(spec.get("edad", "joven"), EDADES["joven"])
    races = RAZAS.get(spec.get("raza", "caucasico"), RAZAS["caucasico"])
    peso = float(spec.get("peso", 0.0)); mus = float(spec.get("musculo", 0.3))
    for g, wg in gw.items():
        if wg <= 0: continue
        for a, wa in ages.items():
            for r, wr in races.items():
                idx, d = _target(f"{r}-{g}-{a}")
                if len(idx): V[idx] += d*wg*wa*wr
            if a == "young" or a in ("child", "old"):
                if peso > 0:
                    idx, d = _target(f"universal-{g}-{a}-averagemuscle-maxweight")
                    if len(idx): V[idx] += d*wg*wa*peso
                elif peso < 0:
                    idx, d = _target(f"universal-{g}-{a}-averagemuscle-minweight")
                    if len(idx): V[idx] += d*wg*wa*(-peso)
                if mus > 0:
                    idx, d = _target(f"universal-{g}-{a}-maxmuscle-averageweight")
                    if len(idx): V[idx] += d*wg*wa*mus
    # pecho discreto en mujeres (la ropa es una capa ajustada)
    if gw["female"] > 0:
        for a, wa in ages.items():
            if a in ("young", "old"):
                idx, d = _target(f"female-{a}-averagemuscle-averageweight-mincup-averagefirmness")
                if len(idx): V[idx] += d*wa*float(spec.get("pecho", 1.0))
    # a coordenadas de Blender (metros, z arriba, mirando a -Y)
    P = np.stack([V[:, 0], -V[:, 2], V[:, 1]], axis=1)*0.1
    ground = P[b["groups"]["joint-ground"]].mean(axis=0)
    P -= np.array([0, 0, ground[2]])
    P[:, 0] -= ground[0]; P[:, 1] -= ground[1]
    return P

# ------------------------------------------------------------------ materiales
_MAT = {}
def _mat(nombre, color):
    k = (nombre, tuple(color))
    if k in _MAT and _MAT[k].name in bpy.data.materials: return _MAT[k]
    m = bpy.data.materials.new(nombre)
    m.diffuse_color = (*[c/255 for c in color], 1)
    m.roughness = 0.7
    _MAT[k] = m
    return m

PIELES = {"clara": (236, 192, 160), "media": (200, 145, 108), "oscura": (120, 80, 56), "palida": (228, 210, 200),
          "morena": (176, 120, 86)}

SHIRT = ("spine", "clavicle", "shoulder01", "breast")
ARM_UP = ("upperarm",)
ARM_LO = ("lowerarm",)
LEG_UP = ("pelvis", "upperleg", "root")
LEG_LO = ("lowerleg",)
FOOT = ("foot", "toe")

def _dominante(W, n):
    best = np.full(n, -1.0); who = np.empty(n, dtype=object); who[:] = ""
    for bone, lst in W.items():
        if not lst: continue
        a = np.array(lst)
        i = a[:, 0].astype(int); w = a[:, 1]
        m = w > best[i]
        best[i[m]] = w[m]; who[i[m]] = bone
    return who

class Humano:
    pass

def crear(spec, nombre="humano", estilo=None):
    b = _base(); rig, W = _rig()
    st = dict(estilo or {})
    P = forma(st)
    n = len(P)
    F = b["F"]; FG = b["FG"]; names = list(b["names"])
    gi = {nm: i for i, nm in enumerate(names)}
    keep_groups = ["body", "helper-l-eye", "helper-r-eye"]
    vestido = st.get("vestido", False)
    if vestido: keep_groups.append("helper-skirt")
    mask = np.isin(FG, [gi[g] for g in keep_groups])
    faces = F[mask]; fgroups = FG[mask]
    # malla
    me = bpy.data.meshes.new(nombre)
    tri = [list(dict.fromkeys(f)) for f in faces.tolist()]
    me.from_pydata(P.tolist(), [], tri)
    me.update()
    ob = bpy.data.objects.new(nombre, me)
    bpy.context.collection.objects.link(ob)
    for p in me.polygons: p.use_smooth = True
    # quién manda en cada vértice
    who = _dominante(W, n)
    piel = st.get("piel", "clara")
    piel = PIELES.get(piel, PIELES["clara"]) if isinstance(piel, str) else tuple(piel)
    cam = tuple(st.get("camiseta", (60, 70, 110))); pan = tuple(st.get("pantalon", (45, 48, 60)))
    zap = tuple(st.get("zapatos", (30, 30, 34))); pelo = tuple(st.get("pelo", (50, 38, 30)))
    ojos = tuple(st.get("ojos", (70, 50, 35)))
    labio = tuple(int(c*0.82) for c in piel); labio = (min(255, labio[0]+18), labio[1], labio[2])
    mats = [_mat("piel", piel), _mat("camiseta", cam), _mat("pantalon", pan), _mat("zapatos", zap),
            _mat("labios", labio), _mat("ojo", (245, 245, 240)), _mat("iris", ojos), _mat("pupila", (8, 8, 8)),
            _mat("ceja", tuple(int(c*0.8) for c in pelo)), _mat("pelo", pelo)]
    for m in mats: me.materials.append(m)
    MI = {m.name.split(".")[0]: i for i, m in enumerate(me.materials)}
    def mid(nm): return MI[nm]
    manga = st.get("manga", "larga"); pierna = st.get("pierna", "larga")
    grp = b["groups"]
    eyeL = P[grp["helper-l-eye"]].mean(axis=0); eyeR = P[grp["helper-r-eye"]].mean(axis=0)
    mouth = P[grp["joint-mouth"]].mean(axis=0)
    head_top = P[grp["body"]][:, 2].max()
    eye_z = (eyeL[2]+eyeR[2])/2
    head_c = (eyeL+eyeR)/2+np.array([0, 0.075, 0.015])  # centro aproximado del cráneo
    cintura = float(P[grp["joint-pelvis"]].mean(axis=0)[2])+0.1
    mat_idx = np.zeros(len(faces), dtype=np.int32)
    cen = P[faces].mean(axis=1)
    _oris = [cen[k] for k, f in enumerate(faces) if names[fgroups[k]] == "body" and who[f[0]].startswith("oris") and cen[k][2] > eye_z-0.13]
    mouth_c = np.mean(_oris, axis=0) if _oris else mouth
    for k, f in enumerate(faces):
        g = names[fgroups[k]]
        c = cen[k]
        if g in ("helper-l-eye", "helper-r-eye"):
            e = eyeL if g == "helper-l-eye" else eyeR
            d = c-e; d /= (np.linalg.norm(d)+1e-9)
            ang = math.degrees(math.acos(max(-1, min(1, -d[1]))))
            mat_idx[k] = mid("pupila") if ang < 11 else (mid("iris") if ang < 24 else mid("ojo"))
            continue
        if g == "helper-skirt":
            mat_idx[k] = mid("camiseta"); continue
        bones = [who[i] for i in f]
        bn = max(set(bones), key=bones.count)
        m = mid("piel")
        if bn.startswith(SHIRT) and c[2] < eye_z-0.12: m = mid("camiseta")
        elif bn.startswith("neck") and c[2] < eye_z-0.17: m = mid("camiseta")
        elif bn.startswith(ARM_UP): m = mid("camiseta")
        elif bn.startswith(ARM_LO): m = mid("camiseta") if manga == "larga" else mid("piel")
        elif bn.startswith(LEG_UP): m = mid("pantalon")
        elif bn.startswith(LEG_LO): m = mid("pantalon") if pierna == "larga" else mid("piel")
        elif bn.startswith(FOOT): m = mid("zapatos")
        if m == mid("piel"):
            # labios
            dm = c-mouth_c
            if bn.startswith("oris") and abs(dm[2]) < 0.0085 and abs(dm[0]) < 0.024: m = mid("labios")
            # cejas
            for e in (eyeL, eyeR):
                de = c-e
                if 0.017 < de[2] < 0.024+0.004*(1-abs(de[0])/0.024) and abs(de[0]) < 0.024 and c[1] < e[1]:
                    m = mid("ceja")
            # pelo (casquete)
            peinado = st.get("peinado", "corto")
            if peinado != "calvo":
                r = c-head_c
                frente = r[1] < -0.04          # mitad delantera de la cabeza
                if frente and r[2] > 0.045+0.25*max(0, -r[1]-0.06): m = mid("pelo")
                elif not frente and r[2] > -0.035-0.3*max(0, r[1]) and abs(r[0]) < 0.1 and c[2] > eye_z-0.09: m = mid("pelo")
                elif r[2] > 0.03 and abs(r[0]) > 0.055 and r[1] > -0.06: m = mid("pelo")
        if m == mid("camiseta") and not bn.startswith(ARM_UP+ARM_LO) and c[2] < cintura: m = mid("pantalon")
        if vestido and m == mid("pantalon"): m = mid("camiseta")
        mat_idx[k] = m
    me.polygons.foreach_set("material_index", mat_idx)
    # pelo con volumen: copia de la zona de pelo, inflada
    peinado = st.get("peinado", "corto")
    hair_obj = None
    if peinado != "calvo":
        hf = faces[mat_idx == mid("pelo")]
        if len(hf):
            vi = np.unique(hf.ravel())
            remap = {v: i for i, v in enumerate(vi)}
            hv = P[vi].copy()
            # normales aproximadas: desde el centro de la cabeza
            dirs = hv-head_c; dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
            vol = {"corto": 0.006, "rizos": 0.016, "largo": 0.01, "coleta": 0.008}.get(peinado, 0.008)
            hv += dirs*vol
            hme = bpy.data.meshes.new(nombre+"_pelo")
            hme.from_pydata(hv.tolist(), [], [list(dict.fromkeys(remap[v] for v in f)) for f in hf.tolist()])
            hme.update()
            for p in hme.polygons: p.use_smooth = True
            hme.materials.append(_mat("pelo", pelo))
            hair_obj = bpy.data.objects.new(nombre+"_pelo", hme)
            bpy.context.collection.objects.link(hair_obj)
            hair_vi = vi
    # pelo largo: melena por detrás hasta los hombros
    if peinado in ("largo", "coleta"):
        L = 0.2 if peinado == "largo" else 0.11
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(head_c[0], head_c[1]+0.035, eye_z-0.02-L*0.55), segments=20, ring_count=12)
        mel = bpy.context.object; mel.name = nombre+"_melena"
        mel.scale = (0.088, 0.055, L)
        bpy.ops.object.shade_smooth()
        mel.data.materials.append(_mat("pelo", pelo))
    else:
        mel = None
    # ---------------- esqueleto
    arm = bpy.data.armatures.new(nombre+"_rig")
    ao = bpy.data.objects.new(nombre+"_rig", arm)
    bpy.context.collection.objects.link(ao)
    bpy.context.view_layer.objects.active = ao
    bpy.ops.object.mode_set(mode="EDIT")
    def pos(spec_):
        s = spec_["strategy"]
        if s == "CUBE": return P[grp[spec_["cube_name"]]].mean(axis=0)
        if s == "VERTEX": return P[spec_["vertex_index"]]
        if s == "MEAN": return P[spec_["vertex_indices"]].mean(axis=0)
        return np.array(spec_.get("default_position", (0, 0, 0)))
    ebs = {}
    for bn, bd in rig.items():
        eb = arm.edit_bones.new(bn)
        eb.head = Vector(pos(bd["head"])); eb.tail = Vector(pos(bd["tail"]))
        if (eb.tail-eb.head).length < 1e-4: eb.tail = eb.head+Vector((0, 0, 0.01))
        eb.roll = bd.get("roll", 0.0)
        ebs[bn] = eb
    for bn, bd in rig.items():
        par = bd.get("parent")
        if par and par in ebs:
            ebs[bn].parent = ebs[par]; ebs[bn].use_connect = bd.get("use_connect", False)
    bpy.ops.object.mode_set(mode="OBJECT")
    # pesos
    for bn, lst in W.items():
        if not lst or bn not in rig: continue
        vg = ob.vertex_groups.new(name=bn)
        a = np.array(lst)
        for i, w in zip(a[:, 0].astype(int).tolist(), a[:, 1].tolist()):
            vg.add([i], w, "REPLACE")
    md = ob.modifiers.new("rig", "ARMATURE"); md.object = ao
    ob.parent = ao
    # ropa con volumen: capa aparte (camiseta/pantalón) suavizada e hinchada
    ropa_m = (mid("camiseta"), mid("pantalon"))
    sel = np.isin(mat_idx, ropa_m)
    if sel.any():
        rf = faces[sel]
        rvi = np.unique(rf.ravel()); rmap = {v: i for i, v in enumerate(rvi)}
        RP = P[rvi].copy()
        # alisar el pecho (la tela no marca el cuerpo)
        pecho = (RP[:, 2] > eye_z-0.45) & (RP[:, 2] < eye_z-0.2) & (np.abs(RP[:, 0]) < 0.17) & (RP[:, 1] < head_c[1]-0.08)
        if pecho.any():
            nb = [set() for _ in rvi]
            for f in rf.tolist():
                ii = [rmap[v] for v in f]
                for x in ii:
                    nb[x].update(ii)
            pi = np.where(pecho)[0]
            # crecer la zona un par de anillos
            zona = set(pi.tolist())
            for _ in range(3):
                zona |= set(j for i in list(zona) for j in nb[i])
            zl = np.array(sorted(zona)); print_ = None
            Z = RP[zl]
            front = Z[:, 1] < head_c[1]-0.04
            idx = zl[front]; Zf = RP[idx]
            for _ in range(3):
                dxz = ((Zf[:, None, 0]-Zf[None, :, 0])**2+(Zf[:, None, 2]-Zf[None, :, 2])**2)
                w = np.exp(-dxz/(2*0.03**2))
                Zf[:, 1] = (w*Zf[None, :, 1]).sum(1)/w.sum(1)
            z = RP[idx, 2]
            fz = np.clip((z-(eye_z-0.48))/0.06, 0, 1)*np.clip(((eye_z-0.25)-z)/0.08, 0, 1)
            fx = np.clip((0.2-np.abs(RP[idx, 0]))/0.05, 0, 1)
            f = fz*fx
            RP[idx, 1] = RP[idx, 1]*(1-f)+Zf[:, 1]*f
        rme = bpy.data.meshes.new(nombre+"_ropa")
        rme.from_pydata(RP.tolist(), [], [list(dict.fromkeys(rmap[v] for v in f)) for f in rf.tolist()])
        rme.update()
        for p in rme.polygons: p.use_smooth = True
        rme.materials.append(me.materials[mid("camiseta")]); rme.materials.append(me.materials[mid("pantalon")])
        rme.polygons.foreach_set("material_index", (mat_idx[sel] == mid("pantalon")).astype(np.int32))
        ro = bpy.data.objects.new(nombre+"_ropa", rme)
        bpy.context.collection.objects.link(ro)
        rset = set(rvi.tolist())
        for bn, lst in W.items():
            if not lst or bn not in rig: continue
            a = np.array(lst); ii = a[:, 0].astype(int)
            m_ = np.isin(ii, rvi)
            if not m_.any(): continue
            vg = ro.vertex_groups.new(name=bn)
            for i, w in zip(ii[m_].tolist(), a[m_, 1].tolist()): vg.add([rmap[i]], w, "REPLACE")
        # quitar del cuerpo lo que tapa la ropa (si no, asoma a través de la tela)
        import bmesh
        bm = bmesh.new(); bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        borrar = [f for f in bm.faces if f.material_index in ropa_m]
        bmesh.ops.delete(bm, geom=borrar, context="FACES_ONLY")
        bm.to_mesh(me); bm.free(); me.update()
        m1 = ro.modifiers.new("rig", "ARMATURE"); m1.object = ao
        m3 = ro.modifiers.new("holgura", "DISPLACE"); m3.strength = st.get("holgura", 0.012); m3.direction = "NORMAL"
        ro.parent = ao
    if hair_obj:
        for bn, lst in W.items():
            if not lst or bn not in rig: continue
            a = np.array(lst); ii = a[:, 0].astype(int)
            sel = np.isin(ii, hair_vi)
            if not sel.any(): continue
            vg = hair_obj.vertex_groups.new(name=bn)
            rm = {v: k for k, v in enumerate(hair_vi)}
            for i, w in zip(ii[sel].tolist(), a[sel, 1].tolist()): vg.add([rm[i]], w, "REPLACE")
        md = hair_obj.modifiers.new("rig", "ARMATURE"); md.object = ao
        hair_obj.parent = ao
    if mel:
        vg = mel.vertex_groups.new(name="head"); vg.add(list(range(len(mel.data.vertices))), 1.0, "REPLACE")
        md = mel.modifiers.new("rig", "ARMATURE"); md.object = ao
        mel.parent = ao
    for pb in ao.pose.bones: pb.rotation_mode = "QUATERNION"
    if st.get("estilizado", True):
        # aspecto 3D estilizado (low-poly, caras planas), como @paralisisaldormir
        objs = [ob]+([hair_obj] if hair_obj else [])+([ro] if sel.any() else [])+([mel] if mel else [])
        for o_ in objs:
            for p in o_.data.polygons: p.use_smooth = False
            d_ = o_.modifiers.new("lowpoly", "DECIMATE"); d_.ratio = st.get("lowpoly", 0.25)
            if o_ is ob: d_.vertex_group_factor = 0.0
    h = Humano()
    h.rig = ao; h.mesh = ob; h.P = P; h.spec = spec
    h.hip_z = float(P[grp["joint-pelvis"]].mean(axis=0)[2])
    h.knee_z = float(P[grp["joint-l-knee"]].mean(axis=0)[2])
    return h

# ------------------------------------------------------------------ poses
def _upd(): bpy.context.view_layer.update()

def apuntar(h, bn, d):
    """Gira el hueso para que apunte en la dirección d (coordenadas del personaje)."""
    pb = h.rig.pose.bones[bn]
    _upd()
    M = pb.matrix.copy()
    y = M.to_3x3().col[1].normalized()
    q = y.rotation_difference(Vector(d).normalized())
    R = q.to_matrix().to_4x4()
    t = M.translation.copy()
    N = R @ Matrix.Translation(-t) @ M
    N = Matrix.Translation(t) @ N
    pb.matrix = N
    _upd()

def girar(h, bn, eje, grados):
    """Gira el hueso alrededor de un eje del personaje (x: lado, y: delante/detrás, z: arriba)."""
    pb = h.rig.pose.bones[bn]
    _upd()
    M = pb.matrix.copy(); t = M.translation.copy()
    R = Quaternion(Vector(eje), math.radians(grados)).to_matrix().to_4x4()
    pb.matrix = Matrix.Translation(t) @ R @ Matrix.Translation(-t) @ M
    _upd()

def _lado(s): return ".L" if s > 0 else ".R"

def _dedos(h, lado, curva):
    for f in range(1, 6):
        for j in (1, 2, 3):
            bn = f"finger{f}-{j}{lado}"
            if bn in h.rig.pose.bones:
                pb = h.rig.pose.bones[bn]
                pb.rotation_quaternion = Quaternion((1, 0, 0), math.radians(curva*(0.6 if f == 1 else 1.0)))
    _upd()

def reset(h):
    for pb in h.rig.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
    _upd()

def brazos_abajo(h):
    for s in (1, -1):
        L = _lado(s)
        apuntar(h, "upperarm01"+L, (0.17*s, 0.03, -1))
        apuntar(h, "lowerarm01"+L, (0.08*s, -0.12, -1))
        _dedos(h, L, 18)

POSES = {}
def pose(h, nombre, extra=None):
    reset(h)
    brazos_abajo(h)
    if nombre == "brazo_arriba":
        apuntar(h, "upperarm01.R", (-0.2, -0.05, 1)); apuntar(h, "lowerarm01.R", (-0.1, -0.15, 1))
        _dedos(h, ".R", 10)
    elif nombre == "senala":
        apuntar(h, "upperarm01.R", (-0.15, -1, 0.05)); apuntar(h, "lowerarm01.R", (-0.05, -1, 0.08))
        for f in (1, 3, 4, 5):
            for j in (1, 2, 3):
                bn = f"finger{f}-{j}.R"
                if bn in h.rig.pose.bones: h.rig.pose.bones[bn].rotation_quaternion = Quaternion((1, 0, 0), math.radians(75))
        h.rig.pose.bones["finger2-1.R"].rotation_quaternion = (1, 0, 0, 0)
        _upd()
    elif nombre == "brazos_cruzados":
        for s in (1, -1):
            L = _lado(s)
            apuntar(h, "upperarm01"+L, (0.12*s, -0.25, -1))
            apuntar(h, "lowerarm01"+L, (-1*s, -0.35, 0.12 if s > 0 else 0.05))
    elif nombre == "manos_cara":
        for s in (1, -1):
            L = _lado(s)
            apuntar(h, "upperarm01"+L, (0.25*s, -0.75, -0.55))
            apuntar(h, "lowerarm01"+L, (-0.35*s, -0.25, 1))
        girar(h, "head", (1, 0, 0), 12)
    elif nombre == "telefono":
        apuntar(h, "upperarm01.R", (-0.25, -0.35, -0.85)); apuntar(h, "lowerarm01.R", (0.35, -0.2, 1))
        _dedos(h, ".R", 50)
    elif nombre == "sentado":
        for s in (1, -1):
            L = _lado(s)
            apuntar(h, "upperleg01"+L, (0.06*s, -1, 0.02))
            apuntar(h, "lowerleg01"+L, (0.02*s, -0.08, -1))
            apuntar(h, "upperarm01"+L, (0.12*s, -0.35, -1))
            apuntar(h, "lowerarm01"+L, (0.02*s, -1, -0.25))
    if extra: extra(h)
    return {pb.name: pb.rotation_quaternion.copy() for pb in h.rig.pose.bones}

def aplicar(h, Q):
    for pb in h.rig.pose.bones:
        pb.rotation_quaternion = Q[pb.name]


# ------------------------------------------------------------------ animación
QUIEN = {
    "anciano": {"sexo": "hombre", "edad": "anciano", "pelo": (225, 225, 225), "peinado": "corto", "camiseta": (40, 55, 110),
                "pantalon": (120, 120, 128), "peso": 0.2},
    "nina": {"sexo": "mujer", "edad": "nino", "piel": "palida", "pelo": (25, 20, 18), "peinado": "largo",
             "camiseta": (236, 236, 230), "pantalon": (236, 236, 230), "vestido": True, "manga": "larga"},
    "sombra": {"sexo": "hombre", "edad": "joven", "piel": (10, 10, 12), "pelo": (10, 10, 12), "peinado": "calvo",
               "camiseta": (10, 10, 12), "pantalon": (10, 10, 12), "zapatos": (10, 10, 12), "ojos": (255, 255, 255),
               "peso": -0.5, "_alto": 1.12, "_sombra": True},
}

def estilo_de(quien, prota):
    if quien in ("prota", "doble"):
        pr = dict(prota)
        st = {"sexo": pr.get("sexo", "hombre"), "edad": pr.get("edad", "joven"), "piel": pr.get("piel", "clara"),
              "pelo": pr.get("pelo", (50, 38, 30)), "peinado": pr.get("peinado", "corto"),
              "camiseta": pr.get("camiseta", pr.get("jersey", (60, 70, 110))), "pantalon": pr.get("pantalon", (45, 48, 60)),
              "ojos": pr.get("ojos", (70, 50, 35))}
        for k in ("peso", "musculo", "raza", "manga", "pierna", "zapatos", "vestido"):
            if k in pr: st[k] = pr[k]
        return st
    if isinstance(quien, dict): return dict(quien)
    return dict(QUIEN.get(quien, QUIEN["anciano"]))

def _slerp(a, b, t): return a.slerp(b, t)

def personaje(spec, prota, nf, fps, nombre):
    st = estilo_de(spec.get("quien", "prota"), prota)
    h = crear(spec, nombre, st)
    if st.get("_sombra"):
        for m in h.mesh.data.materials:
            if m.name.split(".")[0] in ("ojo", "iris"): m.diffuse_color = (1, 1, 1, 1)
    po = spec.get("pose", "de_pie")
    acc = spec.get("accion", "quieto")
    Q0 = pose(h, po)
    Qjaw = pose(h, po, lambda h_: girar(h_, "jaw", (1, 0, 0), -11))["jaw"]
    giro = spec.get("giro", 70)
    Qturn = pose(h, po, lambda h_: (girar(h_, "neck02", (0, 0, 1), giro*0.35), girar(h_, "head", (0, 0, 1), giro*0.65))) if acc == "girar" else None
    if acc in ("andar", "acercarse"):
        def paso(s):
            def f(h_):
                for sg, L in ((1, ".L"), (-1, ".R")):
                    k = s*sg
                    apuntar(h_, "upperleg01"+L, (0.05*sg, -0.42*k, -1))
                    apuntar(h_, "lowerleg01"+L, (0.03*sg, -0.42*k+(0.35 if k < 0 else 0.05), -1))
                    apuntar(h_, "upperarm01"+L, (0.15*sg, 0.3*k, -1))
                    apuntar(h_, "lowerarm01"+L, (0.08*sg, 0.3*k-0.25, -1))
            return f
        QA = pose(h, po, paso(1)); QB = pose(h, po, paso(-1))
    aplicar(h, Q0)
    ao = h.rig
    alto = st.get("_alto", 1.0)
    ao.scale = (alto,)*3
    x, y = spec["pos"]
    z0 = spec.get("z", 0.0)
    if po == "sentado": z0 += 0.52-h.hip_z*alto
    if po == "tumbado":
        ao.rotation_euler = (math.radians(-90), 0, math.radians(spec.get("mira", 0)))
        z0 = spec.get("z", 0.72)
    else:
        ao.rotation_euler = (0, 0, math.radians(spec.get("mira", 0)))
    ao.location = (x, y, z0)
    hasta = spec.get("hasta")
    animados = ["head", "neck02", "spine03", "jaw"]
    if acc in ("andar", "acercarse"):
        animados = list(Q0.keys())
    pbs = {n: ao.pose.bones[n] for n in animados}
    from mathutils import Vector as V3
    l0 = V3((x, y, z0))
    for f in range(1, nf+1):
        t = (f-1)/fps; k = (f-1)/max(1, nf-1); e = 0.5-0.5*math.cos(math.pi*k)
        if acc in ("andar", "acercarse"):
            sw = 0.5+0.5*math.sin(t*6.5)
            for n, pb in pbs.items():
                pb.rotation_quaternion = _slerp(QA[n], QB[n], sw)
            if hasta:
                p = l0.lerp(V3((hasta[0], hasta[1], z0)), e if acc == "acercarse" else k)
                ao.location = (p.x, p.y, z0+0.015*abs(math.sin(t*6.5)))
                ao.keyframe_insert("location", frame=f)
        else:
            for n, pb in pbs.items(): pb.rotation_quaternion = Q0[n]
        # cabeza y respiración
        hq = pbs["head"].rotation_quaternion.copy()
        if Qturn is not None:
            hq = _slerp(Q0["head"], Qturn["head"], e)
            pbs["neck02"].rotation_quaternion = _slerp(Q0["neck02"], Qturn["neck02"], e)
        dx = 0.02*math.sin(t*1.3); dz = 0.015*math.sin(t*0.9)
        if acc == "habla": dx += 0.03*math.sin(t*4.5)
        if acc == "temblar": dx += 0.02*math.sin(t*37); dz += 0.02*math.sin(t*29)
        pbs["head"].rotation_quaternion = hq @ Quaternion((1, 0, 0), dx) @ Quaternion((0, 0, 1), dz)
        pbs["spine03"].rotation_quaternion = Q0["spine03"] @ Quaternion((1, 0, 0), 0.012*math.sin(t*2.2))
        if acc == "habla":
            op = max(0.0, math.sin(t*11))*(0.5+0.5*math.sin(t*3.1))
            pbs["jaw"].rotation_quaternion = _slerp(Q0["jaw"], Qjaw, op)
        for n, pb in pbs.items(): pb.keyframe_insert("rotation_quaternion", frame=f)
    return h
