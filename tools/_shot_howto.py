"""Open the real window on the How To Play screen."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import save_manager, settings
settings.SAVE_FILE = os.path.join(HERE, "_probe_save.json")
data = save_manager.default_save()
data["settings"]["fullscreen"] = False
save_manager.save(data, settings.SAVE_FILE)
import game as game_mod
g = game_mod.Game()
g.set_fullscreen(False, persist=False)
g.show_how_to()
g.run()
