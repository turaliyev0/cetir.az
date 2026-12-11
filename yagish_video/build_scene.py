"""Yağışlı küçə — bloklu (Minecraft tərzi) personajlar, EEVEE.
İstifadə:
  Blender -b -P build_scene.py -- test   # bir neçə test kadrı
  Blender -b -P build_scene.py -- full   # bütün video (PNG kadrlar)
"""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector

OUT = os.path.dirname(os.path.abspath(__file__))
MODE = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "test"
random.seed(7)

# ---------------- reset ----------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
col = scene.collection
FPS, F_END = 24, 288

# ---------------- helpers ----------------
_mats = {}
def mat(name, color, rough=0.6, metal=0.0, emit=None, estr=0.0, alpha=1.0):
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = estr
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    _mats[name] = m
    return m

def box_mesh(name, sx, sy, sz, off=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx + off[0], v.co.y * sy + off[1], v.co.z * sz + off[2]))
    bm.to_mesh(me); bm.free()
    return me

def box(name, size, loc, m, parent=None, off=(0, 0, 0)):
    o = bpy.data.objects.new(name, box_mesh(name, *size, off))
    o.location = loc
    o.data.materials.append(m)
    col.objects.link(o)
    if parent:
        o.parent = parent
    return o

def box_mm(name, x0, x1, y0, y1, z0, z1, m):
    return box(name, (x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), m)

def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    o.location = loc
    col.objects.link(o)
    if parent:
        o.parent = parent
    return o

def point_light(name, loc, power, color, radius=0.2):
    d = bpy.data.lights.new(name, "POINT")
    d.energy, d.color, d.shadow_soft_size = power, color, radius
    o = bpy.data.objects.new(name, d); o.location = loc; col.objects.link(o)
    return o

# ---------------- materials ----------------
M = dict(
    sand=mat("Daş_qum", (0.40, 0.31, 0.21), 0.3),          # Bakı daşı
    sand_dark=mat("Daş_tünd", (0.45, 0.35, 0.24), 0.5),
    blue_bld=mat("Bina_boz", (0.38, 0.40, 0.42), 0.4),
    red_bld=mat("Bina_kərpic", (0.40, 0.17, 0.11), 0.45),
    win_lit=mat("Pəncərə_işıq", (0.9, 0.7, 0.4), 0.2, emit=(1.0, 0.68, 0.35), estr=2.0),
    win_dark=mat("Pəncərə_tünd", (0.01, 0.015, 0.025), 0.05),
    shop=mat("Vitrin", (0.9, 0.7, 0.4), 0.1, emit=(1.0, 0.62, 0.30), estr=2.5),
    sign=mat("Lövhə", (0.1, 0.9, 0.6), 0.3, emit=(0.2, 1.0, 0.7), estr=8.0),
    lobby=mat("Foye", (0.9, 0.75, 0.55), 0.5, emit=(1.0, 0.75, 0.45), estr=1.5),
    wood=mat("Qapı", (0.18, 0.08, 0.04), 0.35),
    metal=mat("Metal", (0.03, 0.03, 0.035), 0.3, metal=0.8),
    lamp=mat("Fənər", (1, 0.6, 0.3), 0.3, emit=(1.0, 0.55, 0.25), estr=30.0),
    walk=mat("Səki", (0.16, 0.16, 0.17), 0.12),
    curb=mat("Bordür", (0.35, 0.35, 0.36), 0.2),
    line=mat("Xətt", (0.7, 0.7, 0.65), 0.15),
    rain=mat("Yağış", (0.8, 0.85, 1.0), 0.1, emit=(0.75, 0.82, 1.0), estr=2.0, alpha=0.4),
    flag_b=mat("Bayraq_mavi", (0.0, 0.45, 0.75), 0.6),
    flag_r=mat("Bayraq_qırmızı", (0.8, 0.08, 0.12), 0.6),
    flag_g=mat("Bayraq_yaşıl", (0.0, 0.55, 0.25), 0.6),
)

