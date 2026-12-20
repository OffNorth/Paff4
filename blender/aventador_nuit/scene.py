"""Étape 2 : scène de nuit, animation et flammes.
Usage : python3 scene.py prep.blend scene.blend
"""
import bpy, sys, math, random
from mathutils import Vector, Matrix

src, dst = sys.argv[-2], sys.argv[-1]
bpy.ops.wm.open_mainfile(filepath=src)
scn = bpy.context.scene
random.seed(7)

FPS, FRAMES = 24, 240
SPEED = 110.0                       # unités/s (~2,3 unités = 1 m -> ~170 km/h)
scn.render.fps = FPS; scn.frame_start = 1; scn.frame_end = FRAMES; scn.frame_set(1)
DIST = SPEED * FRAMES / FPS
CAR_C = Vector((2.5, -27.4, 0.0))   # centre de la voiture au sol

def wbb(o):
    p = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return Vector([min(v[i] for v in p) for i in range(3)]), Vector([max(v[i] for v in p) for i in range(3)])

def new_empty(name, loc):
    e = bpy.data.objects.new(name, None); scn.collection.objects.link(e); e.location = loc
    return e

def set_parent(child, parent):
    bpy.context.view_layer.update()      # matrices à jour pour les objets tout juste créés
    mw = child.matrix_world.copy()
    child.parent = parent; child.parent_type = "OBJECT"
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    child.matrix_world = mw

def lin(obj):
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves if hasattr(obj.animation_data.action, "fcurves") else []:
            for k in fc.keyframe_points: k.interpolation = "LINEAR"

def key_linear(obj, path, frames_values, index=-1):
    for f, v in frames_values:
        if index >= 0:
            getattr(obj, path)[index] = v
        else:
            setattr(obj, path, v)
        obj.keyframe_insert(path, frame=f, index=index)
    set_interp(obj, "LINEAR")

def set_interp(idblock, mode):
    ad = idblock.animation_data
    if not ad or not ad.action: return
    act = ad.action
    curves = []
    if hasattr(act, "fcurves"):
        curves = list(act.fcurves)
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for bag in strip.channelbags:
                curves += list(bag.fcurves)
    for fc in curves:
        for k in fc.keyframe_points: k.interpolation = mode

bpy.context.view_layer.update()
car_objs = list(scn.objects)

# ---------- roues qui tournent ----------
AXLES = []
for tire in ("pneu1.000", "pneu1.001", "pneu1.002", "pneu1.003"):
    mn, mx = wbb(bpy.data.objects[tire])
    AXLES.append(((mn + mx) / 2, (mx.z - mn.z) / 2))
spinners = []
for center, radius in AXLES:
    hub = new_empty("Moyeu", center)
    parts = []
    for o in car_objs:
        if o.type != "MESH": continue
        mn, mx = wbb(o); c = (mn + mx) / 2
        size = mx - mn
        if (c - center).length < 0.6 and max(size) < 2.0 and \
           not any(s.material and s.material.name.startswith("Etrier") for s in o.material_slots):
            parts.append(o)
    # les étriers étaient enfants du pneu : on les détache pour qu'ils ne tournent pas
    for o in car_objs:
        if o.parent in parts and o not in parts:
            mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    for o in parts:
        # fige lattice/edge split pour que la roue tourne sans se déformer
        if o.modifiers:
            dg = bpy.context.evaluated_depsgraph_get()
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
            mw = o.matrix_world.copy()
            o.modifiers.clear(); o.data = me
            o.parent = None; o.matrix_world = mw
        set_parent(o, hub)
    spinners.append((hub, radius, [p.name for p in parts]))
    print("roue", [round(x, 2) for x in center], "r=", round(radius, 2), [p.name for p in parts])

# ---------- rig de la voiture ----------
rig = new_empty("Rig_Voiture", CAR_C)
for o in car_objs + [h for h, _, _ in spinners]:
    if o.parent is None and o is not rig:
        set_parent(o, rig)
key_linear(rig, "location", [(1, CAR_C.y), (FRAMES, CAR_C.y - DIST)], index=1)
scn.frame_set(1)                    # le fichier d'origine s'ouvrait à l'image 3
for hub, r, _ in spinners:
    ang = DIST / r
    key_linear(hub, "rotation_euler", [(1, 0.0), (FRAMES, ang)], index=0)
# légère suspension (caisse seulement : objets non-roues)
body_pivot = None

# ---------- matériaux de décor ----------
def principled(name, color, rough=0.5, metal=0.0, emit=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit[0], 1); b.inputs["Emission Strength"].default_value = emit[1]
    return m

