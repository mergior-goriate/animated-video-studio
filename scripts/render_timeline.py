#!/usr/bin/env python3
"""Render approved multi-layer timelines locally with FFmpeg."""
from __future__ import annotations
import argparse, json, math, shutil, subprocess, sys, tempfile
from pathlib import Path
from typing import Any

from vector_whiteboard import render_svg_sequence

PROFILES = {"youtube-1080p": (1920,1080,30), "youtube-4k": (3840,2160,30), "youtube-720p": (1280,720,30), "youtube-shorts": (1080,1920,30)}
AUDIO_GAIN_DB = {"narration":0,"music":-18,"sound_effect":-6,"ambience":-20}

def _escape_filter_path(path: Path) -> str:
    return path.resolve().as_posix().replace("\\","\\\\").replace(":","\\:").replace("'","\\'")

def _load_timeline(path: Path) -> dict[str,Any]:
    try: data=json.loads(path.read_text(encoding="utf-8"))
    except (OSError,json.JSONDecodeError) as exc: raise ValueError(f"timeline is unreadable or invalid JSON: {exc}") from exc
    if not isinstance(data,dict) or not isinstance(data.get("project"),dict) or not isinstance(data.get("timeline"),dict) or not isinstance(data["timeline"].get("shots"),list):
        raise ValueError("timeline must contain project and timeline.shots.")
    return data

def _number(value: Any,label: str,low: float,high: float) -> float:
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not low<=value<=high:
        raise ValueError(f"{label} must be a finite number between {low} and {high}.")
    return float(value)

def _media(root: Path,relative: Any,label: str) -> Path:
    if not isinstance(relative,str) or not relative.strip() or Path(relative).is_absolute(): raise ValueError(f"{label} paths must be project-relative.")
    path=(root/relative).resolve()
    try: path.relative_to(root)
    except ValueError as exc: raise ValueError(f"{label} path escapes project root: {relative}") from exc
    if not path.is_file(): raise ValueError(f"{label} file is missing: {relative}")
    return path


def _keyframe_expression(keyframes: Any, field: str, default: float, duration: float | None = None) -> str:
    if not isinstance(keyframes, list) or len(keyframes) < 2 or len(keyframes) > 100:
        raise ValueError("character keyframes must contain 2 to 100 entries.")
    points = []
    previous = -1.0
    for index, point in enumerate(keyframes):
        if not isinstance(point, dict):
            raise ValueError(f"keyframe {index} must be an object.")
        time = _number(point.get("time"), "keyframe time", 0, duration if duration is not None else 86400)
        if time <= previous:
            raise ValueError("character keyframe times must be strictly increasing.")
        previous = time
        low, high = (-360, 360) if field == "rotation" else (0, 1)
        value = _number(point.get(field, default), f"keyframe {field}", low, high)
        points.append((time, value))
    expression = f"{points[-1][1]:.6f}"
    for index in range(len(points)-2, -1, -1):
        t0,v0=points[index]; t1,v1=points[index+1]
        segment=f"({v0:.6f}+({v1-v0:.6f})*(t-{t0:.6f})/{(t1-t0):.6f})"
        expression=f"if(lt(t,{t1:.6f}),{segment},{expression})"
    return f"if(lt(t,{points[0][0]:.6f}),{points[0][1]:.6f},{expression})"

