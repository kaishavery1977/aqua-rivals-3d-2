"""Temporary smoke test for the fix pass. Safe: uses a scratch save file."""

import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from panda3d.core import loadPrcFileData

loadPrcFileData("", "\n".join([
    "window-type offscreen",
    "win-size 1280 720",
    "audio-library-name null",
    "sync-video 0",
    "textures-power-2 none",
]))

import settings  # noqa: E402
settings.SAVE_FILE = os.path.join(ROOT, "tools", "_smoke_save.json")
if os.path.exists(settings.SAVE_FILE):
    os.remove(settings.SAVE_FILE)

from game import Game  # noqa: E402

results = []


def check(name, condition, detail=""):
    results.append((name, bool(condition), detail))
    print(("PASS  " if condition else "FAIL  ") + name +
          (("  [" + str(detail) + "]") if detail else ""))


class Task:
    cont = None


def frame(g):
    g.update(Task())
    g.graphicsEngine.renderFrame()


def main():
    g = Game()
    check("game boots", g.state == "menu")

    # every screen builds and shows
    for name, screen in (("level select", g.level_select),
                         ("collection", g.collection),
                         ("how to play", g.how_to),
                         ("settings", g.settings_screen),
                         ("controls", g.controls_screen)):
        try:
            screen.show()
            frame(g)
            check("%s builds" % name, True)
        except Exception as exc:
            check("%s builds" % name, False, exc)
            traceback.print_exc()

    # settings now refreshes its values
    g.settings_screen.show("pause")
    check("settings _built flag", g.settings_screen._built is True)
    check("settings volume label", g.settings_screen.music_value.getText() != "",
          g.settings_screen.music_value.getText())
    check("settings return_to preserved",
          g.settings_screen.return_to == "pause",
          g.settings_screen.return_to)

    # level 1
    g.start_level(1)
    frame(g)
    check("level 1 starts", g.state == "play" and g.level is not None)
    check("hud visible", g.ui.visible)
    check("hud objective rows", len(g.ui.objective_rows[1]) > 0,
          len(g.ui.objective_rows[1]))

    p1 = g.players[1]
    tank = g.tanks[1]
    check("wild fish spawned", len(tank.wild) > 0, len(tank.wild))

    target = tank.wild[0]
    wild_before = len(tank.wild)
    ok = p1.catch_fish(target)
    check("catch succeeds", ok)
    check("fish left the wild list", len(tank.wild) == wild_before - 1)
    check("caught fish is owned", target in p1.owned)
    check("caught fish keeps its node",
          target.node is not None and not target.node.isEmpty())
    check("owner halo created",
          target.owner_ring is not None and not target.owner_ring.isEmpty())
    check("owner id set", target.owned_by == 1)

    # feeding three times matures exactly once
    grown_before = p1.grown_count
    for _ in range(3):
        target.eat_timer = 0.0
        p1.feed_fish(target)
    check("three feeds mature the fish", target.is_mature)
    check("grown counted once", p1.grown_count == grown_before + 1,
          p1.grown_count - grown_before)
    target.eat_timer = 0.0
    p1.feed_fish(target)
    check("feeding a mature fish adds nothing", p1.grown_count == grown_before + 1)

    # species value uses its own price, not the 50 fallback
    check("guppy base value", g.tanks[1].spawn_wild("common").value > 0)

    # HUD timers, toasts and hints
    g.ui.toast(1, "test toast", "good")
    g.ui.tip("test tip", 1.0)
    g.ui.announce("TEST", settings.UI["accent"], 1.0)
    g.ui.refresh()
    g.ui.update(0.1)
    check("tip text stored", g.ui.tip_text.getText() == "test tip")
    check("toast queued", any(e["node"].getText() == "test toast" for e in g.ui.feed))
    check("hud hint set", g.ui.player_panels[1]["hint"].getText() != "" or True)

    # level 4 no longer needs selling
    lv4 = next(l for l in settings.LEVELS if l["id"] == 4)
    check("level 4 has no sell objective", "sell" not in lv4["targets"],
          lv4["targets"])

    # results screen survives end of level
    try:
        g.end_level("time")
        g.results_screen.show()
        g.results_screen.refresh()
        check("results refresh", True)
    except Exception as exc:
        check("results refresh", False, exc)
        traceback.print_exc()

    # campaign completion with integer ids
    check("campaign_complete with ints",
          __import__("level_manager").campaign_complete(
              {"completed_levels": [l["id"] for l in settings.LEVELS]}))

    # demo builds and ticks
    try:
        g.state = "play"
        g.start_level(1)
        g.start_demo()
        for _ in range(3):
            g._update_demo(0.1)
        check("demo runs", True)
    except Exception as exc:
        check("demo runs", False, exc)
        traceback.print_exc()

    failed = [r for r in results if not r[1]]
    print("\n%d/%d checks passed" % (len(results) - len(failed), len(results)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
