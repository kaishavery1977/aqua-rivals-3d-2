"""Save one frame per intro phase so the sequence can be reviewed.

Run:  python tools/capture_intro_phases.py
Output: screenshots/intro_phase_*.png
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

import _probe_intro as P

WANT = {"logo": 1.9, "lockup": 0.6, "loading": 0.45, "cover": 0.30}


def shot(game, name):
    from panda3d.core import PNMImage
    game.graphicsEngine.renderFrame()
    img = PNMImage()
    game.win.getScreenshot(img)
    rel = os.path.join("screenshots", "intro_phase_%s.png" % name)
    img.write(rel)
    print("saved", rel)


def main():
    game = P.boot(show_intro=True)
    intro = game.intro
    seen = set()
    guard = 0
    while not intro.done and guard < 3000:
        game.taskMgr.step()
        guard += 1
        phase = intro.phase
        if phase in WANT and phase not in seen:
            if intro.phase_t >= WANT[phase]:
                shot(game, phase)
                seen.add(phase)
    for name in WANT:
        if name not in seen:
            print("MISSED", name)
    game.destroy()


main()
