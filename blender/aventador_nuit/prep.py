"""Étape 1 : prépare l'Aventador (fichier de l'utilisateur, modèle de Papa_Dragon, CC BY 3.0).
- supprime le garage, ferme les portes, repeint la voiture et remplace les matériaux à textures manquantes.
Usage : python3 prep.py entree.blend sortie.blend
"""
import bpy, sys, math
from mathutils import Vector

src, dst = sys.argv[-2], sys.argv[-1]
bpy.ops.wm.open_mainfile(filepath=src)
scn = bpy.context.scene

def in_car(o):
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return all(-1 < p.x < 6 and -34 < p.y < -21 and -1 < p.z < 5 for p in pts)

# --- garage ---
def rooted_in_car(o):
    while o.parent: o = o.parent
    return o.name == "Armature"
keep = {o for o in scn.objects if (in_car(o) or rooted_in_car(o)) and o.type != "CAMERA"}
for o in list(scn.objects):
    if o not in keep:
        bpy.data.objects.remove(o, do_unlink=True)

# --- portes : remet les os des portes en position de repos (fermées) ---
arm = bpy.data.objects["Armature"]
for b in ("Bone", "Bone.001", "Bone.002", "Bone.005"):   # Bone.005 = direction (roues avant braquées)
    pb = arm.pose.bones[b]
    pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.location = (0, 0, 0)

# la porte gauche (Bone.002) reste pivotée autour d'un axe vertical :
# on cherche l'angle qui la rend symétrique de la porte droite (Plane.030).
from mathutils import Quaternion
def wbb(o):
    p = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return [min(v[i] for v in p) for i in range(3)], [max(v[i] for v in p) for i in range(3)]
bpy.context.view_layer.update()
body = bpy.data.objects["car"]; bmn, bmx = wbb(body); cx = (bmn[0] + bmx[0]) / 2
rmn, rmx = wbb(bpy.data.objects["Plane.030"])
target = (2 * cx - rmx[0], 2 * cx - rmn[0], rmn[1], rmx[1])
door, pb = bpy.data.objects["Plane.000"], arm.pose.bones["Bone.002"]
best = None
for axis in ("X", "Y", "Z"):
    for deg in range(-90, 91):
        pb.rotation_quaternion = Quaternion(Vector({"X": (1,0,0), "Y": (0,1,0), "Z": (0,0,1)}[axis]), math.radians(deg))
        bpy.context.view_layer.update()
        mn, mx = wbb(door)
        err = abs(mn[0]-target[0]) + abs(mx[0]-target[1]) + abs(mn[1]-target[2]) + abs(mx[1]-target[3]) + abs(mx[2]-rmx[2])
        if best is None or err < best[0]: best = (err, axis, deg)
print("porte gauche: axe", best[1], "angle", best[2], "écart", round(best[0], 3))
pb.rotation_quaternion = Quaternion(Vector({"X": (1,0,0), "Y": (0,1,0), "Z": (0,0,1)}[best[1]]), math.radians(best[2]))

# --- matériaux ---
def principled(name, color, metal=0.0, rough=0.4, coat=0.0, emit=None, alpha=1.0, flake=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.03
    b.inputs["Alpha"].default_value = alpha
    if emit:
        b.inputs["Emission Color"].default_value = (*emit[0], 1)
        b.inputs["Emission Strength"].default_value = emit[1]
    if flake:  # paillettes métallisées
        n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 900
        bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.04
        nt.links.new(n.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m

PAINT   = principled("Peinture_BleuElectrique", (0.005, 0.06, 0.55), metal=0.75, rough=0.28, coat=1.0, flake=True)
BLACK   = principled("NoirBrillant", (0.01, 0.01, 0.012), rough=0.25, coat=0.6)
MATTE   = principled("NoirMat", (0.015, 0.015, 0.015), rough=0.6)
METAL   = principled("Metal", (0.55, 0.55, 0.56), metal=1.0, rough=0.3)
RIM     = principled("Jante_Argent", (0.45, 0.46, 0.48), metal=1.0, rough=0.2)
TIRE    = principled("Pneu", (0.018, 0.018, 0.018), rough=0.8)
CALIPER = principled("Etrier_Orange", (0.95, 0.35, 0.02), rough=0.3, coat=0.5)
HEAD    = principled("Phare_LED", (1, 1, 1), emit=((0.8, 0.9, 1.0), 40))
TAIL    = principled("Feu_Arriere", (0.5, 0.0, 0.0), emit=((1.0, 0.03, 0.0), 35))
DASH    = principled("Tableau", (0.01, 0.01, 0.01), rough=0.5, emit=((0.1, 0.4, 1.0), 0.6))

REPLACE = {
    "carpaint": PAINT, "carpaint.005": PAINT, "carpaint.006": PAINT, "carpaint.008": PAINT,
    "etiquette": PAINT,          # ancienne livrée/image -> peinture unie
    "logo": BLACK,               # pas de logo de marque
    "holdout": BLACK,            # les holdout rendaient des trous noirs
    "Material.008": DASH, "disque": METAL, "pneu.002": TIRE, "jante": RIM,
    "etrier": CALIPER, "pneu": TIRE, "pneu.001": TIRE,
    "plastique": MATTE, "plastique.002": BLACK, "grille": MATTE, "noirvitre": BLACK, "light": HEAD, "backlight": TAIL, "immatriculation": MATTE,
}
for o in scn.objects:
    if o.type in ("MESH", "CURVE", "FONT"):
        for slot in o.material_slots:
            if slot.material and slot.material.name in REPLACE:
                slot.material = REPLACE[slot.material.name]
# supprime le texte (plaque) dont la police manque
for o in [o for o in scn.objects if o.type == "FONT"]:
    bpy.data.objects.remove(o, do_unlink=True)

# restant : tout matériau qui référence encore une image manquante -> noir mat
for m in bpy.data.materials:
    if m.node_tree and any(n.type == "TEX_IMAGE" and n.image and not n.image.packed_file and not n.image.has_data
                           for n in m.node_tree.nodes):
        print("image manquante encore dans", m.name)

print("objets gardés:", len(scn.objects))
bpy.ops.outliner.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=dst, compress=True)
print("OK", dst)
