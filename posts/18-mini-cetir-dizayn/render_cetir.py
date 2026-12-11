"""3D preview of the 6-panel mini umbrella with a canopy print mapped on it.

  /Applications/Blender.app/Contents/MacOS/Blender -b -P render_cetir.py -- print/buta-aciq
Reads <dir>/canopy-6.png (top-view hexagon layout from design.canopy) and writes
<dir>/render-34.png (3/4 studio view) and <dir>/render-ust.png (view from above at an angle).
UVs are the flat hexagon layout, so the print lands on each panel exactly as designed.
"""
import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector

DIR = os.path.abspath(sys.argv[sys.argv.index('--') + 1])
TEX = os.path.join(DIR, 'canopy-6.png')
VIEWS = sys.argv[sys.argv.index('--') + 2:] or ['34', 'ust']

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection

# ---------------------------------------------------------------- geometry
R, ALPHA = .46, math.radians(62)      # rib arc: span 92 cm, curvature
N, S_RES, T_RES = 6, 48, 28
H_IMG = .97 / 2                       # design.canopy: h = size/2*.97
CORNER_UV = H_IMG / math.cos(math.radians(30))


def rib(s):
    """Point on a rib at fraction s (0 apex -> 1 tip), in (radial, z)."""
    a = s * ALPHA
    rad = R * math.sin(a) / math.sin(ALPHA)
    z = R * (math.cos(a) - math.cos(ALPHA)) / math.sin(ALPHA)
    return rad, z


def img_angle(i):
    return math.radians(60 * i + 120)          # rib angle in image coords (y down), from design.canopy


def corner_uv(i, s):
    a = img_angle(i)
    return (.5 + s * CORNER_UV * math.cos(a), 1 - (.5 + s * CORNER_UV * math.sin(a)))


def corner_3d(i, s):
    a = -img_angle(i)                          # image y down -> world y up (top view matches the print)
    rad, z = rib(s)
    return Vector((rad * math.cos(a), rad * math.sin(a), z))


me = bpy.data.meshes.new('canopy')
bm = bmesh.new()
uvl = bm.loops.layers.uv.new('UV')
for i in range(N):
    j = (i + 1) % N
    grid, uvs = [], []
    for si in range(S_RES + 1):
        s = si / S_RES
        row, urow = [], []
        for ti in range(T_RES + 1):
            w = ti / T_RES
            p = corner_3d(i, s).lerp(corner_3d(j, s), w)
            bulge = 4 * w * (1 - w)
            # fabric pulled taut between ribs: a little inward/down near the hem, tiny puff mid-panel
            radial = Vector((p.x, p.y, 0)).normalized() if p.length > 1e-6 else Vector((0, 0, 0))
            p += radial * (.012 * bulge * math.sin(math.pi * s)) - Vector((0, 0, .022 * bulge * s ** 2))
            row.append(bm.verts.new(p))
            u0, v0 = corner_uv(i, s)
            u1, v1 = corner_uv(j, s)
            urow.append((u0 + (u1 - u0) * w, v0 + (v1 - v0) * w))
        grid.append(row)
        uvs.append(urow)
    for si in range(S_RES):
        for ti in range(T_RES):
            vs = [grid[si][ti], grid[si + 1][ti], grid[si + 1][ti + 1], grid[si][ti + 1]]
            if si == 0 and len({v.index for v in vs}) < 4:
                pass
            f = bm.faces.new(vs)
            for loop, (a, b) in zip(f.loops, [(si, ti), (si + 1, ti), (si + 1, ti + 1), (si, ti + 1)]):
                loop[uvl].uv = uvs[a][b]
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
bm.normal_update()
bm.to_mesh(me)
bm.free()
canopy = bpy.data.objects.new('canopy', me)
col.objects.link(canopy)
for p in me.polygons:
    p.use_smooth = True
if any(p.normal.z < 0 for p in me.polygons[:5]):
    me.flip_normals()
sol = canopy.modifiers.new('thick', 'SOLIDIFY')
sol.thickness = .0015
sol.offset = -1


# ---------------------------------------------------------------- materials
def mat(name, color, rough=.5, metal=0.0):
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    return m


