"""Supercar originale "Falco SR" — script Blender (bpy).
Usage : blender -b -P supercar.py   (ou python3 supercar.py avec le module bpy)
Génère falco_sr.blend + rendus PNG dans le même dossier.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector

OUT = os.path.dirname(os.path.abspath(__file__))
FAST = "--fast" in sys.argv

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

# ---------- matériaux ----------
def mat(name, color, metal=0.0, rough=0.4, emit=None, coat=0.0, transm=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Transmission Weight"].default_value = transm
    if emit:
        b.inputs["Emission Color"].default_value = (*emit[0], 1)
        b.inputs["Emission Strength"].default_value = emit[1]
    return m

PAINT  = mat("Peinture", (0.02, 0.35, 0.30), metal=0.6, rough=0.25, coat=1.0)   # teal électrique
CARBON = mat("Carbone", (0.015, 0.015, 0.017), metal=0.3, rough=0.35, coat=0.6)
GLASS  = mat("Vitre", (0.0, 0.0, 0.0), metal=0.0, rough=0.18, coat=0.3)
TIRE   = mat("Pneu", (0.02, 0.02, 0.02), rough=0.85)
RIM    = mat("Jante", (0.08, 0.08, 0.09), metal=1.0, rough=0.25)
CALIP  = mat("Etrier", (0.9, 0.55, 0.02), rough=0.3)
HEAD   = mat("Phare", (1, 1, 1), emit=((0.85, 0.95, 1.0), 25))
TAIL   = mat("Feu", (0.6, 0.0, 0.0), emit=((1.0, 0.02, 0.0), 30))
CHROME = mat("Echappement", (0.7, 0.7, 0.7), metal=1.0, rough=0.15)
GROUND = mat("Sol", (0.05, 0.05, 0.055), rough=0.35)

def link(o):
    scn.collection.objects.link(o)
    return o

# ---------- carrosserie (loft de sections) ----------
# x, (bas: w,z), (flanc: w,z), (épaule: w,z), (toit: w,z)  — demi-largeurs en m
SECTIONS = [
    (0.00, (0.78, 0.13), (0.84, 0.24), (0.80, 0.29), (0.66, 0.31)),
    (0.15, (0.88, 0.11), (0.93, 0.27), (0.90, 0.37), (0.74, 0.40)),
    (0.55, (0.96, 0.10), (0.99, 0.32), (0.96, 0.52), (0.78, 0.56)),
    (1.05, (0.98, 0.10), (1.00, 0.36), (0.97, 0.64), (0.76, 0.67)),
    (1.55, (0.98, 0.10), (1.00, 0.38), (0.95, 0.70), (0.66, 0.76)),
    (2.25, (0.94, 0.10), (0.97, 0.40), (0.91, 0.73), (0.54, 1.12)),
    (2.85, (0.97, 0.10), (1.00, 0.42), (0.95, 0.76), (0.55, 1.08)),
    (3.45, (1.00, 0.10), (1.03, 0.46), (1.00, 0.84), (0.62, 0.96)),
    (4.10, (1.00, 0.12), (1.03, 0.50), (0.99, 0.89), (0.72, 0.92)),
    (4.62, (0.92, 0.22), (0.97, 0.55), (0.94, 0.90), (0.78, 0.90)),
]
GLASS_FROM, GLASS_TO = 4, 7      # indices de sections pour la verrière
WIND_FROM, WIND_TO = 4, 5        # pare-brise

me = bpy.data.meshes.new("Carrosserie")
bm = bmesh.new()
rings = []
for x, b, l, s, r in SECTIONS:
    pts = [(-b[0], b[1]), (b[0], b[1]), (l[0], l[1]), (s[0], s[1]),
           (r[0], r[1]), (-r[0], r[1]), (-s[0], s[1]), (-l[0], l[1])]
    rings.append([bm.verts.new((x, y, z)) for y, z in pts])
n = 8
for i in range(len(rings) - 1):
    a, c = rings[i], rings[i + 1]
    for j in range(n):
        f = bm.faces.new((a[j], a[(j + 1) % n], c[(j + 1) % n], c[j]))
        glass = False
        if GLASS_FROM <= i < GLASS_TO and j in (3, 5):   # vitres latérales
            glass = True
        if WIND_FROM <= i < WIND_TO and j == 4:          # pare-brise
            glass = True
        if i == 6 and j == 4:                            # lunette arrière
            glass = True
        f.material_index = 1 if glass else 0
bm.faces.new(list(reversed(rings[0])))
bm.faces.new(rings[-1])
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(me)
body = link(bpy.data.objects.new("Carrosserie", me))
me.materials.append(PAINT)
me.materials.append(GLASS)

def box(name, loc, size, material, rot=(0, 0, 0), bevel=0.01):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(material)
    if bevel:
        m = o.modifiers.new("Bevel", "BEVEL"); m.width = bevel; m.segments = 2
    return o

def cyl(name, loc, r, depth, material, rot=(math.pi / 2, 0, 0), verts=48):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    return o

# passages de roue (booléens)
AXLES = [(1.22, 0.36), (3.88, 0.38)]   # (x, rayon roue)
cutters = []
for x, r in AXLES:
    for side in (-1, 1):
        c = cyl("cut", (x, side * 0.9, r), r + 0.05, 0.5, PAINT)
        cutters.append(c)
for c in cutters:
    m = body.modifiers.new("Arch", "BOOLEAN"); m.object = c; m.operation = "DIFFERENCE"
    m.solver = "EXACT"
    c.hide_render = True; c.hide_viewport = True
bev = body.modifiers.new("Bevel", "BEVEL"); bev.width = 0.012; bev.segments = 2; bev.limit_method = "ANGLE"
bpy.context.view_layer.objects.active = body
body.select_set(True)
bpy.ops.object.shade_auto_smooth(angle=math.radians(35))

# ---------- roues ----------
for x, r in AXLES:
    for side in (-1, 1):
        y = side * 0.86
        cyl("Pneu", (x, y, r), r, 0.30, TIRE)
        cyl("Jante", (x, y + side * 0.152, r), r * 0.70, 0.01, RIM)
        cyl("Moyeu", (x, y + side * 0.158, r), r * 0.13, 0.02, CHROME)
        # disque + étrier
        cyl("Disque", (x, y + side * 0.10, r), r * 0.55, 0.03, CHROME)
        box("Etrier", (x + 0.12, y + side * 0.13, r + 0.12), (0.10, 0.05, 0.14), CALIP, rot=(0, math.radians(35), 0))
        # 10 branches en Y
        for k in range(10):
            a = k * math.tau / 10
            sp = box("Branche", (x + math.cos(a) * r * 0.38, y + side * 0.155, r + math.sin(a) * r * 0.38),
                     (r * 0.62, 0.025, 0.035), RIM, rot=(0, -a, 0), bevel=0.005)

# ---------- détails ----------
# phares : lames fines en coin
for side in (-1, 1):
    box("BoitierPhare", (0.30, side * 0.66, 0.40), (0.40, 0.30, 0.03), CARBON,
        rot=(0, math.radians(-17), side * math.radians(-15)), bevel=0.004)
    box("Phare", (0.27, side * 0.66, 0.415), (0.30, 0.04, 0.02), HEAD,
        rot=(0, math.radians(-17), side * math.radians(-15)), bevel=0.003)
    box("Phare", (0.34, side * 0.74, 0.40), (0.18, 0.04, 0.02), HEAD,
        rot=(0, math.radians(-17), side * math.radians(25)), bevel=0.003)
    # prise d'air avant
    box("PriseAv", (0.06, side * 0.55, 0.17), (0.12, 0.42, 0.10), CARBON, rot=(0, 0, side * math.radians(10)))
    # écope latérale
    box("Ecope", (3.05, side * 0.99, 0.62), (0.75, 0.06, 0.22), CARBON, rot=(math.radians(side * 4), 0, side * math.radians(-6)))
    # bas de caisse carbone
    box("Jupe", (2.55, side * 0.99, 0.10), (2.0, 0.06, 0.06), CARBON)
    # feux arrière : deux barres en chevron
    box("Feu", (4.63, side * 0.66, 0.80), (0.03, 0.34, 0.035), TAIL, rot=(side * math.radians(-12), 0, 0), bevel=0.004)
    box("Feu", (4.63, side * 0.70, 0.71), (0.03, 0.26, 0.035), TAIL, rot=(side * math.radians(12), 0, 0), bevel=0.004)
    # rétroviseurs
    box("Retro", (1.80, side * 1.06, 0.82), (0.16, 0.12, 0.08), CARBON, rot=(0, 0, side * math.radians(10)))
    box("TigeRetro", (1.84, side * 0.97, 0.76), (0.05, 0.14, 0.02), CARBON, rot=(side * math.radians(25), 0, 0))
    # support d'aileron
    box("Mat", (4.40, side * 0.55, 1.00), (0.20, 0.025, 0.22), CARBON, rot=(0, math.radians(-15), 0))
# lame avant
box("Lame", (-0.02, 0, 0.08), (0.18, 1.70, 0.025), CARBON)
# aileron arrière
box("Aileron", (4.48, 0, 1.12), (0.42, 1.90, 0.035), CARBON, rot=(0, math.radians(8), 0))
for side in (-1, 1):
    box("Derive", (4.48, side * 0.95, 1.10), (0.46, 0.02, 0.14), CARBON)
# diffuseur
box("Diffuseur", (4.55, 0, 0.18), (0.30, 1.60, 0.10), CARBON)
for k in range(-3, 4):
    box("Ailette", (4.58, k * 0.22, 0.20), (0.30, 0.015, 0.16), CARBON, bevel=0)
# échappement central hexagonal
for k in (-1, 0, 1):
    cyl("Echappement", (4.66, k * 0.13, 0.42), 0.055, 0.12, CHROME, rot=(0, math.pi / 2, 0), verts=6)
# grille capot moteur
for k in range(6):
    box("Lamelle", (3.55 + k * 0.10, 0, 0.965 - k * 0.006), (0.04, 0.70, 0.012), CARBON, bevel=0)

# ---------- scène ----------
bpy.ops.mesh.primitive_plane_add(size=60, location=(2.3, 0, 0))
bpy.context.active_object.data.materials.append(GROUND)

world = bpy.data.worlds.new("Monde"); scn.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.03, 0.035, 0.045, 1); bg.inputs["Strength"].default_value = 1.0

def light(name, kind, loc, energy, size=1, rot=(0, 0, 0), color=(1, 1, 1)):
    d = bpy.data.lights.new(name, kind); d.energy = energy; d.color = color
    if kind == "AREA": d.size = size
    o = link(bpy.data.objects.new(name, d)); o.location = loc; o.rotation_euler = rot
    return o

def aim(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()

k = light("Key", "AREA", (1.0, -5.5, 5.0), 3000, size=6); aim(k, (2.3, 0, 0.4))
f = light("Fill", "AREA", (6.0, 5.0, 3.0), 1200, size=5, color=(0.7, 0.8, 1.0)); aim(f, (2.3, 0, 0.4))
t = light("Top", "AREA", (2.3, 0, 6.0), 1500, size=8); aim(t, (2.3, 0, 0))
rim = light("Rim", "AREA", (-4.0, 0, 1.5), 800, size=4, color=(0.4, 1.0, 0.9)); aim(rim, (2.3, 0, 0.5))

cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 50
cam = link(bpy.data.objects.new("Cam", cam_d)); scn.camera = cam

scn.render.engine = "CYCLES"
scn.cycles.device = "CPU"
scn.cycles.samples = 24 if FAST else 128
scn.cycles.use_denoising = True
scn.render.resolution_x, scn.render.resolution_y = (960, 540) if FAST else (1600, 900)
scn.view_settings.view_transform = "AgX"
scn.view_settings.look = "AgX - Punchy"

SHOTS = {
    "avant": (-3.2, -5.2, 1.6),
    "arriere": (8.2, -4.6, 1.9),
    "profil": (2.3, -9.0, 0.9),
}
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "falco_sr.blend"))
for name, pos in SHOTS.items():
    cam.location = pos; aim(cam, (2.3, 0, 0.45))
    scn.render.filepath = os.path.join(OUT, f"rendu_{name}.png")
    bpy.ops.render.render(write_still=True)
    print("rendu:", scn.render.filepath)
