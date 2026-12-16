#!/usr/bin/env python3
"""Create deterministic PNG frames that reveal SVG strokes in drawing order."""
from __future__ import annotations
import argparse, math, sys
import xml.etree.ElementTree as ET
from pathlib import Path

DRAWABLE={"path","line","polyline","polygon","rect","circle","ellipse"}
SVG_NS = "http://www.w3.org/2000/svg"
PEN_TRAVEL_FRACTION = 0.22


def _local_name(tag: str) -> str: return tag.rsplit("}",1)[-1].lower()


def _hand_width(root: ET.Element) -> float:
    try:
        _, _, width, height = map(float, root.get("viewBox", "").replace(",", " ").split())
    except ValueError as exc:
        raise ValueError("Whiteboard hand artwork requires a numeric SVG viewBox.") from exc
    if not all(math.isfinite(value) and value > 0 for value in (width, height)):
        raise ValueError("Whiteboard hand artwork requires positive, finite viewBox dimensions.")
    return min(width, height) * 0.24


def _in_canvas(point: complex, element: ET.Element, parents: dict) -> complex:
    from svgpathtools.parser import parse_transform

    while element in parents:
        if _local_name(element.tag) == "svg":
            raise ValueError("Whiteboard hand strokes must use the root SVG viewport.")
        transform = element.get("transform")
        if transform:
            x, y, _ = parse_transform(transform) @ [point.real, point.imag, 1]
            point = complex(x, y)
        element = parents[element]
    return point


def _append_hand(root: ET.Element, tip: complex, width: float) -> None:
    # The pen nib is at the illustration's origin.
    hand = ET.SubElement(root, f"{{{SVG_NS}}}g", {
        "data-whiteboard-hand": "true",
        "transform": f"translate({tip.real:.8g} {tip.imag:.8g}) scale({width / 100:.8g})",
    })
    shapes = (
        ("M 0 0 11 4 41 25 34 34 7 11 Z", "#244462"),
        ("M 0 0 7 11 11 4 Z", "#182331"),
        ("M 100 86 80 93 64 76 C 48 72 38 68 32 59 L 24 47 "
         "C 20 41 24 35 29 37 L 41 46 30 28 C 27 22 33 17 39 21 L 56 37 "
         "C 59 29 66 30 69 35 C 74 33 80 37 82 43 C 90 43 94 50 94 64 Z",
         "#c78e67"),
        ("M 100 79 100 100 83 100 74 84 Z", "#304e6a"),
        ("M 41 46 Q 49 54 60 55 M 56 37 61 43 M 69 35 73 42", "none"),
    )
    for path, fill in shapes:
        ET.SubElement(hand, f"{{{SVG_NS}}}path", {
            "d": path, "fill": fill, "stroke": "#50362b" if fill in {"none", "#c78e67"} else fill,
            "stroke-width": "1.4", "stroke-linejoin": "round", "stroke-linecap": "round",
        })


