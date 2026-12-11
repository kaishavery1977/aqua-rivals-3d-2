"""Open the real window with one fish already caught, to inspect the halo."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import save_manager, settings
settings.SAVE_FILE = os.path.join(HERE, "_probe_save.json")
data = save_manager.default_save()
data["settings"]["fullscreen"] = False
data["settings"]["quality"] = "high"
data["settings"]["graphics_quality"] = "high"
save_manager.save(data, settings.SAVE_FILE)
import game as game_mod
g = game_mod.Game()
g.set_fullscreen(False, persist=False)
g.start_level(1)
p1, p2 = g.players[1], g.players[2]
for player in (p1, p2):
    tk = g.tanks[player.pid]
    for i in range(2):
        f = tk.wild[i]
        f.pos = player.pos + type(player.pos)(0.5 * (i + 1), 0.0, 0.4)
        f.node.setPos(f.pos)
        player.action_cooldown = 0
        player.on_action()
print("P1 owned:", len(p1.owned), "P2 owned:", len(p2.owned),
      "P1 ring:", all(f.owner_ring and not f.owner_ring.isEmpty() for f in p1.owned))
g.run()