# wet road with puddles
road_m = bpy.data.materials.new("Asfalt_yaş"); road_m.use_nodes = True
nt = road_m.node_tree; bs = nt.nodes["Principled BSDF"]
noise = nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 0.35
noise.inputs["Detail"].default_value = 4
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.45; ramp.color_ramp.elements[0].color = (0.02, 0.02, 0.02, 1)
ramp.color_ramp.elements[1].position = 0.55; ramp.color_ramp.elements[1].color = (0.35, 0.35, 0.35, 1)
nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], bs.inputs["Roughness"])
bs.inputs["Base Color"].default_value = (0.025, 0.025, 0.028, 1)

# ---------------- street ----------------
road = box_mm("Yol", -40, 40, -16, -0.1, -0.05, 0.0, road_m)
walk = box_mm("Səki", -40, 40, 0.0, 4.0, 0.0, 0.15, M["walk"])
curb = box_mm("Bordür", -40, 40, -0.15, 0.05, 0.0, 0.17, M["curb"])
for i in range(-12, 13):
    box_mm(f"Xətt_{i}", i * 3.5, i * 3.5 + 1.8, -6.1, -5.95, 0.0, 0.006, M["line"])

def windows(prefix, x0, x1, floors, y=3.96, lit=0.45, step=2.2):
    n = int((x1 - x0 - 0.8) // step)
    start = (x0 + x1) / 2 - (n - 1) * step / 2
    for fi, z in enumerate(floors):
        for i in range(n):
            x = start + i * step
            m = M["win_lit"] if random.random() < lit else M["win_dark"]
            box(f"{prefix}_p{fi}_{i}", (1.0, 0.12, 1.6), (x, y, z), m)
            box(f"{prefix}_ta{fi}_{i}", (0.6, 0.12, 0.25), (x, y, z + 0.92), m)          # bloklu tağ
            box(f"{prefix}_çə{fi}_{i}", (1.3, 0.12, 0.2), (x, y - 0.02, z + 1.15), M["sand_dark"])
            box(f"{prefix}_də{fi}_{i}", (1.3, 0.3, 0.1), (x, y - 0.1, z - 0.85), M["sand_dark"])

# main building (Bakı daşı)
box_mm("Bina_üst", -9, 9, 4, 12, 3.6, 15, M["sand"])
box_mm("Divar_sol", -9, -1.8, 4, 4.4, 0.15, 3.6, M["sand"])
box_mm("Divar_sağ", -0.6, 9, 4, 4.4, 0.15, 3.6, M["sand"])
box_mm("Qapı_üstü", -1.8, -0.6, 4, 4.4, 2.6, 3.6, M["sand"])
box_mm("Bina_arxa", -9, 9, 7, 12, 0.15, 3.6, M["sand"])
box_mm("Foye_sol", -3.2, -3.0, 4.4, 7, 0.15, 3.6, M["lobby"])
box_mm("Foye_sağ", 0.6, 0.8, 4.4, 7, 0.15, 3.6, M["lobby"])
box_mm("Foye_arxa", -3.2, 0.8, 6.8, 7.0, 0.15, 3.6, M["lobby"])
box_mm("Foye_döşəmə", -3.2, 0.8, 4.0, 7, 0.0, 0.16, M["walk"])
box_mm("Foye_tavan", -3.2, 0.8, 4.4, 7, 3.0, 3.1, M["lobby"])
point_light("Foye_işıq", (-1.2, 5.6, 2.6), 250, (1.0, 0.72, 0.45), 0.5)
for z in (3.6, 6.6, 9.6, 12.6):
    box_mm(f"Karniz_{z}", -9.15, 9.15, 3.75, 4.0, z - 0.08, z + 0.08, M["sand_dark"])
box_mm("Karniz_üst", -9.3, 9.3, 3.6, 4.0, 14.8, 15.2, M["sand_dark"])
windows("B", -9, 9, [5.0, 8.0, 11.0, 13.6], lit=0.5)
# door canopy, door
box_mm("Qapı_çətiri", -2.3, -0.1, 3.1, 4.0, 2.75, 2.85, M["metal"])
door_pivot = empty("Qapı_mentəşə", (-1.8, 4.2, 0.15))
box("Qapı", (1.2, 0.08, 2.45), (0, 0, 0), M["wood"], door_pivot, off=(0.6, 0, 1.225))
box("Qapı_dəstək", (0.06, 0.12, 0.25), (1.05, -0.08, 1.1), M["metal"], door_pivot)
# shop window + sign "ÇAYXANA"
box_mm("Vitrin", 1.3, 4.9, 3.94, 4.0, 0.7, 2.6, M["shop"])
box_mm("Vitrin_çərçivə", 1.2, 5.0, 3.9, 4.0, 0.6, 0.7, M["sand_dark"])
box_mm("Lövhə_fon", 1.2, 5.0, 3.85, 4.0, 2.8, 3.4, M["metal"])
cu = bpy.data.curves.new("Lövhə_yazı", "FONT"); cu.body = "ÇAYXANA"
cu.size = 0.45; cu.align_x = "CENTER"; cu.extrude = 0.02
txt = bpy.data.objects.new("Lövhə_yazı", cu); txt.location = (3.1, 3.82, 2.93)
txt.rotation_euler = (math.radians(90), 0, 0); txt.data.materials.append(M["sign"]); col.objects.link(txt)
# Azərbaycan bayrağı
box_mm("Bayraq_dirək", 6.0, 6.06, 3.6, 3.66, 3.4, 5.0, M["metal"])
for i, k in enumerate(("flag_g", "flag_r", "flag_b")):
    box_mm(f"Bayraq_{k}", 6.06, 7.3, 3.62, 3.64, 4.25 + i * 0.25, 4.5 + i * 0.25, M[k])

# neighbours
box_mm("Qonşu_sol", -21, -9, 4.2, 12, 0.15, 12, M["blue_bld"])
windows("L", -21, -9, [1.8, 5.0, 8.0], lit=0.35)
box_mm("Qonşu_sağ", 9, 21, 4.2, 12, 0.15, 18, M["red_bld"])
windows("R", 9, 21, [1.8, 5.0, 8.0, 11.0, 14.0], lit=0.4)

# street lamps
for i, x in enumerate((-5.5, 7.0)):
    box_mm(f"Fənər_dirək_{i}", x - 0.07, x + 0.07, 0.35, 0.49, 0.15, 4.5, M["metal"])
    box_mm(f"Fənər_qol_{i}", x - 0.05, x + 0.05, -0.4, 0.45, 4.4, 4.5, M["metal"])
    box_mm(f"Fənər_baş_{i}", x - 0.2, x + 0.2, -0.6, -0.25, 4.25, 4.4, M["lamp"])
    point_light(f"Fənər_işıq_{i}", (x, -0.42, 4.1), 350, (1.0, 0.62, 0.32), 0.25)

# ---------------- characters ----------------
def make_char(name, p, skin, hair, coat, pants, shoes, female):
    root = empty(name, (0, 0, 0.15))
    parts = {}
    body = box(f"{name}_bədən", (8 * p, 4 * p, 12 * p), (0, 0, 18 * p), coat, root)
    for side, sx in (("sol", 1), ("sağ", -1)):
        leg = box(f"{name}_ayaq_{side}", (4 * p, 4 * p, 12 * p), (sx * 2 * p, 0, 12 * p), pants, root, off=(0, 0, -6 * p))
        box(f"{name}_ayaqqabı_{side}", (4.2 * p, 4.6 * p, 2 * p), (0, -0.3 * p, -11 * p), shoes, leg)
        arm = box(f"{name}_qol_{side}", (4 * p, 4 * p, 12 * p), (sx * 6 * p, 0, 23 * p), coat, root, off=(0, 0, -5 * p))
        box(f"{name}_əl_{side}", (4.1 * p, 4.1 * p, 2.5 * p), (0, 0, -9.9 * p), skin, arm)
        parts["leg_" + side] = leg; parts["arm_" + side] = arm
    head = box(f"{name}_baş", (8 * p, 8 * p, 8 * p), (0, 0, 24 * p), skin, root, off=(0, 0, 4 * p))
    parts["head"] = head
    white = mat("Göz_ağ", (0.9, 0.9, 0.88), 0.3)
    iris = mat("Göz_qəhvəyi", (0.12, 0.06, 0.03), 0.2)
    for sx in (1, -1):
        box(f"{name}_göz_{sx}", (2 * p, 0.3 * p, 1 * p), (sx * 2 * p, -4.05 * p, 4 * p), white, head)
        box(f"{name}_bəbək_{sx}", (1 * p, 0.4 * p, 1 * p), (sx * 1.5 * p, -4.1 * p, 4 * p), iris, head)
        box(f"{name}_qaş_{sx}", (2.2 * p, 0.4 * p, 0.6 * p), (sx * 2 * p, -4.1 * p, 5.3 * p), hair, head)
    box(f"{name}_saç_üst", (8.4 * p, 8.4 * p, 1.8 * p), (0, 0, 7.4 * p), hair, head)
    box(f"{name}_saç_arxa", (8.4 * p, 1 * p, 5 * p), (0, 3.8 * p, 5.5 * p), hair, head)
    if female:
        box(f"{name}_saç_uzun", (8.8 * p, 1.6 * p, 15 * p), (0, 4.4 * p, 0.5 * p), hair, head)
        for sx in (1, -1):
            box(f"{name}_saç_yan_{sx}", (1 * p, 7 * p, 9 * p), (sx * 4.3 * p, 0.6 * p, 3.6 * p), hair, head)
        box(f"{name}_kəkil", (8.4 * p, 0.6 * p, 1.4 * p), (0, -4.1 * p, 6.6 * p), hair, head)
        box(f"{name}_dodaq", (2 * p, 0.3 * p, 0.6 * p), (0, -4.05 * p, 1.8 * p), mat("Dodaq", (0.6, 0.1, 0.12), 0.4), head)
        scarf = mat("Kəlağayı", (0.85, 0.80, 0.70), 0.7)
        box(f"{name}_şərf", (8.6 * p, 4.6 * p, 1.8 * p), (0, 0, 23.4 * p), scarf, root)
        box(f"{name}_şərf_naxış", (8.7 * p, 4.7 * p, 0.5 * p), (0, 0, 23.4 * p), mat("Naxış", (0.6, 0.08, 0.1), 0.7), root)
    else:
        box(f"{name}_bığ", (4 * p, 0.4 * p, 0.9 * p), (0, -4.1 * p, 2.3 * p), hair, head)
        for sx in (1, -1):
            box(f"{name}_saç_yan_{sx}", (0.5 * p, 5 * p, 2.5 * p), (sx * 4.1 * p, 1.2 * p, 5.6 * p), hair, head)
        box(f"{name}_yaxa", (8.6 * p, 4.6 * p, 1.2 * p), (0, 0, 23.6 * p), mat("Yaxa", (0.55, 0.52, 0.48), 0.6), root)
        box(f"{name}_saat", (4.3 * p, 4.3 * p, 0.8 * p), (0, 0, -8 * p), mat("Saat", (0.8, 0.7, 0.3), 0.2, 0.9), parts["arm_sağ"])
    return root, parts

skin = mat("Dəri", (0.55, 0.36, 0.24), 0.5)
hair = mat("Saç", (0.03, 0.02, 0.015), 0.4)
man, MP = make_char("Kişi", 0.05625, skin, hair,
                    mat("Palto_kişi", (0.07, 0.08, 0.10), 0.35), mat("Şalvar", (0.05, 0.05, 0.06), 0.5),
                    mat("Ayaqqabı", (0.02, 0.015, 0.01), 0.25), False)
woman, WP = make_char("Xanım", 0.0528, mat("Dəri_x", (0.6, 0.40, 0.28), 0.45), hair,
                      mat("Palto_xanım", (0.38, 0.03, 0.06), 0.35), mat("Şalvar_x", (0.06, 0.05, 0.06), 0.5),
                      mat("Ayaqqabı_x", (0.02, 0.01, 0.01), 0.2), True)

# umbrella in man's left hand
p = 0.05625
umb = empty("Çətir", (0, 0, -10 * p), MP["arm_sol"])
box("Çətir_sap", (0.03, 0.03, 1.2), (0, 0, 0.5), M["metal"], umb)
box("Çətir_tutacaq", (0.05, 0.12, 0.05), (0, 0.05, -0.08), M["wood"], umb)
cme = bpy.data.meshes.new("Çətir_üz"); bm = bmesh.new()
R, zb, zt, N = 0.9, 1.0, 1.32, 8
rim = [bm.verts.new((R * math.cos(2 * math.pi * i / N), R * math.sin(2 * math.pi * i / N), zb)) for i in range(N)]
tip = bm.verts.new((0, 0, zt))
for i in range(N):
    bm.faces.new((rim[i], rim[(i + 1) % N], tip))
bm.to_mesh(cme); bm.free()
canopy = bpy.data.objects.new("Çətir_üz", cme); canopy.parent = umb; col.objects.link(canopy)
canopy.data.materials.append(mat("Çətir_parça", (0.02, 0.02, 0.025), 0.25))
canopy.modifiers.new("Solid", "SOLIDIFY").thickness = 0.02

# ---------------- animation helpers ----------------
def smooth(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)

def interp(keys, f):
    if f <= keys[0][0]: return keys[0][1]
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f <= f1:
            s = smooth((f - f0) / (f1 - f0))
            if isinstance(v0, tuple):
                return tuple(a + (b - a) * s for a, b in zip(v0, v1))
            return v0 + (v1 - v0) * s
    return keys[-1][1]

D = math.radians
def ang_to(dx, dy):  # rot z so that character (front=-Y) faces (dx,dy)
    return math.degrees(math.atan2(dx, -dy))

# Man path: (frame, (x, y, rotz_deg))
man_path = [(1, (1.7, 1.5, 0)), (118, (1.7, 1.5, 0)), (140, (1.7, 1.5, -55)),
            (170, (1.55, 1.45, -60)), (192, (1.5, 1.4, 90)), (288, (6.4, 1.4, 90))]
w_face = ang_to(2.1, -1.4)
woman_path = [(1, (-1.2, 5.6, 0)), (92, (-1.2, 5.6, 0)), (118, (-1.2, 3.2, 0)), (124, (-1.2, 3.0, w_face)),
              (164, (0.95, 1.95, w_face)), (178, (1.0, 2.0, 40)), (192, (1.2, 2.05, 90)), (288, (6.1, 2.05, 90))]

man_arm_l = [(1, -50.0), (288, -50.0)]                       # holds umbrella
man_arm_r = [(1, 0.0), (28, 0.0), (40, -80.0), (58, -80.0), (70, 0.0), (288, 0.0)]  # looks at watch
man_head = [(1, (0.0, 0.0)), (36, (0.0, 0.0)), (42, (22.0, 10.0)), (58, (22.0, 10.0)), (66, (0.0, 0.0)),
            (80, (0.0, -65.0)), (112, (0.0, -65.0)), (135, (0.0, -10.0)), (150, (8.0, 0.0)),
            (192, (8.0, 0.0)), (205, (0.0, 30.0)), (240, (0.0, 30.0)), (255, (0.0, 0.0)), (288, (0.0, 0.0))]
wom_arm_up = [(1, 0.0), (100, 0.0), (112, -165.0), (150, -165.0), (166, 0.0), (288, 0.0)]  # hands over head
wom_arm_r = [(1, 0.0), (180, 0.0), (195, -22.0), (288, -22.0)]   # takes his arm
wom_head = [(1, (0.0, 0.0)), (115, (-10.0, 0.0)), (150, (-10.0, 0.0)), (170, (0.0, 15.0)), (192, (0.0, 0.0)),
            (205, (0.0, -30.0)), (240, (0.0, -30.0)), (255, (0.0, 0.0)), (288, (0.0, 0.0))]
door_keys = [(1, 0.0), (86, 0.0), (98, 100.0), (128, 100.0), (146, 0.0), (288, 0.0)]

def animate(root, parts, path, arm_l_fn, arm_r_fn, head_keys, stride=1.1, amp=30, lock_l=False):
    prev = None; dist = 0.0
    for f in range(1, F_END + 1):
        x, y, rz = interp(path, f)
        if prev:
            step = math.hypot(x - prev[0], y - prev[1])
            dist += step
            speed = step * FPS
        else:
            speed = 0
        prev = (x, y)
        w = min(1.0, speed / 0.6)
        ph = dist / stride * 2 * math.pi
        swing = D(amp) * math.sin(ph) * w
        root.location = (x, y, 0.15 + 0.025 * abs(math.sin(ph)) * w)
        root.rotation_euler = (0, 0, D(rz))
        parts["leg_sol"].rotation_euler.x = swing
        parts["leg_sağ"].rotation_euler.x = -swing
        al, ar = arm_l_fn(f), arm_r_fn(f)
        parts["arm_sol"].rotation_euler.x = D(al) + (0 if lock_l else -swing * 0.8)
        parts["arm_sağ"].rotation_euler.x = D(ar) + (swing * 0.8 if abs(ar) < 1 else 0)
        hx, hz = interp(head_keys, f)
        parts["head"].rotation_euler = (D(hx), 0, D(hz))
        if f % 2 == 1 or f == F_END:
            for o in (root, parts["leg_sol"], parts["leg_sağ"], parts["arm_sol"], parts["arm_sağ"], parts["head"]):
                o.keyframe_insert("location" if o is root else "rotation_euler", frame=f)
                if o is root:
                    o.keyframe_insert("rotation_euler", frame=f)

animate(man, MP, man_path, lambda f: interp(man_arm_l, f), lambda f: interp(man_arm_r, f), man_head, lock_l=True)
animate(woman, WP, woman_path, lambda f: interp(wom_arm_up, f),
        lambda f: interp(wom_arm_up, f) if f < 175 else interp(wom_arm_r, f), wom_head, stride=0.95)
# keep umbrella vertical (counter the arm angle)
umb.rotation_euler = (D(50), 0, 0)

for f in range(1, F_END + 1, 2):
    door_pivot.rotation_euler.z = D(interp(door_keys, f)); door_pivot.keyframe_insert("rotation_euler", frame=f)

# ---------------- rain ----------------
drop = box("Damcı", (0.007, 0.007, 0.38), (0, 0, -50), M["rain"])
emitter = bpy.data.objects.new("Yağış_mənbəyi", bpy.data.meshes.new("Yağış_mənbəyi"))
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0); bm.to_mesh(emitter.data); bm.free()
emitter.location = (2.0, -1.5, 9.0); emitter.scale = (11, 7, 1); col.objects.link(emitter)
emitter.modifiers.new("Yağış", "PARTICLE_SYSTEM")
ps = emitter.particle_systems[0].settings
ps.count = 90000; ps.frame_start = -40; ps.frame_end = F_END; ps.lifetime = 30
ps.emit_from = "FACE"; ps.normal_factor = -11.0; ps.factor_random = 0.5
ps.render_type = "OBJECT"; ps.instance_object = drop
ps.particle_size = 1.0; ps.size_random = 0.4; ps.use_rotations = False
emitter.show_instancer_for_render = False; emitter.show_instancer_for_viewport = False
for o in (road, walk, curb, canopy):
    o.modifiers.new("Collision", "COLLISION"); o.collision.use_particle_kill = True

