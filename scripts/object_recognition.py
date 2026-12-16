"""Local CPU object detection and short-lived associations on the sample grid."""
import json
from collections import Counter

import cv2 as cv
import numpy as np

from asset_manager import _sha256, _safe_project_file, validate_asset_record
from scene_graph import RIGHTS_ALLOWED

YOLOX_SHA256 = "c5c2d13e59ae883e6af3b45daea64af4833a4951c92d116ec270d9ddbe998063"
COCO = (
    "person,bicycle,car,motorcycle,airplane,bus,train,truck,boat,traffic light,fire hydrant,"
    "stop sign,parking meter,bench,bird,cat,dog,horse,sheep,cow,elephant,bear,zebra,giraffe,"
    "backpack,umbrella,handbag,tie,suitcase,frisbee,skis,snowboard,sports ball,kite,baseball bat,"
    "baseball glove,skateboard,surfboard,tennis racket,bottle,wine glass,cup,fork,knife,spoon,"
    "bowl,banana,apple,sandwich,orange,broccoli,carrot,hot dog,pizza,donut,cake,chair,couch,"
    "potted plant,bed,dining table,toilet,tv,laptop,mouse,remote,keyboard,cell phone,microwave,"
    "oven,toaster,sink,refrigerator,book,clock,vase,scissors,teddy bear,hair drier,toothbrush"
).split(",")


def boxed(label, score, coords, image):
    """Clip xywh to the sampled frame. Padding is outside the source image."""
    height, width = image.shape[:2]
    x, y, w, h = map(float, coords)
    left, top = max(0, round(x)), max(0, round(y))
    right, bottom = min(width, round(x+w)), min(height, round(y+h))
    if left >= right or top >= bottom:
        return None
    return {"label": label, "score": round(float(score), 4),
            "box_px": [left, top, right-left, bottom-top]}


class Detector:
    """Accept either MobileNet SSD/Caffe or the specific OpenCV Zoo YOLOX-S export."""

    def __init__(self, folder, threshold=.5):
        if not .05 <= threshold <= 1:
            raise ValueError("Detection threshold must be in [0.05, 1]")
        self.threshold = threshold
        onnx = folder/"model.onnx"
        caffe = folder/"model.caffemodel"
        if onnx.is_file() == caffe.is_file():
            raise ValueError("Supply exactly one model.onnx or model.caffemodel in the detector folder")
        self.metadata = {"threshold": threshold, "coordinates": "sample xywh pixels",
                         "backend": "OpenCV CPU", "opencv": cv.__version__}
        try:
            if onnx.is_file():
                if _sha256(onnx) != YOLOX_SHA256:
                    raise ValueError("Expected the OpenCV Zoo YOLOX-S 2022nov ONNX file. Check SHA-256")
                self.metadata.update(model="YOLOX-S", sha256=YOLOX_SHA256, labels="COCO-80")
                self.net = cv.dnn.readNetFromONNX(str(onnx))
                # YOLOX feature maps are flattened in stride order, row by row.
                grids = []
                for step in (8, 16, 32):
                    side = 640 // step
                    y, x = np.indices((side, side))
                    grids.append(np.column_stack([x.ravel(), y.ravel(), np.full(side**2, step)]))
                self.grid = np.concatenate(grids)
            else:
                names, proto = folder/"labels.json", folder/"deploy.prototxt"
                self.labels = json.loads(names.read_text(encoding="utf-8"))
                if not isinstance(self.labels, dict) or not self.labels or not all(
                    k.isdecimal() and isinstance(v, str) and v.strip() for k, v in self.labels.items()
                ):
                    raise ValueError("SSD labels must map class numbers to names")
                self.metadata.update(model="MobileNet SSD", sha256=_sha256(caffe),
                                     labels_sha256=_sha256(names), config_sha256=_sha256(proto))
                self.net = cv.dnn_DetectionModel(str(caffe), str(proto))
                self.net.setInputParams(size=(300, 300), scale=1/127.5, mean=(127.5,)*3)
        except cv.error as exc:
            raise ValueError(f"Cannot load local detector: {exc}") from exc

    def __call__(self, image):
        try:
            if self.metadata["model"] == "YOLOX-S":
                return self.yolox(image)
            classes, scores, boxes = self.net.detect(image, confThreshold=self.threshold, nmsThreshold=.4)
            results = [boxed(self.labels.get(str(int(i)), "unknown"), s, b, image)
                       for i, s, b in zip(classes, scores, boxes)]
            return [r for r in results if r is not None]
        except cv.error as exc:
            raise ValueError(f"Local detector inference failed: {exc}") from exc

    def yolox(self, image):
        h, w = image.shape[:2]
        ratio = 640 / max(h, w)
        rw, rh = max(1, int(w*ratio)), max(1, int(h*ratio))
        canvas = np.full((640, 640, 3), 114, np.uint8)
        canvas[:rh, :rw] = cv.resize(image, (rw, rh))
        self.net.setInput(cv.dnn.blobFromImage(canvas, swapRB=True))
        rows = self.net.forward()[0]
        if rows.shape != (len(self.grid), 5+len(COCO)) or not np.isfinite(rows).all():
            raise ValueError("Unexpected YOLOX output")
        labels = rows[:, 5:].argmax(axis=1)
        scores = rows[:, 4] * rows[:, 5:].max(axis=1)
        keep = scores >= self.threshold
        if not keep.any():
            return []
        rows, grid, scores, labels = rows[keep], self.grid[keep], scores[keep], labels[keep]
        stride = grid[:, 2:3]
        center = (rows[:, :2] + grid[:, :2]) * stride
        size = np.exp(rows[:, 2:4]) * stride
        boxes = np.column_stack((center-size/2, size)) / [rw/w, rh/h, rw/w, rh/h]
        ids = cv.dnn.NMSBoxesBatched(boxes.tolist(), scores.tolist(), labels.tolist(), self.threshold, .5)
        results = [boxed(COCO[labels[i]], scores[i], boxes[i], image) for i in ids]
        return [r for r in results if r is not None]


