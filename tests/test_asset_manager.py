import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from asset_manager import register_asset, validate_manifest


class AssetManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "media").mkdir()
        (self.root / "media" / "still.png").write_bytes(b"\x89PNG\r\n\x1a\nasset")
        self.manifest = self.root / "asset-manifest.json"
        self.spec = {
            "asset_id": "IMG_001",
            "shot_id": "SC01-SH001",
            "kind": "image",
            "file": "media/still.png",
            "mime_type": "image/png",
            "source_type": "imported",
            "created_at": "2026-12-15T12:00:00+02:00",
            "licence_status": "pending_verification",
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_register_and_validate_asset(self):
        record = register_asset(self.root, self.manifest, self.spec)
        self.assertEqual(record["review_status"], "pending")
        self.assertEqual(record["file_size_bytes"], len(b"\x89PNG\r\n\x1a\nasset"))
        self.assertEqual(validate_manifest(self.root, self.manifest), [])

    def test_duplicate_id_is_rejected(self):
        register_asset(self.root, self.manifest, self.spec)
        with self.assertRaisesRegex(ValueError, "already exists"):
            register_asset(self.root, self.manifest, self.spec)

    def test_path_traversal_is_rejected(self):
        spec = dict(self.spec, file="../outside.png")
        with self.assertRaisesRegex(ValueError, "escapes"):
            register_asset(self.root, self.manifest, spec)

    def test_missing_file_is_rejected(self):
        spec = dict(self.spec, file="media/missing.png")
        with self.assertRaisesRegex(ValueError, "does not exist"):
            register_asset(self.root, self.manifest, spec)

    def test_generated_asset_requires_provider(self):
        spec = dict(self.spec, source_type="generated", provider=None)
        with self.assertRaisesRegex(ValueError, "must identify their provider"):
            register_asset(self.root, self.manifest, spec)

    def test_verified_licence_requires_name(self):
        spec = dict(self.spec, licence_status="verified", licence_name=None)
        with self.assertRaisesRegex(ValueError, "requires licence_name"):
            register_asset(self.root, self.manifest, spec)

    def test_file_modification_is_detected(self):
        register_asset(self.root, self.manifest, self.spec)
        (self.root / "media" / "still.png").write_bytes(b"changed")
        errors = validate_manifest(self.root, self.manifest)
        self.assertTrue(any("sha256 does not match" in item for item in errors))

    def test_duplicate_ids_in_manifest_are_reported(self):
        record = register_asset(self.root, self.manifest, self.spec)
        data = json.loads(self.manifest.read_text(encoding="utf-8"))
        data["assets"].append(record)
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        errors = validate_manifest(self.root, self.manifest)
        self.assertTrue(any("duplicate asset_id" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