def _ordered_layers(layers: Any) -> list[dict[str,Any]]:
    if not isinstance(layers,list) or not layers: raise ValueError("every shot must contain at least one visual layer.")
    result=[]
    for i,layer in enumerate(layers):
        if not isinstance(layer,dict) or layer.get("kind") not in {"image","video","svg"}: raise ValueError(f"visual layer {i} has an unsupported kind.")
        z=layer.get("z_index",i)
        if isinstance(z,bool) or not isinstance(z,int): raise ValueError("visual layer z_index must be an integer.")
        _number(layer.get("depth",0),"layer depth",0,1); _number(layer.get("scale",1),"layer scale",0.05,4); _number(layer.get("opacity",1),"layer opacity",0,1)
        pos=layer.get("position",{"x":0.5,"y":0.5})
        if not isinstance(pos,dict): raise ValueError("layer position must contain normalized x and y.")
        _number(pos.get("x",0.5),"position.x",0,1); _number(pos.get("y",0.5),"position.y",0,1)
        if layer.get("keyframes") is not None:
            _keyframe_expression(layer["keyframes"], "x", _number(pos.get("x",0.5),"position.x",0,1))
            _keyframe_expression(layer["keyframes"], "y", _number(pos.get("y",0.5),"position.y",0,1))
            _keyframe_expression(layer["keyframes"], "rotation", 0)
        result.append(layer)
    return sorted(result,key=lambda item:item.get("z_index",0))

def dimensions(profile: str) -> tuple[int, int]:
    if profile in PROFILES:
        return PROFILES[profile][:2]
    import re
    match = re.fullmatch(r"(\d{2,4})x(\d{2,4})", profile)
    if match:
        w, h = map(int, match.groups())
        if all(64 <= n <= 4096 and n % 2 == 0 for n in (w, h)):
            return w, h
    raise ValueError(f"unknown output profile: {profile}")


