#!/usr/bin/env python3
"""Create deterministic PNG frames that reveal SVG strokes in drawing order."""
from __future__ import annotations
import argparse, math, sys
import xml.etree.ElementTree as ET
from pathlib import Path

DRAWABLE={"path","line","polyline","polygon","rect","circle","ellipse"}
def _local_name(tag: str) -> str: return tag.rsplit("}",1)[-1].lower()

def prepare_svg(source: Path, progress: float, background: bool=False) -> bytes:
    if not math.isfinite(progress) or not 0 <= progress <= 1: raise ValueError("progress must be between 0 and 1.")
    raw=source.read_bytes(); lowered=raw.lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered: raise ValueError("SVG document types and entity declarations are not allowed.")
    try: root=ET.fromstring(raw)
    except ET.ParseError as exc: raise ValueError(f"invalid SVG XML: {exc}") from exc
    if _local_name(root.tag)!="svg": raise ValueError("vector artwork root element must be <svg>.")
    for parent in list(root.iter()):
        for child in list(parent):
            if _local_name(child.tag) in {"script","foreignobject","iframe","object","embed"}: parent.remove(child)
        for key,value in list(parent.attrib.items()):
            local=_local_name(key)
            if local.startswith("on") or local in {"href","src"} or "url(" in value.lower() or "@import" in value.lower():
                raise ValueError("SVG event handlers and external/resource references are not supported.")
    try:
        from svgpathtools import parse_path
    except ImportError as exc: raise RuntimeError("SVG stroke rendering requires svgpathtools; install requirements-vector.txt.") from exc
    strokes=[]
    for element in root.iter():
        if _local_name(element.tag) not in DRAWABLE: continue
        stroke=element.attrib.get("stroke"); style=element.attrib.get("style","")
        if not stroke and "stroke:" in style:
            for declaration in style.split(";"):
                if declaration.strip().startswith("stroke:"): stroke=declaration.split(":",1)[1].strip()
        if stroke and stroke.lower()!="none":
            if _local_name(element.tag)!="path" or not element.get("d"):
                raise ValueError("Whiteboard strokes must be SVG path elements; convert shapes to paths in a vector editor.")
            try: length=float(parse_path(element.get("d")).length())
            except Exception as exc: raise ValueError("SVG contains a path that could not be measured.") from exc
            if not math.isfinite(length) or length<=0: raise ValueError("SVG stroke paths must have a positive finite length.")
            strokes.append((element,length))
    if not strokes: raise ValueError("SVG contains no drawable path elements with a stroke.")
    for index,(element,length) in enumerate(strokes):
        local_progress=min(1.0,max(0.0,progress*len(strokes)-index)); dash=length+0.01
        element.set("stroke-dasharray",f"{dash:.6f}"); element.set("stroke-dashoffset",f"{dash*(1-local_progress):.6f}")
        element.set("stroke-linecap",element.get("stroke-linecap","round")); element.set("stroke-linejoin",element.get("stroke-linejoin","round"))
        if element.get("fill") and element.get("fill","none").lower()!="none": element.set("fill-opacity",f"{local_progress:.6f}")
    if background:
        ns="http://www.w3.org/2000/svg"
        root.insert(0,ET.Element(f"{{{ns}}}rect",{"x":"0","y":"0","width":"100%","height":"100%","fill":"white"}))
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)

def render_svg_sequence(source: Path,output_dir: Path,duration: float,fps: float,width: int,height: int,background: bool=False)->list[Path]:
    if not source.is_file(): raise ValueError(f"SVG source file does not exist: {source}")
    if not math.isfinite(duration) or duration<=0: raise ValueError("duration must be a positive finite number.")
    if not math.isfinite(fps) or fps<=0: raise ValueError("fps must be a positive finite number.")
    if width<=0 or height<=0: raise ValueError("output dimensions must be positive.")
    try: import cairosvg
    except ImportError as exc: raise RuntimeError("SVG stroke rendering requires CairoSVG; install requirements-vector.txt.") from exc
    output_dir.mkdir(parents=True,exist_ok=True); count=max(2,math.ceil(duration*fps)); paths=[]
    for frame in range(count):
        svg=prepare_svg(source,(frame+1)/count,background)
        path=output_dir/f"frame-{frame:06d}.png"
        cairosvg.svg2png(bytestring=svg,write_to=str(path),output_width=width,output_height=height); paths.append(path)
    return paths

def main()->int:
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument("svg",type=Path); parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--duration",type=float,required=True); parser.add_argument("--fps",type=float,default=30)
    parser.add_argument("--width",type=int,default=1920); parser.add_argument("--height",type=int,default=1080); parser.add_argument("--transparent",action="store_true")
    args=parser.parse_args()
    try:
        frames=render_svg_sequence(args.svg,args.output_dir,args.duration,args.fps,args.width,args.height,not args.transparent)
        print(f"Rendered {len(frames)} vector-drawing frames to {args.output_dir}."); return 0
    except (OSError,ValueError,RuntimeError) as exc: print(f"ERROR: {exc}",file=sys.stderr); return 1
if __name__=="__main__": raise SystemExit(main())
