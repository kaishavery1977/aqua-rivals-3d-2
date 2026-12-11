"""Capture the staged logo reveal: fish -> letters -> lockup.

Run:  python tools/capture_intro_reveal.py
Output: screenshots/intro_reveal.png (2x2 contact sheet)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from PIL import Image  # noqa: E402

import _probe_intro as P  # noqa: E402

# (phase, phase_t) in reveal order
SHOTS = [("logo", 0.45, "1  fish swim in"),
         ("logo", 1.05, "2  AQUA assembles"),
         ("logo", 2.15, "3  mark complete"),
         ("lockup", 0.70, "4  RIVALS 3D plays")]


def main():
    from panda3d.core import PNMImage

    game = P.boot(show_intro=True)
    intro = game.intro
    frames = []
    idx = 0
    guard = 0
    while idx < len(SHOTS) and not intro.done and guard < 4000:
        game.taskMgr.step()
        guard += 1
        phase, at, label = SHOTS[idx]
        if intro.phase != phase or intro.phase_t < at:
            continue
        game.graphicsEngine.renderFrame()
        img = PNMImage()
        game.win.getScreenshot(img)
        rel = os.path.join("screenshots", "reveal_%d.png" % (idx + 1))
        img.write(rel)
        frames.append((label, Image.open(os.path.join(ROOT, rel)).convert("RGB")))
        print("saved", rel, label)
        idx += 1
    game.destroy()

    if not frames:
        print("no frames")
        return
    w, h = frames[0][1].size
    sheet = Image.new("RGB", (w * 2, h * 2), (0, 0, 0))
    for i, (label, im) in enumerate(frames):
        sheet.paste(im.resize((w, h), Image.LANCZOS), ((i % 2) * w, (i // 2) * h))
    out = os.path.join(ROOT, "screenshots", "intro_reveal.png")
    sheet.save(out)
    print("wrote", out, sheet.size, "frames:", [f[0] for f in frames])


main()
