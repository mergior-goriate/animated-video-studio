#!/usr/bin/env python3
"""Two-pass EBU R128 loudness normalisation using FFmpeg loudnorm."""
from __future__ import annotations
import argparse,json,math,re,shutil,subprocess,sys
from pathlib import Path
from typing import Any

def _number(value: Any,label: str,low: float,high: float)->float:
    try: number=float(value)
    except (TypeError,ValueError) as exc: raise ValueError(f"{label} must be numeric.") from exc
    if not math.isfinite(number) or not low<=number<=high: raise ValueError(f"{label} must be between {low} and {high}.")
    return number

def parse_measurements(stderr: str)->dict[str,float]:
    matches=list(re.finditer(r"\{[^{}]*\"input_i\"[^{}]*\}",stderr,re.S))
    if not matches: raise ValueError("FFmpeg loudnorm analysis did not return measurement JSON.")
    try: data=json.loads(matches[-1].group(0))
    except json.JSONDecodeError as exc: raise ValueError("FFmpeg loudnorm measurement JSON is invalid.") from exc
    keys=("input_i","input_tp","input_lra","input_thresh","target_offset")
    values={}
    for key in keys:
        value=data.get(key)
        if value in (None,"-inf","inf","-nan"): raise ValueError(f"FFmpeg could not measure a finite {key} value.")
        values[key]=_number(value,key,-100,100)
    return values

def build_loudnorm_filter(measurements: dict[str,float],target_i: float=-14,target_tp: float=-1,target_lra: float=11)->str:
    target_i=_number(target_i,"target_i",-36,-5);target_tp=_number(target_tp,"target_tp",-9,0);target_lra=_number(target_lra,"target_lra",1,20)
    return (f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:"
            f"measured_I={measurements['input_i']}:measured_TP={measurements['input_tp']}:"
            f"measured_LRA={measurements['input_lra']}:measured_thresh={measurements['input_thresh']}:"
            f"offset={measurements['target_offset']}:linear=true:print_format=summary")

def master_audio(input_file: Path,output_file: Path,target_i: float=-14,target_tp: float=-1,target_lra: float=11,overwrite: bool=False)->dict[str,Any]:
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise RuntimeError("FFmpeg is not installed or not available on PATH.")
    source=input_file.expanduser().resolve();output=output_file.expanduser().resolve()
    if not source.is_file(): raise ValueError("input file does not exist.")
    if source==output: raise ValueError("output must not overwrite the source audio/video.")
    if output.exists() and not overwrite: raise FileExistsError(f"output already exists: {output}; use --overwrite to replace it.")
    output.parent.mkdir(parents=True,exist_ok=True)
    target_i=_number(target_i,"target_i",-36,-5);target_tp=_number(target_tp,"target_tp",-9,0);target_lra=_number(target_lra,"target_lra",1,20)
    analysis=[ffmpeg,"-hide_banner","-nostats","-i",str(source),"-af",f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json","-f","null","-"]
    first=subprocess.run(analysis,capture_output=True,text=True,check=False)
    if first.returncode: raise RuntimeError("FFmpeg loudness analysis failed: "+first.stderr.strip()[-2000:])
    measurements=parse_measurements(first.stderr)
    filt=build_loudnorm_filter(measurements,target_i,target_tp,target_lra)
    command=[ffmpeg,"-nostdin","-hide_banner","-n" if not overwrite else "-y","-i",str(source),"-map","0:v?","-map","0:a:0","-map_metadata","0","-c:v","copy","-af",filt,"-c:a","aac","-b:a","192k","-movflags","+faststart",str(output)]
    second=subprocess.run(command,capture_output=True,text=True,check=False)
    if second.returncode: raise RuntimeError("FFmpeg loudness mastering failed: "+second.stderr.strip()[-2000:])
    if not output.is_file() or output.stat().st_size==0: raise RuntimeError("FFmpeg did not create a non-empty mastered output.")
    return {"status":"mastered","output":str(output),"file_size_bytes":output.stat().st_size,"target_lufs":target_i,"true_peak_dbtp":target_tp,"lra_lu":target_lra,"measurements":measurements}

def main()->int:
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("input",type=Path);parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--target-lufs",type=float,default=-14);parser.add_argument("--true-peak",type=float,default=-1);parser.add_argument("--lra",type=float,default=11);parser.add_argument("--overwrite",action="store_true")
    args=parser.parse_args()
    try: print(json.dumps(master_audio(args.input,args.output,args.target_lufs,args.true_peak,args.lra,args.overwrite),ensure_ascii=False,indent=2));return 0
    except (OSError,ValueError,RuntimeError) as exc: print(f"ERROR: {exc}",file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
