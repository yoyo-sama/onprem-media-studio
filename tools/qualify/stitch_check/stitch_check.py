"""Inside the container of stitch_check.sh: render three segments, assemble them both ways, compare.

The second assembly is the older one: the first clip's latents lose their `ready` mark, so
video-stitch decodes the three clips at once. Report, takes and contact sheets go to /data/report.
Per join, the gap is the mean difference (0 to 255) between the frames on each side of it.
"""

import json
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, "/app")
from studio.pipelines import h3_continue, montage  # noqa: E402

SERVER = "http://127.0.0.1:8090"
REPORT = Path("/data/report")
KEEPER = ("a weathered man in his sixties with a short grey beard, a dark navy wool sweater and oilskin trousers, "
          "in the round lamp room of an old stone lighthouse")
ACTIONS = ["he slowly wipes the great glass lens with a cloth, medium shot, slow push-in",
           "he puts the cloth down and turns his head to look out of the window at the sea",
           "he walks slowly to the window and rests one hand on the frame"]


def call(path: str, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(SERVER + path, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=60) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as err:
        sys.exit(f"{path}: {err.code} {err.read().decode(errors='replace')}")


def run(name: str, pipeline: str, params: dict) -> list[str]:
    job = call("/api/jobs", {"pipeline": pipeline, "params": params})
    while job["status"] in ("queued", "running"):
        time.sleep(1)
        job = call(f"/api/jobs/{job['id']}")
    print(f"{name}: {job['status']} in {job['finished'] - job['started']:.1f} s {job['error'] or ''}", flush=True)
    if job["status"] != "done":
        sys.exit(1)
    return job["outputs"]


def on_disk(ref: str) -> Path:
    return Path("/data/output") / ref.removeprefix("outputs/")


def forget_ready(video: Path) -> None:
    path = h3_continue.latents_path(video)
    raw = path.read_bytes()
    size = int.from_bytes(raw[:8], "little")
    head = json.loads(raw[8:8 + size])
    del head["__metadata__"]["ready"]
    text = json.dumps(head).encode()
    path.write_bytes(len(text).to_bytes(8, "little") + text + raw[8 + size:])


def frames(video: Path) -> np.ndarray:
    import subprocess
    info = montage.probe(video)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, info["height"], info["width"], 3)


def gap(a, b) -> float:
    return float(np.abs(a.astype(np.int16) - b).mean())


def main() -> None:
    for _ in range(90):
        try:
            urllib.request.urlopen(SERVER + "/api/health", timeout=2)
            break
        except OSError:
            time.sleep(2)
    REPORT.mkdir(parents=True, exist_ok=True)
    first = run("segment 1 (text)", "h3-t2v", {"prompt": f"{KEEPER}: {ACTIONS[0]}", "duration": 5, "seed": 42})
    clips = [first[0]]
    for n, action in enumerate(ACTIONS[1:], start=2):
        clips += run(f"segment {n} (continues)", "h3-r2v", {
            "prompt": f"<Subject 1> is the man in <Picture 1>, {KEEPER}. The video continues in one shot: {action}.",
            "references": [first[1]], "continue_from": clips[-1], "duration": 5, "seed": 42})[:1]
    metas = [h3_continue.read_meta(on_disk(c)) for c in clips]
    assert all(m["ready"] for m in metas) and h3_continue.links(clips, metas) == [True, True]
    cut = on_disk(run("take, cut", "video-stitch", {"clips": clips})[0])
    forget_ready(on_disk(clips[0]))
    whole = on_disk(run("take, decoded at once", "video-stitch", {"clips": clips})[0])
    shutil.copyfile(cut, REPORT / "take-cut.mp4")
    shutil.copyfile(whole, REPORT / "take-decoded.mp4")
    for c in clips:
        print(f"{c}: {on_disk(c).stat().st_size / 1e6:.1f} MB")

    a, b = frames(cut), frames(whole)
    print(f"frames: {len(a)} cut, {len(b)} decoded at once")
    spans = h3_continue.cuts([m["latents"] for m in metas])
    joins = np.cumsum([end - start for start, end in spans])[:-1]
    diffs = np.array([gap(x, y) for x, y in zip(a, b)])
    for n, (start, end) in enumerate(zip([0, *joins], [*joins, len(a)]), start=1):
        print(f"segment {n}, frames {start}-{end - 1}: cut against decoded at once, mean gap "
              f"{diffs[start:end].mean():.2f}, worst {diffs[start:end].max():.2f}")
    for name, take in (("cut", a), ("decoded", b)):
        steps = np.array([gap(take[n], take[n - 1]) for n in range(1, len(take))])
        print(f"{name}: step between frames, median {np.median(steps):.2f}, max {steps.max():.2f}; at the joins "
              + ", ".join(f"{steps[j - 1]:.2f} (around it {np.delete(steps[j - 7:j + 6], 6).mean():.2f})" for j in joins))
    for n, j in enumerate(joins, start=1):
        rows = [np.concatenate([t[k][::2, ::2] for k in (j - 9, j - 1, j, j + 8)], axis=1) for t in (a, b)]
        Image.fromarray(np.concatenate(rows)).save(REPORT / f"join-{n}.png")


if __name__ == "__main__":
    main()
