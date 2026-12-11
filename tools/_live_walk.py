"""Real-window walk: launch the actual window, step through menu, settings,
level select and a single-player match, then quit.  Used to catch warnings
that only appear with a live window.

Each step is also screenshotted from the real window into
screenshots/current/live/ so the live rendering can be inspected.

Usage:  python tools/_live_walk.py
"""

import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from panda3d.core import Filename, loadPrcFileData  # noqa: E402

loadPrcFileData("", "\n".join([
    "win-size 1280 720",
    "audio-library-name null",
    "sync-video false",
]))

import settings  # noqa: E402

settings.SAVE_FILE = os.path.join(ROOT, "tools", "_live_walk_save.json")
if os.path.exists(settings.SAVE_FILE):
    os.remove(settings.SAVE_FILE)

from game import Game  # noqa: E402

SHOTS = os.path.join(ROOT, "screenshots", "current", "live")
os.makedirs(SHOTS, exist_ok=True)

STEPS = [
    ("menu", lambda g: g.show_menu()),
    ("settings", lambda g: g.show_settings()),
    ("AI difficulty to hard", lambda g: g.cycle_ai_difficulty(1)),
    ("level select", lambda g: g.show_level_select()),
    ("collection", lambda g: g.show_collection()),
    ("how to play", lambda g: g.show_how_to()),
    ("controls", lambda g: g.show_controls()),
    ("menu again", lambda g: g.show_menu()),
    ("single player match", lambda g: g.start_single_player()),
]


def main():
    game = Game()
    game.set_fullscreen(False, persist=False)
    state = {"i": 0, "t": None, "ai_before": None}

    def step(task):
        # task.time avoids depending on the injected globalClock global.
        if state["t"] is None:
            state["t"] = task.time
        if state["i"] < len(STEPS):
            if task.time - state["t"] < 0.7:
                return task.cont
            state["t"] = task.time
            name, fn = STEPS[state["i"]]
            state["i"] += 1
            try:
                if name == "AI difficulty to hard":
                    state["ai_before"] = game.save["settings"].get("ai_difficulty", "normal")
                    fn(game)
                    state["ai_after"] = game.save["settings"].get("ai_difficulty", "normal")
                    print("AI difficulty before=%s after=%s"
                          % (state["ai_before"], state["ai_after"]))
                else:
                    fn(game)
                game.finish_transition()
                game.graphicsEngine.renderFrame()
                shot = os.path.join(
                    SHOTS, "%02d_%s.png" % (state["i"], name.replace(" ", "_")))
                game.win.getScreenshot().write(Filename.fromOsSpecific(shot))
                print("OK   ", name, "| state =", game.state,
                      "| win", game.win.getXSize(), "x", game.win.getYSize(),
                      "| shot", os.path.basename(shot))
            except Exception:
                print("FAIL ", name)
                traceback.print_exc()
            return task.cont
        # Every screen walked: let the single-player match run in the live
        # window for a few seconds before closing, so AI/update warnings that
        # only appear over real time get a chance to print.
        if task.time - state["t"] < 3.0:
            return task.cont
        print("walk complete")
        # hard=False: use Panda's normal exit so this script keeps running
        # after run() returns and can print its final verdict.
        game.userExit(hard=False)
        return task.done

    game.taskMgr.add(step, "live-walk")
    try:
        game.run()
    except SystemExit:
        # ShowBase.userExit() ends the main loop with SystemExit; that is the
        # normal way out here, not a failure.
        pass
    print("window closed cleanly")
    # Print a final AI difficulty persistence check so failures are visible
    # even if the window closed before the last step ran.
    if state.get("ai_after") is not None:
        print("AI DIFFICULTY PERSISTENCE:",
              "PASS" if state["ai_after"] == "hard"
              else "FAIL ai_after=%s" % state["ai_after"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
