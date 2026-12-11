"""Blockout: yağışlı həyət, sovet tipli Bakı binası, 9:16, EEVEE.
  Blender -b -P build_blockout.py -- test   # test kadrları -> test_bo/
  Blender -b -P build_blockout.py -- full   # bütün kadrlar -> frames_bo/
Sonra: ffmpeg -framerate 24 -i frames_bo/f_%04d.png -c:v libx264 -pix_fmt yuv420p -crf 18 out.mp4
"""
import bpy, bmesh, math, random, sys, os, time
from mathutils import Vector

OUT = os.path.dirname(os.path.abspath(__file__))
MODE = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "test"
FPS, F_END = 24, 336
RES = (720, 1280)                       # 9:16
random.seed(11)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
col = scene.collection
D = math.radians

# ============ helpers ============
_mats = {}
def mat(name, color, rough=0.6, metal=0.0, emit=None, estr=0.0, alpha=1.0):
    if name in _mats: return _mats[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = estr
    if alpha < 1: b.inputs["Alpha"].default_value = alpha
    _mats[name] = m; return m

class Batch:
    """Many static boxes -> one mesh object per material (fast)."""
    def __init__(self, name): self.name, self.parts = name, {}
    def box(self, m, x0, x1, y0, y1, z0, z1):
        self.parts.setdefault(m.name, (m, []))[1].append((x0, x1, y0, y1, z0, z1))
    def build(self):
        for mname, (m, boxes) in self.parts.items():
            bm = bmesh.new()
            for x0, x1, y0, y1, z0, z1 in boxes:
                vs = [bm.verts.new((x, y, z)) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
                for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
                    bm.faces.new([vs[i] for i in f])
            me = bpy.data.meshes.new(f"{self.name}_{mname}"); bm.to_mesh(me); bm.free()
            me.materials.append(m)
            o = bpy.data.objects.new(me.name, me); col.objects.link(o)
            soften(o)

def soften(o, width=0.04):
    """Rounded edges + smooth normals: kills the hard CG look of raw boxes."""
    bv = o.modifiers.new("Bevel", "BEVEL"); bv.width = width; bv.segments = 2
    bv.limit_method = "ANGLE"; bv.harden_normals = True
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))

def obj_from_bm(name, bm, m, loc=(0, 0, 0), parent=None):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.materials.append(m)
    o = bpy.data.objects.new(name, me); o.location = loc; col.objects.link(o)
    if parent: o.parent = parent
    return o

def cyl(name, r1, r2, h, m, loc=(0, 0, 0), off=(0, 0, 0), parent=None, seg=20, sy=1.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=h)
    for v in bm.verts: v.co = Vector((v.co.x + off[0], v.co.y * sy + off[1], v.co.z + off[2]))
    return obj_from_bm(name, bm, m, loc, parent)

def sphere(name, r, m, loc=(0, 0, 0), off=(0, 0, 0), parent=None, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=r)
    for v in bm.verts: v.co = Vector((v.co.x * scale[0] + off[0], v.co.y * scale[1] + off[1], v.co.z * scale[2] + off[2]))
    return obj_from_bm(name, bm, m, loc, parent)

def cube(name, size, m, loc=(0, 0, 0), off=(0, 0, 0), parent=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((v.co.x * size[0] + off[0], v.co.y * size[1] + off[1], v.co.z * size[2] + off[2]))
    o = obj_from_bm(name, bm, m, loc, parent)
    soften(o, min(0.05, min(size) * 0.25))
    return o

def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None); o.location = loc; col.objects.link(o)
    if parent: o.parent = parent
    return o

def point_light(name, loc, power, color, radius=0.2):
    d = bpy.data.lights.new(name, "POINT"); d.energy, d.color, d.shadow_soft_size = power, color, radius
    o = bpy.data.objects.new(name, d); o.location = loc; col.objects.link(o); return o

