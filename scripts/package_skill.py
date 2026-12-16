#!/usr/bin/env python3
"""Package the skill for upload or install it into Codex/Claude Code skill folders."""
import argparse
import shutil
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = (
    "SKILL.md",
    "README.md",
    "COMPATIBILITY.md",
    "INTEGRATIONS.md",
    "HYBRID_VISUAL_PIPELINE.md",
    "STORYBOARD_FORMAT.md",
    "VISUAL_PROMPT_GUIDE.md",
    "PROVIDER_ADAPTERS.md",
    "ASSET_MANAGEMENT.md",
    "TIMELINE_RENDERING.md",
    "ANIMATION_RENDERING.md",
    "SCENE_GRAPH.md",
    "ADVANCED_PRODUCTION.md",
    "examples",
    "requirements-optional.txt",
    "requirements-vector.txt",
    "requirements-segmentation.txt",
    "requirements-transcription.txt",
    "requirements-providers.txt",
    "requirements-youtube.txt",
    "references",
    "workflows",
    "templates",
    "assets/characters",
    "scripts",
)


def bundle_files():
    files = []
    for entry in INCLUDE:
        path = ROOT / entry
        if path.is_file():
            files.append(path)
        elif path.is_dir():
            files.extend(
                item for item in path.rglob("*")
                if item.is_file() and "__pycache__" not in item.parts
                and item.suffix != ".pyc"
            )
    return sorted(set(files))


def create_zip(destination):
    destination = Path(destination).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    files = bundle_files()
    if not any(path.name == "SKILL.md" for path in files):
        raise RuntimeError("SKILL.md is missing from the bundle.")
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, Path("animated-video-studio") / path.relative_to(ROOT))
    return destination, len(files)


def install_skill(agent, scope, target_root):
    if agent in {"codex", "gemini", "antigravity"}:
        folder = ".agents/skills" if scope == "project" else (
            ".agents/skills" if agent == "codex" else
            ".gemini/skills" if agent == "gemini" else
            ".gemini/config/skills"
        )
    else:
        folder = ".claude/skills"
    if scope == "user":
        destination_root = Path.home() / folder
    else:
        destination_root = Path(target_root).expanduser().resolve() / folder
    destination = destination_root / "animated-video-studio"
    if destination.exists():
        raise FileExistsError(
            f"Skill already exists at {destination}; move it or choose another target. "
            "The installer will not overwrite existing work."
        )
    destination_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="animated-video-studio-") as temporary:
        staging = Path(temporary) / "animated-video-studio"
        for source in bundle_files():
            relative = source.relative_to(ROOT)
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        shutil.copytree(staging, destination)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", default=str(ROOT / "dist" / "animated-video-studio.zip"),
        help="ZIP output path (default: dist/animated-video-studio.zip)"
    )
    parser.add_argument("--install", choices=("codex", "claude", "gemini", "antigravity"))
    parser.add_argument("--scope", choices=("project", "user"), default="project")
    parser.add_argument(
        "--target-root", default=".",
        help="Project root for project-scope installation (default: current directory)"
    )
    args = parser.parse_args()

    try:
        archive, count = create_zip(args.output)
        print(f"Created {archive} with {count} files.")
        if args.install:
            destination = install_skill(args.install, args.scope, args.target_root)
            print(f"Installed skill to {destination}")
    except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"ERROR: {exc}\n")


if __name__ == "__main__":
    main()
