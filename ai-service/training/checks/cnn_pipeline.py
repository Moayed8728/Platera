"""CNN integration checks using generated noise, never food-accuracy evidence."""

import hashlib
import io
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch
from PIL import Image

sys.path.insert(0,str(Path(__file__).parents[1]))
from cnn import CameraClassifier,ImageRows,IngredientCNN,decode
from train_cnn import audit_manifest,fit_temperature,run
import image_data as idata


class CnnChecks(unittest.TestCase):
    evidence=None
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix="platera-cnn-fixture-")
        cls.root=Path(cls.temp.name)
        cls.images=cls.root/"images"
        cls.manifest=cls.root/"manifest"
        cls.images.mkdir()
        cls.manifest.mkdir()
        cls.rows=[]
        for index,label in enumerate((*idata.CLASSES,idata.UNKNOWN)):
            for session in range(5 if label!=idata.UNKNOWN else 4):
                rng=random.Random(f"{label}-{session}")
                pixels=np.array([[[rng.randint(0,255) for _ in range(3)] for _ in range(8)] for _ in range(8)],dtype=np.uint8)
                name=f"{index}-{session}.png"
                Image.fromarray(pixels).resize((48,48),Image.Resampling.NEAREST).save(cls.images/name)
                cls.rows.append({"imageId":name,"file":name,"sha256":idata.file_sha256(cls.images/name),
                    "label":label,"captureSession":f"{label}-{session}","source":"original generated test noise",
                    "licence":"team-original","author":"PLATERA synthetic fixture"})
        (cls.manifest/"manifest.jsonl").write_text("".join(json.dumps(row)+"\n" for row in cls.rows),encoding="utf-8")
        (cls.manifest/"splits.json").write_text(json.dumps(idata.build(cls.rows,"cog-006-synthetic-smoke")),encoding="utf-8")
        cls.out=cls.root/"run"
        cls.report=run(cls.manifest,cls.images,cls.out,epochs=2,batch_size=4,device="cpu",synthetic_smoke=True)

    @classmethod
    def tearDownClass(cls):
        if cls.evidence:
            cls.evidence.parent.mkdir(parents=True,exist_ok=True)
            cls.report["purpose"]="Pipeline checks on original generated noise only; not real ingredient classification evidence"
            cls.evidence.write_text(json.dumps(cls.report,indent=2)+"\n",encoding="utf-8",newline="\n")
        cls.temp.cleanup()

    def test_custom_architecture_and_real_optimizer_curve(self):
        model=IngredientCNN(8)
        self.assertEqual(tuple(model(torch.zeros(2,3,128,128)).shape),(2,8))
        self.assertTrue(self.report["trainingCurve"])
        self.assertTrue(all(np.isfinite(row["trainLoss"]) and np.isfinite(row["validationLoss"]) for row in self.report["trainingCurve"]))
        self.assertTrue(self.report["syntheticSmokeOnly"])

    def test_cuda_forward_backward_when_available(self):
        if not torch.cuda.is_available():self.skipTest("CUDA unavailable; CPU pipeline already tested")
        torch.cuda.reset_peak_memory_stats()
        model=IngredientCNN(8).to("cuda")
        optimizer=torch.optim.Adam(model.parameters(),lr=0.001)
        images=torch.randn(16,3,128,128,device="cuda")
        labels=torch.arange(16,device="cuda")%8
        loss=torch.nn.functional.cross_entropy(model(images),labels)
        loss.backward()
        optimizer.step()
        torch.cuda.synchronize()
        self.assertTrue(torch.isfinite(loss).item())
        type(self).report["cudaPipelineSmoke"]={"available":True,"batchSize":16,"loss":loss.item(),
            "peakAllocatedBytes":torch.cuda.max_memory_allocated()}
        del model,optimizer,images,labels,loss
        torch.cuda.empty_cache()

    def test_checkpoint_load_cpu_unknown_and_confirmation(self):
        model=CameraClassifier.load(self.out)
        model.threshold=1.0
        result=model.predict((self.images/self.rows[0]["file"]).read_bytes())
        self.assertEqual(result.outcome,"UNKNOWN")
        self.assertTrue(result.requires_confirmation)
        model.threshold=0.0
        prediction=model.predict((self.images/self.rows[0]["file"]).read_bytes())
        self.assertEqual(prediction.outcome,"PREDICTED_REQUIRES_CONFIRMATION")
        self.assertIn(prediction.label,idata.CLASSES)

    def test_validation_and_ood_are_not_tested_by_default(self):
        self.assertFalse(self.report["testScored"])
        self.assertEqual(set(self.report["metrics"]),{"validation"})

    def test_validation_candidate_is_explicit_and_cpu_only(self):
        manifest = json.loads((self.out / "manifest.json").read_text())
        manifest.update(rejectionCalibration="VALIDATION_CANDIDATE", threshold=0.0, modelVersion="fixture-candidate")
        for filename, key in (("rejection-validation.json", "calibrationEvidenceSha256"),
                              ("rejection-cpu-replay.json", "cpuReplayEvidenceSha256")):
            evidence = b'{"syntheticFixture":true}\n'
            (self.out / filename).write_bytes(evidence)
            manifest[key] = hashlib.sha256(evidence).hexdigest()
        (self.out / "validation-manifest.json").write_text(json.dumps(manifest))
        self.assertNotEqual(CameraClassifier.load(self.out).version, "fixture-candidate")
        with self.assertRaises(ValueError):
            CameraClassifier.load(self.out, "cuda", validation_candidate=True)
        candidate = CameraClassifier.load(self.out, validation_candidate=True)
        result = candidate.predict((self.images / self.rows[0]["file"]).read_bytes())
        self.assertEqual(result.outcome, "PREDICTED_REQUIRES_CONFIRMATION")
        self.assertTrue(result.requires_confirmation)
        (self.out / "rejection-validation.json").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "evidence checksum"):
            CameraClassifier.load(self.out, validation_candidate=True)

    def test_preprocessing_bounds_and_deterministic_validation(self):
        payload=(self.images/self.rows[0]["file"]).read_bytes()
        self.assertTrue(torch.equal(decode(payload),decode(payload)))
        self.assertEqual(tuple(decode(payload).shape),(3,128,128))
        self.assertGreaterEqual(decode(payload).min().item(),-1)
        self.assertLessEqual(decode(payload).max().item(),1)
        for bad in (b"",b"invalid image",b"x"*(5*1024*1024+1)):
            with self.assertRaises(ValueError):decode(bad)
        gif=io.BytesIO()
        Image.new("RGB",(4,4)).save(gif,format="GIF")
        with self.assertRaises(ValueError):decode(gif.getvalue())

    def test_validation_does_not_augment_and_inference_does_not_retain(self):
        rows=ImageRows(self.rows[:1],self.images,idata.CLASSES,False)
        self.assertTrue(torch.equal(rows[0][0],rows[0][0]))
        before={p.relative_to(self.root) for p in self.root.rglob("*") if p.is_file()}
        CameraClassifier.load(self.out).predict((self.images/self.rows[0]["file"]).read_bytes())
        self.assertEqual(before,{p.relative_to(self.root) for p in self.root.rglob("*") if p.is_file()})

    def test_manifest_path_escape_is_rejected(self):
        directory=self.root/"escape"
        directory.mkdir()
        row=dict(self.rows[0],file="../outside.png")
        (directory/"manifest.jsonl").write_text(json.dumps(row)+"\n")
        with self.assertRaises(ValueError):audit_manifest(directory,self.images)

    def test_checkpoint_tampering_and_output_overwrite_rejected(self):
        target=self.root/"tampered"
        target.mkdir()
        (target/"manifest.json").write_bytes((self.out/"manifest.json").read_bytes())
        (target/"cnn.pt").write_bytes(b"invalid")
        with self.assertRaises(ValueError):CameraClassifier.load(target)
        with self.assertRaises(ValueError):run(self.manifest,self.images,self.out)

    def test_permitted_format_and_no_safety_or_quantity_fields(self):
        result=CameraClassifier.load(self.out).predict((self.images/self.rows[0]["file"]).read_bytes())
        self.assertFalse(hasattr(result,"quantity"))
        self.assertFalse(hasattr(result,"expiry"))
        self.assertFalse(hasattr(result,"safe"))

    def test_validation_temperature_is_positive_and_bounded(self):
        value=fit_temperature([[4.,1.,0.,0.,0.,0.,0.,0.],[1.,4.,0.,0.,0.,0.,0.,0.]],[0,1])
        self.assertGreaterEqual(value,0.25)
        self.assertLessEqual(value,4)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence",type=Path)
    args,remaining=parser.parse_known_args()
    CnnChecks.evidence=args.evidence
    unittest.main(argv=[sys.argv[0],*remaining],verbosity=2)
