import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import local_ai_media
import mesh_rig
import live_generation
import procedural_scene
import youtube_upload


class LocalMediaTests(unittest.TestCase):
    def test_segment_injected_backend_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source=root/"source.png"
            source.write_bytes(b"source")
            target=root/"out.png"
            backend=Mock(side_effect=lambda src,dst:dst.write_bytes(b"mock PNG"))
            report=local_ai_media.extract(source,target,root/"model.onnx",segmenter=backend)
            self.assertEqual(report["review_status"],"pending")
            self.assertEqual(target.read_bytes(),b"mock PNG")
            with self.assertRaises(FileExistsError):
                local_ai_media.extract(source,target,root/"model.onnx",segmenter=backend)
            backend.assert_called_once()

    def test_rotoscope_limits_before_backend(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source=root/"video.mp4"
            source.write_bytes(b"video")
            backend=Mock()
            with self.assertRaises(ValueError):
                local_ai_media.extract(source,root/"frames",root/"model.onnx",
                                       video=True,fps=30,seconds=60,segmenter=backend)
            backend.assert_not_called()

    def test_real_recognition_timing_contract(self):
        segments=[SimpleNamespace(start=0.5,end=1.25,text="Olá mundo"),
                  SimpleNamespace(start=1.2,end=2.5,text="Outra frase")]
        recognizer=Mock()
        recognizer.transcribe.return_value=(segments,SimpleNamespace(language="pt"))
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source=root/"audio.wav"
            source.write_bytes(b"audio")
            target=root/"captions.srt"
            report=local_ai_media.transcribe(source,target,root,"pt",recognizer=recognizer)
            self.assertEqual(report["language"],"pt")
            self.assertIn("00:00:00,500 --> 00:00:01,250",target.read_text(encoding="utf-8"))
            self.assertIn("00:00:01,250 --> 00:00:02,500",target.read_text(encoding="utf-8"))
            recognizer.transcribe.assert_called_once()
        with self.assertRaises(ValueError):
            local_ai_media.segments_to_srt([SimpleNamespace(start=0,end=float("nan"),text="x")])


class RigTests(unittest.TestCase):
    def setUp(self):
        self.spec=json.loads((ROOT/"examples/mesh-rig.json").read_text())

    def test_rest_mesh_preserves_vertices(self):
        self.assertEqual(mesh_rig.deform(self.spec),[tuple(v["point"]) for v in self.spec["vertices"]])

    def test_inverse_kinematics_reaches_target(self):
        a,b=mesh_rig.solve_ik((0,0),(3,4),3,3)
        x=3*math.cos(a)+3*math.cos(a+b)
        y=3*math.sin(a)+3*math.sin(a+b)
        self.assertAlmostEqual(x,3)
        self.assertAlmostEqual(y,4)
        a,b=mesh_rig.solve_ik((0,0),(100,0),3,3)
        self.assertAlmostEqual(3*math.cos(a)+3*math.cos(a+b),6)

    def test_weights_and_skeletal_rotation(self):
        changed=mesh_rig.deform(self.spec,{"upper":45,"lower":-20})
        self.assertNotEqual(changed,mesh_rig.deform(self.spec))
        self.spec["vertices"][0]["weights"]={"upper":0.5}
        with self.assertRaises(ValueError):
            mesh_rig.deform(self.spec)

    def test_renders_actual_png_sequence(self):
        motion=json.loads((ROOT/"examples/mesh-motion.json").read_text())
        motion["fps"]=2
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)/"frames"
            mesh_rig.render_frames(self.spec,motion,output)
            frames=sorted(output.glob("*.png"))
            self.assertEqual(len(frames),5)
            self.assertTrue(frames[0].read_bytes().startswith(b"\x89PNG"))
            self.assertNotEqual(frames[0].read_bytes(),frames[2].read_bytes())


class SceneTests(unittest.TestCase):
    def test_scene_validation_and_script_syntax(self):
        cfg=json.loads((ROOT/"examples/procedural-scene.json").read_text())
        normalized=procedural_scene.validate(cfg)
        self.assertEqual(normalized["objects"][0]["motion"][0]["frame"],60)
        compile(procedural_scene.SCRIPT,"scene.py","exec")
        cfg["objects"][0]["kind"]="import_file"
        with self.assertRaises(ValueError):
            procedural_scene.validate(cfg)


