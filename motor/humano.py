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
        cuello_z = eye_z-0.175-0.035*min(1.0, max(0.0, (eyeL[1]+0.035-c[1])/0.04))
        if bn.startswith(SHIRT+("neck",)) and c[2] < cuello_z: m = mid("camiseta")
        elif bn.startswith(SHIRT+("neck",)): m = mid("piel")
        elif bn.startswith(ARM_UP): m = mid("camiseta")
        elif bn.startswith(ARM_LO): m = mid("camiseta") if manga == "larga" else mid("piel")
        elif bn.startswith(LEG_UP): m = mid("pantalon")
        elif bn.startswith(LEG_LO): m = mid("pantalon") if pierna == "larga" else mid("piel")
        elif bn.startswith(FOOT): m = mid("zapatos")
        if m == mid("piel"):
            # labios
            dm = c-mouth_c
            if bn.startswith("oris") and abs(dm[2]) < 0.0085 and abs(dm[0]) < 0.024: m = mid("labios")
        if m == mid("camiseta") and not bn.startswith(ARM_UP+ARM_LO) and c[2] < cintura: m = mid("pantalon")
        if vestido and m == mid("pantalon"): m = mid("camiseta")
        mat_idx[k] = m
    me.polygons.foreach_set("material_index", mat_idx)
    peinado = st.get("peinado", "corto")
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
    import scipy.sparse as sp, bmesh
    borde_glob = set()
    def capa(sufijo, sel, mats_, sub, iters, holg, grosor, borrar=True, extra_sel=None, corte=None):
        """Capa con volumen (ropa, zapatos, pelo): copia de las caras, alisada (Taubin) e inflada."""
        rf = faces[sel]
        if not len(rf): return None
        rvi = np.unique(rf.ravel()); rmap = np.full(n, -1, dtype=np.int64); rmap[rvi] = np.arange(len(rvi))
        RP = P[rvi].copy(); tf = rmap[rf]
        e = np.concatenate([tf[:, [0, 1]], tf[:, [1, 2]], tf[:, [2, 3]], tf[:, [3, 0]]])
        e = e[e[:, 0] != e[:, 1]]
        A = sp.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(rvi),)*2).tocsr()
        A = ((A+A.T) > 0).astype(float)
        deg = np.asarray(A.sum(1)).ravel(); deg[deg == 0] = 1
        for _ in range(iters):
            for lam in (0.5, -0.53):
                RP = RP+lam*((A@RP)/deg[:, None]-RP)
        bv = np.zeros(len(rvi), bool)
        # bordes (cuello, puños, cintura): alisar la línea del borde para que no salga en dientes de sierra
        cnt = {}
        for a_, b_ in map(tuple, np.sort(e, axis=1).tolist()):
            cnt[(a_, b_)] = cnt.get((a_, b_), 0)+1
        bd = [k for k, v in cnt.items() if v == 1]
        if bd:
            be = np.array(bd)
            B = sp.coo_matrix((np.ones(len(be)), (be[:, 0], be[:, 1])), shape=(len(rvi),)*2).tocsr()
            B = ((B+B.T) > 0).astype(float); bdeg = np.asarray(B.sum(1)).ravel()
            bv = bdeg > 0; bdeg[~bv] = 1
            borde_glob.update(rvi[bv].tolist())
            for _ in range(30):
                nb = (B@RP)/bdeg[:, None]
                RP[bv] = 0.5*RP[bv]+0.5*nb[bv]
            for _ in range(3):
                for lam in (0.5, -0.53):
                    RP[~bv] = RP[~bv]+lam*((A@RP)/deg[:, None]-RP)[~bv]
        rme = bpy.data.meshes.new(nombre+sufijo)
        rme.from_pydata(RP.tolist(), [], [list(dict.fromkeys(r)) for r in tf.tolist()])
        rme.update()
        if holg:
            nrm = np.array([v.normal[:] for v in rme.vertices])
            off = holg(RP) if callable(holg) else np.full(len(RP), holg)
            RP = RP+nrm*off[:, None]
            rme.vertices.foreach_set("co", RP.ravel())
            rme.update()
            holg = 0
        for p_ in rme.polygons: p_.use_smooth = True
        for m_ in mats_: rme.materials.append(m_)
        rme.polygons.foreach_set("material_index", np.asarray(sub, dtype=np.int32))
        ro = bpy.data.objects.new(nombre+sufijo, rme)
        bpy.context.collection.objects.link(ro)
        for bn, lst in W.items():
            if not lst or bn not in rig: continue
            a = np.array(lst); ii = a[:, 0].astype(int)
            m_ = rmap[ii] >= 0
            if not m_.any(): continue
            vg = ro.vertex_groups.new(name=bn)
            for i, w in zip(rmap[ii[m_]].tolist(), a[m_, 1].tolist()): vg.add([i], w, "REPLACE")
        if corte:
            # cortes rectos (bajo de la camiseta / de la chaqueta) en la pose de reposo
            bm = bmesh.new(); bm.from_mesh(rme)
            for z_, modo in corte:
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], plane_co=(0, 0, z_), plane_no=(0, 0, 1))
                bm.faces.ensure_lookup_table()
                if modo == "material":
                    for f_ in bm.faces:
                        c_ = f_.calc_center_median()
                        if abs(c_.x) < 0.25: f_.material_index = 1 if c_.z < z_ else 0
                elif modo == "abrir":
                    for sx in (1, -1):
                        bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], plane_co=(sx*0.05, 0, 0), plane_no=(1, 0, 0))
                    bm.faces.ensure_lookup_table()
                    fuera = [f_ for f_ in bm.faces if abs(f_.calc_center_median().x) < 0.05 and f_.calc_center_median().y < eyeL[1]+0.03
                             and f_.calc_center_median().z > z_]
                    bmesh.ops.delete(bm, geom=fuera, context="FACES")
                else:
                    fuera = [f_ for f_ in bm.faces if f_.calc_center_median().z < z_ and abs(f_.calc_center_median().x) < 0.25]
                    bmesh.ops.delete(bm, geom=fuera, context="FACES")
            bm.to_mesh(rme); bm.free(); rme.update()
        m1 = ro.modifiers.new("rig", "ARMATURE"); m1.object = ao
        if holg:
            m3 = ro.modifiers.new("holgura", "DISPLACE"); m3.strength = holg; m3.direction = "NORMAL"
        if grosor:
            m4 = ro.modifiers.new("grosor", "SOLIDIFY"); m4.thickness = grosor; m4.offset = -1
        ro.parent = ao
        return ro
    pelo_m = _mat("pelo", pelo)
    # pelo: casquete alisado e inflado (antes de borrar nada, los índices de 'faces' coinciden con la malla)
    hair_obj = None
    if peinado != "calvo":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=tuple(head_c), segments=64, ring_count=40)
        hair_obj = bpy.context.object; hair_obj.name = nombre+"_pelo"
        sw = hair_obj.modifiers.new("sw", "SHRINKWRAP"); sw.target = ob; sw.wrap_method = "NEAREST_SURFACEPOINT"
        hoff = {"corto": 0.012, "rizos": 0.026, "largo": 0.014, "coleta": 0.011}.get(peinado, 0.012)
        sw.offset = hoff
        bpy.ops.object.modifier_apply(modifier="sw")
        hv = np.array([v.co[:] for v in hair_obj.data.vertices])+np.array(head_c)
        r = hv-np.array(head_c)
        # línea del pelo: alta en la frente, baja en la nuca, por encima de las orejas
        y = r[:, 1]
        hl = np.interp(y, [-0.12, -0.07, -0.02, 0.05, 0.12], [0.04, 0.03, -0.01, -0.06, -0.085])
        lado = np.abs(r[:, 0]) > 0.055
        hl = np.where(lado & (y > -0.06) & (y < 0.03), np.maximum(hl, -0.025), hl)
        if peinado in ("largo",):
            hl = np.where(y > -0.04, hl-0.05, hl)
        borrar_v = r[:, 2] < hl
        bm = bmesh.new(); bm.from_mesh(hair_obj.data); bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in np.where(borrar_v)[0].tolist()], context="VERTS")
        # alisar la línea del pelo (el borde), para que no salga en dientes de sierra
        bm.verts.ensure_lookup_table()
        bvs = [v for v in bm.verts if v.is_boundary]
        for _ in range(25):
            nuevo = {}
            for v in bvs:
                nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
                if len(nb) == 2: nuevo[v] = (v.co*0.4+nb[0].co*0.3+nb[1].co*0.3)
            for v, c_ in nuevo.items(): v.co = c_
        # el borde se pega a la piel (si no, flota y hace sombra en la frente)
        anillo1 = set(e.other_vert(v) for v in bvs for e in v.link_edges) - set(bvs)
        for v in bvs: v.co = v.co-v.co.normalized()*(hoff*0.85)
        for v in anillo1: v.co = v.co-v.co.normalized()*(hoff*0.4)
        bm.to_mesh(hair_obj.data); bm.free()
        # volumen arriba y alisado
        for v in hair_obj.data.vertices:
            rz = v.co.z
            if rz > 0.03: v.co.z += (rz-0.03)*0.18
        sm = hair_obj.modifiers.new("sm", "SMOOTH"); sm.factor = 0.8; sm.iterations = 6
        bpy.ops.object.modifier_apply(modifier="sm")
        bpy.ops.object.shade_smooth()
        hair_obj.data.materials.append(pelo_m)
        so = hair_obj.modifiers.new("grosor", "SOLIDIFY"); so.thickness = 0.01; so.offset = -1
        hair_obj.modifiers.move(0, 0) if False else None
        vg = hair_obj.vertex_groups.new(name="head"); vg.add(list(range(len(hair_obj.data.vertices))), 1.0, "REPLACE")
        md = hair_obj.modifiers.new("rig", "ARMATURE"); md.object = ao
        bpy.ops.object.modifier_move_to_index(modifier="rig", index=0)
        hair_obj.parent = ao
        hair_obj.matrix_parent_inverse = ao.matrix_world.inverted()
    # ropa (camiseta + pantalón en una sola pieza) y zapatos, y se borra del cuerpo lo que tapan
    ropa_m = (mid("camiseta"), mid("pantalon"))
    sel_ropa = np.isin(mat_idx, ropa_m)
    sel_zap = mat_idx == mid("zapatos")
    ro = capa("_ropa", sel_ropa, [me.materials[mid("camiseta")], me.materials[mid("pantalon")]],
              (mat_idx[sel_ropa] == mid("pantalon")).astype(int), 60, lambda R: st.get("holgura", 0.018)+0.012*np.clip((eye_z-0.3-R[:, 2])/0.25, 0, 1)*np.clip((R[:, 2]-cintura+0.12)/0.1, 0, 1)*(np.abs(R[:, 0]) < 0.2), 0.008, borrar=False,
              corte=[(cintura-0.06, "material")])
    zo = capa("_zapatos", sel_zap, [me.materials[mid("zapatos")]], np.zeros(sel_zap.sum()), 14, 0.016, 0.0, borrar=False)
    # chaqueta abierta por delante (opcional)
    if st.get("chaqueta"):
        tors = (mat_idx == mid("camiseta")) | ((mat_idx == mid("pantalon")) & (cen[:, 2] > cintura-0.2))
        sel_ch = tors
        capa("_chaqueta", sel_ch, [_mat("chaqueta", tuple(st["chaqueta"]))], np.zeros(sel_ch.sum()), 10,
             st.get("holgura", 0.018)+0.009, 0.01, borrar=False, corte=[(cintura-0.11, "borrar"), (cintura-0.2, "abrir")])
    quitar = sel_ropa | sel_zap
    # no borrar la piel junto a los bordes de la ropa (si no, se ven huecos)
    cerca = np.zeros(n, bool); cerca[list(borde_glob)] = True
    adj = {}
    for f in faces.tolist():
        for v in f: adj.setdefault(v, set()).update(f)
    for _ in range(3):
        idx_ = np.where(cerca)[0]
        for v in idx_.tolist(): cerca[list(adj.get(v, ()))] = True
    quitar &= ~cerca[faces].any(axis=1)
    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.where(quitar)[0].tolist()], context="FACES_ONLY")
    bm.to_mesh(me); bm.free(); me.update()
    # pelo largo: melena por detrás hasta los hombros
    if peinado in ("largo", "coleta"):
        L = 0.2 if peinado == "largo" else 0.11
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(head_c[0], head_c[1]+0.035, eye_z-0.02-L*0.55), segments=20, ring_count=12)
        mel = bpy.context.object; mel.name = nombre+"_melena"
        mel.scale = (0.088, 0.055, L)
        bpy.ops.object.shade_smooth()
        mel.data.materials.append(pelo_m)
        vg = mel.vertex_groups.new(name="head"); vg.add(list(range(len(mel.data.vertices))), 1.0, "REPLACE")
        md = mel.modifiers.new("rig", "ARMATURE"); md.object = ao
        mel.parent = ao
    # cejas: dos trazos con volumen
    ceja_m = _mat("ceja", tuple(int(c*0.7) for c in pelo) if peinado != "calvo" else (150, 130, 120))
    for e_ in (eyeL, eyeR):
        sg = 1 if e_[0] > 0 else -1
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(e_[0]+0.002*sg, e_[1]-0.016, e_[2]+0.022), segments=12, ring_count=6)
        cj = bpy.context.object; cj.name = nombre+"_ceja"
        cj.scale = (0.02, 0.005, 0.0038); cj.rotation_euler = (0, math.radians(-8*sg), 0)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        bpy.ops.object.shade_smooth()
        cj.data.materials.append(ceja_m)
        vg = cj.vertex_groups.new(name="head"); vg.add(list(range(len(cj.data.vertices))), 1.0, "REPLACE")
        md = cj.modifiers.new("rig", "ARMATURE"); md.object = ao
        cj.parent = ao
    for pb in ao.pose.bones: pb.rotation_mode = "QUATERNION"
    # proporciones algo estilizadas (cabeza y manos un poco más grandes, como en la referencia)
    ao.pose.bones["head"].scale = (1.07, 1.07, 1.07)
    for L_ in (".L", ".R"):
        if "wrist"+L_ in ao.pose.bones: ao.pose.bones["wrist"+L_].scale = (1.08, 1.08, 1.08)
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
        apuntar(h, "upperarm01"+L, (0.1*s, 0.04, -1))
        apuntar(h, "lowerarm01"+L, (0.02*s, -0.2, -1))
        girar(h, "lowerarm01"+L, (0, 0, 1), -25*s)
        _dedos(h, L, 28)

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
    elif nombre == "manos_delante":  # plano en primera persona: te miras las manos
        for s in (1, -1):
            L = _lado(s)
            apuntar(h, "upperarm01"+L, (0.02*s, -0.8, -0.6))
            apuntar(h, "lowerarm01"+L, (-0.3*s, -1, 0.4))
            girar(h, "lowerarm01"+L, (0, 1, 0), 70*s)
            _dedos(h, L, 6)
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
        for k in ("peso", "musculo", "raza", "manga", "pierna", "zapatos", "vestido", "chaqueta", "holgura"):
            if k in pr: st[k] = pr[k]
        return st
    if isinstance(quien, dict): return dict(quien)
    return dict(QUIEN.get(quien, QUIEN["anciano"]))

