"""Make an original 3D teaching prop with an optional installed Sculta CLI."""
import argparse
import json
import subprocess
from pathlib import Path

from asset_manager import _sha256

MODELS = {
    "lens": 'rim = cyl(1,0.24) | cut(cyl(0.78,0.5)) | mat("blue",color=(0.1,0.4,0.7))',
    "plinth": 'base = box(3,2,0.4) | bevel("vertical",0.08)',
    "sample": 'rock = box(1.8,1.8,1.8) | cut(cyl(0.55,3))',
}


def generate(model, dest, wasm_cli=None):
    dest.mkdir(parents=True)
    cmd = ["node", str(wasm_cli.resolve())] if wasm_cli else ["sculta"]
    source = MODELS[model] + "\n"
    subprocess.run(cmd+["eval", "--strict", "--out", "model.glb", "--render", "preview.png"],
                   input=source.encode(), check=True, timeout=60, cwd=dest)
    glb, png = dest/"model.glb", dest/"preview.png"
    if glb.read_bytes()[:4] != b"glTF" or png.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Sculta output invalid")
    record = {"source_type": "created_in_project", "provider": "Sculta", "pipe": source,
              "licence_status": "pending_verification", "review_status": "pending",
              "hashes": {f.name: _sha256(f) for f in (glb, png)}}
    (dest/"source.json").write_text(json.dumps(record, indent=2), encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("model", choices=MODELS)
    p.add_argument("dest", type=Path)
    p.add_argument("--wasm-cli", type=Path)
    a = p.parse_args()
    generate(a.model, a.dest, a.wasm_cli)
