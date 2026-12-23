"""Compare the faces of the bench clips with their references (run by bench.sh in the image).

    faces.py BENCH_DIR VARIANT [VARIANT ...]

YuNet finds the faces and SFace compares them (OpenCV Zoo, MIT and Apache-2.0): for each image
reference that shows a face, the cosine of the closest face of each sampled frame (4 per
second). Same person from about 0.36 up; what counts here is the difference between variants
on the same case and seed. The numbers sort the clips, they do not judge them: look at
faces-<case>-<seed>.jpg (one row per variant, the largest face of each half second) and
frames-<case>-<seed>.jpg, then at the clips.
"""

import json
import statistics
import sys
from pathlib import Path

import av
import cv2
import numpy as np

IMAGES = (".png", ".jpg", ".jpeg", ".webp")
bench, variants = Path(sys.argv[1]), sys.argv[2:]
detector = cv2.FaceDetectorYN.create(str(bench / "face_detection_yunet_2023mar.onnx"), "", (320, 320), 0.7)
recogniser = cv2.FaceRecognizerSF.create(str(bench / "face_recognition_sface_2021dec.onnx"), "")


def faces(image) -> list:
    """(box, feature) of every face of a BGR image."""
    detector.setInputSize((image.shape[1], image.shape[0]))
    found = detector.detect(image)[1]
    return [(f[:4], recogniser.feature(recogniser.alignCrop(image, f)).copy()) for f in
            (found if found is not None else [])]


def cosine(a, b) -> float:
    return float(recogniser.match(a, b, cv2.FaceRecognizerSF_FR_COSINE))


def read(clip: Path) -> tuple[list, float]:
    """Four BGR frames per second, and the level of the sound (dBFS, RMS)."""
    with av.open(str(clip)) as box:
        step = max(1, round(float(box.streams.video[0].average_rate) / 4))
        frames = [f.to_ndarray(format="bgr24") for k, f in enumerate(box.decode(video=0)) if k % step == 0]
    with av.open(str(clip)) as box:
        if not box.streams.audio:
            return frames, float("-inf")
        resampler = av.AudioResampler(format="flt", layout="mono")
        sound = [r.to_ndarray().ravel() for f in box.decode(audio=0) for r in resampler.resample(f)]
    power = float(np.mean(np.concatenate(sound) ** 2)) if sound else 0.0
    return frames, 10 * np.log10(power) if power > 0 else float("-inf")


def crop(image, box, size=192):
    x, y, w, h = box
    side = max(w, h) * 1.5
    cx, cy = x + w / 2, y + h / 2
    x0, y0 = max(0, int(cx - side / 2)), max(0, int(cy - side / 2))
    return cv2.resize(image[y0:int(cy + side / 2) + 1, x0:int(cx + side / 2) + 1], (size, size))


def row(name: str, tiles: list, height: int):
    label = np.full((height, 150, 3), 255, np.uint8)
    cv2.putText(label, name, (6, height // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
    return np.hstack([label, *tiles])


def stack(rows: list):
    width = max(r.shape[1] for r in rows)
    return np.vstack([cv2.copyMakeBorder(r, 0, 4, 0, width - r.shape[1], cv2.BORDER_CONSTANT,
                                         value=(255, 255, 255)) for r in rows])


report = []
times = {v: {(t["case"], t["seed"]): t for t in json.loads((bench / f"times-{v}.json").read_text())} for v in variants}
for case in json.loads((bench / "cases.json").read_text()):
    people = []
    for ref in case["params"]["references"]:
        if ref.lower().endswith(IMAGES):
            kind, rel = ref.split("/", 1)
            image = cv2.imread(str(bench / "data" / {"inputs": "input", "outputs": "output"}[kind] / rel))
            found = faces(image)
            if found:
                people.append((ref, image, found))
    seeds = sorted({seed for v in variants for (c, seed) in times[v] if c == case["id"]})
    for seed in seeds:
        face_rows, frame_rows = [], []
        for variant in variants:
            entry = times[variant].get((case["id"], seed))
            if not entry or "clip" not in entry:
                continue
            frames, level = read(bench / entry["clip"])
            seen = [faces(f) for f in frames]
            likeness = {}
            for ref, _, known in people:
                best = [max(cosine(k, f) for _, k in known for _, f in found) for found in seen if found]
                if best:
                    likeness[ref] = {"median": round(statistics.median(best), 3),
                                     "worst_tenth": round(float(np.percentile(best, 10)), 3)}
            report.append({"case": case["id"], "seed": seed, "variant": variant, "seconds": entry["seconds"],
                           "frames": len(frames), "frames_with_face": sum(bool(s) for s in seen),
                           "most_faces": max((len(s) for s in seen), default=0),
                           "sound_dbfs": round(level, 1) if np.isfinite(level) else None, "likeness": likeness})
            tiles = [crop(f, max(s, key=lambda x: x[0][2] * x[0][3])[0]) if s else np.full((192, 192, 3), 200, np.uint8)
                     for f, s in list(zip(frames, seen))[::2]]
            face_rows.append(row(variant, tiles, 192))
            small = [cv2.resize(f, (round(f.shape[1] * 270 / f.shape[0]), 270)) for f in frames[::4]]
            frame_rows.append(row(variant, small, 270))
        if not face_rows:
            continue
        known = [crop(image, max(found, key=lambda x: x[0][2] * x[0][3])[0]) for _, image, found in people]
        if known:
            face_rows.insert(0, row("reference", known, 192))
        cv2.imwrite(str(bench / f"faces-{case['id']}-{seed}.jpg"), stack(face_rows), [cv2.IMWRITE_JPEG_QUALITY, 90])
        cv2.imwrite(str(bench / f"frames-{case['id']}-{seed}.jpg"), stack(frame_rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
(bench / "report.json").write_text(json.dumps(report, indent=2))
for r in report:
    marks = ", ".join(f"{v['median']:.2f}/{v['worst_tenth']:.2f}" for v in r["likeness"].values()) or "no face"
    print(f"{r['case']} seed {r['seed']} {r['variant']:<8} {r['seconds']:>6} s  likeness (median/worst tenth) {marks}  "
          f"faces in {r['frames_with_face']}/{r['frames']} frames, at most {r['most_faces']}  sound {r['sound_dbfs']} dBFS")
