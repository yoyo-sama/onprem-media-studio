"""Start the studio inside a bench container and log what a render really used.

Mounted at /bench by bench.sh. Same server as `python -m studio`; the H3 engine is only
observed: after each FastVideo request, a `bench:` line gives the number of dense FP4 prefix
attention calls that ran and that FastVideo declined (it then falls back to the exact path
without a word), and the peak of GPU memory. A render whose line says 0 calls did not test FP4.

`serve.py --check` renders nothing: it imports every FastVideo module MiniMax H3 uses and
installs the studio's patches, on the image's own torch (a pre-release of 2.10 by NVIDIA, which
lacks modules the public 2.10.0 has).

`serve.py --without-adaln-cache` serves the FastVideo of the running image as it is used there.
"""

import importlib
import pkgutil
import runpy
import sys

sys.path.insert(0, "/app")

from studio.pipelines import h3_runtime

counts = {"ran": 0, "declined": 0}
build, generate = h3_runtime.Engine.__init__, h3_runtime.Engine.generate


def watch_prefix_attention() -> None:
    try:
        from fastvideo.models.dits.minimax_h3_fusions import prefix_attention
    except ImportError:  # the FastVideo pinned today has no such path
        return
    dense = prefix_attention.dense_fp4_prefix_attention
    if getattr(dense, "watched", False):
        return

    def watched(*args, **kwargs):
        out = dense(*args, **kwargs)
        counts["declined" if out is None else "ran"] += 1
        return out
    watched.watched = True
    prefix_attention.dense_fp4_prefix_attention = watched


def check() -> int:
    from studio.pipelines import h3_continue, h3_start_frame
    h3_runtime.supply_varlen()
    stand_in = sys.modules["torch.nn.attention.varlen"].varlen_attn is None
    names, failed = ["fastvideo.api"], []
    for package in ("fastvideo.models", "fastvideo.pipelines.basic", "fastvideo.layers.quantization",
                    "fastvideo.models.loader"):
        found = importlib.import_module(package)
        every = package in ("fastvideo.layers.quantization", "fastvideo.models.loader")
        names += [m.name for m in pkgutil.walk_packages(found.__path__, package + ".", onerror=lambda name: None)
                  if every or "minimax_h3" in m.name]
    for name in names:
        try:
            importlib.import_module(name)
        except Exception as err:
            failed.append(f"{name}: {type(err).__name__}: {err}")
    for patch in (h3_runtime._encode_images_without_varlen, h3_runtime._read_weights_whole, h3_runtime.report_stages,
                  h3_runtime._size_references_like_comfyui, h3_continue.install, h3_start_frame.install):
        try:
            patch()
        except Exception as err:
            failed.append(f"{patch.__module__}.{patch.__name__}: {type(err).__name__}: {err}")
    print(f"check: {len(names)} modules, varlen {'absent, replaced' if stand_in else 'present'}, "
          f"{len(failed)} failure(s)", *failed, sep="\n  ", flush=True)
    return 1 if failed else 0


def watched_build(self, *args, **kwargs):
    build(self, *args, **kwargs)
    watch_prefix_attention()


def watched_generate(self, *args, **kwargs):
    import torch
    counts.update(ran=0, declined=0)
    torch.cuda.reset_peak_memory_stats()
    try:
        return generate(self, *args, **kwargs)
    finally:
        print(f"bench: dense FP4 prefix calls {counts['ran']}, declined {counts['declined']}, "
              f"peak {torch.cuda.max_memory_allocated() / 1024**3:.1f} GiB", flush=True)


if "--check" in sys.argv:
    sys.exit(check())
if "--without-adaln-cache" in sys.argv:
    profile = h3_runtime.environment
    h3_runtime.environment = lambda spec: {k: v for k, v in profile(spec).items() if k != h3_runtime._ADALN_CACHE}
h3_runtime.Engine.__init__, h3_runtime.Engine.generate = watched_build, watched_generate
runpy.run_module("studio", run_name="__main__")
