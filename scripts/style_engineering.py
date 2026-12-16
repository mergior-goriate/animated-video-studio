#!/usr/bin/env python3
"""Declarative visual-style profiles for the existing Animated Video Studio pipeline."""
from __future__ import annotations
import argparse, copy, json, re, sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"
PROFILE_DIR = Path(__file__).resolve().parents[1] / "profiles" / "styles"
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
SECTIONS = {
 "rendering": ("dimensionality","linework","shading","surface"),
 "palette": ("base","accents","background"),
 "lighting": ("model","contrast","edge_light"),
 "character": ("silhouette","proportion_lock","face_language","costume_lock"),
 "camera": ("framing","movement","screen_direction"),
 "acting": ("pose_readability","anticipation","gaze_continuity"),
 "continuity": ("identity_lock","prop_lock","environment_lock"),
}
VISUAL_TYPES = {"image","video","svg","mesh","character","object"}

def validate_profile(profile: Any) -> list[str]:
    errors=[]
    if not isinstance(profile,dict): return ["Style profile must be a JSON object."]
    if profile.get("schema_version") != SCHEMA_VERSION: errors.append(f"schema_version must be '{SCHEMA_VERSION}'.")
    for key in ("id","name","description","style_anchor"):
        if not isinstance(profile.get(key),str) or not profile[key].strip(): errors.append(f"{key} must be a non-empty string.")
    for section, required in SECTIONS.items():
        value=profile.get(section)
        if not isinstance(value,dict):
            errors.append(f"{section} must be an object."); continue
        for key in required:
            if section == "palette":
                raw=value.get(key); vals=raw if isinstance(raw,list) else [raw]
                if not vals or any(not isinstance(x,str) or not HEX.fullmatch(x) for x in vals):
                    errors.append(f"palette.{key} must contain valid #RRGGBB colours.")
            elif not isinstance(value.get(key),str) or not value[key].strip():
                errors.append(f"{section}.{key} must be a non-empty string.")
    for key in ("negative_constraints","review_checks","motion_constraints"):
        val=profile.get(key)
        if not isinstance(val,list) or any(not isinstance(x,str) or not x.strip() for x in val):
            errors.append(f"{key} must be an array of non-empty strings.")
    hints=profile.get("render_hints",{})
    if not isinstance(hints,dict): errors.append("render_hints must be an object.")
    else:
        for key,lo,hi in (("outline_width_ratio",0,.1),("shadow_strength",0,1),("edge_light_strength",0,1),("grain_strength",0,1)):
            if key in hints and (isinstance(hints[key],bool) or not isinstance(hints[key],(int,float)) or not lo <= hints[key] <= hi):
                errors.append(f"render_hints.{key} must be between {lo} and {hi}.")
    return errors

def load_profile(profile: str | Path | dict[str,Any]) -> dict[str,Any]:
    if isinstance(profile,dict): data=copy.deepcopy(profile)
    else:
        path=Path(profile)
        if not path.exists(): path=PROFILE_DIR/(str(profile) if str(profile).endswith(".json") else f"{profile}.json")
        data=json.loads(path.read_text(encoding="utf-8"))
    errors=validate_profile(data)
    if errors: raise ValueError("\n".join(errors))
    return data

def compile_style(profile: dict[str,Any], shot: dict[str,Any] | None=None) -> dict[str,Any]:
    errors=validate_profile(profile)
    if errors: raise ValueError("\n".join(errors))
    p=profile
    palette="; ".join(f"{k}: {', '.join(v if isinstance(v,list) else [v])}" for k,v in p["palette"].items())
    directives=[
      p["style_anchor"],
      "Rendering: "+"; ".join(p["rendering"].values()),
      "Palette: "+palette,
      "Lighting: "+"; ".join(p["lighting"].values()),
      "Character continuity: "+"; ".join(p["character"].values()),
      "Camera language: "+"; ".join(p["camera"].values()),
      "Acting: "+"; ".join(p["acting"].values()),
      "Continuity locks: "+"; ".join(p["continuity"].values()),
    ]
    if shot:
        overrides=shot.get("style_overrides",{})
        if not isinstance(overrides,dict): raise ValueError("shot.style_overrides must be an object.")
        unknown=set(overrides)-{"palette","lighting","framing","linework"}
        if unknown: raise ValueError("Unsupported shot style override(s): "+", ".join(sorted(unknown)))
        if overrides: directives.append("Approved shot-level style overrides: "+json.dumps(overrides,ensure_ascii=False,sort_keys=True))
    return {"engine":"Style Engineering Engine","schema_version":SCHEMA_VERSION,"profile_id":p["id"],
      "profile_name":p["name"],"directives":directives,"negative_constraints":list(p["negative_constraints"]),
      "motion_constraints":list(p["motion_constraints"]),"review_checks":list(p["review_checks"]),
      "render_hints":copy.deepcopy(p.get("render_hints",{})),"animation_engine":"existing_animated_video_studio",
      "animation_engine_replaced":False,"animation_data_modified":False}