def build_render_command(timeline: dict[str,Any],project_root: Path,output: Path,ffmpeg: str,profile: str="youtube-1080p",work_dir: Path|None=None,overwrite: bool=False, *, opening_seconds=None, fade_in=False) -> tuple[list[str],list[Path]]:
    width,height=dimensions(profile); profile_fps=30; project=timeline["project"]; fps=project.get("fps",profile_fps)
    if isinstance(fps,bool) or not isinstance(fps,(int,float)) or not math.isfinite(fps) or fps<=0: raise ValueError("timeline project fps must be a positive finite number.")
    shots=timeline["timeline"]["shots"]
    if not shots: raise ValueError("timeline must contain at least one shot.")
    if opening_seconds is not None:
        _number(opening_seconds, "opening_seconds", .001, 15)
        if len(shots) != 1:
            raise ValueError("Opening limits apply to one scene at a time")
    root=project_root.resolve(); inputs=[ffmpeg,"-nostdin","-hide_banner","-n"]; filters=[]; audio_labels=[]; temp_files=[]; visual_labels=[]
    input_index=0; expected_start=0.0; total_duration=0.0; previous_transition="fade" if fade_in else "cut"
    for si,shot in enumerate(shots):
        if not isinstance(shot,dict): raise ValueError(f"shot {si} must be an object.")
        duration=shot.get("duration_seconds"); start=shot.get("start_seconds")
        if isinstance(duration,bool) or not isinstance(duration,(int,float)) or not math.isfinite(duration) or duration<=0 or isinstance(start,bool) or not isinstance(start,(int,float)) or not math.isfinite(start) or not math.isclose(start,expected_start,abs_tol=0.03):
            raise ValueError(f"shot {shot.get('shot_id',si)} has invalid or non-contiguous timing.")
        visible = min(duration, opening_seconds) if opening_seconds is not None else duration
        layers=_ordered_layers(shot.get("visual_layers")); animation=shot.get("animation") or {}; mode=animation.get("mode","pan_zoom")
        if mode not in {"pan_zoom","zoom_in","zoom_out","pan_left","pan_right","pan_up","pan_down","static","whiteboard_reveal","whiteboard_draw"}: raise ValueError(f"shot {shot.get('shot_id')} uses unsupported animation mode {mode!r}.")
        whiteboard_hand = animation.get("whiteboard_hand", False)
        if not isinstance(whiteboard_hand, bool) or (whiteboard_hand and mode != "whiteboard_draw"):
            raise ValueError("animation.whiteboard_hand must be a boolean and requires whiteboard_draw when enabled.")
        hand_layer = max((i for i, layer in enumerate(layers) if layer["kind"] == "svg"), default=-1) if whiteboard_hand else -1
        if mode == "whiteboard_draw" and not any(layer["kind"] == "svg" for layer in layers):
            raise ValueError("whiteboard_draw requires at least one registered SVG vector layer.")
        if any(layer["kind"] == "svg" for layer in layers) and mode != "whiteboard_draw":
            raise ValueError("SVG layers currently require animation.mode='whiteboard_draw'.")
        if layers[0].get("keyframes"):
            raise ValueError("character keyframes are supported on overlay/cutout layers, not the background layer.")
        layer_inputs=[]
        for li,layer in enumerate(layers):
            path=_media(root,layer.get("file"),"visual media")
            if layer["kind"]=="svg":
                if work_dir is None: raise ValueError("SVG stroke rendering requires a temporary work directory.")
                sequence_dir=work_dir/f"svg-{si}-{li}"
                render_svg_sequence(path,sequence_dir,float(duration),float(fps),width,height,background=(li==0),hand=(li==hand_layer),frame_limit=math.ceil(visible*fps))
                inputs += ["-framerate",str(fps),"-i",str(sequence_dir/"frame-%06d.png")]
            elif layer["kind"]=="image": inputs += ["-protocol_whitelist","file","-loop","1","-framerate",str(fps),"-t",f"{visible:.3f}","-i",str(path)]
            else: inputs += ["-protocol_whitelist","file","-i",str(path)]
            layer_inputs.append(input_index); input_index+=1
        base=layers[0]; base_idx=layer_inputs[0]; base_label=f"s{si}base"
        if base["kind"] in {"image","svg"} and mode in {"pan_zoom","zoom_in","zoom_out","pan_left","pan_right","pan_up","pan_down"}:
            frames=max(1,round(float(duration)*float(fps)))
            zoom=f"max(1.0,1.12-on/({frames}*8))" if mode=="zoom_out" else f"min(1.12,1+on/({frames}*8))" if mode=="zoom_in" else f"min(1.10,1+on/({frames}*12))"
            x="iw/2-(iw/zoom/2)"; y="ih/2-(ih/zoom/2)"
            if mode=="pan_left": x=f"(iw-iw/zoom)*(1-on/{frames})"
            elif mode=="pan_right": x=f"(iw-iw/zoom)*on/{frames}"
            elif mode=="pan_up": y=f"(ih-ih/zoom)*on/{frames}"
            elif mode=="pan_down": y=f"(ih-ih/zoom)*(1-on/{frames})"
            base_chain=f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},zoompan=z='{zoom}':x='{x}':y='{y}':d=1:s={width}x{height}:fps={fps}"
        elif base["kind"] in {"image","svg"}: base_chain=f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps}"
        else: base_chain=f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps},trim=duration={duration:.3f},setpts=PTS-STARTPTS"
        base_chain+=",setsar=1,format=rgba"
        if mode=="whiteboard_reveal" and base["kind"]=="image": base_chain+=",fade=t=in:st=0:d=0.9:color=white"
        filters.append(f"[{base_idx}:v]{base_chain}[{base_label}]"); current=base_label
        for li,layer in enumerate(layers[1:],start=1):
            idx=layer_inputs[li]; raw=f"s{si}layer{li}"; out=f"s{si}comp{li}"
            scale=_number(layer.get("scale",1),"layer scale",0.05,4); opacity=_number(layer.get("opacity",1),"layer opacity",0,1); depth=_number(layer.get("depth",0),"layer depth",0,1)
            pos=layer.get("position",{"x":0.5,"y":0.5}); px=_number(pos.get("x",0.5),"position.x",0,1); py=_number(pos.get("y",0.5),"position.y",0,1)
            sw=max(1,round(width*scale)); sh=max(1,round(height*scale))
            chain=f"fps={fps},format=rgba,scale={sw}:{sh}:force_original_aspect_ratio=decrease,pad={sw}:{sh}:(ow-iw)/2:(oh-ih)/2:color=black@0,format=rgba"
            if opacity<1: chain+=f",colorchannelmixer=aa={opacity:.4f}"
            keyframes=layer.get("keyframes")
            if keyframes:
                angle=_keyframe_expression(keyframes,"rotation",0,float(duration))
                chain+=f",rotate=angle='({angle})*0.0174532925199433':ow=rotw(iw):oh=roth(ih):c=none"
            filters.append(f"[{idx}:v]{chain}[{raw}]")
            travel_x=(depth-0.5)*width*0.08; travel_y=(depth-0.5)*height*0.08; dx="0"; dy="0"
            progress=f"(t/max(0.001\\,{float(duration):.3f}))"
            if mode=="pan_right": dx=f"{travel_x:.3f}*{progress}"
            elif mode=="pan_left": dx=f"-{travel_x:.3f}*{progress}"
            elif mode=="pan_down": dy=f"{travel_y:.3f}*{progress}"
            elif mode=="pan_up": dy=f"-{travel_y:.3f}*{progress}"
            if keyframes:
                xexpr=f"(W-w)*({_keyframe_expression(keyframes,'x',px,float(duration))})+{dx}"
                yexpr=f"(H-h)*({_keyframe_expression(keyframes,'y',py,float(duration))})+{dy}"
            else:
                xexpr=f"(W-w)*{px:.5f}+{dx}"; yexpr=f"(H-h)*{py:.5f}+{dy}"
            if layer.get("anchor_center") is True and not keyframes:
                xexpr=f"W*{px:.5f}-w/2+{dx}"
                yexpr=f"H*{py:.5f}-h/2+{dy}"
            filters.append(f"[{current}][{raw}]overlay=x='{xexpr}':y='{yexpr}':shortest=1:eof_action=pass[{out}]"); current=out
        if previous_transition=="fade":
            filters.append(f"[{current}]fade=t=in:st=0:d=0.45:color=black[s{si}fade]")
            current=f"s{si}fade"
        transition=shot.get("transition_out","cut")
        if transition not in {"cut","fade"}: raise ValueError(f"unsupported transition {transition!r}; use cut or fade.")
        if transition=="fade": filters.append(f"[{current}]fade=t=out:st={max(0,float(duration)-0.45):.3f}:d=0.45:color=black,format=yuv420p[s{si}out]")
        else: filters.append(f"[{current}]format=yuv420p[s{si}out]")
        visual_labels.append(f"[s{si}out]")
        text=shot.get("on_screen_text")
        if text:
            if not isinstance(text,str) or work_dir is None: raise ValueError("text overlays require a string and work_dir.")
            text_path=work_dir/f"overlay-{si}.txt"; text_path.write_text(text,encoding="utf-8"); temp_files.append(text_path)
            filters.append(f"[s{si}out]drawtext=textfile='{_escape_filter_path(text_path)}':expansion=none:fontcolor=white:fontsize={max(14,round(height/23))}:box=1:boxcolor=black@0.55:boxborderw={max(4,round(height/60))}:x=(w-text_w)/2:y=h-text_h-{round(height/15)}[s{si}text]")
            visual_labels[-1]=f"[s{si}text]"
        previous_transition=transition; expected_start+=float(duration); total_duration+=float(visible)
        for layer in shot.get("audio_layers",[]):
            if not isinstance(layer,dict) or layer.get("kind")!="audio": raise ValueError(f"shot {si} contains an invalid audio layer.")
            role=layer.get("audio_role")
            if role not in AUDIO_GAIN_DB: raise ValueError(f"audio layer has unsupported role: {role!r}")
            path=_media(root,layer.get("file"),"audio"); inputs += ["-protocol_whitelist","file","-i",str(path)]
            adur=_number(layer.get("duration_seconds",duration),"audio duration",0.000001,86400); astart=_number(layer.get("start_seconds",start),"audio start",0,86400); gain=_number(layer.get("volume_db",AUDIO_GAIN_DB[role]),"audio volume",-96,24)
            delay=round(astart*1000); label=f"a{len(audio_labels)}"
            filters.append(f"[{input_index}:a]atrim=duration={adur:.3f},asetpts=PTS-STARTPTS,volume={gain:.2f}dB,adelay={delay}|{delay}[{label}]")
            audio_labels.append(f"[{label}]"); input_index+=1
    joined = "[joined]" if len(shots) == 1 else "[vout]"
    filters.append("".join(visual_labels)+f"concat=n={len(visual_labels)}:v=1:a=0{joined}")
    if len(shots) == 1:
        # Some demuxers deliver one fewer frame at exact loop boundaries.
        # Round cumulative boundaries in the scene producer to avoid drift.
        offset = _number(project.get("frame_offset_seconds", 0), "frame_offset_seconds", 0, 1e9)
        count = max(1, round((offset+total_duration)*fps)-round(offset*fps))
        total_duration = count/fps
        filters.append(f"[joined]tpad=stop_mode=clone:stop=2,trim=end_frame={count}[vout]")
    if audio_labels: filters.append("".join(audio_labels)+f"amix=inputs={len(audio_labels)}:duration=longest:normalize=0,alimiter=limit=0.95,atrim=duration={total_duration:.3f}[aout]")
    if overwrite: inputs[inputs.index("-n")]="-y"
    command=inputs+["-filter_complex",";".join(filters),"-map","[vout]"]
    command += ["-map","[aout]","-c:a","aac","-b:a","192k"] if audio_labels else ["-an"]
    command += ["-c:v","libx264","-preset","medium","-crf","20"]
    if width*height >= 3840*2160:
        # Limit queued UHD frames on machines with many CPUs and little RAM.
        command += ["-threads:v", "4", "-x264-params", "rc-lookahead=12:ref=3"]
    command += ["-pix_fmt","yuv420p","-r",str(fps),"-t",f"{total_duration:.3f}","-movflags","+faststart",str(output)]
    return command,temp_files