def _slerp(a, b, t): return a.slerp(b, t)

def _ruido(t, seed, f=1.0):
    """Ruido suave (suma de senos desfasados) en [-1, 1]."""
    r = 0.0
    for k, (a_, w_) in enumerate(((0.55, 0.37), (0.3, 0.83), (0.15, 1.71))):
        r += a_*math.sin(t*w_*f*2*math.pi/1.0+seed*(k+1.3)+k)
    return r

def _ciclo(h, po, fase, amp=1.0, atras=False):
    """Pose del ciclo de andar/correr en la fase dada (radianes)."""
    def f(h_):
        girar(h_, "spine03", (0, 0, 1), 6*amp*math.sin(fase))
        if amp > 1.2: girar(h_, "spine03", (1, 0, 0), -10)
        for sg, L, off in ((1, ".L", 0.0), (-1, ".R", math.pi)):
            ph = fase+off
            sw = math.sin(ph)                      # >0: pierna adelantada
            fl = max(0.0, math.cos(ph))            # >0: la pierna avanza (se dobla la rodilla)
            if atras: sw, fl = -sw, max(0.0, -math.cos(ph))
            girar(h_, "upperleg01"+L, (1, 0, 0), -26*amp*sw-12*amp*fl)
            girar(h_, "lowerleg01"+L, (1, 0, 0), 8+40*amp*fl)
            girar(h_, "foot"+L, (1, 0, 0), -8*amp*sw)
            girar(h_, "upperarm01"+L, (1, 0, 0), 20*amp*sw)
            girar(h_, "lowerarm01"+L, (1, 0, 0), -12-14*amp*max(0, -sw) if amp < 1.2 else -70)
    return pose(h, po, f)

