"""Low resolution sample statistics and camera hypotheses in frame coordinates."""
from collections import Counter

import cv2 as cv
import numpy as np


def measurements(image):
    gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
    sat = cv.cvtColor(image, cv.COLOR_BGR2HSV)[:, :, 1]
    edges = cv.Canny(gray, 60, 140)
    m = cv.moments(edges)
    h, w = gray.shape
    centroid = ([round(m["m10"]/m["m00"]/w, 3), round(m["m01"]/m["m00"]/h, 3)]
                if m["m00"] else None)
    values = dict(flat_fraction=(cv.absdiff(gray, cv.blur(gray, (5, 5))) <= 2).mean(),
                  luma=gray.mean(), contrast_std=gray.std(), saturation=sat.mean(),
                  shadow_fraction=(gray < 45).mean(), white_fraction=(gray > 235).mean(),
                  edge_fraction=(edges > 0).mean(), texture=cv.Laplacian(gray, cv.CV_32F).std())
    # Count bins, then use the mean RGB within each dominant bin.
    rgb = cv.resize(image, (64, 36))[:, :, ::-1].reshape(-1, 3)
    bins = (rgb.astype(np.int32) // 32) @ [64, 8, 1]
    colors = Counter()
    for key, count in Counter(bins.tolist()).most_common(12):
        colors["#%02x%02x%02x" % tuple(rgb[bins == key].mean(axis=0).astype(int))] += count
    return {**{k: round(float(v), 4) for k, v in values.items()}, "edge_centroid": centroid}, colors


def movement(prev, gray):
    prev, gray = (cv.GaussianBlur(image, (5, 5), 1) for image in (prev, gray))
    points = cv.goodFeaturesToTrack(prev, 240, .01, 6)
    if points is None or len(points) < 6:
        return {"camera": "undetermined"}
    nxt, status, err = cv.calcOpticalFlowPyrLK(prev, gray, points, None)
    ok = (status.ravel() == 1) & (err.ravel() < 22)
    a, b = points[ok], nxt[ok]
    if len(a) < 6:
        return {"camera": "undetermined"}
    model, mask = cv.estimateAffinePartial2D(a, b, ransacReprojThreshold=2)
    if model is None or mask.mean() < .5:
        return {"camera": "undetermined", "tracked": len(a)}
    h, w = gray.shape
    center = np.array([w/2, h/2])
    dx, dy = model @ [*center, 1] - center
    scale = np.linalg.norm(model[:, 0])
    if abs(scale-1) > .007:
        mode = "zoom_in" if scale > 1 else "zoom_out"
    elif max(abs(dx), abs(dy)) < 1.5:
        mode = "static"
    elif abs(dx) > abs(dy):
        mode = "pan_right" if dx < 0 else "pan_left"
    else:
        mode = "pan_down" if dy < 0 else "pan_up"
    residual = np.linalg.norm(b-cv.transform(a, model), axis=2).ravel()
    moving = b[residual > 3]
    box = cv.boundingRect(moving) if len(moving) >= 3 else None
    return {"camera": mode, "scale": round(float(scale), 3), "tracked": len(a),
            "displacement_px": [round(float(dx), 2), round(float(dy), 2)],
            "inlier_fraction": round(float(mask.mean()), 3),
            "independent_motion_box_px": box, "residual_points": len(moving),
            "tracking_candidate": bool(box and mode.startswith("pan") and
                                       abs(box[0]+box[2]/2-w/2) < w*.2)}


def compare(prev, frame):
    if prev is None:
        return {"camera": "undetermined"}, None
    delta = cv.absdiff(prev, frame).mean()/255
    def histogram(im):
        hist = cv.calcHist([im], [0, 1, 2], None, [8]*3, [0, 256]*3)
        return hist / hist.sum()
    distance = cv.compareHist(histogram(prev), histogram(frame), cv.HISTCMP_BHATTACHARYYA)
    if delta > .32 or (delta > .105 and distance > .65):
        return {"camera": "undetermined"}, "cut_or_flash"
    old, new = [cv.cvtColor(im, cv.COLOR_BGR2GRAY) for im in (prev, frame)]
    if min(old.mean(), new.mean()) < 25 and abs(old.mean()-new.mean()) > 12:
        return {"camera": "undetermined"}, "fade_candidate"
    motion = movement(old, new)
    if motion["camera"] == "undetermined" and delta > .045 and abs(old.mean()-new.mean()) > 9:
        return motion, "composition_change"
    return motion, None


def summarize(samples, palette, duration):
    modes = Counter(x["estimate"]["camera"] for x in samples)
    modes.pop("undetermined", None)
    stats = {key: round(float(np.mean([s["observed"][key] for s in samples])), 3)
             for key in samples[0]["observed"] if key != "edge_centroid"}
    cuts = []
    # Collapse both sides of a brief dip to black into one transition.
    for i, frame in enumerate(samples):
        if not frame["transition"]:
            continue
        t = frame["sample_seconds"]
        if cuts and t-cuts[-1] <= 1.1 and i and samples[i-1]["observed"]["luma"] < .65*frame["observed"]["luma"]:
            cuts[-1] = (cuts[-1]+t)/2
            frame["transition"] = "fade_candidate"
        else:
            cuts.append(t)
    boundaries = [0]
    for time in cuts:
        if time - boundaries[-1] >= .45:
            boundaries.append(time)
    shots = [{"start": a, "end": b, "duration": round(b-a, 3)}
             for a, b in zip(boundaries, boundaries[1:] + [duration]) if b > a]
    residual = any(s["estimate"].get("independent_motion_box_px") for s in samples)
    candidates = []
    if stats["white_fraction"] > .68 and stats["saturation"] < 50:
        candidates.append("whiteboard")
    if stats["flat_fraction"] > .66:
        candidates.append("2d")
    if residual and any(k.startswith("pan") for k in modes):
        candidates.append("2.5d/parallax")
    if stats["flat_fraction"] < .5 and stats["shadow_fraction"] > .1:
        candidates.append("shaded 3d or live action")
    dominant = []
    for color, _ in palette.most_common():
        rgb = bytes.fromhex(color[1:])
        if all(np.linalg.norm(np.subtract(list(rgb), list(bytes.fromhex(c[1:])))) > 42 for c in dominant):
            dominant.append(color)
        if len(dominant) == 6:
            break
    return {"sample_means": stats, "dominant_colors": dominant,
            "estimated_shots": shots, "mean_shot_seconds": round(duration/len(shots), 2),
            "camera_votes": dict(modes), "technique_hypotheses": candidates,
            "limitations": ["Sample times are approximate. Fast cuts can be missed or merged.",
                            "Image motion cannot prove camera travel, depth or character identity.",
                            "Contrast, texture and shadows are pixel proxies. Verify technique manually."]}

def load_detector(folder):
    """Trusted local OpenCV SSD detector with explicit numeric labels and no model download."""
    import json
    labels = json.loads((folder/"labels.json").read_text(encoding="utf-8"))
    model = cv.dnn_DetectionModel(str(folder/"model.caffemodel"), str(folder/"deploy.prototxt"))
    model.setInputParams(size=(300, 300), scale=1/127.5, mean=(127.5, 127.5, 127.5))

    def detect(image):
        ids, scores, boxes = model.detect(image, confThreshold=.5, nmsThreshold=.4)
        return [{"label": labels.get(str(int(i)), "unknown"), "score": round(float(s), 3),
                 "box_px": [int(v) for v in box]} for i, s, box in zip(ids, scores, boxes)]
    return detect
