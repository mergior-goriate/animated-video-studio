#!/usr/bin/env python3
"""Create SRT or WebVTT captions from approved timeline narration cues."""
from __future__ import annotations
import argparse,json,sys,textwrap
from pathlib import Path
from typing import Any

def _timestamp(seconds: float, vtt: bool=False)->str:
    ms=round(seconds*1000); hours,ms=divmod(ms,3_600_000); minutes,ms=divmod(ms,60_000); secs,ms=divmod(ms,1000)
    separator="." if vtt else ","
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{separator}{ms:03d}"

def build_captions(timeline: dict[str,Any],fmt: str="srt",max_chars: int=42)->str:
    if fmt not in {"srt","vtt"}: raise ValueError("format must be srt or vtt.")
    if not isinstance(max_chars,int) or max_chars<10 or max_chars>120: raise ValueError("max_chars must be between 10 and 120.")
    shots=timeline.get("timeline",{}).get("shots")
    if not isinstance(shots,list): raise ValueError("timeline.shots must be an array.")
    cues=[]
    for index,shot in enumerate(shots):
        if not isinstance(shot,dict): raise ValueError(f"shot {index} must be an object.")
        text=shot.get("narration","")
        if not isinstance(text,str): raise ValueError(f"shot {index} narration must be text.")
        text=" ".join(text.split())
        if not text: continue
        start=shot.get("start_seconds"); end=shot.get("end_seconds")
        if isinstance(start,bool) or not isinstance(start,(int,float)) or isinstance(end,bool) or not isinstance(end,(int,float)) or start<0 or end<=start:
            raise ValueError(f"shot {shot.get('shot_id',index)} has invalid caption timing.")
        lines=textwrap.wrap(text,width=max_chars,break_long_words=False,break_on_hyphens=False) or [text]
        cues.append((float(start),float(end),lines))
    blocks=[]
    if fmt=="vtt": blocks.append("WEBVTT")
    for number,(start,end,lines) in enumerate(cues,1):
        prefix="" if fmt=="vtt" else f"{number}\n"
        blocks.append(prefix+f"{_timestamp(start,fmt=='vtt')} --> {_timestamp(end,fmt=='vtt')}\n"+"\n".join(lines))
    return "\n\n".join(blocks)+("\n" if blocks else "")

def main()->int:
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("timeline",type=Path);parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--format",choices=("srt","vtt"));parser.add_argument("--max-chars",type=int,default=42);args=parser.parse_args()
    try:
        data=json.loads(args.timeline.read_text(encoding="utf-8"));fmt=args.format or args.output.suffix.lstrip(".").lower()
        result=build_captions(data,fmt,args.max_chars);args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(result,encoding="utf-8")
        print(f"Wrote {fmt.upper()} captions to {args.output}. Timing follows shot boundaries; review synchronisation before publication.");return 0
    except (OSError,json.JSONDecodeError,ValueError) as exc: print(f"ERROR: {exc}",file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