# ============ materials (clay blockout palette) ============
M = dict(
    panel=mat("Panel_açıq", (0.50, 0.46, 0.40), 0.55),
    tower=mat("Pilləkən_qülləsi", (0.38, 0.35, 0.31), 0.55),
    balc=mat("Balkon", (0.58, 0.56, 0.52), 0.55),
    glass=mat("Şüşə", (0.02, 0.025, 0.03), 0.08),
    lit=mat("Şüşə_işıqlı", (0.8, 0.6, 0.4), 0.2, emit=(1.0, 0.70, 0.42), estr=0.8),
    clay=mat("Gil", (0.30, 0.30, 0.30), 0.6),
    clay_d=mat("Gil_tünd", (0.08, 0.08, 0.09), 0.4),
    curb=mat("Bordür", (0.32, 0.32, 0.33), 0.25),
    tree=mat("Ağac", (0.22, 0.20, 0.12), 0.8),
    trunk=mat("Gövdə", (0.10, 0.08, 0.06), 0.8),
    car_w=mat("Maşın_ağ", (0.75, 0.75, 0.75), 0.15, 0.3),
    car_d=mat("Maşın_tünd", (0.05, 0.05, 0.06), 0.15, 0.3),
    lamp=mat("Fənər", (1, 0.7, 0.4), 0.3, emit=(1.0, 0.62, 0.32), estr=25.0),
    porch=mat("Giriş_işıq", (0.6, 0.55, 0.45), 0.5, emit=(1.0, 0.8, 0.55), estr=1.2),
    door=mat("Qapı_metal", (0.10, 0.12, 0.13), 0.35, 0.6),
    rain=mat("Yağış", (0.8, 0.85, 1.0), 0.1, emit=(0.75, 0.82, 1.0), estr=0.7, alpha=0.3),
)
ground = bpy.data.materials.new("Yaş_asfalt"); ground.use_nodes = True
nt = ground.node_tree; bs = nt.nodes["Principled BSDF"]
noise = nt.nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 0.4; noise.inputs["Detail"].default_value = 4
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.45; ramp.color_ramp.elements[0].color = (0.02, 0.02, 0.02, 1)
ramp.color_ramp.elements[1].position = 0.56; ramp.color_ramp.elements[1].color = (0.4, 0.4, 0.4, 1)
nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], bs.inputs["Roughness"])
bs.inputs["Base Color"].default_value = (0.045, 0.045, 0.048, 1)

# ============ ground ============
G = Batch("Yer")
G.box(ground, -60, 60, -30, -0.1, -0.05, 0.0)          # road
G.box(ground, -60, 60, 0.0, 30, 0.0, 0.15)             # sidewalk + yard
G.box(M["curb"], -60, 60, -0.15, 0.05, 0.0, 0.18)
for i in range(-15, 16):
    G.box(M["curb"], i * 4, i * 4 + 2, -5.1, -4.95, 0.0, 0.006)
G.build()

# ============ Soviet-era 9-floor block (Bakı) ============
B = Batch("Bina")
FY, BACK, FLOORS, FH = 6.0, 18.0, 9, 2.9
X0, X1 = -17.0, 17.0
TOWERS = (-11.5, 0.0, 11.5)          # pilləkən qüllələri (entrance under x=0)
TW = 2.6
top = 0.15 + FLOORS * FH
B.box(M["panel"], X0, X1, FY, BACK, 0.15, top)
B.box(M["balc"], X0 - 0.1, X1 + 0.1, FY - 0.15, BACK, top, top + 0.6)     # parapet
for tx in TOWERS:
    B.box(M["tower"], tx - TW / 2, tx + TW / 2, FY - 0.5, FY + 0.1, 0.15, top + 1.6)
    for f in range(FLOORS):
        z = 0.15 + f * FH + 1.9
        B.box(M["glass"], tx - 0.35, tx + 0.35, FY - 0.55, FY - 0.45, z, z + 0.7)
