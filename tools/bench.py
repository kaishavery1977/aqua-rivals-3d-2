"""Frame-time benchmark for Aqua Rivals 3D.

Opens the real game window with vsync disabled, then reports per-frame times for
the menu showcase and for a running level.  Use it to prove performance work
actually helped instead of guessing.

Usage:
    python tools/bench.py                 # menu + level 1, 240 frames each
    python tools/bench.py --frames 400
    python tools/bench.py --profile       # cProfile the level section
"""

import argparse
import cProfile
import os
import pstats
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import settings  # noqa: E402
# never read or write the player's real save from a benchmark
settings.SAVE_FILE = os.path.join(ROOT, "tools", "_bench_save.json")

import game  # noqa: E402  (import first: its module-level prc data is overridden below)

from panda3d.core import loadPrcFileData  # noqa: E402

loadPrcFileData("", "\n".join([
    "window-type onscreen",
    "win-size 1280 720",
    "sync-video 0",              # measure the work, not the wait for vblank
    "audio-library-name null",
    "notify-level-display error",
    "notify-level-glgsg error",
    "framebuffer-multisample 0",
    "multisamples 0",
]))


def step_frames(g, count):
    for _ in range(count):
        g.taskMgr.step()


def scene_stats(g, label):
    geom_nodes = g.render.findAllMatches("**/+GeomNode")
    total = sum(np.node().getNumGeoms() for np in geom_nodes)
    print("%-12s %d geom nodes, %d geoms (%d nodes in scene)"
          % (label, len(geom_nodes), total, g.render.getNumDescendants()), flush=True)


def measure(g, count, label):
    step_frames(g, 30)                   # let timers/settling frames pass
    samples = []
    for _ in range(count):
        start = time.perf_counter()
        g.taskMgr.step()
        samples.append((time.perf_counter() - start) * 1000.0)
    samples.sort()
    mean = sum(samples) / len(samples)
    p50 = samples[len(samples) // 2]
    p95 = samples[int(len(samples) * 0.95)]
    print("%-12s mean %5.2f ms  p50 %5.2f  p95 %5.2f  max %5.2f  -> %5.1f fps"
          % (label, mean, p50, p95, samples[-1], 1000.0 / mean), flush=True)
    return mean


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=int, default=240)
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--quality", default=None, help="low / medium / high")
    parser.add_argument("--msaa", type=int, default=None, help="multisample count (0 = off)")
    args = parser.parse_args()

    if args.msaa is not None:
        loadPrcFileData("", "framebuffer-multisample %d\nmultisamples %d"
                        % (1 if args.msaa else 0, args.msaa))

    g = game.Game()
    if args.quality:
        g.save["settings"]["quality"] = args.quality
    step_frames(g, 40)
    measure(g, args.frames, "menu")

    g.start_level(1)
    step_frames(g, 40)
    if args.profile:
        profiler = cProfile.Profile()
        profiler.enable()
        step_frames(g, min(200, args.frames))
        profiler.disable()
        stats = pstats.Stats(profiler)
        stats.sort_stats("tottime")
        stats.print_stats(15)
    scene_stats(g, "level 1")
    measure(g, args.frames, "level 1")
    g.destroy()
    os._exit(0)


if __name__ == "__main__":
    main()
