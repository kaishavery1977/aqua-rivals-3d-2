"""End-to-end: two demo bots play a level through the real game loop."""
import os, sys
from panda3d.core import loadPrcFileData
loadPrcFileData("", "\n".join(["window-type offscreen", "audio-library-name null",
                               "sync-video 0", "notify-level error"]))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import settings, demo
# Redirect the save before importing game, which loads it at import time.
settings.SAVE_FILE = os.path.join(HERE, "_probe_save.json")
import game as game_mod


class Task:
    cont = 1


def play(g, level_id, seconds=120):
    g.fixed_dt = 1.0 / 60.0
    g.show_menu()
    g.start_level(level_id)
    bots = {pid: demo.Bot(g, g.players[pid], scripted=True) for pid in (1, 2)}
    keys = set()
    for i in range(int(seconds * 60)):
        for b in bots.values():
            b.update(1.0 / 60.0)
            keys |= b.keys
        g.pressed = set(keys)
        keys.clear()
        g.update(Task())
        if g.state != "play":
            break
    p1, p2 = g.players[1], g.players[2]
    print("level %-2d state=%-8s t=%5.1fs  P1 obj %d/%d score %d fish %d  "
          "P2 obj %d/%d score %d fish %d" % (
              level_id, g.state, g.time_left,
              p1.mission.completed, p1.mission.total, p1.score, len(p1.owned),
              p2.mission.completed, p2.mission.total, p2.score, len(p2.owned)))
    return g


def main():
    g = game_mod.Game()
    for lid, secs in ((1, 120), (4, 110), (6, 130), (9, 160), (10, 310)):
        g2 = play(g, lid, secs)
        print("   winner:", g2.result.winner if g2.result else None)


if __name__ == "__main__":
    main()
