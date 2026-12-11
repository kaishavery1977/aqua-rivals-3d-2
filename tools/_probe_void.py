"""Measure how much raw window background shows through on each screen.

The tank is 24 world units wide but the menu camera sees about 45, so the
water ends around x = +-12 and the rest of the viewport is the flat
background colour.  This probe counts those pixels and reports where they
are, so "the black part" can be checked before and after a fix.

Usage:  python tools/_probe_void.py
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from panda3d.core import Filename, PNMImage, loadPrcFileData  # noqa: E402

loadPrcFileData("", "\n".join([
    "window-type offscreen",
    "win-size 1280 720",
    "audio-library-name null",
    "textures-power-2 none",
    "notify-level-display error",
]))

import settings  # noqa: E402

settings.SAVE_FILE = os.path.join(ROOT, "tools", "_void_save.json")
from game import Game  # noqa: E402

OUT = os.path.join(ROOT, "screenshots", "diag")
os.makedirs(OUT, exist_ok=True)

# the ShowBase clear colour
BG = (0.006, 0.028, 0.048)
TOL = 0.006


class Task:
    cont = None


def frames(game, count=1):
    for _ in range(count):
        game.update(Task())
        game.graphicsEngine.renderFrame()


def grab(game):
    game.graphicsEngine.renderFrame()
    pnm = PNMImage()
    game.win.getScreenshot().store(pnm)
    return pnm


def scan(pnm, name, breakdown=False):
    w, h = pnm.getXSize(), pnm.getYSize()
    count = 0
    minx, maxx, miny, maxy = w, -1, h, -1
    cols = {}
    # skip the UI band at the very bottom and top: those are painted panels
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            c = pnm.getXel(x, y)
            if (abs(c[0] - BG[0]) < TOL and abs(c[1] - BG[1]) < TOL
                    and abs(c[2] - BG[2]) < TOL):
                count += 1
                minx, maxx = min(minx, x), max(maxx, x)
                miny, maxy = min(miny, y), max(maxy, y)
                cols[x] = cols.get(x, 0) + 1
    total = (w // 2) * (h // 2 + (h % 2))
    pct = 100.0 * count / total
    print("%-22s void %5d px (%5.2f%%)" % (name, count, pct), end="")
    if count:
        print("  x=%d..%d  y=%d..%d" % (minx, maxx, miny, maxy))
        # the widest column of void tells you where the water stops
        hotspot = max(cols, key=cols.get)
        print("%-22s   widest void column x=%d" % ("", hotspot))
    else:
        print("")
    if breakdown and count:
        rows = {}
        for y in range(0, h, 4):
            for x in range(0, w, 4):
                c = pnm.getXel(x, y)
                if (abs(c[0] - BG[0]) < TOL and abs(c[1] - BG[1]) < TOL
                        and abs(c[2] - BG[2]) < TOL):
                    rows[y // 40] = rows.get(y // 40, 0) + 1
        print("    void by row band (40px):",
              " ".join("y%d:%d%%" % (b * 40, 100 * n / ((w // 4) * 10))
                       for b, n in sorted(rows.items())))
        cband = {}
        for x in range(0, w, 4):
            for y in range(0, h, 4):
                c = pnm.getXel(x, y)
                if (abs(c[0] - BG[0]) < TOL and abs(c[1] - BG[1]) < TOL
                        and abs(c[2] - BG[2]) < TOL):
                    cband[x // 40] = cband.get(x // 40, 0) + 1
        print("    void by col band (40px):",
              " ".join("x%d:%d%%" % (b * 40, 100 * n / ((h // 4) * 10))
                       for b, n in sorted(cband.items())))
    return count


def main():
    from save_manager import default_save, save
    data = default_save()
    data["settings"]["fullscreen"] = False
    save(data, settings.SAVE_FILE)

    game = Game()
    game.set_fullscreen(False, persist=False)

    game.show_menu()
    frames(game, 90)
    s = grab(game)
    scan(s, "menu")
    s.write(Filename.fromOsSpecific(os.path.join(OUT, "_void_menu.png")))

    game.show_level_select()
    frames(game, 40)
    scan(grab(game), "level select")

    game.show_collection()
    frames(game, 40)
    scan(grab(game), "collection")

    game.show_how_to()
    frames(game, 40)
    scan(grab(game), "how to play")

    game.show_settings()
    frames(game, 40)
    scan(grab(game), "settings")

    game.show_menu()
    game.start_level(1)
    frames(game, 150)
    s = grab(game)
    scan(s, "gameplay", breakdown=True)
    s.write(Filename.fromOsSpecific(os.path.join(OUT, "_void_play.png")))

    # results: the third camera setup - one full-window view of the winner's
    # tank, so it has to cover the frame on its own
    game.end_level("time")
    frames(game, 60)
    scan(grab(game), "results")
    return 0


if __name__ == "__main__":
    sys.exit(main())
