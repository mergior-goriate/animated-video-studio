import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from blender_character_adapter import apply_blend, build_config


def run_scene(scene, expression):
    subprocess.run(["blender", "-b", "--factory-startup", "--python-exit-code", "1",
                    "--python-expr", "import bpy, sys, math\npath=sys.argv[-1]\n" + expression,
                    "--", str(scene)], check=True, timeout=90)


@unittest.skipUnless(shutil.which("blender"), "Blender required")
class BlenderRuntimeTests(unittest.TestCase):
    def test_bone_and_face_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "rig.blend"
            output = Path(tmp) / "animated.blend"
            run_scene(source, """
face = bpy.data.objects['Cube']
face.shape_key_add(name='Basis')
face.shape_key_add(name='Smile')
bpy.ops.object.armature_add()
bpy.ops.wm.save_as_mainfile(filepath=path)
""")
            original = source.read_bytes()
            report = {"engine": "CAIE", "motion_plan": {"duration": 2, "fps": 24,
                      "clips": [{"action": "nod", "start": 0.5, "duration": 0.5}]},
                      "rig_events": [{"channel": "mouth", "value": "A", "time": 0.5, "end": 1}]}
            mapping = {"armature": "Armature", "actions": {"nod": {
                       "target": {"type": "bone", "bone": "Bone"}, "value": 30}},
                       "channels": {"mouth": {"A": {"target": {
                           "type": "shapekey", "object": "Cube", "key": "Smile"}}}}}
            apply_blend(build_config(report, mapping, source, output))
            self.assertEqual(original, source.read_bytes())
            run_scene(output, """
bpy.ops.wm.open_mainfile(filepath=path)
bone = bpy.data.objects['Armature'].pose.bones['Bone']
key = bpy.data.objects['Cube'].data.shape_keys.key_blocks['Smile']
for frame, weight in [(1, 0), (12, 0), (13, 1), (25, 0)]:
    bpy.context.scene.frame_set(frame)
    assert abs(bone.rotation_euler.z - math.radians(30)*weight) < 1e-5
    assert abs(key.value - weight) < 1e-5
""")
