"""Check the menu fills the frame at a given window size.

Usage:  python tools/_probe_aspect.py 1024 768
"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
W, H = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (1280, 720)
# game.py sets its own PRC win-size; this override is read there so an
# offscreen buffer is created at the size actually being measured.
os.environ["AQUA_WIN_W"] = str(W)
os.environ["AQUA_WIN_H"] = str(H)
from panda3d.core import PNMImage, loadPrcFileData
loadPrcFileData("", "\n".join([
    "window-type offscreen", "win-size %d %d" % (W, H), "audio-library-name null",
    "textures-power-2 none", "notify-level-display error"]))
import settings
# game.py loads the save at import time, so redirect it before that import.
settings.SAVE_FILE = os.path.join(ROOT, "tools", "_aspect_save.json")
from game import Game
BG = (0.006, 0.028, 0.048)
TOL = 0.006

class Task:
    cont = None

def frames(game, n=1):
    for _ in range(n):
        game.update(Task()); game.graphicsEngine.renderFrame()

def void_count(pnm):
    w, h = pnm.getXSize(), pnm.getYSize()
    n = 0
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            c = pnm.getXel(x, y)
            if abs(c[0]-BG[0]) < TOL and abs(c[1]-BG[1]) < TOL and abs(c[2]-BG[2]) < TOL:
                n += 1
    return 100.0 * n / ((w // 2) * (h // 2))

from save_manager import default_save, save
data = default_save()
# The save's remembered window size wins over the PRC, so seed it with the
# size under test before Game() creates the window.
data["settings"]["window_width"] = W
data["settings"]["window_height"] = H
save(data, settings.SAVE_FILE)
game = Game()
game.set_fullscreen(False, persist=False)
game.show_menu()
frames(game, 60)
actual_w, actual_h = game.win.getXSize(), game.win.getYSize()
print("geometry: save=%sx%s display=%s windowed=%s actual=%sx%s" % (
    game.save["settings"].get("window_width"),
    game.save["settings"].get("window_height"),
    game.display_size(), game.windowed_geometry(), actual_w, actual_h))
pnm = PNMImage()
game.win.getScreenshot().store(pnm)
print("%dx%d requested, %dx%d actual  void %.2f%%" % (
    W, H, actual_w, actual_h, void_count(pnm)))
if (actual_w, actual_h) != (W, H):
    print("WARN: driver/display clamped the window; result is for %dx%d"
          % (actual_w, actual_h))
os.makedirs("screenshots/diag", exist_ok=True)
pnm.write("screenshots/diag/aspect_%dx%d.png" % (actual_w, actual_h))
