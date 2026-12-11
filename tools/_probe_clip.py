"""Does a clip plane cut text in the 2D overlay, and in which space?

Renders AQUA with a plane at x = 0 and counts ink either side of the frame
centre.  If clipping works, one side is empty.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

from panda3d.core import (loadPrcFileData, Plane, Point3, Vec3, PNMImage,
                          PlaneNode)
import numpy as np

loadPrcFileData("", "\n".join([
    "win-size 1280 720", "audio-library-name null", "notify-level error",
]))
import settings
settings.SAVE_FILE = os.path.join(ROOT, "tools", "_clip_save.json")
from save_manager import default_save, save
save(default_save(), settings.SAVE_FILE)

import game as game_mod
import ui

g = game_mod.Game(show_intro=False)
g.set_fullscreen(False, persist=False)
ui.init_fonts()
g._hide_screens()

def plane_node(x):
    """A vertical clip plane at design-pixel x, living in render2d."""
    node = PlaneNode("front")
    node.setPlane(Plane(Vec3(1, 0, 0), Point3(x, 0, 0)))
    return g.render2d.attachNewNode(node)

for i, mode in enumerate(("none", "plane_x0", "plane_x_px")):
    node = ui.text(g.aspect2d, "AQUA", 0, 0, 100, (1, 1, 1, 1), font="title")
    holder = None
    if mode == "plane_x0":
        holder = plane_node(0)
    elif mode == "plane_x_px":
        # the game's design-pixel helper: the same units the wordmark uses
        holder = plane_node(ui.px(0))
    if holder is not None:
        node.setClipPlane(holder)
    g.graphicsEngine.renderFrame()
    path = os.path.join(ROOT, "screenshots", "current", "_clip_%s.png" % mode)
    from panda3d.core import Filename
    g.win.saveScreenshot(Filename.fromOsSpecific(path))
    import time
    for _ in range(40):                      # saveScreenshot runs on a thread
        if os.path.exists(path):
            break
        time.sleep(0.02)
    img = PNMImage(Filename.fromOsSpecific(path))
    arr = np.array([[img.getXel(x, y)[0] for x in range(img.getXSize())]
                    for y in range(img.getYSize())])
    half = arr.shape[1] // 2
    left = int((arr[:, :half] > 0.55).sum())
    right = int((arr[:, half:] > 0.55).sum())
    print("%-12s ink left %6d  right %6d" % (mode, left, right))
    if holder is not None:
        holder.removeNode()
    node.removeNode()

g.destroy()
os.remove(settings.SAVE_FILE)
