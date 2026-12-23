"""Compare the `rest` renders of the two FastVideo versions (bench.sh rest), inside the image.

    same.py BENCH_FOLDER

For each case: whether the decoded frames and sound are the same to the bit, and otherwise the
PSNR of the frames (the container's metadata differ on every render, so files are not compared).
Writes one contact sheet per case, a frame per second, today's version above the new one.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

BENCH = Path(sys.argv[1])


def ffmpeg(*args) -> str:
    done = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-y", *map(str, args)], capture_output=True, text=True)
    if done.returncode:
        sys.exit(done.stderr[-2000:])
    return done.stdout + done.stderr


def md5(clip: Path, stream: str) -> str:
    return re.search(r"MD5=(\w+)", ffmpeg("-i", clip, "-map", f"0:{stream}", "-f", "md5", "-"))[1]


def sheet(clips: list[Path], out: Path) -> None:
    rows = "".join(f"[{i}:v]fps=1,scale=320:-2,tile=6x1[r{i}];" for i in range(len(clips)))
    stack = "".join(f"[r{i}]" for i in range(len(clips))) + f"vstack=inputs={len(clips)}"
    ffmpeg(*[a for c in clips for a in ("-i", c)], "-filter_complex", rows + stack, "-frames:v", 1, out)


def main() -> None:
    today = {r["case"]: r for r in json.loads((BENCH / "rest-current.json").read_text())}
    sheets = BENCH / "rest" / "sheets"
    sheets.mkdir(parents=True, exist_ok=True)
    for row in json.loads((BENCH / "rest-new.json").read_text()):
        case, base = row["case"], row["same_as"]
        old, new = BENCH / "rest/current" / f"{base}.mp4", BENCH / "rest/new" / f"{case}.mp4"
        if row["status"] != "done" or not old.is_file():
            against = {"r2v-fast": "r2v", "continue-fast": "continue"}.get(case)
            if row["status"] != "done" or against is None:
                print(f"{case}: {row['status']} {row['error'] or 'has no render on the current version'}")
                continue
            old = BENCH / "rest/current" / f"{against}.mp4"
            if not old.is_file():
                continue
        sheet([old, new], sheets / f"{case}.png")
        video, sound = (md5(old, s) == md5(new, s) for s in ("v", "a"))
        text = "same frames" if video else "PSNR " + re.search(
            r"average:(\S+)", ffmpeg("-i", old, "-i", new, "-lavfi", "psnr", "-f", "null", "-"))[1] + " dB"
        was = today.get(old.stem, {}).get("seconds")
        print(f"{case}: {text}, {'same' if sound else 'other'} sound, {was} s -> {row['seconds']} s")


if __name__ == "__main__":
    main()