def render(timeline: dict[str,Any],project_root: Path,output: Path,profile: str="youtube-1080p",overwrite: bool=False, *, opening_seconds=None, fade_in=False) -> dict[str,Any]:
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise RuntimeError("FFmpeg is not installed or not available on PATH.")
    output=output.expanduser().resolve()
    if output.exists() and not overwrite: raise FileExistsError(f"output already exists: {output}; use --overwrite to replace it.")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="av-studio-render-") as temporary:
        root=project_root.resolve(); referenced=[]
        for shot in timeline["timeline"]["shots"]:
            for layer in shot.get("visual_layers",[]): referenced.append(_media(root,layer.get("file"),"visual media"))
            for layer in shot.get("audio_layers",[]): referenced.append(_media(root,layer.get("file"),"audio"))
        if output in referenced: raise ValueError("output path must not overwrite a source media asset.")
        command,_=build_render_command(timeline,project_root,output,ffmpeg,profile,Path(temporary),overwrite,opening_seconds=opening_seconds,fade_in=fade_in)
        result=subprocess.run(command,capture_output=True,text=True,check=False)
        if result.returncode: raise RuntimeError("FFmpeg render failed: "+(result.stderr.strip()[-3000:] or "no error output"))
    if not output.is_file() or output.stat().st_size==0: raise RuntimeError("FFmpeg did not produce a non-empty output file.")
    return {"status":"rendered","output":str(output),"file_size_bytes":output.stat().st_size,"profile":profile,"render_executed":True,"provider_calls":False,"network_calls":False}

def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument("timeline",type=Path); parser.add_argument("--project-root",type=Path,required=True); parser.add_argument("--output",type=Path,required=True); parser.add_argument("--profile",help="YouTube preset or even WxH",default="youtube-1080p"); parser.add_argument("--overwrite",action="store_true")
    args=parser.parse_args()
    try:
        report=render(_load_timeline(args.timeline),args.project_root,args.output,args.profile,args.overwrite); print(json.dumps(report,ensure_ascii=False,indent=2)); return 0
    except (OSError,ValueError,RuntimeError) as exc: print(f"ERROR: {exc}",file=sys.stderr); return 1
if __name__=="__main__": raise SystemExit(main())
