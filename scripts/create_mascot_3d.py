"""Build an editable, stylised 3D interpretation of a bundled mascot."""
from __future__ import annotations

import argparse
import sys
from math import pi
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from add_character import CHARACTERS


def material(name, rgb):
    result = bpy.data.materials.new(name)
    result.diffuse_color = (*rgb, 1)
    return result


def attach(obj, parent):
    if parent is not None:
        obj.parent = parent
        obj.matrix_parent_inverse = parent.matrix_world.inverted()
    return obj


def joint(name, location, parent=None):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    bpy.context.view_layer.update()
    return attach(obj, parent)


def finish(name, colour, scale, parent):
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(colour)
    for face in obj.data.polygons:
        face.use_smooth = True
    return attach(obj, parent)


def oval(name, location, scale, colour, parent=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, location=location)
    return finish(name, colour, scale, parent)


def rim(name, location, scale, colour, parent, rotation=(pi / 2, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(
        major_segments=32, minor_segments=10, location=location, rotation=rotation,
        major_radius=1, minor_radius=0.10,
    )
    return finish(name, colour, scale, parent)


def prop_box(name, location, scale, colour, parent):
    bpy.ops.mesh.primitive_cube_add(size=2, location=location)
    obj = finish(name, colour, scale, parent)
    bevel = obj.modifiers.new("Rounded edges", "BEVEL")
    bevel.width = 0.15
    bevel.segments = 3
    obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj


def make_character(role):
    blue = material("Cobalt", (0.035, 0.11, 0.58))
    white = material("Ivory", (0.91, 0.93, 0.98))
    skin = material("Warm brown", (0.56, 0.29, 0.12))
    black = material("Navy ink", (0.035, 0.024, 0.055))
    iris = material("Blue eyes", (0.08, 0.28, 0.64))
    green = material("Circuit green", (0.026, 0.29, 0.09))
    jacket, trousers = {
        "presenter": (blue, blue),
        "researcher": (white, blue),
        "ecologist": (material("Olive vest", (0.19, 0.23, 0.09)),
                      material("Field khaki", (0.36, 0.27, 0.15))),
        "astronaut": (white, white),
        "maker": (material("Workshop navy", (0.035, 0.075, 0.16)), blue),
        "archivist": (material("Cardigan", (0.06, 0.16, 0.34)), blue),
    }[role]
    hips = joint("Body root", (0, 0, 0))
    chest = joint("Torso pivot", (0, 0, 0.97), hips)
    head = joint("Head pivot", (0, 0, 1.57), chest)
    oval("Jacket", (0, 0, 1.24), (0.35, 0.23, 0.39), jacket, chest)
    oval("Front panel", (0, -0.222, 1.27), (0.07, 0.02, 0.31), white if jacket != white else blue, chest)
    oval("Backpack", (0, 0.25, 1.29), (0.28, 0.18, 0.32), blue, chest)
    oval("Neck", (0, 0, 1.57), (0.12, 0.11, 0.16), skin, chest)
    oval("Face", (0, 0, 1.99), (0.43, 0.34, 0.47), skin, head)
    oval("Cap", (0, 0.035, 2.25), (0.453, 0.355, 0.28), blue, head)
    oval("Cap band", (0, -0.005, 2.294), (0.457, 0.366, 0.057), white, head)
    oval("Nose", (0, -0.353, 1.97), (0.072, 0.075, 0.061), skin, head)
    mouth = oval("Mouth control", (0, -0.322, 1.82), (0.122, 0.027, 0.044), black, head)
    oval("Glasses bridge", (0, -0.365, 2.049), (0.088, 0.018, 0.019), blue, head)
    arms = []
    for side in (-1, 1):
        x = side * 0.177
        oval("Eye", (x, -0.317, 2.05), (0.114, 0.055, 0.111), white, head)
        oval("Iris", (x, -0.365, 2.05), (0.069, 0.021, 0.074), iris, head)
        oval("Pupil", (x + 0.006, -0.382, 2.055), (0.042, 0.011, 0.044), black, head)
        oval("Eye highlight", (x - 0.015, -0.393, 2.082), (0.015, 0.006, 0.016), white, head)
        rim("Round glasses", (x, -0.371, 2.056), (0.138, 0.135, 0.15), blue, head)
        oval("Brow", (x, -0.307, 2.221), (0.096, 0.025, 0.021), black, head)
        oval("Headphone", (side * 0.421, -0.017, 2.071), (0.086, 0.127, 0.165), white, head)
        leg = joint("Hip joint", (side * 0.144, 0, 0.88), hips)
        oval("Trouser leg", (side * 0.144, 0, 0.53), (0.138, 0.143, 0.42), trousers, leg)
        oval("Shoe", (side * 0.159, -0.065, 0.14), (0.146, 0.224, 0.125), blue, leg)
        oval("Sole", (side * 0.159, -0.077, 0.082), (0.149, 0.225, 0.055), white, leg)
        shoulder = joint("Shoulder", (side * 0.294, 0, 1.485), chest)
        elbow = joint("Elbow", (side * 0.35, 0, 1.19), shoulder)
        oval("Upper sleeve", (side * 0.327, 0, 1.34), (0.109, 0.112, 0.21), jacket, shoulder)
        oval("Forearm", (side * 0.363, -0.012, 1.075), (0.085, 0.087, 0.16), jacket, elbow)
        oval("Cuff", (side * 0.373, -0.015, 0.949), (0.084, 0.085, 0.069), white, elbow)
        oval("Hand", (side * 0.376, -0.031, 0.879), (0.075, 0.074, 0.105),
             white if role == "astronaut" else skin, elbow)
        arms.append((shoulder, elbow))

    _, prop_hand = arms[1]
    if role == "researcher":
        oval("Sample vial", (0.395, -0.125, 0.86), (0.059, 0.05, 0.119), green, prop_hand)
        oval("Vial cap", (0.395, -0.125, 0.961), (0.062, 0.056, 0.027), blue, prop_hand)
    elif role == "ecologist":
        for x in (0.31, 0.43):
            oval("Binocular tube", (x, -0.142, 0.87), (0.057, 0.12, 0.06), black, prop_hand)
    elif role == "astronaut":
        rim("Helmet collar", (0, 0, 1.615), (0.29, 0.27, 0.27), white, chest, (0, 0, 0))
        prop_box("Suit control panel", (0, -0.246, 1.28), (0.135, 0.045, 0.088), blue, chest)
    else:
        prop_box("Circuit board" if role == "maker" else "Book",
                 (0.398, -0.123, 0.856), (0.084, 0.029, 0.128),
                 green if role == "maker" else blue, prop_hand)
    return chest, head, mouth, arms


def animate(chest, head, mouth, arms, duration, fps):
    left, right = arms
    end = round(duration * fps)
    for phase, turn, lift, bend, open_mouth in (
        (0.00, 0, 0.04, 0.10, 0.028),
        (0.20, -0.16, 0.08, 0.27, 0.056),
        (0.40, -0.21, 0.37, 0.80, 0.037),
        (0.59, -0.13, 0.40, 0.75, 0.060),
        (0.75, -0.03, 0.20, 0.34, 0.035),
        (1.00, 0, 0.04, 0.10, 0.028),
    ):
        frame = 1 + round(phase * (end - 1))
        head.rotation_euler = (-turn / 3, 0, turn)
        chest.rotation_euler = (0, -lift * 0.14, turn * 0.38)
        left[0].rotation_euler = (-lift * 0.16, -0.12 - lift, 0)
        left[1].rotation_euler = (-bend, 0, 0)
        right[0].rotation_euler = (-0.08, 0.11, 0)
        right[1].rotation_euler = (-0.29 - bend * 0.16, 0, 0)
        mouth.scale.z = open_mouth
        for control in (head, chest, *left, *right):
            control.keyframe_insert(data_path="rotation_euler", frame=frame)
        mouth.keyframe_insert(data_path="scale", frame=frame)
    bpy.context.scene.frame_end = end


def stage():
    scene = bpy.context.scene
    target = Vector((0, 0, 1.28))
    bpy.ops.object.camera_add(location=(3.0, -8.8, 3.05))
    camera = bpy.context.object
    camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 5.3
    scene.camera = camera
    for name, location, power, size in (
        ("Key", (-3, -4, 6), 500, 4),
        ("Fill", (4, -2, 3), 260, 4),
        ("Rim", (0, 3, 5), 420, 3),
    ):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = name
        light.rotation_euler = (target - light.location).to_track_quat("-Z", "Y").to_euler()
        light.data.energy = power
        light.data.shape = "DISK"
        light.data.size = size
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    return scene


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--character", required=True, choices=CHARACTERS)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--seconds", type=int, choices=range(1, 31), default=4)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    output = args.output.resolve()
    if output.suffix.lower() != ".blend" or output.exists():
        parser.error("output must be a new .blend file")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = stage()
    scene.render.fps = 24
    animate(*make_character(args.character), args.seconds, scene.render.fps)
    scene.frame_set(1)
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output))


if __name__ == "__main__":
    main()