def apply_style_to_prompt_packages(document: dict[str,Any], profile: dict[str,Any]) -> dict[str,Any]:
    result=copy.deepcopy(document); compiled=compile_style(profile)
    for shot in result.get("storyboard",{}).get("shots",[]):
        visual=shot.get("visual",{}); package=visual.get("prompt_package")
        if not isinstance(package,dict): continue
        item=compile_style(profile,shot)
        package["image_prompt"] += "\n\nSTYLE ENGINEERING DIRECTIVES:\n"+"\n".join(item["directives"])
        package["motion_prompt"] += "\n\nSTYLE-PRESERVATION CONSTRAINTS:\n"+"\n".join(item["motion_constraints"])
        package["negative_prompt"] += ", "+", ".join(item["negative_constraints"])
        package["style_engineering"]={"profile_id":profile["id"],"profile_name":profile["name"],
          "render_hints":item["render_hints"],"review_checks":item["review_checks"],"animation_data_modified":False}
    result["style_engineering"]={**compiled,"mode":"style_specification_only","media_generated":False,"human_approval_required":True}
    return result

def apply_style_to_scene_graph(graph: dict[str,Any], profile: dict[str,Any]) -> dict[str,Any]:
    result=copy.deepcopy(graph); compiled=compile_style(profile)
    result.setdefault("project",{})["visual_style"]={"profile_id":profile["id"],"profile_name":profile["name"],"render_hints":compiled["render_hints"]}
    for scene in result.get("scenes",[]):
        scene["style_engineering"]={"profile_id":profile["id"],"profile_name":profile["name"]}
        for node in scene.get("nodes",[]):
            if node.get("type") in VISUAL_TYPES:
                node.setdefault("style",{}).update({"profile_id":profile["id"],"render_hints":copy.deepcopy(compiled["render_hints"])})
    result["style_engineering"]={"engine":"Style Engineering Engine","profile_id":profile["id"],
      "animation_engine_replaced":False,"animation_data_modified":False}
    return result

def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile",required=True,help="Built-in profile ID or JSON path.")
    parser.add_argument("--list",action="store_true")
    parser.add_argument("--validate-only",action="store_true")
    parser.add_argument("--storyboard",type=Path)
    parser.add_argument("--visual-bible",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    try:
        if args.list:
            print(json.dumps({"profiles":sorted(p.stem for p in PROFILE_DIR.glob("*.json"))},indent=2)); return 0
        profile=load_profile(args.profile)
        if args.validate_only:
            print(json.dumps({"valid":True,"profile_id":profile["id"]})); return 0
        if not args.storyboard:
            print(json.dumps(compile_style(profile),ensure_ascii=False,indent=2)); return 0
        from visual_prompt_builder import build_prompt_package
        source=json.loads(args.storyboard.read_text(encoding="utf-8"))
        bible=json.loads(args.visual_bible.read_text(encoding="utf-8")) if args.visual_bible else None
        result=apply_style_to_prompt_packages(build_prompt_package(source,bible),profile)
        rendered=json.dumps(result,ensure_ascii=False,indent=2)+"\n"
        if args.output:
            if args.output.resolve()==args.storyboard.resolve(): raise ValueError("Output must not overwrite the source storyboard.")
            args.output.parent.mkdir(parents=True,exist_ok=True); args.output.write_text(rendered,encoding="utf-8")
            print(f"Style-enriched prompt package written to {args.output}")
        else: print(rendered,end="")
        return 0
    except (OSError,json.JSONDecodeError,ValueError) as exc:
        print(f"Error: {exc}",file=sys.stderr); return 2

if __name__=="__main__": raise SystemExit(main())
