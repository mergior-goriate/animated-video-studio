import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from blender_character_adapter import apply_blend, build_config


def run_scene(scene, expression):
    subprocess.run(
        [
            "blender", "-b", "--factory-startup", "--python-exit-code", "1",
            "--python-expr", "import bpy, sys, math\npath=sys.argv[-1]\n" + expression,
            "--", str(scene),
        ],
        check=True,
        timeout=120,
    )


@unittest.skipUnless(shutil.which("blender"), "Blender required")
class BlenderRuntimeTests(unittest.TestCase):
    def test_bone_face_animation_and_source_preservation_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "rig.blend"
            output = Path(tmp) / "animated.blend"

            run_scene(source, """
face = bpy.data.objects['Cube']
face.name = 'Face'
face.shape_key_add(name='Basis')
face.shape_key_add(name='Mouth_A')
face.shape_key_add(name='Blink')
material = bpy.data.materials.new(name='CharacterMaterial')
face.data.materials.clear()
face.data.materials.append(material)

bpy.ops.object.armature_add()
arm = bpy.data.objects['Armature']
bone = arm.pose.bones['Bone']
bone.rotation_euler.z = 0.1
bone.keyframe_insert(data_path='rotation_euler', frame=1)
assert arm.animation_data and arm.animation_data.action
original_action_name = arm.animation_data.action.name
bpy.context.scene.render.fps = 24
bpy.ops.wm.save_as_mainfile(filepath=path)
""")
            original_bytes = source.read_bytes()

            report = {
                "engine": "CAIE",
                "motion_plan": {
                    "duration": 2,
                    "fps": 24,
                    "clips": [{
                        "action": "nod", "start": 0.5,
                        "duration": 0.5, "intensity": 1,
                    }],
                },
                "rig_events": [
                    {"channel": "mouth", "value": "A", "time": 0.5, "end": 1.0},
                    {"channel": "eye_action", "value": "blink", "time": 1.1, "end": 1.25},
                ],
            }
            mapping = {
                "armature": "Armature",
                "actions": {
                    "nod": {
                        "target": {
                            "type": "bone", "bone": "Bone",
                            "channel": "rotation_euler", "index": 2,
                        },
                        "value": 30,
                    }
                },
                "channels": {
                    "mouth": {
                        "A": {
                            "target": {
                                "type": "shapekey", "object": "Face", "key": "Mouth_A",
                            }
                        }
                    },
                    "eye_action": {
                        "blink": {
                            "target": {
                                "type": "shapekey", "object": "Face", "key": "Blink",
                            }
                        }
                    },
                },
            }

            result = apply_blend(build_config(report, mapping, source, output))
            self.assertEqual(result["status"], "applied")
            self.assertTrue(output.is_file())
            self.assertEqual(original_bytes, source.read_bytes())

            run_scene(output, """
bpy.ops.wm.open_mainfile(filepath=path)
scene = bpy.context.scene
arm = bpy.data.objects['Armature']
face = bpy.data.objects['Face']
bone = arm.pose.bones['Bone']
keys = face.data.shape_keys.key_blocks

assert arm.animation_data is not None
assert arm.animation_data.action is not None
assert arm.animation_data.action.name.startswith('AVS CAIE Performance')
if hasattr(arm.animation_data.action, "slots"):
    assert arm.animation_data.action_slot is not None
    assert face.data.shape_keys.animation_data.action_slot is not None
assert len(arm.animation_data.nla_tracks) == 1
preserved = arm.animation_data.nla_tracks[0].strips[0].action
assert preserved is not None
assert len(preserved.fcurves) >= 1
assert face.data.materials[0].name == 'CharacterMaterial'
assert 'Basis' in keys and 'Mouth_A' in keys and 'Blink' in keys

for frame, weight in [(13, 1), (25, 0)]:
    scene.frame_set(frame)
    assert abs(bone.rotation_euler.z - math.radians(30)*weight) < 1e-4
    assert abs(keys['Mouth_A'].value - weight) < 1e-4
for frame, weight in [(27, 1), (31, 0)]:
    scene.frame_set(frame)
    assert abs(keys['Blink'].value - weight) < 1e-4

assert scene.frame_end >= 49
""")