def in_tower(x, w):
    return any(abs(x - tx) < TW / 2 + w / 2 + 0.2 for tx in TOWERS)
cols = [x for x in [X0 + 1.6 + i * 2.85 for i in range(13)] if not in_tower(x, 1.6)]
for f in range(FLOORS):
    zb = 0.15 + f * FH
    B.box(M["balc"], X0, X1, FY - 0.08, FY, zb - 0.06, zb + 0.06)            # floor seam
    for i, x in enumerate(cols):
        wm = M["lit"] if random.random() < 0.28 else M["glass"]
        kind = random.random() if f > 0 else 1.0
        if kind < 0.35:      # enclosed balcony (zastekl.)
            B.box(M["balc"], x - 1.2, x + 1.2, FY - 1.0, FY, zb, zb + 1.0)
            B.box(wm, x - 1.15, x + 1.15, FY - 1.02, FY - 0.9, zb + 1.0, zb + 2.3)
            B.box(M["balc"], x - 1.2, x + 1.2, FY - 1.0, FY, zb + 2.3, zb + 2.55)
            if random.random() < 0.4:   # kondisioner
                B.box(M["clay"], x + 0.4, x + 1.0, FY - 1.35, FY - 1.0, zb + 1.2, zb + 1.7)
        elif kind < 0.65:    # open balcony
            B.box(M["balc"], x - 1.2, x + 1.2, FY - 1.0, FY, zb, zb + 0.12)
            B.box(M["balc"], x - 1.2, x + 1.2, FY - 1.0, FY - 0.9, zb + 0.12, zb + 1.05)
            B.box(wm, x - 0.6, x + 0.6, FY - 0.04, FY + 0.02, zb + 0.9, zb + 2.3)
        else:                # plain window
            B.box(wm, x - 0.7, x + 0.7, FY - 0.04, FY + 0.02, zb + 0.9, zb + 2.3)
            B.box(M["balc"], x - 0.8, x + 0.8, FY - 0.25, FY, zb + 0.8, zb + 0.9)
# second block, further right/back for depth
B.box(M["panel"], 22, 40, 2, 14, 0.15, 0.15 + 12 * 2.9)
for f in range(12):
    for i in range(6):
        x = 23.5 + i * 2.8; zb = 0.15 + f * 2.9
        B.box(M["lit"] if random.random() < 0.25 else M["glass"], x - 0.6, x + 0.6, 1.95, 2.0, zb + 0.9, zb + 2.2)
B.box(M["tower"], -40, -18, 8, 20, 0.15, 0.15 + 12 * 2.9)
# entrance porch (podyezd) at x=0, door on y=4.3
PY0, PY1 = 4.3, 5.55
B.box(M["panel"], -1.1, -0.6, PY0, PY1, 0.15, 2.75)
B.box(M["panel"], 0.6, 1.1, PY0, PY1, 0.15, 2.75)
B.box(M["panel"], -0.6, 0.6, PY0, PY0 + 0.15, 2.35, 2.75)
B.box(M["porch"], -0.6, 0.6, PY1 - 0.05, PY1, 0.15, 2.35)
B.box(M["porch"], -0.6, 0.6, PY0 + 0.15, PY1, 2.3, 2.35)
B.box(M["clay"], -1.5, 1.5, PY0 - 0.5, PY1, 2.75, 2.9)
# parking canopy (left), lamp, fence
for x in (-15.0, -11.0, -7.0):
    for y in (0.8, 3.8):
        B.box(M["clay_d"], x - 0.06, x + 0.06, y - 0.06, y + 0.06, 0.15, 2.4)
B.box(M["clay_d"], -15.3, -6.7, 0.5, 4.1, 2.4, 2.5)
for x in (-4.0, 8.0):
    B.box(M["clay_d"], x - 0.07, x + 0.07, 0.3, 0.44, 0.15, 4.6)
    B.box(M["clay_d"], x - 0.05, x + 0.05, -0.5, 0.4, 4.5, 4.6)
    B.box(M["lamp"], x - 0.18, x + 0.18, -0.7, -0.35, 4.35, 4.5)
