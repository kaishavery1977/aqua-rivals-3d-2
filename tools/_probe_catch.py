"""Does catching actually take the fish out of the wild pool?"""
import os, sys
from panda3d.core import loadPrcFileData
loadPrcFileData("", "\n".join(["window-type offscreen", "audio-library-name null",
                               "sync-video 0", "notify-level error"]))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import settings
# Redirect the save before importing game, which loads it at import time.
settings.SAVE_FILE = os.path.join(HERE, "_probe_save.json")
import game as game_mod


class Task:
    cont = 1


def frames(g, n, dt=1.0 / 60.0):
    g.fixed_dt = dt
    for _ in range(n):
        g.update(Task())


g = game_mod.Game()
g.start_level(1)
frames(g, 30)
p1, tank = g.players[1], g.tanks[1]
print("start: wild=%d owned=%d" % (len(tank.wild), len(p1.owned)))

caught = []
for i in range(8):
    if not tank.wild:
        break
    f = tank.wild[0]
    p1.node.setPos(f.pos)
    p1.action_cooldown = 0
    f.eat_timer = 0.0
    p1.on_action()
    frames(g, 3)
    in_wild = f in tank.wild
    in_owned = f in p1.owned
    node_alive = not (f.node is None or f.node.isEmpty())
    print("catch %-2d -> in_wild=%-5s in_owned=%-5s node_alive=%-5s wild=%d owned=%d" % (
        i + 1, in_wild, in_owned, node_alive, len(tank.wild), len(p1.owned)))
    if in_owned:
        caught.append(f)
    frames(g, 20)

# a caught fish must never be updated as wild any more
frames(g, 30)
dupe = [f for f in caught if f in tank.wild]
print("caught fish back in wild:", len(dupe))
print("tank full guard: owned=%d capacity=%d wild=%d" % (len(p1.owned), p1.capacity, len(tank.wild)))
