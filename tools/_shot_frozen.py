"""Catch two fish for P1, freeze, and report where they are on screen."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import save_manager, settings
settings.SAVE_FILE = os.path.join(HERE, "_probe_save.json")
data = save_manager.default_save()
data["settings"]["fullscreen"] = False
save_manager.save(data, settings.SAVE_FILE)
import game as game_mod
from panda3d.core import Vec3
g = game_mod.Game()
g.set_fullscreen(False, persist=False)
g.start_level(1)
p1 = g.players[1]


class Task:
    cont = 1


g.fixed_dt = 1.0 / 60.0
for _ in range(20):
    g.update(Task())
f = p1.tank.wild[0]
f.pos = Vec3(p1.pos.x + 3.0, 0.0, p1.pos.z + 1.5)
f.node.setPos(f.pos)
p1.action_cooldown = 0
p1.on_action()
for _ in range(5):
    g.update(Task())
p1.action_cooldown = 0
g.update(Task())
g.pause()
for _ in range(5):
    g.update(Task())
win = g.cam.node().getDisplayRegion()
pts = g.cam.findTexture  # unused
cam = g.cam
lens = cam.node().getLens()
lens.setFilmSize(g.win.getXSize() / 2.0, g.win.getYSize())  # half-screen for split view
pts = []
for fish in p1.owned:
    sp = lens.project(fish.pos + Vec3(-settings.TANK["center_x"][1], 0, 0))
    pts.append((fish.spec["name"], fish.pos, sp))
out = []
for name, pos, sp in pts:
    if sp:
        out.append("%s pos=(%.2f,%.2f,%.2f) screen=(%.0f,%.0f)" % (
            name, pos.x, pos.y, pos.z,
            sp[0] * g.win.getXSize(), (1 - sp[1]) * g.win.getYSize()))
    else:
        out.append("%s OFFSCREEN pos=(%.2f,%.2f,%.2f)" % (name, pos.x, pos.y, pos.z))
with open(os.path.join(HERE, "_frozen_points.txt"), "w") as fh:
    fh.write("\n".join(out))
g.run()
