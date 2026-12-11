"""Capture an intro frame at an arbitrary window size.

Run:  python tools/capture_intro_1080.py [width] [height]
Output: screenshots/intro_<W>x<H>_<phase>.png
"""
import os
import sys

W = int(sys.argv[1]) if len(sys.argv) > 1 else 1920
H = int(sys.argv[2]) if len(sys.argv) > 2 else 1080

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

from panda3d.core import PNMImage, loadPrcFileData  # noqa: E402

loadPrcFileData("", "\n".join([
    "window-type offscreen",
    "win-size %d %d" % (W, H),
    "audio-library-name null",
    "notify-level error",
]))

import settings  # noqa: E402
settings.SAVE_FILE = os.path.join(ROOT, "tools", "_capture_save.json")
from save_manager import default_save, save  # noqa: E402

data = default_save()
data["settings"]["intro_seen"] = False
save(data, settings.SAVE_FILE)

from game import Game  # noqa: E402

TARGETS = {"logo": 2.0, "lockup": 0.55}
seen = []

g = Game(show_intro=True)
intro = g.intro
guard = 0
while not intro.done and guard < 4000 and len(seen) < len(TARGETS):
    g.taskMgr.step()
    guard += 1
    phase = intro.phase
    if phase in TARGETS and phase not in seen and intro.phase_t >= TARGETS[phase]:
        g.graphicsEngine.renderFrame()
        img = PNMImage()
        g.win.getScreenshot(img)
        rel = os.path.join("screenshots", "intro_%dx%d_%s.png" % (W, H, phase))
        img.write(rel)
        seen.append(phase)
        print("saved", rel, img.getXSize(), "x", img.getYSize())
g.destroy()
print("phases:", seen)