# ---------------- camera & lights ----------------
target = empty("Kamera_hədəf")
for f, loc in ((1, (0.6, 3.0, 1.6)), (150, (0.6, 2.4, 1.35)), (192, (1.3, 1.9, 1.25)), (288, (5.2, 1.9, 1.3))):
    target.location = loc; target.keyframe_insert("location", frame=f)
camd = bpy.data.cameras.new("Kamera"); camd.lens = 30
cam = bpy.data.objects.new("Kamera", camd); col.objects.link(cam); scene.camera = cam
for f, loc in ((1, (0.6, -7.6, 1.55)), (110, (0.3, -6.6, 1.45)), (192, (0.8, -6.3, 1.4)), (288, (4.2, -6.6, 1.5))):
    cam.location = loc; cam.keyframe_insert("location", frame=f)
c = cam.constraints.new("TRACK_TO"); c.target = target; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"

sun_d = bpy.data.lights.new("Ay", "SUN"); sun_d.energy = 0.25; sun_d.color = (0.6, 0.7, 1.0)
sun = bpy.data.objects.new("Ay", sun_d); sun.rotation_euler = (D(55), 0, D(-30)); col.objects.link(sun)
fill = point_light("Doldurma", (1.0, -3.0, 3.0), 55, (0.6, 0.7, 1.0), 1.5)

