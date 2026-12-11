"""Random-input fuzz: drive the real update loop and report any exception."""
import os
import random
import sys
import traceback

from panda3d.core import loadPrcFileData

loadPrcFileData("", "\n".join([
    "window-type offscreen",
    "audio-library-name null",
    "sync-video 0",
    "notify-level error",
]))

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import settings
# Redirect the save before importing game, which loads it at import time.
settings.SAVE_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "_probe_save.json")
import game as game_mod


class Task:
    cont = 1


def main():
    random.seed(7)
    g = game_mod.Game()
    g.fixed_dt = 1.0 / 60.0

    keys = ["w", "a", "s", "d", "f", "g", "arrow_up", "arrow_down",
            "arrow_left", "arrow_right", "l", "k"]

    errors = 0
    for level in range(1, 11):
        g.start_level(level)
        for frame in range(60 * 12):
            if random.random() < 0.25:
                g._on_key_down(random.choice(keys))
            if random.random() < 0.25:
                g._on_key_up(random.choice(keys))
            if random.random() < 0.004:
                g.pause()
            if random.random() < 0.02 and g.state == "pause":
                g.resume()
            try:
                g.update(Task())
            except Exception:
                errors += 1
                print("FRAME ERROR at level %d frame %d" % (level, frame))
                traceback.print_exc()
                break
            if g.state == "results":
                break
        print("level %-2d reached state %-8s time_left %.1f wild %d/%d owned %d/%d"
              % (level, g.state, g.time_left,
                 len(g.tanks[1].wild) if 1 in g.tanks else -1,
                 len(g.tanks[2].wild) if 2 in g.tanks else -1,
                 len(g.players[1].owned) if 1 in g.players else -1,
                 len(g.players[2].owned) if 2 in g.players else -1))
        g.show_menu()

    # demo fuzz
    g.start_demo()
    for frame in range(60 * 50):
        try:
            g.update(Task())
        except Exception:
            errors += 1
            print("DEMO FRAME ERROR", frame)
            traceback.print_exc()
            break

    print("fuzz errors:", errors)


if __name__ == "__main__":
    main()
