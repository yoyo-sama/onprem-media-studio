"""Host side of the FastVideo bench (bench.sh): standard library only.

    bench.py list    --studio URL                          past h3-r2v jobs that can be replayed
    bench.py prepare --studio URL --data DIR --bench DIR JOB[:SEEDS] ...
    bench.py render  --server URL --bench DIR --variant NAME --seeds N
    bench.py rest    --server URL --bench DIR --variant NAME

`prepare` copies past h3-r2v jobs of the studio (request, seed, reference files) into the
bench folder, so a variant renders what the owner really rendered. `render` posts them to a
bench server, one at a time: a warm-up first, not kept, then each case with its own seed and
the next ones (JOB:1 keeps to its own seed). `rest` renders rest_cases.json: every other H3
path once (text, image, end image, LoRA, start frame, continuation, montage), on the
references of the first prepared case, with the studio's LoRA named by LORA.
"""

import argparse
import json
import shutil
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# A neutral style LoRA, never "the first of the folder": what a folder holds can be anything.
LORA = "H3_RealismSlider"


def call(url: str, body=None, timeout: float = 60):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as err:
        sys.exit(f"{url}: {err.code} {err.read().decode(errors='replace')}")


def replayable(job: dict) -> bool:
    """A finished render that depends on nothing but its references: no LoRA, no clip continued."""
    request = job.get("request") or {}
    return (job["pipeline"] == "h3-r2v" and job["status"] == "done" and not request.get("loras")
            and not request.get("continue_from") and not request.get("preview"))


def files_of(request: dict) -> list[str]:
    return [*request.get("references", []), *([request["image"]] if request.get("image") else [])]


def on_disk(root: Path, ref: str) -> Path:
    kind, rel = ref.split("/", 1)
    return root / {"inputs": "input", "outputs": "output"}[kind] / rel


def list_jobs(args) -> None:
    for job in call(args.studio + "/api/jobs"):
        if replayable(job):
            took = (job["finished"] or 0) - (job["started"] or 0)
            print(f"{job['id']}  {time.strftime('%Y-%m-%d %H:%M', time.localtime(job['created']))}  "
                  f"{job['params'].get('duration')} s  {len(files_of(job['request']))} file(s)  took {took:.0f} s  "
                  f"{job.get('origin') or ''}")


def prepare(args) -> None:
    cases = []
    for name in args.jobs:
        job_id, _, seeds = name.partition(":")
        job = call(f"{args.studio}/api/jobs/{job_id}")
        if not replayable(job):
            sys.exit(f"{job_id} cannot be replayed (not a finished h3-r2v render on references alone)")
        request = dict(job["request"])
        request["seed"] = job["params"]["seed"]
        for ref in files_of(request):
            source, target = on_disk(args.data, ref), on_disk(args.bench / "data", ref)
            if not source.is_file():
                sys.exit(f"{job_id}: {ref} is no longer on disk")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        cases.append({"id": job_id, "params": request, **({"seeds": int(seeds)} if seeds else {})})
    (args.bench / "cases.json").write_text(json.dumps(cases, indent=2))
    print(f"{len(cases)} case(s) in {args.bench / 'cases.json'}")


def render_one(server: str, params: dict, pipeline: str = "h3-r2v") -> dict:
    job = call(server + "/api/jobs", {"pipeline": pipeline, "params": params})
    while job["status"] in ("queued", "running"):
        time.sleep(3)
        job = call(f"{server}/api/jobs/{job['id']}")
    return job


def fill(value, known: dict):
    """'@id' in a case is the first output of that earlier case, '@id:1' the next one (its last
    frame); '@prompt', '@references' and '@lora' come from what was prepared."""
    if isinstance(value, list):
        return [fill(v, known) for v in value]
    if isinstance(value, str) and value.startswith("@"):
        name, _, n = value[1:].partition(":")
        found = known[name]
        return found[int(n or 0)] if name not in ("prompt", "references", "lora") else found
    return value


