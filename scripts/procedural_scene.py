#!/usr/bin/env python3
"""Create a simple editable Blender scene from a bounded, declarative JSON file."""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path

SCRIPT = '''
import bpy, json, sys
from mathutils import Vector
config, output = sys.argv[sys.argv.index("--")+1:]
with open(config, encoding="utf-8") as file:
    cfg = json.load(file)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.frame_start = 1
scene.frame_end = cfg["frames"]
scene.render.fps = cfg["fps"]
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080
scene.render.resolution_percentage = 100
for spec in cfg["objects"]:
    if spec["kind"] == "cube":
        bpy.ops.mesh.primitive_cube_add()
    elif spec["kind"] == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16)
    else:
        bpy.ops.mesh.primitive_cylinder_add(vertices=32)
    obj = bpy.context.object
    obj.name = spec["name"]
    obj.location = spec["location"]
    obj.scale = spec["scale"]
    mat = bpy.data.materials.new(spec["name"]+" material")
    mat.diffuse_color = (*spec["color"], 1)
    obj.data.materials.append(mat)
    obj.keyframe_insert(data_path="location", frame=1)
    for key in spec["motion"]:
        obj.location = key["location"]
        obj.keyframe_insert(data_path="location", frame=key["frame"])
def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()
bpy.ops.object.camera_add(location=cfg["camera"])
camera=bpy.context.object
aim(camera,cfg["look_at"])
scene.camera=camera
for location,energy in (((4,-4,6),1500),((-4,-2,3),1000),((0,4,6),1200)):
    bpy.ops.object.light_add(type="AREA", location=location)
    light=bpy.context.object
    light.data.energy=energy
    light.data.size=5
    aim(light,cfg["look_at"])
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=output)
'''


def vector(value, low=-1000, high=1000):
    if (not isinstance(value,list) or len(value)!=3 or
            any(type(x) not in (int,float) or not math.isfinite(x) or not low<=x<=high for x in value)):
        raise ValueError("Invalid three-component vector.")
    return value


def validate(cfg):
    if not isinstance(cfg,dict):
        raise ValueError("Scene must be an object.")
    fps,frames=cfg.get("fps",30),cfg.get("frames",120)
    if type(fps) is not int or not 1<=fps<=60 or type(frames) is not int or not 1<=frames<=1800:
        raise ValueError("Invalid timeline range.")
    objects=cfg.get("objects")
    if not isinstance(objects,list) or not 1<=len(objects)<=100:
        raise ValueError("Provide 1-100 objects.")
    normalized=[]
    names=set()
    for obj in objects:
        name,kind=obj["name"],obj["kind"]
        if not isinstance(name,str) or not 1<=len(name)<=64 or name in names or kind not in ("cube","sphere","cylinder"):
            raise ValueError("Invalid primitive or object name.")
        names.add(name)
        motion=[]
        previous=1
        for key in obj.get("motion",[]):
            frame=key["frame"]
            if type(frame) is not int or not previous<frame<=frames:
                raise ValueError("Motion frames must strictly increase after frame 1.")
            previous=frame
            motion.append({"frame":frame,"location":vector(key["location"])})
        normalized.append({"name":name,"kind":kind,"location":vector(obj.get("location",[0,0,0])),
                           "scale":vector(obj.get("scale",[1,1,1]),0.001,100),
                           "color":vector(obj.get("color",[0.3,0.5,0.8]),0,1),"motion":motion})
    camera=vector(cfg.get("camera",[8,-8,6]))
    target=vector(cfg.get("look_at",[0,0,0]))
    if camera==target:
        raise ValueError("Camera cannot coincide with target.")
    return {"objects":normalized,"camera":camera,"look_at":target,"fps":fps,"frames":frames}


def create(cfg,output,executable=None):
    config=validate(cfg)
    if output.suffix.lower()!=".blend" or output.exists() or output.is_symlink():
        raise ValueError("Use a new .blend destination.")
    blender=executable or shutil.which("blender")
    if not blender:
        raise RuntimeError("Install Blender and add it to PATH.")
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        script=root/"scene.py"
        scene=root/"scene.blend"
        data=root/"config.json"
        script.write_text(SCRIPT,encoding="utf-8")
        data.write_text(json.dumps(config),encoding="utf-8")
        subprocess.run([blender,"--background","--factory-startup","--disable-autoexec",
                        "--python-exit-code","1","--python",str(script),"--",str(data),str(scene)],
                       check=True,timeout=180)
        if not scene.is_file() or scene.stat().st_size==0:
            raise RuntimeError("Blender produced no scene.")
        with scene.open("rb") as source, output.open("xb") as target:
            shutil.copyfileobj(source,target)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    try:
        create(json.loads(args.config.read_text(encoding="utf-8")),args.output)
        return 0
    except (ValueError,KeyError,TypeError,OSError,RuntimeError,subprocess.SubprocessError) as exc:
        parser.exit(2,f"Error: {exc}\n")


if __name__=="__main__":
    raise SystemExit(main())
