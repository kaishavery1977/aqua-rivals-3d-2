"""Measure real on-screen fps for each graphics quality."""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import save_manager, settings
settings.SAVE_FILE = os.path.join(HERE, "_probe_save.json")
data = save_manager.default_save()
data["settings"]["fullscreen"] = False
save_manager.save(data, settings.SAVE_FILE)
import game as game_mod
g = game_mod.Game()
g.set_fullscreen(False, persist=False)
g.start_level(3)
order = ["low", "medium", "high", "ultra"]
g.save["settings"]["quality"] = order[0]
g.save["settings"]["graphics_quality"] = order[0]
g.apply_quality_live()
state = {"i": 0, "t": time.perf_counter(), "frames": 0}
def tick(task):
    state["frames"] += 1
    now = time.perf_counter()
    if now - state["t"] >= 4.0:
        fps = state["frames"] / (now - state["t"])
        print("FPS %-7s %5.1f  (wild %d)" % (order[state["i"]], fps,
              len(g.tanks[1].wild)), flush=True)
        state["i"] += 1
        state["frames"] = 0
        state["t"] = now
        if state["i"] >= len(order):
            g.userExit()
            return task.done
        q = order[state["i"]]
        g.save["settings"]["quality"] = q
        g.save["settings"]["graphics_quality"] = q
        g.apply_quality_live()
    return task.cont
g.taskMgr.add(tick, "fps_probe")
g.run()