B.build()
for x in (-4.0, 8.0):
    point_light(f"Fənər_{x}", (x, -0.52, 4.2), 450, (1.0, 0.65, 0.35), 0.25)
point_light("Giriş_işıq", (0, 4.6, 2.2), 60, (1.0, 0.8, 0.55), 0.3)

def car(name, x, y, m, rotz=0):
    root = empty(name, (x, y, 0.15)); root.rotation_euler.z = D(rotz)
    cube(name + "_gövdə", (4.2, 1.75, 0.65), m, (0, 0, 0.6), parent=root)
    cube(name + "_salon", (2.3, 1.6, 0.55), m, (-0.2, 0, 1.2), parent=root)
    cube(name + "_şüşə", (2.32, 1.55, 0.4), M["glass"], (-0.2, 0, 1.2), parent=root)
    for wx in (-1.35, 1.35):
        for wy in (-0.8, 0.8):
            w = cyl(name + "_təkər", 0.33, 0.33, 0.25, M["clay_d"], (wx, wy, 0.33), parent=root, seg=16)
            w.rotation_euler.x = D(90)
car("Maşın_1", -13, 2.2, M["car_w"], 90)
car("Maşın_2", -9, 2.3, M["car_d"], 90)
car("Maşın_3", 11, 1.1, M["car_w"], 0)

def tree(name, x, y, h=6.0):
    cyl(name + "_gövdə", 0.14, 0.09, h * 0.55, M["trunk"], (x, y, 0.15 + h * 0.275))
    sphere(name + "_tac", 1.0, M["tree"], (x, y, 0.15 + h * 0.75), scale=(1.6, 1.6, 1.9))
# trees removed (read as balls in frame): tree("Ağac_1", -5.5, 4.6, 6.5); tree("Ağac_2", 10.5, 5.0, 5.5); tree("Ağac_3", 15.0, 4.5, 7.0)

# door (pivot = hinge)
door_pivot = empty("Qapı_mentəşə", (-0.6, PY0 + 0.07, 0.15))
cube("Qapı", (1.2, 0.06, 2.2), M["door"], off=(0.6, 0, 1.1), parent=door_pivot)

# ============ mannequin characters ============
def make_char(name, H, skin, coat, pants, hair, female):
    s = H / 1.78
    root = empty(name, (0, 0, 0.15)); P = {}
    for side, sx in (("sol", 1), ("sağ", -1)):
        leg = cyl(f"{name}_ayaq_{side}", 0.058 * s, 0.078 * s, 0.86 * s, pants, (sx * 0.1 * s, 0, 0.92 * s),
                  off=(0, 0, -0.43 * s), parent=root)
        cube(f"{name}_ayaqqabı_{side}", (0.1 * s, 0.25 * s, 0.08 * s), M["clay_d"], (0, -0.05 * s, -0.86 * s), parent=leg)
        arm = cyl(f"{name}_qol_{side}", 0.045 * s, 0.058 * s, 0.6 * s, coat, (sx * 0.23 * s, 0, 1.44 * s),
                  off=(0, 0, -0.3 * s), parent=root)
        sphere(f"{name}_əl_{side}", 0.05 * s, skin, (0, 0, -0.62 * s), parent=arm)
        P["leg_" + side], P["arm_" + side] = leg, arm
    cyl(f"{name}_bədən", 0.17 * s, 0.21 * s, 0.58 * s, coat, (0, 0, 1.2 * s), sy=0.62)
    bpy.data.objects[f"{name}_bədən"].parent = root
    if female:   # flared coat
        cyl(f"{name}_ətək", 0.27 * s, 0.18 * s, 0.42 * s, coat, (0, 0, 0.8 * s), parent=root, sy=0.75)
    else:
        cyl(f"{name}_palto_alt", 0.21 * s, 0.18 * s, 0.3 * s, coat, (0, 0, 0.82 * s), parent=root, sy=0.7)
    cyl(f"{name}_boyun", 0.05 * s, 0.05 * s, 0.1 * s, skin, (0, 0, 1.52 * s), parent=root)
    head = empty(f"{name}_baş", (0, 0, 1.53 * s), parent=root); P["head"] = head
    sphere(f"{name}_üz", 0.105 * s, skin, off=(0, 0, 0.13 * s), parent=head, scale=(0.9, 1.0, 1.15))
    cube(f"{name}_burun", (0.03 * s, 0.05 * s, 0.05 * s), skin, (0, -0.1 * s, 0.12 * s), parent=head)
    if female:
        sphere(f"{name}_saç", 0.115 * s, hair, off=(0, 0.02 * s, 0.16 * s), parent=head, scale=(0.95, 1.0, 1.05))
        cyl(f"{name}_saç_uzun", 0.1 * s, 0.11 * s, 0.38 * s, hair, (0, 0.06 * s, -0.04 * s), parent=head, sy=0.6)
        cyl(f"{name}_şərf", 0.09 * s, 0.09 * s, 0.07 * s, mat("Şərf", (0.75, 0.70, 0.62), 0.7), (0, 0, 1.48 * s), parent=root)
    else:
        sphere(f"{name}_saç", 0.11 * s, hair, off=(0, 0.025 * s, 0.17 * s), parent=head, scale=(0.95, 1.0, 0.85))
        cube(f"{name}_bığ", (0.08 * s, 0.02 * s, 0.02 * s), hair, (0, -0.095 * s, 0.07 * s), parent=head)
    return root, P