def asphalt():
    m = bpy.data.materials.new("Asphalte_Mouille"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 0.08; n1.inputs["Detail"].default_value = 4
    n2 = nt.nodes.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 60; n2.inputs["Detail"].default_value = 8
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"]); nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")            # flaques : zones lisses
    ramp.color_ramp.elements[0].position = 0.45; ramp.color_ramp.elements[0].color = (0.04, 0.04, 0.04, 1)
    ramp.color_ramp.elements[1].position = 0.6;  ramp.color_ramp.elements[1].color = (0.45, 0.45, 0.45, 1)
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Roughness"])
    col = nt.nodes.new("ShaderNodeValToRGB")
    col.color_ramp.elements[0].color = (0.012, 0.012, 0.014, 1); col.color_ramp.elements[1].color = (0.05, 0.05, 0.055, 1)
    nt.links.new(n2.outputs["Fac"], col.inputs["Fac"]); nt.links.new(col.outputs["Color"], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.15
    nt.links.new(n2.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m

ROAD = asphalt()
LINE = principled("Marquage", (0.8, 0.8, 0.75), rough=0.4)
RAIL = principled("Glissiere", (0.5, 0.5, 0.52), rough=0.35, metal=1.0)
POLE = principled("Lampadaire", (0.1, 0.1, 0.11), rough=0.4, metal=0.8)
LAMP = principled("Ampoule", (1, 1, 1), emit=((1.0, 0.62, 0.25), 60))
GRASS = principled("Bas_cote", (0.01, 0.015, 0.01), rough=0.9)

Y0, Y1 = CAR_C.y + 200, CAR_C.y - DIST - 400
L = Y0 - Y1; YC = (Y0 + Y1) / 2
ROAD_X, ROAD_W = -1.5, 28.0       # voiture sur la voie de droite (x≈2.5)

def box(name, loc, size, mat):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    o = bpy.context.active_object; o.name = name
    o.scale = (size[0] / 2, size[1] / 2, size[2] / 2); bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(mat); return o

box("Route", (ROAD_X, YC, -0.05), (ROAD_W, L, 0.1), ROAD)
box("BasCote_G", (ROAD_X - ROAD_W / 2 - 40, YC, -0.06), (80, L, 0.1), GRASS)
box("BasCote_D", (ROAD_X + ROAD_W / 2 + 40, YC, -0.06), (80, L, 0.1), GRASS)
for x in (ROAD_X - ROAD_W / 2 + 1.0, ROAD_X + ROAD_W / 2 - 1.0):
    box("LigneBord", (x, YC, 0.005), (0.35, L, 0.02), LINE)
# pointillés centraux (un tiret + array)
d = box("Tiret", (ROAD_X, Y0, 0.005), (0.35, 7.0, 0.02), LINE)
a = d.modifiers.new("Array", "ARRAY"); a.relative_offset_displace = (0, -2.6, 0); a.count = int(L / 18.2)
# glissières
for x in (ROAD_X - ROAD_W / 2 - 1.5, ROAD_X + ROAD_W / 2 + 1.5):
    box("Glissiere", (x, YC, 1.4), (0.15, L, 0.6), RAIL)
    p = box("Poteau", (x, Y0, 0.7), (0.2, 0.2, 1.4), POLE)
    a = p.modifiers.new("Array", "ARRAY"); a.use_relative_offset = False; a.use_constant_offset = True
    a.constant_offset_displace = (0, -8, 0); a.count = int(L / 8)

# lampadaires alternés des deux côtés
SPACING = 45.0
y = Y0; side = 1; n = 0
while y > Y1:
    x = ROAD_X + side * (ROAD_W / 2 + 3)
    box("Mat", (x, y, 7.5), (0.35, 0.35, 15), POLE)
    box("Bras", (x - side * 3, y, 15), (6, 0.3, 0.3), POLE)
    box("Tete", (x - side * 5.5, y, 14.8), (2.2, 0.8, 0.3), LAMP)
    ld = bpy.data.lights.new("Eclairage", "SPOT"); ld.energy = 90000; ld.spot_size = math.radians(120)
    ld.spot_blend = 0.6; ld.color = (1.0, 0.62, 0.3); ld.shadow_soft_size = 0.8
    lo = bpy.data.objects.new("Eclairage", ld); scn.collection.objects.link(lo)
    lo.location = (x - side * 5.5, y, 14.4)
    y -= SPACING; side = -side; n += 1
print("lampadaires:", n)

# ---------- phares de la voiture (lumière réelle sur la route) ----------
for dx in (-1.6, 1.6):
    ld = bpy.data.lights.new("PhareSpot", "SPOT"); ld.energy = 25000; ld.spot_size = math.radians(55)
    ld.spot_blend = 0.5; ld.color = (0.85, 0.92, 1.0); ld.shadow_soft_size = 0.2
    lo = bpy.data.objects.new("PhareSpot", ld); scn.collection.objects.link(lo)
    lo.location = (CAR_C.x + dx, -32.5, 1.2); lo.rotation_euler = (math.radians(-80), 0, 0)
    # spot pointe vers -Z par défaut ; rotation X -80° -> vers -Y (avant) et un peu vers le sol
    lo.rotation_euler = (math.radians(80), 0, math.radians(180))
    set_parent(lo, rig)
ld = bpy.data.lights.new("LueurFeux", "AREA"); ld.energy = 800; ld.size = 4; ld.color = (1.0, 0.05, 0.02)
lo = bpy.data.objects.new("LueurFeux", ld); scn.collection.objects.link(lo)
lo.location = (CAR_C.x, -21.5, 1.4); lo.rotation_euler = (math.radians(90), 0, 0); set_parent(lo, rig)   # éclaire vers l'arrière

for name, loc, e, size, col in (("Lune", (2.5, -27.4, 18), 6000, 20, (0.55, 0.65, 1.0)),
                                 ("Reflet", (-12, -27.4, 6), 2500, 12, (0.7, 0.8, 1.0))):
    ld = bpy.data.lights.new(name, "AREA"); ld.energy = e; ld.size = size; ld.color = col
    lo = bpy.data.objects.new(name, ld); scn.collection.objects.link(lo); lo.location = loc
    lo.rotation_euler = (Vector((2.5, -27.4, 0.8)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    set_parent(lo, rig)

# ---------- flammes d'échappement ----------
def flame_material():
    m = bpy.data.materials.new("Flamme"); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    noise = nt.nodes.new("ShaderNodeTexNoise"); noise.noise_dimensions = "4D"
    noise.inputs["Scale"].default_value = 4.0; noise.inputs["Detail"].default_value = 6; noise.inputs["Distortion"].default_value = 1.5
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])
    noise.inputs["W"].default_value = 0
    noise.inputs["W"].keyframe_insert("default_value", frame=1)
    noise.inputs["W"].default_value = 60
    noise.inputs["W"].keyframe_insert("default_value", frame=FRAMES)
    # gradient le long du cône (Z généré : 0 à la sortie, 1 au bout)
    inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    nt.links.new(sep.outputs["Z"], inv.inputs[1])
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    nt.links.new(noise.outputs["Fac"], mul.inputs[0]); nt.links.new(inv.outputs[0], mul.inputs[1])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position = 0.12; e[0].color = (0, 0, 0, 0)
    e[1].position = 0.85; e[1].color = (1.0, 0.85, 0.55, 1)
    mid = ramp.color_ramp.elements.new(0.25); mid.color = (0.9, 0.12, 0.01, 1)
    mid2 = ramp.color_ramp.elements.new(0.5); mid2.color = (1.0, 0.4, 0.04, 1)
    nt.links.new(mul.outputs[0], ramp.inputs["Fac"])
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 18
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(ramp.outputs["Alpha"], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    set_interp(m.node_tree, "LINEAR")
    return m

FLAME = flame_material()
EXH_Y, EXH_Z = -21.85, 0.86
# rafales : (image de début, durée)
BURSTS = [(118, 6), (131, 5), (176, 7), (190, 4), (199, 8), (214, 5), (226, 6)]
flames = []
for dx in (-0.32, 0.0, 0.32):
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.11, radius2=0.24, depth=2.4,
                                    location=(CAR_C.x + dx, EXH_Y + 1.2, EXH_Z), rotation=(math.radians(-90), 0, 0))
    c = bpy.context.active_object; c.name = "Flamme"
    c.data.materials.append(FLAME)
    sub = c.modifiers.new("Sub", "SUBSURF"); sub.levels = 2; sub.render_levels = 2
    disp_tex = bpy.data.textures.new("FlammeBruit", "CLOUDS"); disp_tex.noise_scale = 0.25
    dm = c.modifiers.new("Disp", "DISPLACE"); dm.texture = disp_tex; dm.strength = 0.06
    set_parent(c, rig)
    c.visible_shadow = False
    flames.append(c)
# lumière de flamme
fl = bpy.data.lights.new("LueurFlamme", "POINT"); fl.color = (1.0, 0.45, 0.1); fl.shadow_soft_size = 0.5
flo = bpy.data.objects.new("LueurFlamme", fl); scn.collection.objects.link(flo)
flo.location = (CAR_C.x, EXH_Y + 1.8, EXH_Z + 0.1); set_parent(flo, rig)

def burst_keys():
    for c in flames:
        c.scale = (0, 0, 0); c.keyframe_insert("scale", frame=1)
    fl.energy = 0; fl.keyframe_insert("energy", frame=1)
    for start, dur in BURSTS:
        peak = start + 1
        for c in flames:
            s = random.uniform(0.8, 1.25)
            c.scale = (0, 0, 0); c.keyframe_insert("scale", frame=start - 1)
            c.scale = (1.1 * s, 1.1 * s, 1.3 * s); c.keyframe_insert("scale", frame=peak)
            c.scale = (0.8 * s, 0.8 * s, 1.0 * s); c.keyframe_insert("scale", frame=start + dur - 1)
            c.scale = (0, 0, 0); c.keyframe_insert("scale", frame=start + dur)
        fl.energy = 0; fl.keyframe_insert("energy", frame=start - 1)
        fl.energy = 2500; fl.keyframe_insert("energy", frame=peak)
        fl.energy = 1500; fl.keyframe_insert("energy", frame=start + dur - 1)
        fl.energy = 0; fl.keyframe_insert("energy", frame=start + dur)
burst_keys()
for c in flames: set_interp(c, "LINEAR")
set_interp(fl, "CONSTANT"); set_interp(fl, "LINEAR")

# ---------- ciel de nuit ----------
w = scn.world; nt = w.node_tree
bg = nt.nodes["Background"]
for l in list(bg.inputs["Color"].links): nt.links.remove(l)
sky = nt.nodes.new("ShaderNodeTexGradient"); sky.gradient_type = "LINEAR"
tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.5; ramp.color_ramp.elements[0].color = (0.035, 0.03, 0.05, 1)   # horizon (halo de ville)
ramp.color_ramp.elements[1].position = 0.75; ramp.color_ramp.elements[1].color = (0.002, 0.003, 0.012, 1)
nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 1.0

# ---------- caméras (3 plans) ----------
def camera(name, offset, target_offset, lens):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.clip_end = 3000
    cam = bpy.data.objects.new(name, cd); scn.collection.objects.link(cam)
    cam.location = CAR_C + Vector(offset)
    cam.rotation_euler = ((CAR_C + Vector(target_offset)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    set_parent(cam, rig)
    # tremblement léger
    for i in range(3):
        cam.keyframe_insert("location", index=i, frame=1)
    return cam

camA = camera("Plan_Avant", (-7.5, -17, 1.3), (0, -2, 1.0), 28)        # 3/4 avant, ras du sol
camB = camera("Plan_Profil", (-17, 0, 1.6), (0, 0, 1.0), 32)            # profil travelling
camC = camera("Plan_Arriere", (3.2, 19, 1.3), (0, 2.5, 0.9), 40)        # poursuite arrière basse
# dolly : le plan avant recule doucement, le plan arrière se rapproche
for cam, a, b, f0, f1 in ((camA, -17, -14, 1, 80), (camC, 19, 15, 161, 240), (camB, 2.5, -2.5, 81, 160)):
    base = cam.location.copy()
    cam.location.y = CAR_C.y + a + (base.y - (CAR_C.y + a)) if False else cam.location.y
    cam.keyframe_insert("location", index=1, frame=f0)
    cam.location.y += (b - a); cam.keyframe_insert("location", index=1, frame=f1)
    set_interp(cam, "BEZIER")
    ad = cam.animation_data
    act = ad.action
    curves = list(getattr(act, "fcurves", []))
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for bag in strip.channelbags: curves += list(bag.fcurves)
    for fc in curves:
        if fc.data_path == "location" and fc.array_index in (0, 2):
            nm = fc.modifiers.new("NOISE"); nm.scale = 6; nm.strength = 0.06; nm.phase = random.uniform(0, 50)

for f, cam in ((1, camA), (81, camB), (161, camC)):
    mk = scn.timeline_markers.new(cam.name, frame=f); mk.camera = cam
scn.camera = camA

# ---------- rendu ----------
r = scn.render
r.engine = "CYCLES"; scn.cycles.device = "CPU"
scn.cycles.samples = 48; scn.cycles.use_denoising = True
scn.cycles.max_bounces = 6; scn.cycles.transparent_max_bounces = 16
r.use_motion_blur = True; r.motion_blur_shutter = 0.5
r.resolution_x, r.resolution_y, r.resolution_percentage = 1280, 720, 100
r.use_compositing = False
scn.view_settings.view_transform = "AgX"; scn.view_settings.look = "AgX - Punchy"; scn.view_settings.exposure = 0.3
r.image_settings.file_format = "PNG"
bpy.ops.wm.save_as_mainfile(filepath=dst, compress=True)
print("OK", dst)