def rest(args) -> None:
    today = args.variant == "current"
    prepared = json.loads((args.bench / "cases.json").read_text())[0]["params"]
    loras = [f for f in call(args.server + "/api/loras")["h3"] if f["name"].startswith(LORA)]
    known = {"prompt": prepared["prompt"], "references": prepared["references"]}
    if loras:
        known["lora"] = [{"name": loras[0]["name"], "strength": 1}]
    folder = args.bench / "rest" / args.variant
    folder.mkdir(parents=True, exist_ok=True)
    results = []
    for case in json.loads((Path(__file__).parent / "rest_cases.json").read_text()):
        if case.get("new_only") and today:
            continue
        entry = {"case": case["id"], "same_as": case.get("same_as", case["id"])}
        try:
            params = {k: fill(v, known) for k, v in case["params"].items()}
        except KeyError as err:
            entry.update(status="skipped", error=f"needs {err.args[0]}, which this run does not have")
        else:
            job = render_one(args.server, params, case["pipeline"])
            entry.update(status=job["status"], error=job["error"], seconds=round(job["finished"] - job["started"], 1))
            if job["status"] == "done":
                known[case["id"]] = job["outputs"]
                shutil.copyfile(on_disk(args.bench / "data", job["outputs"][0]), folder / f"{case['id']}.mp4")
        results.append(entry)
        print(f"{args.variant} {case['id']}: {entry['status']} {entry.get('seconds', '')} {entry['error'] or ''}", flush=True)
        (args.bench / f"rest-{args.variant}.json").write_text(json.dumps(results, indent=2))
    if any(r["status"] == "error" for r in results):
        sys.exit(1)


def render(args) -> None:
    cases = json.loads((args.bench / "cases.json").read_text())
    if args.variant == "new-fp4":
        for case in cases:
            case["params"]["fast"] = True
    folder = args.bench / "clips" / args.variant
    folder.mkdir(parents=True, exist_ok=True)
    warm = render_one(args.server, cases[0]["params"])
    print(f"{args.variant} warm-up: {warm['status']} in {warm['finished'] - warm['started']:.0f} s", flush=True)
    if warm["status"] != "done":
        sys.exit(warm["error"])
    results = []
    for case in cases:
        for k in range(case.get("seeds", args.seeds)):
            seed = case["params"]["seed"] + k
            job = render_one(args.server, {**case["params"], "seed": seed})
            entry = {"case": case["id"], "seed": seed, "status": job["status"], "error": job["error"],
                     "seconds": round(job["finished"] - job["started"], 1), "job": job["id"]}
            if job["status"] == "done":
                clip = folder / f"{case['id']}-{seed}.mp4"
                shutil.copyfile(on_disk(args.bench / "data", job["outputs"][0]), clip)
                entry["clip"] = str(clip.relative_to(args.bench))
            results.append(entry)
            print(f"{args.variant} {case['id']} seed {seed}: {job['status']} in {entry['seconds']} s "
                  f"{job['error'] or ''}", flush=True)
            (args.bench / f"times-{args.variant}.json").write_text(json.dumps(results, indent=2))
    if any(r["status"] != "done" for r in results):
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    for name, run in (("list", list_jobs), ("prepare", prepare), ("render", render), ("rest", rest)):
        p = sub.add_parser(name)
        p.set_defaults(run=run)
        if name in ("list", "prepare"):
            p.add_argument("--studio", default="http://localhost:8090")
        if name == "prepare":
            p.add_argument("--data", type=Path, required=True)
            p.add_argument("jobs", nargs="+")
        if name != "list":
            p.add_argument("--bench", type=Path, required=True)
        if name in ("render", "rest"):
            p.add_argument("--server", required=True)
            p.add_argument("--variant", required=True)
        if name == "render":
            p.add_argument("--seeds", type=int, default=2)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