skin = mat("Dəri", (0.52, 0.36, 0.26), 0.5)
hair = mat("Saç", (0.03, 0.02, 0.015), 0.45)
man, MP = make_char("Kişi", 1.78, skin, mat("Palto_k", (0.08, 0.09, 0.11), 0.4), mat("Şalvar", (0.05, 0.05, 0.06), 0.5), hair, False)
woman, WP = make_char("Xanım", 1.66, mat("Dəri_x", (0.58, 0.40, 0.30), 0.45), mat("Palto_x", (0.40, 0.05, 0.07), 0.4),
                      mat("Corab", (0.04, 0.03, 0.03), 0.5), hair, True)

# umbrellas: one in man's left hand, one in woman's right hand; swapped by visibility at the handoff
def make_umbrella(name, arm, hand_z, arm_angle):
    u = empty(name, (0, 0, hand_z), arm); u.rotation_euler.x = D(-arm_angle)   # keeps it vertical
    parts = [cyl(name + "_sap", 0.012, 0.012, 1.25, M["clay_d"], (0, 0, 0.55), parent=u, seg=8)]
    bm = bmesh.new(); N = 16
    rings = [(0.88, 0.0), (0.6, 0.2), (0.25, 0.33)]
    vv = [[bm.verts.new((r * math.cos(2 * math.pi * i / N), r * math.sin(2 * math.pi * i / N), 1.0 + z)) for i in range(N)] for r, z in rings]
    tip = bm.verts.new((0, 0, 1.38))
    for a, b_ in zip(vv, vv[1:]):
        for i in range(N): bm.faces.new((a[i], a[(i + 1) % N], b_[(i + 1) % N], b_[i]))
    for i in range(N): bm.faces.new((vv[-1][i], vv[-1][(i + 1) % N], tip))
    c = obj_from_bm(name + "_üz", bm, mat("Çətir_parça", (0.02, 0.02, 0.025), 0.3), parent=u)
    c.modifiers.new("Solid", "SOLIDIFY").thickness = 0.015
    parts.append(c)
    return parts