fab = bpy.data.materials.new('fabric')
nt = fab.node_tree
bsdf = nt.nodes['Principled BSDF']
tex = nt.nodes.new('ShaderNodeTexImage')
tex.image = bpy.data.images.load(TEX)
tex.interpolation = 'Cubic'
nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
bsdf.inputs['Roughness'].default_value = .75
bsdf.inputs['Sheen Weight'].default_value = .12
bsdf.inputs['Sheen Roughness'].default_value = .4
bsdf.inputs['Subsurface Weight'].default_value = 0.0
canopy.data.materials.append(fab)

METAL = mat('metal', (.75, .72, .68), .28, 1)
DARK = mat('dark', (.03, .03, .035), .35, .6)
GOLDM = mat('gold', (.80, .58, .25), .3, 1)
HANDLE = mat('handle', (.09, .03, .025), .35)


def cyl(name, a, b, r, m):
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=r, depth=d.length, location=(a + b) / 2)
    o = bpy.context.object
    o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    o.name = name
    o.data.materials.append(m)
    return o


def sphere(loc, r, m):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=20, ring_count=12)
    o = bpy.context.object
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


apex_z = rib(0)[1]
cyl('shaft', Vector((0, 0, apex_z - .56)), Vector((0, 0, apex_z + .035)), .0055, DARK)
cyl('cap', Vector((0, 0, apex_z)), Vector((0, 0, apex_z + .022)), .016, GOLDM)
sphere(Vector((0, 0, apex_z + .03)), .01, GOLDM)
# ribs under the fabric + rib tips
for i in range(N):
    prev = None
    for k in range(13):
        p = corner_3d(i, k / 12) - Vector((0, 0, .004))
        if prev is not None:
            cyl(f'rib{i}_{k}', prev, p, .0018, DARK)
        prev = p
    tip = corner_3d(i, 1)
    sphere(tip - Vector((0, 0, .006)), .0065, GOLDM)
    # stretcher from the runner to mid-rib
    cyl(f'str{i}', Vector((0, 0, apex_z - .2)), corner_3d(i, .55) - Vector((0, 0, .005)), .0015, DARK)
cyl('runner', Vector((0, 0, apex_z - .215)), Vector((0, 0, apex_z - .185)), .011, DARK)
# straight mini handle
cyl('handle', Vector((0, 0, apex_z - .70)), Vector((0, 0, apex_z - .55)), .016, HANDLE)
sphere(Vector((0, 0, apex_z - .70)), .016, HANDLE)
cyl('ring', Vector((0, 0, apex_z - .556)), Vector((0, 0, apex_z - .548)), .0172, GOLDM)

# ---------------------------------------------------------------- studio
world = bpy.data.worlds.new('w')
sc.world = world
world.node_tree.nodes['Background'].inputs['Color'].default_value = (.16, .12, .10, 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = .5

bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, apex_z - .72))
floor = bpy.context.object
floor.data.materials.append(mat('floor', (.16, .10, .075), .9))
bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 3, 2), rotation=(math.radians(90), 0, 0))
bpy.context.object.data.materials.append(mat('wall', (.16, .10, .075), .9))


def light(name, loc, energy, size, color=(1, .96, .9)):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy, ld.size, ld.color = energy, size, color
    o = bpy.data.objects.new(name, ld)
    o.location = loc
    o.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    col.objects.link(o)


light('key', (-1.6, -1.8, 2.4), 260, 2.2)
light('fill', (1.8, -1.2, 1.2), 80, 2.0, (.95, .97, 1))
light('rim', (0.6, 2.0, 1.8), 220, 1.2)
light('top', (0, 0, 2.6), 35, 1.5)

cam_d = bpy.data.cameras.new('cam')
cam = bpy.data.objects.new('cam', cam_d)
col.objects.link(cam)
sc.camera = cam

sc.render.engine = 'CYCLES'
sc.cycles.device = 'GPU'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for dv in prefs.devices:
        dv.use = True
except Exception:
    sc.cycles.device = 'CPU'
sc.cycles.samples = 128
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1080, 1350
sc.view_settings.view_transform = 'Khronos PBR Neutral'
sc.view_settings.exposure = -.2

SHOTS = {
    '34': ((-.25, -1.2, 0.62), (0, 0, apex_z - .27), 44),
    'ust': ((0, -.62, 1.55), (0, 0, apex_z - .1), 36),
}
for v in VIEWS:
    loc, target, lens = SHOTS[v]
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cam_d.lens = lens
    sc.render.filepath = os.path.join(DIR, f'render-{v}.png')
    bpy.ops.render.render(write_still=True)
    print('wrote', sc.render.filepath)
