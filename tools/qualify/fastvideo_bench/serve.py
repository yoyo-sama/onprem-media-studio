"""Start the studio inside a bench container and log what a render really used.

Mounted at /bench by bench.sh. Same server as `python -m studio`; the H3 engine is only
observed: after each FastVideo request, a `bench:` line gives the number of dense FP4 prefix
attention calls that ran and that FastVideo declined (it then falls back to the exact path
without a word), and the peak of GPU memory. A render whose line says 0 calls did not test FP4.
"""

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


h3_runtime.Engine.__init__, h3_runtime.Engine.generate = watched_build, watched_generate
runpy.run_module("studio", run_name="__main__")
