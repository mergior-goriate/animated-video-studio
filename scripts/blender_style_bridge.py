#!/usr/bin/env python3
"""Apply a validated SEE profile to a separate Blender scene copy."""
from __future__ import annotations
import argparse, json, shutil, subprocess, sys, tempfile
from pathlib import Path
from typing import Any
from style_engineering import load_profile, validate_profile

BLENDER_SCRIPT = r'''
import bpy, json, sys
cfg = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8"))
bpy.ops.wm.open_mainfile(filepath=cfg["source"])
profile = cfg["profile"]
hints = profile.get("render_hints", {})
width_ratio = float(hints.get("outline_width_ratio", 0.006))
shadow_strength = float(hints.get("shadow_strength", 0.55))
if not 0.001 <= width_ratio <= 0.03 or not 0 <= shadow_strength <= 1:
    raise ValueError("Style render hints are outside supported bounds.")
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT"

def shaded(base, factor):
    return (base[0]*factor, base[1]*factor, base[2]*factor, base[3] if len(base)>3 else 1.0)

def toon_copy(source):
    if source is None: return None
    mat = source.copy()
    mat.name = source.name + " [AVS Toon]"
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    principled = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    output = next((n for n in nodes if n.type == "OUTPUT_MATERIAL"), None)
    if principled is None or output is None: return None
    socket = principled.inputs.get("Base Color")
    base = tuple(socket.default_value) if socket else tuple(source.diffuse_color)
    for link in list(output.inputs["Surface"].links): links.remove(link)
    capture = nodes.new("ShaderNodeShaderToRGB")
    capture.name = "AVS Toon Light Capture"
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.name = "AVS Cel Tone Bands"
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = shaded(base, max(0.08, 1.0-shadow_strength*0.78))
    mid = ramp.color_ramp.elements.new(0.48); mid.color = shaded(base, 0.82)
    high = ramp.color_ramp.elements.new(0.78); high.color = shaded(base, 1.0)
    emission = nodes.new("ShaderNodeEmission")
    links.new(principled.outputs["BSDF"], capture.inputs["Shader"])
    links.new(capture.outputs["Color"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], emission.inputs["Color"])
    links.new(emission.outputs["Emission"], output.inputs["Surface"])
    return mat

def ink_material(name):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (0.012, 0.016, 0.026, 1.0)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes; nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (0.012, 0.016, 0.026, 1.0)
    mat.node_tree.links.new(emission.outputs["Emission"], out.inputs["Surface"])
    mat.use_backface_culling = True
    return mat

materials_count = 0
outlined = 0
for obj in list(bpy.data.objects):
    if obj.type != "MESH" or obj.data is None: continue
    for slot in obj.material_slots:
        replacement = toon_copy(slot.material)
        if replacement is not None:
            slot.material = replacement
            materials_count += 1
    if not any(m.name == "AVS Style Outline" for m in obj.modifiers):
        extent = max((float(v) for v in obj.dimensions), default=0.0)
        if extent > 0:
            ink = ink_material("AVS Style Ink - " + obj.name)
            obj.data.materials.append(ink)
            index = len(obj.data.materials)-1
            mod = obj.modifiers.new("AVS Style Outline", "SOLIDIFY")
            mod.thickness = max(0.0001, extent*width_ratio)
            mod.offset = 1.0
            mod.use_flip_normals = True
            mod.use_rim = False
            mod.material_offset = index
            mod.material_offset_rim = index
            outlined += 1
scene["avs_style_profile_id"] = profile["id"]
scene["avs_style_bridge_version"] = "1.0"
bpy.ops.wm.save_as_mainfile(filepath=cfg["output"])
print(json.dumps({"status":"styled","profile_id":profile["id"],"renderer":"BLENDER_EEVEE_NEXT",
 "materials_processed":materials_count,"objects_outlined":outlined,
 "keyframes_modified":False,"object_transforms_modified":False,"source_scene_preserved":True}))
'''

def build_bridge_config(scene_file: Path, output: Path, profile: dict[str, Any]) -> dict[str, Any]:
    errors = validate_profile(profile)
    if errors: raise ValueError("Invalid style profile: " + "; ".join(errors))
    source, target = scene_file.expanduser().resolve(), output.expanduser().resolve()
    if source.suffix.lower() != ".blend" or not source.is_file():
        raise ValueError("scene_file must be an existing .blend project.")
    if target.suffix.lower() != ".blend": raise ValueError("output must use .blend extension.")
    if source == target: raise ValueError("output must differ from source; source is never overwritten.")
    if target.exists(): raise FileExistsError(f"output already exists: {target}")
    hints = profile.get("render_hints", {})
    width, strength = hints.get("outline_width_ratio", 0.006), hints.get("shadow_strength", 0.55)
    if isinstance(width, bool) or not isinstance(width, (int,float)) or not 0.001 <= width <= 0.03:
        raise ValueError("render_hints.outline_width_ratio must be between 0.001 and 0.03.")
    if isinstance(strength, bool) or not isinstance(strength, (int,float)) or not 0 <= strength <= 1:
        raise ValueError("render_hints.shadow_strength must be between 0 and 1.")
    return {"source":str(source),"output":str(target),"profile":profile,
      "renderer":"BLENDER_EEVEE_NEXT","changes":["cel_tone_materials","solidify_silhouette_outlines"],
      "preserves":["source_blend_file","object_transforms","keyframes","rigs","camera_animation","scene_timing"]}

def apply_style(scene_file: Path, output: Path, profile: dict[str, Any], blender: str | None = None) -> dict[str, Any]:
    executable = blender or shutil.which("blender")
    if not executable: raise RuntimeError("Blender is not installed or not available on PATH.")
    config = build_bridge_config(scene_file, output, profile)
    target = Path(config["output"]); target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="avs-style-bridge-") as folder:
        config_path, script_path = Path(folder)/"config.json", Path(folder)/"apply.py"
        config_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        script_path.write_text(BLENDER_SCRIPT, encoding="utf-8")
        result = subprocess.run([executable,"-b","--python-exit-code","1","--python",str(script_path),"--",str(config_path)],
          capture_output=True,text=True,check=False)
        if result.returncode:
            raise RuntimeError("Blender style application failed: "+(result.stderr.strip()[-3000:] or result.stdout.strip()[-3000:]))
    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError("Blender completed without producing a non-empty .blend file.")
    return {"status":"styled","output":str(target),"profile_id":profile["id"],"renderer":"Blender Eevee Next","source_preserved":True,"network_calls":False}

def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene",type=Path)
    parser.add_argument("--profile",required=True)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--blender")
    parser.add_argument("--apply",action="store_true",help="Write a separate styled .blend copy.")
    args=parser.parse_args()
    try:
        profile=load_profile(args.profile)
        output=args.output or args.scene.with_name(args.scene.stem+"-styled.blend")
        if not args.apply:
            print(json.dumps(build_bridge_config(args.scene,output,profile),ensure_ascii=False,indent=2))
            print("Dry run only. Add --apply to create the styled copy.")
            return 0
        if args.output is None: raise ValueError("--output is required with --apply.")
        print(json.dumps(apply_style(args.scene,args.output,profile,args.blender),ensure_ascii=False,indent=2))
        return 0
    except (OSError,json.JSONDecodeError,ValueError,RuntimeError) as exc:
        print(f"ERROR: {exc}",file=sys.stderr); return 1

if __name__=="__main__": raise SystemExit(main())
