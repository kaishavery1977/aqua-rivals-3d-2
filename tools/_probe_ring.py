"""Where does the owner halo actually sit relative to the fish body?"""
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
frames(g, 10)
p1, tank = g.players[1], g.tanks[1]
f = tank.wild[0]
p1.node.setPos(f.pos)
p1.action_cooldown = 0
p1.on_action()
frames(g, 3)
print("species:", f.spec["name"], "len", f.length, "height", f.height)
print("node pos (render):", f.node.getPos(g.render))
print("node hidden:", f.node.isHidden(), " node scale:", f.node.getScale())
print("ring pos (render):", f.owner_ring.getPos(g.render), "hidden:", f.owner_ring.isHidden())
geoms = f.node.findAllMatches("**/+GeomNode")
print("geom nodes under fish:", len(geoms))
for i in range(len(geoms)):
    gn = geoms[i]
    print("   geom", i, gn.getName(), "pos", gn.getPos(), "hidden", gn.isHidden())
print("direct children:", [c.getName() for c in f.node.getChildren()])
