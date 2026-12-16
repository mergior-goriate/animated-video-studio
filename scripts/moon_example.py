"""Prepare a local example with pending review and original backgrounds."""
import argparse
from datetime import datetime, timezone
from pathlib import Path

from asset_manager import register_asset
from production_engine import read, save
from scene_library import draw
from voice_engine import prepare


def create(root, mespeak=None):
    root.mkdir(parents=True)
    graph = read(Path(__file__).resolve().parents[1]/"examples"/"mindcurioso-graph.json")
    for scene, phase in zip(graph["scenes"], [.77, .5, 0]):
        sid = scene["scene_id"]
        image = root/(sid+".png")
        draw("observatory", image, phase=phase)
        spec = root/(sid+".json")
        save(spec, {"preset": "pt", "voice_authorized": True, "text": scene["narration"], "pause": .35})
        meta = prepare(spec, root/sid, mespeak)
        if meta["seconds"] > scene["duration_seconds"]:
            raise ValueError("Extend the scene and actor before rendering " + sid)
        common = {"shot_id": sid, "created_at": datetime.now(timezone.utc).isoformat()}
        register_asset(root, root/"asset-manifest.json", dict(
            common, asset_id="lua-"+sid, kind="image", file=image.name, source_type="created_in_project"))
        register_asset(root, root/"asset-manifest.json", dict(
            common, asset_id="fala-"+sid, kind="audio", audio_role="narration", file=sid+"/voice.wav",
            source_type="generated", provider=meta["provider"], notes="Local synthetic voice"))
    save(root/"scene-graph.json", graph)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--mespeak", type=Path)
    args = parser.parse_args()
    create(args.project, args.mespeak)
