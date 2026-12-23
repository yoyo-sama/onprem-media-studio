"""Montage: CPU jobs on files that other jobs rendered, run with ffmpeg and Pillow.

- `video-concat` joins clips with hard cuts, sound included: the assistant's joined
  clips, the Relay sequence and the multi-image sequence. For one continuous
  take (`smooth_audio`), every clip's sound is brought to one loudness first
  (TAKE_LUFS), under a limiter.
- `image-grid` lays shot images out as one contact sheet.
- `video-frames` saves frames counted back from the end of a clip: the
  candidate transition images of a Relay segment.

They need no model and no GPU, but go through the job queue like the engines,
so their files reach the gallery and their progress the page the same way. They
run on the queue's CPU worker (`gpu = False`): a Relay transition or an animatic
does not wait behind a video render.
"""

import json
import math
import re
import shutil
import subprocess
import time
from pathlib import Path

from ..files import VIDEO_EXTENSIONS
from . import Pipeline, register
from . import common

MAX_CLIPS = 32
MAX_GRID = 16
MAX_FRAME_OFFSET = 48  # two seconds at 24 fps
FPS = 24  # every H3 clip
MAX_GAIN_DB = 24.0  # level matching never lifts or cuts a clip by more
SILENT_LUFS = -69.0  # at or below this loudness a clip is left as it is (EBU R128 gates at -70)
# Loudness of a continuous take: every clip is brought to it. H3 clips come out anywhere from
# -17 LUFS (with music) to -51 LUFS (ambience only: a 50 s take measured -33 LUFS with one
# nearly mute segment, GB10 2026-11-18), and H3 Ref2VA renders 10 to 20 dB lower again.
TAKE_LUFS = -18.0
# -2 dBFS: the limiter after the lift keeps isolated clicks from clipping, with room for the
# AAC encoding that follows it (a take limited at -1 dBFS measured +0.2 dBTP, at -1.5 dBFS
# -0.9 dBTP, GB10 2026-11-20).
LIMIT = 0.794
JOIN_FADE = 0.025   # seconds: a fade this short removes the click, not the sound
LIFT_PASSES = 6     # extra lifts of a take the limiter kept below TAKE_LUFS
# The limiter runs on 4x oversampled sound so it also holds the peaks between samples
# (true peak): at 48 kHz a lifted take came out at +0.3 dBTP (GB10 2026-11-19).
LIMITER = f"aresample=192000,alimiter=limit={LIMIT}:level=0:latency=1,aresample=48000"


def ffmpeg(*args: str, timeout: float = 900, check=None, capture_stderr: bool = False) -> str:
    """Run ffmpeg or ffprobe and return its output (its error output with
    `capture_stderr`, where ffmpeg prints filter reports). `check` (a job's ctx.check) is
    called twice a second: a cancelled job stops the process instead of waiting up to `timeout`."""
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise RuntimeError("ffmpeg is not installed: montage jobs need ffmpeg and ffprobe")
    deadline = time.monotonic() + timeout
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        while True:
            try:
                out, err = proc.communicate(timeout=0.5)
                break
            except subprocess.TimeoutExpired:
                try:
                    if time.monotonic() > deadline:
                        raise RuntimeError(f"{args[0]} took more than {timeout:.0f} s")
                    if check:
                        check()
                except BaseException:
                    proc.kill()
                    proc.communicate()
                    raise
    if proc.returncode:
        raise RuntimeError(f"{args[0]} failed: {err.decode(errors='replace')[-400:]}")
    return (err if capture_stderr else out).decode(errors="replace")


def probe(path: Path) -> dict:
    """Width, height, frame count and whether the file has sound."""
    out = json.loads(ffmpeg("ffprobe", "-v", "error", "-count_packets", "-show_entries",
                            "stream=codec_type,width,height,nb_read_packets", "-of", "json", str(path)))
    video = next((s for s in out.get("streams", []) if s.get("codec_type") == "video"), None)
    if video is None:
        raise RuntimeError(f"{path.name} has no video stream")
    return {"width": int(video["width"]), "height": int(video["height"]),
            "frames": int(video.get("nb_read_packets") or 0),
            "audio": any(s.get("codec_type") == "audio" for s in out.get("streams", []))}


