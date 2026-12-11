"""Caught fish must leave the wild pool and pick up the owner's halo."""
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


def check(label, ok, extra=""):
    print("  %-36s %s %s" % (label, "PASS" if ok else "FAIL", extra))
    return ok


g = game_mod.Game()
g.start_level(1)
frames(g, 20)
p1, p2, tank = g.players[1], g.players[2], g.tanks[1]

ok_all = True
for pid, player in ((1, p1), (2, p2)):
    tk = g.tanks[pid]
    f = tk.wild[0]
    player.node.setPos(f.pos)
    player.action_cooldown = 0
    player.on_action()
    frames(g, 5)
    ok_all &= check("P%d catch removes from wild" % pid, f not in tk.wild)
    ok_all &= check("P%d fish joins owned" % pid, f in player.owned)
    ok_all &= check("P%d owner ring attached" % pid,
                    f.owner_ring is not None and not f.owner_ring.isEmpty(),
                    "wild=%d owned=%d" % (len(tk.wild), len(player.owned)))
    ok_all &= check("P%d ring is child of fish" % pid,
                    f.owner_ring is not None and f.owner_ring.getParent() is not None
                    and f.owner_ring.getParent() == f.node)
    ok_all &= check("P%d ring colour is player colour" % pid,
                    tuple(round(c, 2) for c in f.owner_ring.getColor()) ==
                    tuple(round(c, 2) for c in settings.PLAYER_COLORS[pid]["main"][:3]) + (0.5,),
                    str(tuple(round(c, 2) for c in f.owner_ring.getColor())))
    # wild fish must stay unmarked
ok_all &= check("wild fish stay unmarked", all(f.owner_ring is None for f in tank.wild))

# selling was removed: mature fish must stay owned, node and halo intact
f = p1.owned[0]
f.eat_timer = 0.0
for _ in range(3):
    f.eat_timer = 0.0
    p1.feed_fish(f)
f.eat_timer = 0.0
sx, sz = 0.0, -6.0
p1.node.setPos(sx, 0, sz + 0.9)
p1.action_cooldown = 0
p1.on_action()
frames(g, 3)
ok_all &= check("mature fish is not sold", f in p1.owned)
ok_all &= check("no market panel exists", p1.panel is None and
                not hasattr(g, "open_market"))
print("ALL OWNER CHECKS PASSED" if ok_all else "SOME CHECKS FAILED")
