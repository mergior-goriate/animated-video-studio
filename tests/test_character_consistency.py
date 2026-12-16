import sys, unittest
from copy import deepcopy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from character_consistency import apply_character_consistency, validate_character_anchors

class CharacterConsistencyTests(unittest.TestCase):
    def setUp(self):
        self.bible={"character_anchors":[{"character_id":"presenter","name":"Presenter",
          "description":"Illustrated science presenter with short dark hair.",
          "silhouette":"rounded head, compact torso","proportions":"same head-to-body ratio",
          "face":"large oval eyes and small nose","hair":"short dark hair",
          "costume":"navy jacket and warm-white shirt","palette":"navy, warm white, muted teal",
          "accessories":"small circular lapel badge","reference_asset_id":"asset-presenter-v1",
          "continuity_rules":["Keep badge on left lapel."]}]}
        self.document={"storyboard":{"shots":[
          {"shot_id":"S01","visual":{"character_ids":["presenter"],"character_performance":{"expression":"curious","gaze":"toward diagram"},
            "prompt_package":{"image_prompt":"A presenter by a diagram.","motion_prompt":"Presenter points.","negative_prompt":"blurry","continuity_constraints":[]}}},
          {"shot_id":"S02","visual":{"character_ids":["Presenter"],"character_performance":{"pose":"three-quarter view"},
            "prompt_package":{"image_prompt":"Presenter enters.","motion_prompt":"Walks in.","negative_prompt":"noise","continuity_constraints":[]}}}]}}
    def test_locks_identity_in_image_and_motion_prompts(self):
        result=apply_character_consistency(self.document,self.bible)
        package=result["storyboard"]["shots"][0]["visual"]["prompt_package"]
        self.assertIn("identity lock presenter",package["image_prompt"])
        self.assertIn("navy jacket",package["motion_prompt"])
        self.assertIn("curious",package["motion_prompt"])
        self.assertFalse(package["character_consistency"]["identity_changes_allowed"])
    def test_reports_all_appearances(self):
        result=apply_character_consistency(self.document,self.bible)
        row=result["character_consistency"]["characters"][0]
        self.assertEqual(row["appearance_shots"],["S01","S02"])
        self.assertEqual(row["appearance_count"],2)
    def test_does_not_mutate_source(self):
        original=deepcopy(self.document)
        apply_character_consistency(self.document,self.bible)
        self.assertEqual(self.document,original)
    def test_unknown_character_is_rejected(self):
        bad=deepcopy(self.document); bad["storyboard"]["shots"][0]["visual"]["character_ids"]=["ghost"]
        with self.assertRaisesRegex(ValueError,"unknown character"): apply_character_consistency(bad,self.bible)
    def test_identity_override_is_rejected(self):
        bad=deepcopy(self.document); bad["storyboard"]["shots"][0]["visual"]["character_identity_overrides"]={"presenter":{"costume":"red suit"}}
        with self.assertRaisesRegex(ValueError,"identity-locked fields"): apply_character_consistency(bad,self.bible)
    def test_only_performance_fields_can_vary(self):
        bad=deepcopy(self.document); bad["storyboard"]["shots"][0]["visual"]["character_performance"]={"hair":"blonde"}
        with self.assertRaisesRegex(ValueError,"unsupported character_performance"): apply_character_consistency(bad,self.bible)
    def test_duplicate_character_ids_rejected(self):
        bad=deepcopy(self.bible); bad["character_anchors"].append(dict(bad["character_anchors"][0],name="Other"))
        self.assertTrue(any("Duplicate character_id" in e for e in validate_character_anchors(bad["character_anchors"])))
    def test_unreferenced_anchors_are_reported_not_applied(self):
        doc={"storyboard":{"shots":[{"shot_id":"S1","visual":{"prompt_package":{"image_prompt":"x","motion_prompt":"y","negative_prompt":"z","continuity_constraints":[]}}}]}}
        result=apply_character_consistency(doc,self.bible)
        self.assertEqual(result["character_consistency"]["unreferenced_characters"],["presenter"])
    def test_missing_prompt_package_is_not_created(self):
        doc={"storyboard":{"shots":[{"shot_id":"S1","visual":{"character_ids":["presenter"]}}]}}
        result=apply_character_consistency(doc,self.bible)
        self.assertNotIn("prompt_package",result["storyboard"]["shots"][0]["visual"])

if __name__=="__main__": unittest.main()