def overlap(a, b):
    x, y, w, h = a
    u, v, p, q = b
    area = max(0, min(x+w, u+p)-max(x, u))*max(0, min(y+h, v+q)-max(y, v))
    return area/(w*h+p*q-area)


def associate(samples, field="ai_inferred_objects"):
    """Greedy one-to-one matches across adjacent samples only, reset at transitions."""
    previous = []
    tracks = {}
    counts = Counter()
    for sample in samples:
        objects = sample[field]
        if sample["transition"]:
            previous = []
        pairs = sorted(((overlap(obj["box_px"], old["box_px"]), i, j)
                        for i, obj in enumerate(objects) for j, old in enumerate(previous)
                        if obj["label"] == old["label"]), reverse=True)
        used, matches = set(), {}
        for iou, i, j in pairs:
            if iou >= .3 and i not in matches and j not in used:
                matches[i] = previous[j]["track"]
                used.add(j)
        time = sample["sample_seconds"]
        for i, obj in enumerate(objects):
            track = matches.get(i, len(tracks)+1)
            obj["track"] = track
            counts[obj["label"]] += 1
            item = tracks.setdefault(track, {"track": track, "label": obj["label"],
                                              "start": time, "samples": 0, "max_score": 0})
            item.update(end=time, samples=item["samples"]+1, max_score=max(item["max_score"], obj["score"]))
        previous = objects
    return {"detections_by_label": dict(counts), "candidate_tracks": list(tracks.values()),
            "limits": "Counts include repeated detections. Tracks are local overlap estimates, not identities."}


