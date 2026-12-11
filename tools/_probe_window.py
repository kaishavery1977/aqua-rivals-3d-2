"""Real-window check: fullscreen must be borderless, not exclusive.

Exclusive fullscreen (a real display-mode switch) is what made the screen
flash whenever a Windows volume/brightness overlay appeared and delayed
quitting.  This probe boots the real game in a real window and asserts:

  * fullscreen is a borderless window at the desktop size (no mode switch)
  * leaving fullscreen restores a decorated window at the saved size
  * a rapid double toggle only applies once (key auto-repeat guard)

Usage:  python tools/_probe_window.py
Exit:   0 on pass, 1 on fail.
"""

import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from panda3d.core import loadPrcFileData  # noqa: E402

loadPrcFileData("", "\n".join([
    "win-size 1280 720",
    "audio-library-name null",
    "sync-video 0",
    "notify-level error",
]))

import settings  # noqa: E402

settings.SAVE_FILE = os.path.join(ROOT, "tools", "_window_save.json")
if os.path.exists(settings.SAVE_FILE):
    os.remove(settings.SAVE_FILE)

from save_manager import default_save, save  # noqa: E402
from game import Game  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print("  %-46s %s %s" % (name, "PASS" if ok else "FAIL", detail))
    if not ok:
        FAILS.append(name)
    return ok


class Task:
    cont = None


data = default_save()
data["settings"]["fullscreen"] = True
save(data, settings.SAVE_FILE)

game = Game()


def frames(n=20):
    for _ in range(n):
        game.update(Task())
        game.graphicsEngine.renderFrame()


frames()


def props():
    return game.win.getProperties()


display_w, display_h = game.display_size()
check("boots straight into fullscreen",
      game.save["settings"]["fullscreen"] is True)
check("fullscreen is a window, not a display mode switch",
      props().getFullscreen() is False)
check("fullscreen window is undecorated", props().getUndecorated() is True)
check("fullscreen covers the desktop",
      (game.win.getXSize(), game.win.getYSize()) == (display_w, display_h),
      "%dx%d vs %dx%d" % (game.win.getXSize(), game.win.getYSize(),
                          display_w, display_h))
check("fullscreen sits at the desktop origin",
      (props().getXOrigin(), props().getYOrigin()) == (0, 0),
      "(%d,%d)" % (props().getXOrigin(), props().getYOrigin()))

# leave fullscreen the way F11 does
game.toggle_fullscreen()
frames()
check("leaving fullscreen restores a decorated window",
      props().getUndecorated() is False and props().getFullscreen() is False)
check("leaving fullscreen keeps the saved windowed size",
      (game.win.getXSize(), game.win.getYSize())
      == (data["settings"]["window_width"], data["settings"]["window_height"]),
      "%dx%d" % (game.win.getXSize(), game.win.getYSize()))

# back on
time.sleep(0.5)
game.toggle_fullscreen()
frames()
check("re-entering fullscreen is borderless again",
      props().getUndecorated() is True and props().getFullscreen() is False)

# a rapid double press must be swallowed by the debounce
time.sleep(0.5)
game.toggle_fullscreen()
game.toggle_fullscreen()
frames()
check("rapid double toggle applies once (still windowed)",
      props().getUndecorated() is False and props().getFullscreen() is False)

# the quit button must not block the main thread before exiting.
# os._exit is replaced by a sentinel so this probe can inspect the real
# hard-exit path without actually killing the test process.
import game as game_module  # noqa: E402

_real_exit = os._exit
exited = {}


def _fake_exit(code=0):
    exited["code"] = code
    raise SystemExit(code)


game_module.os._exit = _fake_exit
try:
    t0 = time.perf_counter()
    try:
        game.quit_game()
    except SystemExit:
        pass
    elapsed = time.perf_counter() - t0
finally:
    game_module.os._exit = _real_exit

check("quit_game ends the process immediately",
      exited.get("code") == 0 and elapsed < 0.25, "%.3f s" % elapsed)
check("quit_game saved the file before exiting",
      os.path.exists(settings.SAVE_FILE))

try:
    game.destroy()
except Exception:
    pass
if os.path.exists(settings.SAVE_FILE):
    os.remove(settings.SAVE_FILE)

print("\nWINDOW CHECKS:", "PASS" if not FAILS else "FAIL " + ", ".join(FAILS))
sys.exit(0 if not FAILS else 1)