UMB_ANGLE = -50.0
umb_man = make_umbrella("Çətir_kişi", MP["arm_sol"], -0.6, UMB_ANGLE)
umb_wom = make_umbrella("Çətir_xanım", WP["arm_sağ"], -0.6 * 1.66 / 1.78, UMB_ANGLE)
SWAP = 150
def set_vis(objs, visible_until, frame_switch):
    for o in objs:
        for f, hid in ((1, not visible_until), (frame_switch - 1, not visible_until), (frame_switch, visible_until)):
            o.hide_render = hid; o.hide_viewport = hid
            o.keyframe_insert("hide_render", frame=f); o.keyframe_insert("hide_viewport", frame=f)
set_vis(umb_man, True, SWAP)     # visible -> hidden at SWAP
set_vis(umb_wom, False, SWAP)    # hidden -> visible at SWAP

# ============ animation: "Çətir" ============
def smooth(t): t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def interp(keys, f):
    if f <= keys[0][0]: return keys[0][1]
    for (f0, v0), (f1, v1) in zip(keys, keys[1:]):
        if f <= f1:
            s = smooth((f - f0) / (f1 - f0))
            return tuple(a + (b - a) * s for a, b in zip(v0, v1)) if isinstance(v0, tuple) else v0 + (v1 - v0) * s
    return keys[-1][1]

# beats (24 fps, 14 s):
#  1- 70  man waits in the rain with umbrella, checks watch
# 72-104  door opens, woman steps out under the porch, no umbrella
# 104-130 she looks up at the rain, holds her hand out
# 106-140 man walks to her (profile), 140-150 hands her the umbrella
# 165-195 he steps back into the rain, gestures "go ahead", looks up at the rain
# 200-228 she walks to him and holds the umbrella over both of them
# 228-250 both turn, 250-336 they walk away together under one umbrella
man_path = [(1, (2.8, 3.0, 0)), (100, (2.8, 3.0, 0)), (108, (2.8, 3.0, -75)), (140, (0.8, 3.85, -90)),
            (165, (0.8, 3.85, -90)), (195, (1.65, 3.75, -90)), (226, (1.65, 3.75, -90)),
            (248, (1.7, 3.2, 90)), (336, (6.9, 3.2, 90))]
woman_path = [(1, (0, 4.95, 0)), (82, (0, 4.95, 0)), (104, (0, 3.95, 0)), (130, (0, 3.95, 0)),
              (142, (0.1, 3.85, 90)), (200, (0.1, 3.85, 90)), (226, (1.15, 3.8, 90)),
              (248, (1.75, 3.7, 90)), (336, (6.95, 3.7, 90))]
# arm keys: angle (deg, X rot) and whether the arm is locked (no walk swing)
man_arm_l = [(1, -50.0), (150, -50.0), (165, 0.0), (336, 0.0)]
man_l_lock = lambda f: f < 158
man_arm_r = [(1, 0.0), (25, 0.0), (37, -80.0), (56, -80.0), (68, 0.0), (172, 0.0), (182, -45.0), (196, -45.0),
             (206, 0.0), (336, 0.0)]
man_r_lock = lambda f: 30 < f < 70 or 175 < f < 205
man_head = [(1, (0.0, 0.0)), (34, (0.0, 0.0)), (40, (22.0, 10.0)), (56, (22.0, 10.0)), (64, (0.0, 0.0)),
            (78, (0.0, -60.0)), (104, (0.0, -60.0)), (114, (0.0, 0.0)), (186, (0.0, 0.0)), (196, (-22.0, 0.0)),
            (214, (-22.0, 0.0)), (222, (0.0, 0.0)), (255, (0.0, 0.0)), (262, (0.0, 30.0)), (300, (0.0, 30.0)),
            (312, (0.0, 0.0)), (336, (0.0, 0.0))]