class CastMatcher:
    '''Match one occurrence per approved illustrated sprite using masked correlation.'''

    def __init__(self, manifest, ids):
        root = manifest.parent
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if not ids or len(ids) > 12 or len(set(ids)) != len(ids):
            raise ValueError("Choose 1–12 distinct cast template IDs")
        self.templates = {}
        self.metadata = {"method": "masked normalized correlation", "threshold": .72, "assets": {}}
        for key in ids:
            records = [r for r in data["assets"] if r["asset_id"] == key]
            if len(records) != 1:
                raise ValueError(f"Missing or duplicate cast template {key}")
            asset = records[0]
            if (asset["kind"] != "image" or asset["review_status"] != "approved"
                    or asset["licence_status"] not in RIGHTS_ALLOWED or validate_asset_record(root, asset)):
                raise ValueError(f"Cast template {key} needs valid provenance and approval")
            source = _safe_project_file(root, asset["file"])
            image = cv.imdecode(np.fromfile(source, np.uint8), cv.IMREAD_UNCHANGED)
            if image is None or image.ndim != 3 or image.shape[2] != 4 or image.dtype != np.uint8:
                raise ValueError("Cast templates must be 8-bit RGBA cutouts")
            mask = (image[:, :, 3] >= 192).astype(np.uint8)
            x, y, w, h = cv.boundingRect(mask)
            gray = cv.cvtColor(image, cv.COLOR_BGRA2GRAY)
            if w < 16 or h < 16 or mask.sum() < 128 or gray[mask > 0].std() < 8:
                raise ValueError("Use detailed, nonempty cast cutouts")
            self.templates[key] = (gray[y:y+h, x:x+w], mask[y:y+h, x:x+w])
            self.metadata["assets"][key] = asset["sha256"]

    def __call__(self, image):
        frame = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
        h, w = frame.shape
        matches = []
        for key, (art, alpha) in self.templates.items():
            best = None
            max_scale = min(h/art.shape[0], w/art.shape[1])
            # Locate a plausible region, then refine size and tilt in a small crop.
            # This avoids running every rotation against the entire frame.
            peak = (0, 0, 0, 0)
            for size in range(10, 101, 5):
                scale = max_scale*size/100
                score, box = self._search(frame, art, alpha, scale, 0)
                if score > peak[0]:
                    x, y, pw, ph = box
                    peak = (score, size, x+pw//2, y+ph//2)
            confidence, size, cx, cy = peak
            if confidence < .35:
                continue
            for pct in range(max(5, size-5), min(size+6, 101)):
                for tilt in (0, -10, 10):
                    score, box = self._search(frame, art, alpha, max_scale*pct/100, tilt, (cx, cy))
                    if score >= self.metadata["threshold"] and (best is None or score > best["score"]):
                        best = boxed(key, min(score, 1), box, frame)
            if best:
                matches.append(best)
        return matches

    @staticmethod
    def _search(frame, art, alpha, scale, tilt, center=None):
        w, h = round(art.shape[1]*scale), round(art.shape[0]*scale)
        if min(w, h) < 16:
            return 0, None
        left = top = 0
        if center:
            x, y = center
            margin = max(6, max(w, h)//6)
            left, top = max(0, x-w//2-margin), max(0, y-h//2-margin)
            frame = frame[top:y+h//2+margin+1, left:x+w//2+margin+1]
            if frame.shape[0] < h or frame.shape[1] < w:
                return 0, None
        patch = cv.resize(art, (w, h), interpolation=cv.INTER_AREA)
        mask = cv.resize(alpha, (w, h), interpolation=cv.INTER_NEAREST)
        if tilt:
            transform = cv.getRotationMatrix2D((w/2, h/2), tilt, 1)
            patch = cv.warpAffine(patch, transform, (w, h))
            mask = cv.warpAffine(mask, transform, (w, h), flags=cv.INTER_NEAREST)
        if cv.countNonZero(mask) < 64:
            return 0, None
        scores = cv.matchTemplate(frame, patch, cv.TM_CCOEFF_NORMED, mask=mask)
        scores[~np.isfinite(scores) | (scores > 1.0001)] = -1
        _, score, _, pos = cv.minMaxLoc(scores)
        return score, (pos[0]+left, pos[1]+top, w, h)