def loudness(path: Path) -> tuple[float, float]:
    """Integrated loudness (LUFS, EBU R128) and length (s) of a clip's sound."""
    out = ffmpeg("ffmpeg", "-v", "info", "-nostats", "-i", str(path), "-map", "0:a:0", "-af", "ebur128=framelog=quiet",
                 "-f", "null", "-", capture_stderr=True)
    found = re.findall(r"\bI:\s*(-?[\d.]+|-inf) LUFS", out)
    length = json.loads(ffmpeg("ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                               "stream=duration:format=duration", "-of", "json", str(path)))
    seconds = float(length.get("streams", [{}])[0].get("duration") or length["format"]["duration"])
    return (float(found[-1]) if found and found[-1] != "-inf" else -math.inf), seconds


def level_gains(levels: list[float]) -> list[float]:
    """Gain (dB) that brings each audible clip to TAKE_LUFS, clamped to MAX_GAIN_DB."""
    return [max(-MAX_GAIN_DB, min(MAX_GAIN_DB, TAKE_LUFS - v)) if v > SILENT_LUFS else 0.0 for v in levels]


def lift_take(path: Path, check=None) -> None:
    """The limiter takes back part of a large lift (an ambience full of footsteps went from
    -33 to -23 LUFS instead of -18, GB10 2026-11-18): the joined sound is measured and lifted
    again by what it lacks, under the same limiter, up to LIFT_PASSES times; the image is copied."""
    for _ in range(LIFT_PASSES):
        lufs, _ = loudness(path)
        missing = TAKE_LUFS - lufs
        if not -math.inf < lufs or missing < 0.5:
            return
        tmp = path.with_suffix(".lift.mp4")
        ffmpeg("ffmpeg", "-v", "error", "-y", "-i", str(path), "-map", "0:v", "-map", "0:a", "-c:v", "copy",
               "-af", f"volume={min(missing, MAX_GAIN_DB):.2f}dB,{LIMITER}",
               "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp), check=check)
        tmp.replace(path)


def video_refs(params: dict, key: str, files, low: int, high: int) -> list[str]:
    refs = params.get(key, [])
    if not isinstance(refs, list) or not low <= len(refs) <= high:
        raise ValueError(f"{key} must be a list of {low} to {high} video references")
    for ref in refs:
        files.resolve(ref)
        if not ref.lower().endswith(VIDEO_EXTENSIONS):
            raise ValueError(f"{key}: {ref} is not a video")
    return refs


def output_stem(ctx) -> str:
    return f"{time.strftime('%Y%m%d-%H%M%S')}-{ctx.job.id}"


class VideoConcat(Pipeline):
    """Clips end to end with hard cuts. Every clip is scaled into the first one's
    frame (letterboxed when its aspect differs) at 24 fps; sound is kept when
    every clip has some, else the result is silent and the job says so.

    `smooth_audio` is for the clips of one continuous take, each of which rendered
    its own sound: every clip's sound is brought to TAKE_LUFS (a Relay join jumped
    by 7 dB on the GB10, and a take of ambience only was barely audible), gets a
    25 ms fade at each join, against the click, and the joined sound goes through a
    limiter at -1 dBFS, so a lift never clips. Sound and image stay in step: a real
    crossfade would need sound beyond each clip's end, which a clip does not have."""

    id = "video-concat"
    models = []
    gpu = False

    def validate(self, params, files):
        common.check_keys(params, {"clips", "smooth_audio"}, "a montage has no prompt.")
        smooth = params.get("smooth_audio", False)
        if not isinstance(smooth, bool):
            raise ValueError("smooth_audio must be true or false")
        return {"clips": video_refs(params, "clips", files, 2, MAX_CLIPS), "smooth_audio": smooth}

    def run(self, params, models, ctx):
        paths = [ctx.files.resolve(ref) for ref in params["clips"]]
        info = [probe(p) for p in paths]
        width, height = info[0]["width"], info[0]["height"]
        audio = all(i["audio"] for i in info)
        if not audio:
            ctx.progress(0.1, "A clip has no sound: the sequence is silent")
        smooth = audio and params.get("smooth_audio", False)
        if smooth:
            ctx.progress(0.1, "Matching the sound level of the clips")
            levels = [loudness(p) for p in paths]
            gains = level_gains([v for v, _ in levels])
        args, chain = ["ffmpeg", "-v", "error", "-y"], ""
        for n, path in enumerate(paths):
            args += ["-i", str(path)]
            chain += (f"[{n}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
                      f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={FPS}[v{n}];")
            if audio:
                chain += f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo"
                if smooth:
                    chain += f",volume={gains[n]:.2f}dB"
                    if n:
                        chain += f",afade=t=in:d={JOIN_FADE}"
                    if n < len(paths) - 1:
                        chain += f",afade=t=out:st={max(0.0, levels[n][1] - JOIN_FADE):.3f}:d={JOIN_FADE}"
                chain += f"[a{n}];"
        chain += "".join(f"[v{n}]" + (f"[a{n}]" if audio else "") for n in range(len(paths)))
        chain += f"concat=n={len(paths)}:v=1:a={int(audio)}[v]" + ("[a]" if audio and not smooth else "")
        if smooth:
            chain += f"[joined];[joined]{LIMITER}[a]"
        folder = ctx.output_dir / self.id
        folder.mkdir(parents=True, exist_ok=True)
        out = folder / f"{output_stem(ctx)}.mp4"
        args += ["-filter_complex", chain, "-map", "[v]"] + (["-map", "[a]", "-c:a", "aac", "-b:a", "192k"] if audio else [])
        args += ["-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                 "-movflags", "+faststart", str(out)]
        ctx.progress(0.2, f"Joining {len(paths)} clips")
        ffmpeg(*args, check=ctx.check)
        ctx.check()
        if smooth:
            lift_take(out, ctx.check)
        common.tag_video(out, ctx, params)
        return [out]


def assemble(videos: list[tuple[Path, int, int | None]], sounds: list[tuple[Path, float, float]],
             out: Path, smooth: bool, ctx) -> None:
    """One take for video-stitch: `videos` (clip, first frame, end frame or None for all) end to end,
    and as its sound each (clip, start, seconds) cut out of a clip's own sound and put end to end,
    padded with silence where a clip's sound is shorter, so that the sound stays in step with the
    image (a clip's image and sound are not cut at the same frame, and a decoded run is one video
    for the sounds of several clips). Silent when a clip has none; `smooth` levels the sounds as
    video-concat does."""
    first = probe(videos[0][0])
    width, height = first["width"], first["height"]
    audio = all(probe(p)["audio"] for p, _, _ in sounds)
    if not audio:
        ctx.progress(0.92, "A clip has no sound: the take is silent")
    smooth = audio and smooth
    gains = level_gains([loudness(p)[0] for p, _, _ in sounds]) if smooth else [0.0] * len(sounds)
    args, chain = ["ffmpeg", "-v", "error", "-y"], ""
    for n, (path, start, end) in enumerate(videos):
        args += ["-i", str(path)]
        cut = f"trim=start_frame={start}" + (f":end_frame={end}" if end is not None else "")
        chain += (f"[{n}:v]{cut},setpts=PTS-STARTPTS,scale={width}:{height}:force_original_aspect_ratio=decrease,"
                  f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={FPS}[v{n}];")
    chain += "".join(f"[v{n}]" for n in range(len(videos))) + f"concat=n={len(videos)}:v=1:a=0[v]"
    if audio:
        chain += ";"
        for k, (path, start, seconds) in enumerate(sounds):
            n = len(videos) + k
            args += ["-i", str(path)]
            chain += (f"[{n}:a]atrim=start={start:.4f},asetpts=PTS-STARTPTS,aresample=48000,"
                      f"aformat=channel_layouts=stereo,apad,atrim=end={seconds:.4f}")
            if smooth:
                chain += f",volume={gains[k]:.2f}dB"
                if k:
                    chain += f",afade=t=in:d={JOIN_FADE}"
                if k < len(sounds) - 1:
                    chain += f",afade=t=out:st={max(0.0, seconds - JOIN_FADE):.4f}:d={JOIN_FADE}"
            chain += f"[a{k}];"
        chain += "".join(f"[a{k}]" for k in range(len(sounds))) + f"concat=n={len(sounds)}:v=0:a=1"
        chain += f"[joined];[joined]{LIMITER}[a]" if smooth else "[a]"
    args += ["-filter_complex", chain, "-map", "[v]"] + (["-map", "[a]", "-c:a", "aac", "-b:a", "192k"] if audio else [])
    args += ["-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(out)]
    ffmpeg(*args, check=ctx.check)
    ctx.check()
    if smooth:
        lift_take(out, ctx.check)


class ImageGrid(Pipeline):
    """A square-ish contact sheet (4 → 2×2, 9 → 3×3), rows filled from the left,
    every cell at the first image's size (1.4's grid)."""

    id = "image-grid"
    models = []
    gpu = False

    def validate(self, params, files):
        common.check_keys(params, {"images"}, "a contact sheet has no prompt.")
        return {"images": common.image_refs(params, "images", files, 2, MAX_GRID)}

    def run(self, params, models, ctx):
        from PIL import Image
        images = [common.open_image(ctx.files.resolve(ref)) for ref in params["images"]]
        width, height = images[0].size
        cols = math.ceil(math.sqrt(len(images)))
        rows = math.ceil(len(images) / cols)
        sheet = Image.new("RGB", (cols * width, rows * height), "white")
        for n, img in enumerate(images):
            if img.size != (width, height):
                img = img.resize((width, height), Image.LANCZOS)
            sheet.paste(img, ((n % cols) * width, (n // cols) * height))
        return common.save_images([sheet], ctx, params)


class VideoFrames(Pipeline):
    """Frames `offsets` frames before the end of a clip (0 = the last one), as PNG
    files in the order asked. They are working images, hidden from the gallery's
    default view like a clip's last frame."""

    id = "video-frames"
    models = []
    gpu = False

    def validate(self, params, files):
        common.check_keys(params, {"video", "offsets"}, "extracting frames has no prompt.")
        video = video_refs({"video": [params.get("video")]}, "video", files, 1, 1)[0]
        offsets = params.get("offsets")
        if (not isinstance(offsets, list) or not 1 <= len(offsets) <= 8
                or any(isinstance(o, bool) or not isinstance(o, int) or not 0 <= o <= MAX_FRAME_OFFSET
                       for o in offsets)):
            raise ValueError(f"offsets must be a list of 1 to 8 integers between 0 and {MAX_FRAME_OFFSET}")
        return {"video": video, "offsets": offsets}

    def run(self, params, models, ctx):
        path = ctx.files.resolve(params["video"])
        frames = probe(path)["frames"]
        if frames < 1:
            raise RuntimeError(f"{path.name}: no frame to extract")
        # An offset past the start falls back on the first frame, as 1.4 clamped its index.
        wanted = [max(0, frames - 1 - off) for off in params["offsets"]]
        folder = ctx.output_dir / ".frames"
        folder.mkdir(parents=True, exist_ok=True)
        tmp = folder / f"{ctx.job.id}-%02d.png"
        select = "+".join(f"eq(n\\,{i})" for i in sorted(set(wanted)))
        ffmpeg("ffmpeg", "-v", "error", "-y", "-i", str(path), "-vf", f"select='{select}'",
               "-vsync", "0", str(tmp), check=ctx.check)
        try:
            got = sorted(folder.glob(f"{ctx.job.id}-*.png"))
            by_index = dict(zip(sorted(set(wanted)), got))
            images = []
            for i in wanted:
                if i not in by_index:
                    raise RuntimeError(f"{path.name}: frame {i} could not be read")
                images.append(common.open_image(by_index[i]))
        finally:
            for f in folder.glob(f"{ctx.job.id}-*.png"):
                f.unlink()
        return common.save_images(images, ctx, params, role="frame")


register(VideoConcat())
register(ImageGrid())
register(VideoFrames())
