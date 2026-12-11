"""Capture one screenshot per screen from the current build for visual review.

Usage:  python tools/_shot_all.py
Output: screenshots/current/*.png
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from panda3d.core import Filename, loadPrcFileData  # noqa: E402

loadPrcFileData("", "\n".join([
    "window-type offscreen",
    "win-size 1280 720",
    "audio-library-name null",
    "textures-power-2 none",
    "notify-level-display error",
]))

import settings  # noqa: E402

settings.SAVE_FILE = os.path.join(ROOT, "tools", "_shot_all_save.json")
from game import Game  # noqa: E402

OUT = os.path.join(ROOT, "screenshots", "current")
os.makedirs(OUT, exist_ok=True)


class Task:
    cont = None


def frames(game, count=1):
    for _ in range(count):
        game.update(Task())
        game.graphicsEngine.renderFrame()


def shot(game, name):
    game.finish_transition()
    for _ in range(2):
        game.graphicsEngine.renderFrame()
    game.win.getScreenshot().write(Filename.fromOsSpecific(os.path.join(OUT, name)))
    print("shot ->", name)


def main():
    from save_manager import default_save, save
    data = default_save()
    data["unlocked_levels"] = [1, 2, 3, 4]
    data["stars"] = {"1": 3, "2": 2}
    save(data, settings.SAVE_FILE)

    game = Game()
    game.set_fullscreen(False, persist=False)

    game.show_menu()
    frames(game, 90)
    shot(game, "01_menu.png")

    game.show_level_select()
    frames(game, 60)
    shot(game, "02_level_select.png")

    game.show_collection()
    frames(game, 40)
    shot(game, "03_collection.png")

    # the same book with every species discovered, so the filled-in card
    # layout (name / rarity / value) is reviewed too
    game.save["discoveries"] = [s["id"] for s in settings.FISH_SPECIES]
    game.collection.refresh()
    frames(game, 20)
    shot(game, "03b_collection_known.png")
    game.save["discoveries"] = []

    game.show_how_to()
    frames(game, 40)
    shot(game, "04_how_to.png")

    game.show_settings()
    frames(game, 40)
    shot(game, "05_settings.png")

    game.show_controls()
    frames(game, 40)
    shot(game, "06_controls.png")

    game.show_menu()
    game.start_level(1)
    frames(game, 150)
    shot(game, "07_gameplay.png")

    # one of every species side by side in the live tank
    tank = game.tanks[1]
    tank.wild = []
    for i, spec in enumerate(settings.FISH_SPECIES):
        tank.spawn_wild(spec=spec, pos=None)
    frames(game, 60)
    shot(game, "08_all_species.png")

    # single player: same aquarium art, lighting and effects as multiplayer,
    # but one full-screen camera and an AI rival in the shared tank
    game.show_menu()
    game.save["settings"]["single_player"] = True
    game.single_player = True
    game.start_single_player()
    frames(game, 120)
    shot(game, "09_single_player.png")

    game.show_how_to()
    frames(game, 40)
    shot(game, "10_how_to_single.png")

    game.show_controls()
    frames(game, 40)
    shot(game, "11_controls_single.png")

    game.set_single_player(False)
    game.show_menu()
    frames(game, 30)
    print("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