world = bpy.data.worlds.new("Gecə"); scene.world = world; world.use_nodes = True
wn = world.node_tree.nodes; wn["Background"].inputs["Color"].default_value = (0.012, 0.016, 0.028, 1)
wn["Background"].inputs["Strength"].default_value = 1.0
vol = wn.new("ShaderNodeVolumePrincipled"); vol.inputs["Density"].default_value = 0.012
vol.inputs["Color"].default_value = (0.7, 0.75, 0.85, 1)
world.node_tree.links.new(vol.outputs[0], wn["World Output"].inputs["Volume"])

# ---------------- render settings ----------------
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        scene.render.engine = eng; break
    except TypeError:
        pass
ee = scene.eevee
ee.taa_render_samples = 24
for attr, val in (("use_raytracing", True), ("volumetric_tile_size", "8"), ("volumetric_samples", 32)):
    try: setattr(ee, attr, val)
    except Exception as e: print("skip", attr, e)
scene.render.resolution_x, scene.render.resolution_y = 1280, 720
scene.render.fps = FPS; scene.frame_start, scene.frame_end = 1, F_END
scene.view_settings.view_transform = "AgX"
try: scene.view_settings.look = "AgX - Medium High Contrast"
except Exception: pass
scene.view_settings.exposure = -0.6
scene.render.image_settings.file_format = "PNG"

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "yagish_kuche.blend"))

# bake rain particles to disk so renders see a filled sky from frame 1
pc = emitter.particle_systems[0].point_cache
pc.use_disk_cache = True; pc.frame_start = -40; pc.frame_end = F_END
for f in range(-40, F_END + 1):
    scene.frame_set(f)
bpy.ops.wm.save_mainfile()

import time
if MODE == "test":
    for f in (100, 250):
        scene.frame_set(f)
        scene.render.filepath = os.path.join(OUT, "test", f"kadr_{f:03d}.png")
        t = time.time(); bpy.ops.render.render(write_still=True)
        print(f"RENDER frame {f}: {time.time() - t:.1f}s")
else:
    scene.render.filepath = os.path.join(OUT, "frames", "f_")
    bpy.ops.render.render(animation=True)
