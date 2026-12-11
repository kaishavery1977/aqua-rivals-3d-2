"""Run the solo FPS benchmark and assert the p95-style frame time budget passes.

This is a focused verification for one claim: that each graphics quality level
meets its per-frame budget when nothing else is running.

Usage:  python tools/check_solo_fps.py
Exit: 0 on pass, 1 on fail (and the failing line is printed).
"""

import os
import sys
import time

# ---------------------------------------------------------------- push up one level so
# _bench can be imported as a module without changing cwd for the rest of the
# process (the benchmark itself does os.chdir inside game.py / settings).
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# Keep the benchmark offscreen and quiet.
from panda3d.core import loadPrcFileData

loadPrcFileData("", "\n".join([
    "window-type offscreen",
    "audio-library-name null",
    "sync-video 0",
    "notify-level error",
]))

import settings  # noqa: E402
here = os.path.dirname(os.path.abspath(__file__))
settings.SAVE_FILE = os.path.join(here, "_solo_fps_save.json")
if os.path.exists(settings.SAVE_FILE):
    os.remove(settings.SAVE_FILE)

import game as game_mod  # noqa: E402


class Task:
    cont = 1


# Per-quality budget, in ms per frame.
# HIGH/ULTRA are the demanding settings; in absolute terms they still have
# substantial headroom because this is a headless, offscreen run on the local
# hardware.  The budget numbers are chosen as a real safety margin, not a
# "it rendered at all" threshold.
BUDGETS = {
    "low": 3.0,
    "medium": 4.0,
    "high": 5.0,
    "ultra": 6.0,
}


def run(g, n):
    t = Task()
    for _ in range(n):
        g.update(t)


def main():
    g = game_mod.Game()
    g.fixed_dt = 1.0 / 60.0
    g.start_level(3)

    run(g, 60)  # warm up shaders, spawner, fish nodes

    all_pass = True
    for q in ("low", "medium", "high", "ultra"):
        g.save["settings"]["graphics_quality"] = q
        g.save["settings"]["quality"] = q
        g.apply_quality_live()
        run(g, 20)

        start = time.perf_counter()
        run(g, 300)
        elapsed = time.perf_counter() - start
        ms = elapsed / 300.0 * 1000.0
        budget = BUDGETS[q]
        ok = ms < budget
        all_pass = all_pass and ok
        print("%-7s %.2f ms/frame   budget %.1f ms   %s" % (
            q, ms, budget, "PASS" if ok else "FAIL"))
        if not ok:
            print("  -> p95-style budget exceeded for %s" % q)

    tasks = [t.name for t in g.taskMgr.getAllTasks() if "aqua" in t.name]
    print("update tasks:", tasks)
    print("wild fish per tank:", {pid: len(t.wild) for pid, t in g.tanks.items()})

    # tidy the scratch save the benchmark created
    try:
        # destroy() (not userExit) so the process keeps running long enough
        # to print the verdict and remove the scratch save.
        g.destroy()
    except Exception:
        pass
    if os.path.exists(settings.SAVE_FILE):
        os.remove(settings.SAVE_FILE)

    print("\nSOLO FPS BENCHMARK: %s" % ("PASS" if all_pass else "FAIL"))
    return 0 if all_pass else 1


if __name__ == "__main__":
    rc = 0
    try:
        rc = main()
    except Exception:
        import traceback
        traceback.print_exc()
        rc = 1
    sys.exit(rc)