def personaje(spec, prota, nf, fps, nombre):
    st = estilo_de(spec.get("quien", "prota"), prota)
    h = crear(spec, nombre, st)
    if st.get("_sombra"):
        for m in h.mesh.data.materials:
            if m.name.split(".")[0] in ("ojo", "iris"): m.diffuse_color = (1, 1, 1, 1)
    if spec.get("sin_cabeza"):  # plano en primera persona: la cámara va donde estaría la cabeza
        for bn in ("head", "neck02"):
            if bn in h.rig.pose.bones: h.rig.pose.bones[bn].scale = (0.001,)*3
    po = spec.get("pose", "de_pie")
    acc = spec.get("accion", "quieto")
    seed = (sum(map(ord, nombre)) % 97)*0.37
    Q0 = pose(h, po)
    Qjaw = pose(h, po, lambda h_: girar(h_, "jaw", (1, 0, 0), -11))["jaw"]
    QB = pose(h, po, lambda h_: [girar(h_, b_, (1, 0, 0), 32) for b_ in ("orbicularis03.L", "orbicularis03.R") if b_ in h_.rig.pose.bones])
    giro = spec.get("giro", 70)
    Qturn = pose(h, po, lambda h_: (girar(h_, "neck02", (0, 0, 1), giro*0.35), girar(h_, "head", (0, 0, 1), giro*0.65))) if acc == "girar" else None
    andando = acc in ("andar", "acercarse", "correr", "retroceder")
    NC = 8
    if andando:
        amp = 1.45 if acc == "correr" else 1.0
        CIC = [_ciclo(h, po, 2*math.pi*i/NC, amp, atras=(acc == "retroceder")) for i in range(NC)]
    Qsusto = pose(h, po, lambda h_: (girar(h_, "spine03", (1, 0, 0), 10), girar(h_, "head", (1, 0, 0), 8),
                                     [apuntar(h_, "upperarm01"+L, (0.35*s_, -0.8, -0.35)) for s_, L in ((1, ".L"), (-1, ".R"))],
                                     [apuntar(h_, "lowerarm01"+L, (0.05*s_, -0.45, 1)) for s_, L in ((1, ".L"), (-1, ".R"))],
                                     _dedos(h_, ".L", 5), _dedos(h_, ".R", 5))) if acc == "asustarse" else None
    if acc == "pulsar":
        Qpul = pose(h, po, lambda h_: (apuntar(h_, "upperarm01.R", (-0.25, -1, -0.15)), apuntar(h_, "lowerarm01.R", (0.05, -1, 0.1)),
                                       [h_.rig.pose.bones[f"finger{f_}-{j}.R"].__setattr__("rotation_quaternion", Quaternion((1, 0, 0), math.radians(80)))
                                        for f_ in (1, 3, 4, 5) for j in (1, 2, 3) if f"finger{f_}-{j}.R" in h_.rig.pose.bones], _upd()))
        Qpul2 = pose(h, po, lambda h_: (apuntar(h_, "upperarm01.R", (-0.25, -1, -0.45)), apuntar(h_, "lowerarm01.R", (0.05, -1, -0.1))))
    aplicar(h, Q0)
    ao = h.rig
    alto = st.get("_alto", 1.0)
    ao.scale = (alto,)*3
    x, y = spec["pos"]
    z0 = spec.get("z", 0.0)
    if po == "sentado": z0 += 0.52-h.hip_z*alto
    rz = math.radians(spec.get("mira", 0))
    hasta = spec.get("hasta")
    if andando and hasta and spec.get("mira") is None:
        d = (hasta[0]-x, hasta[1]-y)
        rz = math.atan2(d[0], -d[1]) + (math.pi if acc == "retroceder" else 0)
    if po == "tumbado":
        ao.rotation_euler = (math.radians(-90), 0, rz)
        z0 = spec.get("z", 0.72)
    else:
        ao.rotation_euler = (0, 0, rz)
    ao.location = (x, y, z0)
    pbs = {n: ao.pose.bones[n] for n in Q0}
    from mathutils import Vector as V3
    l0 = V3((x, y, z0))
    vel = 2*math.pi*(1.0 if acc != "correr" else 1.5)  # pasos por segundo (ciclo completo = 2 pasos)
    parpadeos = []
    tb = 0.6+(seed % 1.5)
    while tb < nf/fps+1:
        parpadeos.append(tb); tb += 2.2+2.5*abs(math.sin(tb*7.3+seed))
    t_ev = spec.get("en", 0.25)*(nf/fps) if acc in ("asustarse",) else 0
    QL = {}
    for f in range(1, nf+1):
        t = (f-1)/fps; k = (f-1)/max(1, nf-1); e = 0.5-0.5*math.cos(math.pi*k)
        if andando:
            fase = (t*vel) % (2*math.pi)
            i = int(fase/(2*math.pi)*NC); u = fase/(2*math.pi)*NC-i
            A_, B_ = CIC[i % NC], CIC[(i+1) % NC]
            cur = {n: _slerp(A_[n], B_[n], u) for n in Q0}
            if hasta:
                p = l0.lerp(V3((hasta[0], hasta[1], z0)), e if acc in ("acercarse",) else k)
                ao.location = (p.x, p.y, z0+0.018*(1.4 if acc == "correr" else 1)*abs(math.sin(fase)))
            ao.keyframe_insert("location", frame=f)
        else:
            cur = {n: Q0[n].copy() for n in Q0}
            # cambio de peso y balanceo suave del cuerpo
            if po not in ("tumbado", "sentado"):
                ao.location = (x+0.012*_ruido(t, seed, 0.25), y+0.006*_ruido(t, seed+3, 0.2), z0)
                ao.keyframe_insert("location", frame=f)
        if Qturn is not None:
            for n in ("head", "neck02"): cur[n] = _slerp(Q0[n], Qturn[n], e)
        if Qsusto is not None:
            w = min(1.0, max(0.0, (t-t_ev)/0.25)); w = w*w*(3-2*w)
            for n in Q0: cur[n] = _slerp(cur[n], Qsusto[n], w)
        if acc == "pulsar":
            ph = 0.5-0.5*math.cos(min(1.0, t/0.6)*math.pi)
            tap = max(0.0, math.sin(t*7.0))**3 if t > 0.6 else 0.0
            for n in Q0:
                cur[n] = _slerp(_slerp(Q0[n], Qpul2[n], ph), Qpul[n], tap*ph)
        if po == "brazo_arriba":  # saluda con la mano
            cur["lowerarm01.R"] = cur["lowerarm01.R"] @ Quaternion((0, 0, 1), 0.38*math.sin(t*5.5))
        # respiración, hombros y brazos vivos
        resp = math.sin(t*2*math.pi/3.6+seed)
        if "spine03" in cur: cur["spine03"] = cur["spine03"] @ Quaternion((1, 0, 0), 0.018*resp)
        if "spine05" in cur: cur["spine05"] = cur["spine05"] @ Quaternion((0, 0, 1), 0.02*_ruido(t, seed+5, 0.15))
        for L_, sg in ((".L", 1), (".R", -1)):
            if "clavicle"+L_ in cur: cur["clavicle"+L_] = cur["clavicle"+L_] @ Quaternion((1, 0, 0), 0.025*resp)
            if not andando and acc not in ("pulsar", "asustarse") and po in ("de_pie",):
                cur["upperarm01"+L_] = cur["upperarm01"+L_] @ Quaternion((1, 0, 0), 0.035*_ruido(t, seed+7*sg, 0.18))
                cur["lowerarm01"+L_] = cur["lowerarm01"+L_] @ Quaternion((1, 0, 0), 0.05*_ruido(t, seed+11*sg, 0.22))
        # cabeza: mira alrededor con pequeños giros (más nervioso si 'mirar' o 'temblar')
        yaw = 0.07*_ruido(t, seed+1, 0.17); pit = 0.04*_ruido(t, seed+2, 0.21)
        if acc == "mirar":
            yaw += 0.75*math.sin(t*1.6+seed)*abs(math.sin(t*0.7+seed))
            pit += 0.12*math.sin(t*0.9)
        if acc == "habla": pit += 0.03*math.sin(t*4.5)
        if acc == "temblar":
            yaw += 0.02*math.sin(t*37); pit += 0.02*math.sin(t*29)
            for n in ("spine03", "upperarm01.L", "upperarm01.R"):
                cur[n] = cur[n] @ Quaternion((1, 0, 0), 0.012*math.sin(t*41+len(n)))
        cur["head"] = cur["head"] @ Quaternion((0, 1, 0), yaw) @ Quaternion((1, 0, 0), pit)
        cur["neck02"] = cur["neck02"] @ Quaternion((0, 1, 0), yaw*0.5)
        # boca
        if acc == "habla":
            op = max(0.0, math.sin(t*11))*(0.5+0.5*math.sin(t*3.1))
            cur["jaw"] = _slerp(cur["jaw"], Qjaw, op)
        # parpadeo
        bl = 0.0
        for tb in parpadeos:
            if abs(t-tb) < 0.12: bl = max(bl, 1-abs(t-tb)/0.12)
        if bl > 0:
            for n in ("orbicularis03.L", "orbicularis03.R"):
                if n in cur: cur[n] = _slerp(cur[n], QB[n], bl)
        for n, q in cur.items():
            if QL.get(n) is not None and QL[n] == q and f not in (1, nf): continue
            pbs[n].rotation_quaternion = q
            pbs[n].keyframe_insert("rotation_quaternion", frame=f)
            QL[n] = q
    return h