wom_arm_r = [(1, 0.0), (108, 0.0), (116, -70.0), (126, -70.0), (134, 0.0), (140, 0.0), (148, -50.0), (336, -50.0)]
wom_r_lock = lambda f: f > 106
wom_arm_l = [(1, 0.0), (336, 0.0)]
wom_l_lock = lambda f: False
wom_head = [(1, (0.0, 0.0)), (104, (0.0, 0.0)), (110, (-22.0, 0.0)), (128, (-22.0, 0.0)), (136, (0.0, 0.0)),
            (196, (0.0, 0.0)), (202, (-5.0, 15.0)), (226, (0.0, 0.0)), (255, (0.0, 0.0)), (262, (0.0, -30.0)),
            (300, (0.0, -30.0)), (312, (0.0, 0.0)), (336, (0.0, 0.0))]
door_keys = [(1, 0.0), (72, 0.0), (84, 100.0), (118, 100.0), (134, 0.0), (336, 0.0)]

def animate(root, P, path, arm_l, l_lock, arm_r, r_lock, head_keys, stride=1.2, amp=26):
    prev, dist = None, 0.0
    for f in range(1, F_END + 1):
        x, y, rz = interp(path, f)
        speed = 0.0
        if prev:
            st = math.hypot(x - prev[0], y - prev[1]); dist += st; speed = st * FPS
        prev = (x, y)
        w = min(1.0, speed / 0.5); ph = dist / stride * 2 * math.pi
        sw = D(amp) * math.sin(ph) * w
        root.location = (x, y, 0.15 + 0.018 * abs(math.sin(ph)) * w)
        root.rotation_euler = (0, 0, D(rz))
        P["leg_sol"].rotation_euler.x, P["leg_sağ"].rotation_euler.x = sw, -sw
        P["arm_sol"].rotation_euler.x = D(interp(arm_l, f)) + (0 if l_lock(f) else -sw * 0.7)
        P["arm_sağ"].rotation_euler.x = D(interp(arm_r, f)) + (0 if r_lock(f) else sw * 0.7)
        P["arm_sol"].rotation_euler.y = D(-6); P["arm_sağ"].rotation_euler.y = D(6)
        hx, hz = interp(head_keys, f); P["head"].rotation_euler = (D(hx), 0, D(hz))
        if f % 2 == 1 or f == F_END:
            root.keyframe_insert("location", frame=f); root.keyframe_insert("rotation_euler", frame=f)
            for k in ("leg_sol", "leg_sağ", "arm_sol", "arm_sağ", "head"):
                P[k].keyframe_insert("rotation_euler", frame=f)

animate(man, MP, man_path, man_arm_l, man_l_lock, man_arm_r, man_r_lock, man_head)
animate(woman, WP, woman_path, wom_arm_l, wom_l_lock, wom_arm_r, wom_r_lock, wom_head, stride=1.0)
for f in range(1, F_END + 1, 2):
    door_pivot.rotation_euler.z = D(interp(door_keys, f)); door_pivot.keyframe_insert("rotation_euler", frame=f)


# ============ rain: two identical looping sheets (no simulation, full from frame 1) ============
RX, RY, RH = (-5.0, 11.0), (-1.5, 7.0), 14.0
bm = bmesh.new()
for _ in range(3800):
    x, y, z = random.uniform(*RX), random.uniform(*RY), random.uniform(0, RH)
    L = random.uniform(0.22, 0.38); t = 0.004
    vs = [bm.verts.new((x + dx, y + dy, z + dz)) for dz in (0, L) for dy in (-t, t) for dx in (-t, t)]
    for fc in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        bm.faces.new([vs[i] for i in fc])
rain_me = bpy.data.meshes.new("Yağış"); bm.to_mesh(rain_me); bm.free(); rain_me.materials.append(M["rain"])
rain_root = empty("Yağış_kök")
for k in range(2):
    o = bpy.data.objects.new(f"Yağış_{k}", rain_me); o.location.z = k * RH; o.parent = rain_root; col.objects.link(o)
