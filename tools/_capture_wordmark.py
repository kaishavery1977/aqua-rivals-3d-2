"""Capture the wordmark draw-on at a few points in time."""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

from panda3d.core import loadPrcFileData, Filename

loadPrcFileData("", "\n".join([
    "win-size 1280 720", "audio-library-name null", "notify-level error",
]))
import settings
settings.SAVE_FILE = os.path.join(ROOT, "tools", "_wm_save.json")
from save_manager import default_save, save
data = default_save()
data["settings"]["intro_seen"] = False
data["settings"]["fullscreen"] = False
save(data, settings.SAVE_FILE)

import game as game_mod

g = game_mod.Game(show_intro=True)
g.set_fullscreen(False, persist=False)
intro = g.intro
intro.short = False

MARKS = [0.45, 0.85, 1.10, 1.30, 1.55, 1.75, 2.20]
shots = {m: os.path.join(ROOT, "screenshots", "current",
                         "intro_anim_%04d.png" % int(m * 100)) for m in MARKS}
done = set()

dt = 1.0 / 60.0
while intro.t < 2.45 and not intro.done:
    intro.update(dt)
    for mark in MARKS:
        if mark in done or intro.phase_t < mark or intro.phase != "logo":
            continue
        g.graphicsEngine.renderFrame()
        path = shots[mark]
        g.win.saveScreenshot(Filename.fromOsSpecific(path))
        for _ in range(50):
            if os.path.exists(path):
                break
            time.sleep(0.02)
        done.add(mark)
        print("captured %.2f s (phase_t %.2f, phase %s)" % (intro.t, intro.phase_t, intro.phase))

print("captured %d/%d" % (len(done), len(MARKS)))
g.destroy()
os.remove(settings.SAVE_FILE)
