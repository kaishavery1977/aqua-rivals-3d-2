"""Headless frame-cost benchmark for the four graphics qualities."""
import os
import sys
import time

from panda3d.core import loadPrcFileData

loadPrcFileData("", "\n".join([
    "window-type offscreen",
    "audio-library-name null",
    "sync-video 0",
    "notify-level error",
]))

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import settings
# never read or write the player's real save from a benchmark
settings.SAVE_FILE = os.path.join(HERE, "_bench_save.json")

import game as game_mod


class Task:
    cont = 1


def main():
    g = game_mod.Game()
    g.fixed_dt = 1.0 / 60.0
    g.start_level(3)

    def run(n):
        t = Task()
        for _ in range(n):
            g.update(t)

    run(60)  # warm up shaders, spawner, fish nodes

    for q in ("low", "medium", "high", "ultra"):
        g.save["settings"]["graphics_quality"] = q
        g.save["settings"]["quality"] = q
        g.apply_quality_live()
        run(20)
        start = time.perf_counter()
        run(300)
        elapsed = time.perf_counter() - start
        print("%-7s %6.2f ms/frame   (~%3.0f fps headless)" % (
            q, elapsed / 300 * 1000.0, 300 / elapsed))

    tasks = [t.name for t in g.taskMgr.getAllTasks() if "aqua" in t.name]
    print("update tasks:", tasks)
    print("wild fish per tank:", {pid: len(t.wild) for pid, t in g.tanks.items()})


if __name__ == "__main__":
    main()
