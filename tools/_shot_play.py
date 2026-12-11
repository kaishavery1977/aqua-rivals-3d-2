"""Open the real window on a level so the layout can be inspected."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import settings
# Redirect the save before importing game, which loads it at import time.
settings.SAVE_FILE = os.path.join(HERE, "_probe_save.json")
import game as game_mod
g = game_mod.Game()
g.start_level(1)
for r in ("rare", "uncommon", "legendary"):
    for tank in g.tanks.values():
        tank.spawn_wild(r)
g.run()
