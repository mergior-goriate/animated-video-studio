#!/usr/bin/env python3
"""Package the skill for upload or install it into Codex/Claude Code skill folders."""
import argparse
import shutil
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STYLE = "animated-video-style-engineering-production"
DEFAULT = "animated-video-studio"
INCLUDE = (
    "LICENSE",
    "profiles/styles",
    "schemas",
    "STYLE_PRODUCTION.md",
    "STYLE_ENGINEERING.md",
    "STYLE_TO_RENDER_BRIDGE.md",
    "CAIE_2D_RIG_ADAPTER.md",
    "CAIE_BLENDER_CHARACTER_ADAPTER.md",
    "CHARACTER_ANIMATION_INTELLIGENCE.md",
    "CHARACTER_STYLE_CONSISTENCY.md",
    "requirements-analysis.txt",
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
    "SCENE_EDITOR_3D.md",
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


def entries(style):
    for source in bundle_files():
        rel = source.relative_to(ROOT)
        if style and rel == Path("SKILL.md"):
            continue
        yield source, rel
    if style:
        skill_root = ROOT/"skills"/STYLE
        if not skill_root.is_dir():
            skill_root = ROOT
        for name in ("SKILL.md", "agents/openai.yaml"):
            yield skill_root/name, Path(name)
        for test in ("test_style_production.py", "test_media_validation.py", "test_blender_runtime.py"):
            yield ROOT/"tests"/test, Path("tests")/test


def create_zip(destination, style=False):
    destination = Path(destination).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    files = list(entries(style))
    if not any(path.name == "SKILL.md" for path, _ in files):
        raise RuntimeError("SKILL.md is missing from the bundle.")
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, relative in files:
            archive.write(path, Path(STYLE if style else DEFAULT) / relative)
    return destination, len(files)


def install_skill(agent, scope, target_root, style=False):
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
    destination = destination_root / (STYLE if style else DEFAULT)
    if destination.exists():
        raise FileExistsError(
            f"Skill already exists at {destination}; move it or choose another target. "
            "The installer will not overwrite existing work."
        )
    destination_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="animated-video-studio-") as temporary:
        staging = Path(temporary) / "animated-video-studio"
        for source, relative in entries(style):
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        shutil.copytree(staging, destination)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--style", action="store_true", help="Bundle the style engineering skill")
    parser.add_argument(
        "--output",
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
        name = STYLE if args.style else DEFAULT
        archive, count = create_zip(args.output or ROOT/"dist"/(name+".zip"), args.style)
        print(f"Created {archive} with {count} files.")
        if args.install:
            destination = install_skill(args.install, args.scope, args.target_root, args.style)
            print(f"Installed skill to {destination}")
    except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"ERROR: {exc}\n")


if __name__ == "__main__":
    main()