def prepare_svg(source: Path, progress: float, background: bool=False, *, hand: bool=False) -> bytes:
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
            try:
                path = parse_path(element.get("d"))
                length = float(path.length())
            except Exception as exc: raise ValueError("SVG contains a path that could not be measured.") from exc
            if not math.isfinite(length) or length<=0: raise ValueError("SVG stroke paths must have a positive finite length.")
            if hand and len(path.continuous_subpaths()) != 1:
                raise ValueError("Whiteboard hand requires one continuous stroke per SVG path.")
            strokes.append((element, path, length))
    if not strokes: raise ValueError("SVG contains no drawable path elements with a stroke.")
    stroke_position = progress * len(strokes)
    active_index = min(int(stroke_position), len(strokes) - 1)
    for index,(element,path,length) in enumerate(strokes):
        phase = min(1.0, max(0.0, stroke_position - index))
        draw_fraction = 1 - PEN_TRAVEL_FRACTION if hand and index < len(strokes) - 1 else 1
        local_progress = min(1.0, phase / draw_fraction)
        dash = length + 0.01
        # Hide zero-length reveals completely, including round caps.
        if hand and not local_progress:
            element.set("display", "none")
        offset = dash - length * local_progress if hand else dash * (1 - local_progress)
        element.set("stroke-dasharray",f"{dash:.6f}"); element.set("stroke-dashoffset",f"{offset:.6f}")
        element.set("stroke-linecap",element.get("stroke-linecap","round")); element.set("stroke-linejoin",element.get("stroke-linejoin","round"))
        if element.get("fill") and element.get("fill","none").lower()!="none": element.set("fill-opacity",f"{local_progress:.6f}")
        if hand and index == active_index:
            parameter = (path.ilength(length * local_progress)
                         if 0 < local_progress < 1 else local_progress)
            tip = path.point(parameter)
    if hand:
        width = _hand_width(root)
        parents = {child: element for element in root.iter() for child in element}
        tip = _in_canvas(tip, strokes[active_index][0], parents)
        phase = stroke_position - active_index
        if active_index < len(strokes) - 1 and phase > 1 - PEN_TRAVEL_FRACTION:
            element, path, _ = strokes[active_index + 1]
            next_tip = _in_canvas(path.start, element, parents)
            travel = (phase - (1 - PEN_TRAVEL_FRACTION)) / PEN_TRAVEL_FRACTION
            tip += (next_tip - tip) * travel - 0.22j * width * math.sin(math.pi * travel)
        _append_hand(root, tip, width)
    if background:
        ns="http://www.w3.org/2000/svg"
        root.insert(0,ET.Element(f"{{{ns}}}rect",{"x":"0","y":"0","width":"100%","height":"100%","fill":"white"}))
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)

def render_svg_sequence(source: Path,output_dir: Path,duration: float,fps: float,width: int,height: int,background: bool=False,*,hand: bool=False,frame_limit: int|None=None)->list[Path]:
    if not source.is_file(): raise ValueError(f"SVG source file does not exist: {source}")
    if not math.isfinite(duration) or duration<=0: raise ValueError("duration must be a positive finite number.")
    if not math.isfinite(fps) or fps<=0: raise ValueError("fps must be a positive finite number.")
    if width<=0 or height<=0: raise ValueError("output dimensions must be positive.")
    try: import cairosvg
    except ImportError as exc: raise RuntimeError("SVG stroke rendering requires CairoSVG; install requirements-vector.txt.") from exc
    output_dir.mkdir(parents=True,exist_ok=True); count=max(2,math.ceil(duration*fps)); paths=[]
    for frame in range(count if frame_limit is None else min(count, frame_limit)):
        progress = frame / (count - 1) if hand else (frame + 1) / count
        svg=prepare_svg(source,progress,background,hand=hand)
        path=output_dir/f"frame-{frame:06d}.png"
        cairosvg.svg2png(bytestring=svg,write_to=str(path),output_width=width,output_height=height); paths.append(path)
    return paths

def main()->int:
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument("svg",type=Path); parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--duration",type=float,required=True); parser.add_argument("--fps",type=float,default=30)
    parser.add_argument("--width",type=int,default=1920); parser.add_argument("--height",type=int,default=1080); parser.add_argument("--transparent",action="store_true")
    parser.add_argument("--hand", action="store_true", help="Show a hand moving the pen along the strokes.")
    args=parser.parse_args()
    try:
        frames=render_svg_sequence(args.svg,args.output_dir,args.duration,args.fps,args.width,args.height,not args.transparent,hand=args.hand)
        print(f"Rendered {len(frames)} vector-drawing frames to {args.output_dir}."); return 0
    except (OSError,ValueError,RuntimeError) as exc: print(f"ERROR: {exc}",file=sys.stderr); return 1
if __name__=="__main__": raise SystemExit(main())
