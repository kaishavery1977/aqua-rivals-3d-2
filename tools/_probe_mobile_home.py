"""Render the phone home screen offscreen and save it for visual review.

Usage:  python tools/_probe_mobile_home.py [width] [height]
Output: mobile_home_probe.png

The phone home screen is authored against a 1080x2392 landscape frame, but a
desktop run cannot open that window through the mobile PRC (it asks for
1920x1080), so this probe boots the mobile game offscreen, then re-requests the
real phone size before capturing.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.append(os.path.join(ROOT, "Aqua_Rivals_Mobile", "game"))
sys.path.append(os.path.join(ROOT, "Aqua_Rivals_Mobile", "controls"))
os.chdir(ROOT)

from panda3d.core import Filename, WindowProperties, loadPrcFileData  # noqa: E402

WIDTH = int(sys.argv[1]) if len(sys.argv) > 1 else 2392
HEIGHT = int(sys.argv[2]) if len(sys.argv) > 2 else 1080

loadPrcFileData("", "\n".join([
    "window-type offscreen",
    "win-size %d %d" % (WIDTH, HEIGHT),
    "audio-library-name null",
    "sync-video 0",
    "textures-power-2 none",
    "notify-level-display error",
]))

import settings  # noqa: E402

settings.SAVE_FILE = os.path.join(ROOT, "tools", "_probe_home_save.json")

import mobile_app  # noqa: E402


class Task:
    cont = None


def main():
    # The mobile PRC asks for 1920x1080 and is loaded during __init__, i.e.
    # after this module's own PRC. A later loadPrcFileData wins, so re-apply
    # the phone size from inside the hook that would otherwise override it.
    # (An offscreen window is a GraphicsBuffer, so it cannot be resized.)
    original_prc = mobile_app._apply_mobile_prc

    def prc():
        original_prc()
        loadPrcFileData("", "win-size %d %d" % (WIDTH, HEIGHT))

    mobile_app._apply_mobile_prc = prc
    game = mobile_app.mobile_boot(show_intro=False)
    for _ in range(30):
        game.update(Task())
        game.graphicsEngine.renderFrame()

    game.show_menu()
    for _ in range(90):
        game.update(Task())
        game.graphicsEngine.renderFrame()
    game.finish_transition()
    for _ in range(4):
        game.update(Task())
        game.graphicsEngine.renderFrame()

    out = os.path.join(ROOT, "mobile_home_probe.png")
    game.win.getScreenshot().write(Filename.fromOsSpecific(out))

    # The mode sheet only exists while it is open, so it needs its own capture.
    game.main_menu._open_sheet()
    for _ in range(40):
        game.update(Task())
        game.graphicsEngine.renderFrame()
    sheet = os.path.join(ROOT, "mobile_home_sheet.png")
    game.win.getScreenshot().write(Filename.fromOsSpecific(sheet))
    print("sheet -> %s" % sheet)
    game.main_menu._close_sheet()
    for _ in range(20):
        game.update(Task())
        game.graphicsEngine.renderFrame()
    print("sheet closed, hidden=%s" % game.main_menu.sheet_root.isHidden())
    print("shot -> %s  window=%dx%d  aspect=%.3f" % (
        out, game.win.getXSize(), game.win.getYSize(),
        game.win.getXSize() / float(max(1, game.win.getYSize()))))
    print("menu class:", type(game.main_menu).__name__)
    print("menu visible:", not game.main_menu.root.isHidden())

    # Every home-screen widget must sit inside the frame it was authored for.
    from panda3d.core import Point3
    root = game.aspect2d
    half_w = game.getAspectRatio() * 360.0
    for child in game.main_menu.root.getChildren():
        try:
            bounds = child.getBounds()
            if not bounds:
                continue
            lo = child.getRelativePoint(root, Point3(bounds[0], 0, bounds[2]))
            hi = child.getRelativePoint(root, Point3(bounds[1], 0, bounds[3]))
        except Exception:
            continue
        over = []
        if lo.x < -half_w - 1:
            over.append("left %.0f" % (lo.x + half_w))
        if hi.x > half_w + 1:
            over.append("right %.0f" % (hi.x - half_w))
        if lo.z < -362:
            over.append("bottom %.0f" % (lo.z + 362))
        if hi.z > 362:
            over.append("top %.0f" % (hi.z - 362))
        if over:
            print("  OUTSIDE:", child.getName(), over)


main()
