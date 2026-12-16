#!/usr/bin/env python3
"""Render an authored Blender scene to MP4 for import into the video timeline."""
from __future__ import annotations
import argparse, json, shutil, subprocess, sys, tempfile
from pathlib import Path
from typing import Any

BLENDER_SCRIPT = r'''
import argparse, json, sys
import bpy
argv = sys.argv[sys.argv.index("--") + 1:]
parser = argparse.ArgumentParser()
parser.add_argument("--config", required=True)
args = parser.parse_args(argv)
cfg = json.load(open(args.config, encoding="utf-8"))
scene = bpy.context.scene
scene.render.resolution_x = cfg["width"]
scene.render.resolution_y = cfg["height"]
scene.render.resolution_percentage = 100
scene.render.fps = cfg["fps"]
scene.frame_start = cfg["start_frame"]
scene.frame_end = cfg["end_frame"]
scene.render.image_settings.file_format = "FFMPEG"
scene.render.ffmpeg.format = "MPEG4"
scene.render.ffmpeg.codec = "H264"
scene.render.ffmpeg.constant_rate_factor = "HIGH"
scene.render.filepath = cfg["output_without_extension"]
scene.render.use_file_extension = True
bpy.ops.render.render(animation=True)
'''

def build_config(output: Path, fps: int, start_frame: int, end_frame: int,
                 width: int, height: int) -> dict[str, Any]:
    if fps <= 0 or start_frame < 0 or end_frame < start_frame or width <= 0 or height <= 0:
        raise ValueError("fps, frame range and output dimensions are invalid.")
    if output.suffix.lower() != ".mp4":
        raise ValueError("Blender output must use the .mp4 extension.")
    return {"output":str(output.resolve()), "output_without_extension":str(output.resolve().with_suffix("")),
            "fps":fps, "start_frame":start_frame, "end_frame":end_frame, "width":width, "height":height}

def render_scene(scene_file: Path, output: Path, fps: int = 30, start_frame: int = 1,
                 end_frame: int = 120, width: int = 1920, height: int = 1080,
                 blender: str | None = None, overwrite: bool = False) -> dict[str, Any]:
    executable = blender or shutil.which("blender")
    if not executable:
        raise RuntimeError("Blender is not installed or not available on PATH.")
    scene_file = scene_file.expanduser().resolve()
    if scene_file.suffix.lower() != ".blend" or not scene_file.is_file():
        raise ValueError("scene_file must be an existing .blend project.")
    output = output.expanduser().resolve()
    if output.exists() and not overwrite:
        raise FileExistsError(f"output already exists: {output}; use --overwrite to replace it.")
    output.parent.mkdir(parents=True, exist_ok=True)
    config = build_config(output, fps, start_frame, end_frame, width, height)
    with tempfile.TemporaryDirectory(prefix="av-studio-blender-") as tmp:
        config_path = Path(tmp) / "render-config.json"
        script_path = Path(tmp) / "render_scene.py"
        config_path.write_text(json.dumps(config), encoding="utf-8")
        script_path.write_text(BLENDER_SCRIPT, encoding="utf-8")
        command = [executable, "-b", str(scene_file), "--python", str(script_path), "--", "--config", str(config_path)]
        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode:
            raise RuntimeError("Blender render failed: " + (result.stderr.strip()[-3000:] or result.stdout.strip()[-3000:]))
    if not output.is_file() or output.stat().st_size == 0:
        raise RuntimeError("Blender completed without producing a non-empty MP4.")
    return {"status":"rendered", "output":str(output), "file_size_bytes":output.stat().st_size,
            "renderer":"Blender", "network_calls":False}

def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene",type=Path); parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--fps",type=int,default=30); parser.add_argument("--start-frame",type=int,default=1)
    parser.add_argument("--end-frame",type=int,default=120); parser.add_argument("--width",type=int,default=1920)
    parser.add_argument("--height",type=int,default=1080); parser.add_argument("--blender")
    parser.add_argument("--overwrite",action="store_true")
    args=parser.parse_args()
    try:
        report=render_scene(args.scene,args.output,args.fps,args.start_frame,args.end_frame,args.width,args.height,args.blender,args.overwrite)
        print(json.dumps(report,ensure_ascii=False,indent=2)); return 0
    except (OSError,ValueError,RuntimeError) as exc:
        print(f"ERROR: {exc}",file=sys.stderr); return 1
if __name__=="__main__": raise SystemExit(main())