PERIOD = 34                              # 14 m / 34 frames ≈ 9.9 m/s
rain_root.location.z = 0; rain_root.keyframe_insert("location", index=2, frame=0)
rain_root.location.z = -RH; rain_root.keyframe_insert("location", index=2, frame=PERIOD)
fc = rain_root.animation_data.action.fcurves[0] if hasattr(rain_root.animation_data.action, "fcurves") else None
if fc is None:   # Blender 5 layered actions
    fc = rain_root.animation_data.action.layers[0].strips[0].channelbag(rain_root.animation_data.action.slots[0]).fcurves[0]
for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
fc.modifiers.new("CYCLES")

# ============ camera, light, world ============
target = empty("Kamera_hədəf")
for f, loc in ((1, (1.4, 3.0, 2.9)), (140, (0.6, 3.6, 2.6)), (230, (1.2, 3.5, 2.6)), (336, (6.2, 3.3, 2.8))):
    target.location = loc; target.keyframe_insert("location", frame=f)
camd = bpy.data.cameras.new("Kamera"); camd.lens = 24
cam = bpy.data.objects.new("Kamera", camd); col.objects.link(cam); scene.camera = cam
for f, loc in ((1, (1.6, -4.6, 1.35)), (140, (0.9, -3.6, 1.3)), (230, (1.2, -3.6, 1.3)), (336, (5.8, -4.4, 1.45))):
    cam.location = loc; cam.keyframe_insert("location", frame=f)
camd.dof.use_dof = True; camd.dof.focus_object = target; camd.dof.aperture_fstop = 2.0
c = cam.constraints.new("TRACK_TO"); c.target = target; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"

sun_d = bpy.data.lights.new("Səma", "SUN"); sun_d.energy = 1.2; sun_d.color = (0.65, 0.72, 0.9); sun_d.angle = D(30)
sun = bpy.data.objects.new("Səma", sun_d); sun.rotation_euler = (D(50), 0, D(-25)); col.objects.link(sun)
point_light("Doldurma", (1.2, -3.0, 2.8), 60, (0.65, 0.72, 0.95), 1.5)
world = bpy.data.worlds.new("Axşam"); scene.world = world; world.use_nodes = True
wn = world.node_tree.nodes
wn["Background"].inputs["Color"].default_value = (0.09, 0.10, 0.13, 1)
vol = wn.new("ShaderNodeVolumePrincipled"); vol.inputs["Density"].default_value = 0.01
vol.inputs["Color"].default_value = (0.7, 0.75, 0.85, 1)
world.node_tree.links.new(vol.outputs[0], wn["World Output"].inputs["Volume"])

# ============ render ============
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try: scene.render.engine = eng; break
    except TypeError: pass
ee = scene.eevee; ee.taa_render_samples = 24
for a, v in (("use_raytracing", True), ("volumetric_tile_size", "8")):
    try: setattr(ee, a, v)
    except Exception as e: print("skip", a, e)
scene.render.resolution_x, scene.render.resolution_y = RES
scene.render.fps = FPS; scene.frame_start, scene.frame_end = 1, F_END
scene.view_settings.view_transform = "AgX"
try: scene.view_settings.look = "AgX - Medium High Contrast"
except Exception: pass
scene.view_settings.exposure = 0.5
scene.render.use_motion_blur = True; scene.render.motion_blur_shutter = 0.5
scene.render.filter_size = 1.8
scene.render.image_settings.file_format = "PNG"
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "yagish_blockout.blend"))

if MODE == "test":
    for f in [int(x) for x in (sys.argv[sys.argv.index("--") + 2:] or ["1", "120", "146", "190", "215", "300"])]:
        scene.frame_set(f); scene.render.filepath = os.path.join(OUT, "test_bo", f"kadr_{f:03d}.png")
        t = time.time(); bpy.ops.render.render(write_still=True); print(f"RENDER frame {f}: {time.time() - t:.1f}s")
else:
    scene.frame_start = int(os.environ.get("FSTART", 1))   # partial re-render of a tail
    scene.render.filepath = os.path.join(OUT, "frames_bo", "f_")
    bpy.ops.render.render(animation=True)