class GenerationTests(unittest.TestCase):
    def setUp(self):
        self.request={"job_id":"job-1","shot_id":"shot-1","provider":"openai-images",
                      "capability":"text_to_image","prompt":"Example illustration",
                      "approved_budget":1,"estimated_cost":0.5,"currency":"USD",
                      "human_approved":True,"terms_and_access_verified":True,
                      "model":"gpt-image-2.6-flare"}
        self.registry={"providers":[{"name":"openai-images","enabled":True,
            "capabilities":["text_to_image"],"credential_env":"OPENAI_API_KEY"}]}

    def test_blocked_unknown_cost_and_unverified_terms(self):
        request={**self.request,"estimated_cost":None,"terms_and_access_verified":False}
        plan=live_generation.prepare(request,self.registry,Path("job"))
        self.assertEqual(plan["status"],"blocked")
        self.assertIn("cost_estimate_unknown",plan["blocking_reasons"])
        self.assertIn("terms_and_access_not_verified",plan["blocking_reasons"])
        backend=Mock()
        with self.assertRaises(ValueError):
            live_generation.execute(plan,live_generation.approval_id(plan),backend,environ={"OPENAI_API_KEY":"x"})
        backend.assert_not_called()

    def test_exact_approval_and_duplicate_guard(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/"attempt"
            plan=live_generation.prepare(self.request,self.registry,root)
            approval=live_generation.approval_id(plan)
            backend=Mock(side_effect=lambda p,t,k,r:t.write_bytes(b"mock content"))
            validator=Mock()
            with self.assertRaises(ValueError):
                live_generation.execute(plan,"invalid",backend,validator,{"OPENAI_API_KEY":"secret"})
            with self.assertRaises(ValueError):
                live_generation.execute(plan,approval,backend,validator,{})
            backend.assert_not_called()
            result=live_generation.execute(plan,approval,backend,validator,{"OPENAI_API_KEY":"secret"})
            self.assertEqual(result["status"],"media_generated")
            self.assertEqual(result["rights_status"],"unverified")
            self.assertNotIn("secret",(root/"attempt.json").read_text())
            with self.assertRaises(FileExistsError):
                live_generation.execute(plan,approval,backend,validator,{"OPENAI_API_KEY":"secret"})
            backend.assert_called_once()

    def test_all_adapter_plans(self):
        for name,(capability,env,suffix) in live_generation.ADAPTERS.items():
            with self.subTest(name=name):
                request={**self.request,"provider":name,"capability":capability,
                         "model":{"openai-images":"gpt-image-2.6-flare","google-veo":"veo-3.1-generate-001","elevenlabs-voice":"eleven_multilingual_v2"}[name],
                         "voice_id":"ExampleVoice","voice_use_authorized":True}
                registry={"providers":[{"name":name,"enabled":True,"capabilities":[capability],"credential_env":env}]}
                plan=live_generation.prepare(request,registry,Path("job"))
                self.assertEqual(plan["status"],"awaiting_exact_approval")
                self.assertTrue(plan["output_name"].endswith(suffix))


class YouTubeTests(unittest.TestCase):
    def test_approval_channel_and_upload_receipt(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            video=root/"video.mp4"
            video.write_bytes(b"original")
            secrets=root/"oauth.json"
            secrets.write_text("{}")
            metadata={"title":"Test title","channel_id":"UC"+"a"*22,
                      "made_for_kids":False,"contains_synthetic_media":True}
            receipt=root/"receipt.json"
            plan=youtube_upload.prepare(video,metadata,receipt)
            self.assertEqual(plan["body"]["status"]["privacyStatus"],"private")
            service=Mock()
            factory=Mock(return_value=service)
            service.channels.return_value.list.return_value.execute.return_value={"items":[{"id":"UC"+"b"*22}]}
            upload=service.videos.return_value.insert
            with self.assertRaises(ValueError):
                youtube_upload.execute(plan,"incorrect",secrets,factory,Mock())
            factory.assert_not_called()
            with self.assertRaises(ValueError):
                youtube_upload.execute(plan,youtube_upload.digest(plan),secrets,factory,Mock())
            upload.assert_not_called()
            service.channels.return_value.list.return_value.execute.return_value={"items":[{"id":metadata["channel_id"]}]}
            upload.return_value.next_chunk.return_value=(None,{"id":"abc123","status":{"privacyStatus":"private"}})
            result=youtube_upload.execute(plan,youtube_upload.digest(plan),secrets,factory,Mock())
            self.assertEqual(result["video_id"],"abc123")
            self.assertTrue(receipt.is_file())
            with self.assertRaises(FileExistsError):
                youtube_upload.execute(plan,youtube_upload.digest(plan),secrets,factory,Mock())
            upload.assert_called_once()

    def test_changed_video_after_approval(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            video=root/"video.mp4"
            video.write_bytes(b"original")
            secrets=root/"oauth.json"
            secrets.write_text("{}")
            plan=youtube_upload.prepare(video,{"title":"Title","channel_id":"UC"+"a"*22,
                "made_for_kids":False,"contains_synthetic_media":False},root/"receipt.json")
            video.write_bytes(b"modified")
            factory=Mock()
            with self.assertRaises(ValueError):
                youtube_upload.execute(plan,youtube_upload.digest(plan),secrets,factory,Mock())
            factory.assert_not_called()


if __name__=="__main__":
    unittest.main()
