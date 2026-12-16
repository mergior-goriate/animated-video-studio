import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from package_skill import create_zip, install_skill


class SkillPackagingTests(unittest.TestCase):
    def test_zip_has_one_top_level_skill_folder(self):
        with tempfile.TemporaryDirectory() as temporary:
            archive_path = Path(temporary) / "skill.zip"
            created, count = create_zip(archive_path)
            self.assertGreater(count, 0)
            with zipfile.ZipFile(created) as archive:
                names = archive.namelist()
            self.assertIn("animated-video-studio/SKILL.md", names)
            self.assertIn("animated-video-studio/HYBRID_VISUAL_PIPELINE.md", names)
            self.assertIn("animated-video-studio/examples/visual-router-config.json", names)
            self.assertIn("animated-video-studio/scripts/visual_router.py", names)
            self.assertIn("animated-video-studio/STORYBOARD_FORMAT.md", names)
            self.assertIn("animated-video-studio/scripts/shot_planner.py", names)
            self.assertIn("animated-video-studio/examples/structured-script.json", names)
            self.assertIn("animated-video-studio/VISUAL_PROMPT_GUIDE.md", names)
            self.assertIn("animated-video-studio/PROVIDER_ADAPTERS.md", names)
            self.assertIn("animated-video-studio/ASSET_MANAGEMENT.md", names)
            self.assertIn("animated-video-studio/scripts/asset_manager.py", names)
            self.assertIn("animated-video-studio/TIMELINE_RENDERING.md", names)
            self.assertIn("animated-video-studio/scripts/timeline_builder.py", names)
            self.assertIn("animated-video-studio/scripts/render_preflight.py", names)
            self.assertIn("animated-video-studio/scripts/render_timeline.py", names)
            self.assertIn("animated-video-studio/scripts/vector_whiteboard.py", names)
            self.assertIn("animated-video-studio/scripts/blender_render.py", names)
            self.assertIn("animated-video-studio/scripts/captions.py", names)
            self.assertIn("animated-video-studio/scripts/loudness_master.py", names)
            self.assertIn("animated-video-studio/requirements-vector.txt", names)
            self.assertIn("animated-video-studio/scripts/vector_whiteboard.py", names)
            self.assertIn("animated-video-studio/scripts/blender_render.py", names)
            self.assertIn("animated-video-studio/requirements-vector.txt", names)
            self.assertIn("animated-video-studio/scripts/quality_report.py", names)
            self.assertIn("animated-video-studio/ANIMATION_RENDERING.md", names)
            self.assertIn("animated-video-studio/examples/timeline-example.json", names)
            self.assertIn("animated-video-studio/examples/asset-record.json", names)
            self.assertIn("animated-video-studio/scripts/provider_jobs.py", names)
            self.assertIn("animated-video-studio/examples/provider-registry.json", names)
            self.assertIn("animated-video-studio/scripts/visual_prompt_builder.py", names)
            self.assertIn("animated-video-studio/examples/visual-bible.json", names)
            self.assertTrue(all(name.startswith("animated-video-studio/") for name in names))
            self.assertFalse(any(name.startswith("animated-video-studio/tests/") for name in names))

    def test_codex_project_installation_and_overwrite_protection(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = install_skill("codex", "project", temporary)
            self.assertTrue((target / "SKILL.md").is_file())
            self.assertTrue((target / "references").is_dir())
            with self.assertRaises(FileExistsError):
                install_skill("codex", "project", temporary)


if __name__ == "__main__":
    unittest.main()
