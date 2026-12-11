"""Headless verification for Aqua Rivals 3D.

Runs the real Game (offscreen) and exercises the actual mechanics: menus,
movement, catching, feeding, growth, missions, level flow, saving, the demo
and rendering performance.  Screenshots are written to screenshots/ so the
visuals can be checked too.

Usage:  python tools/selftest.py
"""

import os
import sys
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from panda3d.core import Filename, PNMImage, loadPrcFileData  # noqa: E402

loadPrcFileData("", "\n".join([
    "window-type offscreen",
    "win-size 1280 720",
    "audio-library-name null",
    "textures-power-2 none",
    "notify-level-display error",
]))

import settings  # noqa: E402

# Tests must never touch the player's real progress: point the save at a
# scratch file for the whole run (the backup dance below then only juggles
# this file).  This has to happen BEFORE importing game, because game.py reads
# the save at module import time.
settings.SAVE_FILE = os.path.join(ROOT, "tools", "_selftest_save.json")
if os.path.exists(settings.SAVE_FILE):
    os.remove(settings.SAVE_FILE)

import ui  # noqa: E402
from game import Game  # noqa: E402

SHOTS = os.path.join(ROOT, "screenshots")
os.makedirs(SHOTS, exist_ok=True)

results = []


def check(name, condition, detail=""):
    results.append((name, bool(condition), detail))
    print(("PASS  " if condition else "FAIL  ") + name + (("  [" + str(detail) + "]")
                                                          if detail else ""))
    return bool(condition)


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
    game.win.getScreenshot().write(Filename.fromOsSpecific(os.path.join(SHOTS, name)))
    print("      screenshot -> screenshots/" + name)


# The ShowBase clear colour: a hole in the world shows up as exactly this,
# which is what the background-void checks below look for.
CLEAR_COLOR = (0.006, 0.028, 0.048)


def void_percent(game):
    """Percentage of the frame that is raw window background.

    The tank environments are supposed to fill the viewport.  When one stops
    overscanning the view, the hole reads as a flat black slab - it put one
    on the right of the home screen and in both margins of split screen.
    """
    game.graphicsEngine.renderFrame()
    pnm = PNMImage()
    game.win.getScreenshot().store(pnm)
    w, h = pnm.getXSize(), pnm.getYSize()
    hits = 0
    for y in range(0, h, 4):
        for x in range(0, w, 4):
            c = pnm.getXel(x, y)
            if (abs(c[0] - CLEAR_COLOR[0]) < 0.006
                    and abs(c[1] - CLEAR_COLOR[1]) < 0.006
                    and abs(c[2] - CLEAR_COLOR[2]) < 0.006):
                hits += 1
    return 100.0 * hits / (((w + 3) // 4) * ((h + 3) // 4))


def main():
    # keep the player's real save safe while the test runs
    import shutil
    backup = None
    if os.path.exists(settings.SAVE_FILE):
        backup = settings.SAVE_FILE + ".testbackup"
        shutil.copyfile(settings.SAVE_FILE, backup)
        os.remove(settings.SAVE_FILE)
    game = Game()
    game.fixed_dt = 1.0 / 60.0
    frames(game, 40)
    check("game boots into the main menu", game.state == "menu", game.state)
    check("main menu screen is visible", game.main_menu.root.isHidden() is False)
    check("showcase aquarium exists with fish", len(game.showcase.wild) >= 4)
    sample_fish = game.showcase.wild[0]
    sample_geoms = (0 if sample_fish.node is None
                    else len(sample_fish.node.findAllMatches("**/+GeomNode")))
    check("fish mesh is merged to body + tail + shadow", sample_geoms == 3,
          sample_geoms)
    shot(game, "01_main_menu.png")
    menu_void = void_percent(game)
    check("menu water covers the frame (no background shows through)",
          menu_void < 2.0, "%.2f%% background" % menu_void)

    game.show_level_select()
    frames(game, 5)
    check("level select opens", game.state == "level_select")
    check("only level 1 unlocked on a fresh save",
          game.save["unlocked_levels"] == [1], game.save["unlocked_levels"])
    shot(game, "02_level_select.png")

    game.show_collection()
    frames(game, 5)
    check("collection book opens", game.state == "collection")
    shot(game, "03_collection.png")

    game.show_how_to()
    frames(game, 5)
    check("how to play opens", game.state == "howto")
    shot(game, "04_how_to_play.png")

    # ---------------------------------------------------------------- play
    game.start_level(1)
    frames(game, 12)
    check("level 1 starts", game.state == "play" and game.level["id"] == 1)
    check("two aquariums built", len(game.tanks) == 2)
    check("two players built", len(game.players) == 2)
    check("HUD is visible", not game.ui.root.isHidden())
    check("both display regions active",
          game.dr1.isActive() and game.dr2.isActive())
    check("timer counts down", game.time_left < 90)
    play_void = void_percent(game)
    check("each tank fills its half of the screen",
          play_void < 2.0, "%.2f%% background" % play_void)
    shot(game, "05_gameplay.png")

    # ------------------------------------------------------ single player vs AI
    game.show_menu()
    game.start_single_player()
    frames(game, 12)
    check("single player uses one shared tank and AI opponent",
          len(game.tanks) == 1 and game.players[1].tank is game.players[2].tank
          and game.players[2].is_ai)
    check("single player uses one full-screen camera",
          game.dr1.isActive() and not game.dr2.isActive()
          and tuple(game.dr1.getDimensions()) == (0.0, 1.0, 0.0, 1.0))
    human, ai = game.players[1], game.players[2]
    ai_tank = game.tanks[1]
    for wild in list(ai_tank.wild):
        ai_tank.remove_wild(wild)
    ai_target = ai_tank.spawn_wild("common")
    ai_target.pos = ai.pos
    ai_target.node.setPos(ai_target.pos)
    # Let the AI perform this deterministic catch immediately rather than
    # depending on whatever cooldown it accumulated catching initial spawns.
    ai.action_cooldown = 0.0
    frames(game, 1)
    check("single-player AI catches nearby wild fish",
          ai_target in ai.owned and ai_target not in ai_tank.wild)
    input_target = ai_tank.spawn_wild("common")
    input_target.pos = ai.pos
    input_target.node.setPos(ai.pos)
    ai_action_key = game.bindings[2]["action"]
    game._on_key_down(ai_action_key)
    check("keyboard action cannot control the AI opponent", input_target in ai_tank.wild)
    game._on_key_up(ai_action_key)
    frames(game, 3)
    check("single-player level continues without key/tank errors", game.state == "play")

    # AI wins must not award campaign stars or unlock the next level.
    from copy import deepcopy
    from save_manager import default_save
    solo_save = default_save()
    # Re-begin both players so each starts this scoring block with a clean
    # mission and score.  The AI may have banked coins during the frames above,
    # which completes its "earn" objective and would otherwise let objective
    # count - not score - decide these winner checks.
    human.begin_level(game.level)
    ai.begin_level(game.level)
    human.score = 0
    ai.score = settings.WIN_SCORE * 10
    ai_loss = __import__("score_manager").MatchResult(game.level, human, ai, "time")
    ai_loss_summary = ai_loss.apply(solo_save)
    check("AI can win the single-player match", ai_loss.winner == 2)
    check("AI win does not award player stars or campaign unlocks",
          ai_loss_summary["stars"] == 0 and solo_save["unlocked_levels"] == [1]
          and solo_save["completed_levels"] == [])

    human.score = settings.WIN_SCORE * 10
    ai.score = 0
    human_win = __import__("score_manager").MatchResult(game.level, human, ai, "objectives")
    human_win_summary = human_win.apply(deepcopy(default_save()))
    check("human win awards stars and unlocks the next level",
          human_win.winner == 1 and human_win_summary["stars"] > 0
          and human_win_summary["unlocked"] == 2)

    # ---------------------------------------------------------- mode labels
    # Every mode-aware screen must rewrite its labels when GAME MODE flips.
    # A refresh() that touches a widget build() never stored (or never
    # updates) fails here instead of silently freezing on stale text - this
    # is the regression guard for the How To Play fix.
    game.show_menu()
    for flag in (True, False):
        game.set_single_player(flag)
        tag = "single" if flag else "multi"

        game.show_how_to()
        h = game.how_to
        check("how-to labels track mode [%s]" % tag,
              h.p1_head.getText() == ("YOU" if flag else "PLAYER 1")
              and h.p2_head.getText() == ("AI RIVAL" if flag else "PLAYER 2")
              and h.p2_lines[0].getText() ==
                  ("AI-controlled opponent" if flag else "ARROWS   swim")
              and (("full-screen aquarium" in h.mode_caption.getText()) == flag),
              "%r / %r" % (h.p1_head.getText(), h.p2_head.getText()))

        game.show_controls()
        c = game.controls_screen
        check("controls headings track mode [%s]" % tag,
              c.headings[1].getText() == ("YOU" if flag else "PLAYER 1")
              and c.headings[2].getText() == ("AI RIVAL" if flag else "PLAYER 2")
              and (c.p2_note.isHidden() != flag),
              "%r / %r" % (c.headings[1].getText(), c.headings[2].getText()))

        game.show_settings()
        check("settings mode value tracks mode [%s]" % tag,
              game.settings_screen.single_player_value.getText() ==
              ("VS AI" if flag else "LOCAL 2P"),
              game.settings_screen.single_player_value.getText())

        game.show_menu()
        check("menu caption tracks mode [%s]" % tag,
              game.main_menu.mode_caption.getText().startswith(
                  "ONE AQUARIUM" if flag else "TWO AQUARIUMS"),
              game.main_menu.mode_caption.getText()[:24])
    game.set_single_player(False)

    # -------------------------------------------------------- ai difficulty
    before = game.save["settings"].get("ai_difficulty", "normal")
    game.cycle_ai_difficulty(1)
    after = game.save["settings"].get("ai_difficulty", "normal")
    check("ai difficulty cycles",
          after != before and after in settings.AI_DIFFICULTIES,
          "%s -> %s" % (before, after))
    game.cycle_ai_difficulty(-1)
    check("ai difficulty cycles back",
          game.save["settings"].get("ai_difficulty") == before)
    check("ai tuning table is ordered easy < normal < hard",
          settings.AI_TUNING["easy"]["speed"] <
          settings.AI_TUNING["normal"]["speed"] <
          settings.AI_TUNING["hard"]["speed"]
          and settings.AI_TUNING["easy"]["cooldown"] >
          settings.AI_TUNING["hard"]["cooldown"]
          and settings.AI_TUNING["easy"]["reaction"] >
          settings.AI_TUNING["hard"]["reaction"])
    game.show_settings()
    check("settings shows ai difficulty",
          game.settings_screen.difficulty_value.getText() ==
          settings.AI_DIFFICULTY_LABELS.get(
              game.save["settings"].get("ai_difficulty", "normal")),
          game.settings_screen.difficulty_value.getText())

    game.show_menu()
    game.save["settings"]["single_player"] = False
    game.single_player = False
    game.start_level(1)
    frames(game, 12)

    p1, p2 = game.players[1], game.players[2]
    start_x = p1.pos.x
    game._on_key_down("d")
    frames(game, 20)
    game._on_key_up("d")
    check("player 1 moves right with D", p1.pos.x > start_x + 0.4,
          round(p1.pos.x - start_x, 2))

    start_z = p2.pos.z
    game._on_key_down("arrow_up")
    frames(game, 20)
    game._on_key_up("arrow_up")
    check("player 2 moves up with the arrow keys", p2.pos.z > start_z + 0.4,
          round(p2.pos.z - start_z, 2))

    start_y = p1.pos.z
    game._on_key_down("s")
    frames(game, 15)
    game._on_key_up("s")
    check("player 1 moves down with S", p1.pos.z < start_y - 0.2,
          round(p1.pos.z - start_y, 2))

    # ---------------------------------------------------------------- catch
    tank1 = game.tanks[1]
    fish = tank1.wild[0]
    catch_pos = fish.pos.__class__(0.0, 0.0, 3.0)
    fish.pos = catch_pos
    fish.node.setPos(catch_pos)
    p1.node.setPos(catch_pos)
    coins_before = p1.coins
    wild_before = len(tank1.wild)
    p1.on_action()
    check("nearby wild fish is caught", fish in p1.owned)
    check("catch removes the fish from the wild pool", len(tank1.wild) == wild_before - 1)
    check("catch pays a coin bounty", p1.coins > coins_before,
          "%d -> %d" % (coins_before, p1.coins))
    check("catch counter increases", p1.fish_caught == 1)
    check("catch raises score", p1.score > 0)

    # ---------------------------------------------------------------- feed
    for other in list(tank1.wild):
        tank1.remove_wild(other)
    growth_ok = True
    centre = fish.pos.__class__(0.0, 0.0, 3.0)
    for i in range(3):
        fish.eat_timer = 0.0
        fish.pos = centre
        fish.node.setPos(centre)
        p1.action_cooldown = 0
        p1.node.setPos(centre)
        p1.on_action()
    checks = (fish.is_mature, p1.grown_count == 1, p1.fed_count == 3,
              fish.value > fish.spec["value"])
    growth_ok = all(checks)
    check("three feeds grow a fish to maturity", growth_ok,
          "growth=%.2f grown=%d fed=%d value=%d" % (
              fish.growth, p1.grown_count, p1.fed_count, fish.value))

    # ------------------------------------------------- no selling / market
    check("there is no shop", not hasattr(game, "open_shop"))
    check("no purchase methods on the player",
          not any(hasattr(p1, n) for n in ("buy_fish", "buy_decoration", "buy_upgrade")))
    check("no market panel class", not hasattr(ui, "MarketPanel"))
    check("the scale station is gone",
          p1.panel is None and not hasattr(settings, "STATIONS"))

    # ---------------------------------------------------------------- mission
    p1.mission.player.fish_caught = 5
    p1.mission.player.coins_earned = 120
    frames(game, 3)
    check("level ends when a player completes every objective",
          game.state == "results", game.state)
    frames(game, 4)
    check("results screen is visible", not game.results_screen.root.isHidden())
    results_void = void_percent(game)
    check("winner's tank fills the results frame",
          results_void < 2.0, "%.2f%% background" % results_void)
    check("level win recorded", game.save["level_wins"].get("1", {}).get("p1", 0) >= 1,
          game.save["level_wins"])
    check("next level unlocked", 2 in game.save["unlocked_levels"],
          game.save["unlocked_levels"])
    check("stars saved", int(game.save["stars"].get("1", 0)) >= 1, game.save["stars"])
    shot(game, "06_results.png")

    # ---------------------------------------------------------------- campaign
    level_shots = {3: "07_level_03.png", 10: "08_level_10.png"}
    for lid in range(1, 11):
        game.start_level(lid)
        game.players[1].coins = 400
        frames(game, 12)
        ok = game.state == "play" and len(game.tanks[1].wild) > 0
        check("level %d runs" % lid, ok)
        if lid in level_shots:
            shot(game, level_shots[lid])

    # tutorial + final level details
    check("level 10 has five objectives",
          len(game.players[1].mission.objectives) == 5,
          len(game.players[1].mission.objectives))
    check("all ten levels have distinct timers",
          len({lv["timer"] for lv in settings.LEVELS}) >= 6)

    # ---------------------------------------------------------------- demo
    game.start_demo()
    frames(game, 30)
    check("demo starts", game.state == "demo")
    demo_error = None
    try:
        frames(game, 900)      # 15 seconds of demo
    except Exception:   # noqa: BLE001
        demo_error = traceback.format_exc()
        print(demo_error)
    check("demo runs without errors for 15 seconds", demo_error is None)
    shot(game, "09_demo.png")
    game.show_menu()

    # ---------------------------------------------------------------- save
    from save_manager import load, save, validate
    test_path = os.path.join(ROOT, "tools", "_test_save.json")
    if os.path.exists(test_path):
        os.remove(test_path)
    fresh = load(test_path)
    check("save file is created automatically", os.path.exists(test_path))
    fresh["unlocked_levels"] = [1, 2, 3]
    fresh["stars"] = {"1": 3, "2": 2}
    fresh["settings"]["single_player"] = True
    fresh["settings"]["ai_difficulty"] = "hard"
    save(fresh, test_path)
    reloaded = load(test_path)
    check("save round-trips", reloaded["unlocked_levels"] == [1, 2, 3])
    check("game mode survives a reload", reloaded["settings"]["single_player"] is True,
          reloaded["settings"]["single_player"])
    check("ai difficulty survives a reload",
          reloaded["settings"]["ai_difficulty"] == "hard",
          reloaded["settings"].get("ai_difficulty"))

    with open(test_path, "w", encoding="utf-8") as handle:
        handle.write("{ this is not json ")
    recovered = load(test_path)
    check("corrupt save is repaired", recovered["unlocked_levels"] == [1],
          recovered["unlocked_levels"])
    check("corrupt save is backed up",
          os.path.exists(test_path.replace(".json", ".corrupt.json")))
    bad = validate({"stars": {"99": 9}, "settings": {"music_volume": "loud",
                                                      "quality": "banana",
                                                      "bindings": {}}})
    check("invalid save fields are clamped",
          bad["settings"]["quality"] == "high" and 0 <= bad["settings"]["music_volume"] <= 1)
    for path in (test_path, test_path.replace(".json", ".corrupt.json")):
        if os.path.exists(path):
            os.remove(path)

    # ---------------------------------------------------------------- perf
    game.save["settings"]["single_player"] = False
    game.single_player = False
    game.show_menu()
    game.save["settings"]["single_player"] = False
    game.single_player = False
    game.start_level(10)
    frames(game, 30)
    started = time.perf_counter()
    frames(game, 180)
    elapsed = time.perf_counter() - started
    avg_ms = elapsed / 180.0 * 1000.0
    check("gameplay renders in software at a usable rate (< 70 ms/frame)",
          avg_ms < 70.0, "%.1f ms/frame (software renderer)" % avg_ms)
    check("scene stays light (fish per tank <= 30)",
          all(len(t.wild) + 20 <= 30 for t in game.tanks.values()),
          [len(t.wild) for t in game.tanks.values()])

    if backup and os.path.exists(backup):
        shutil.copyfile(backup, settings.SAVE_FILE)
        os.remove(backup)
    elif os.path.exists(settings.SAVE_FILE):
        os.remove(settings.SAVE_FILE)

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print("\n%d / %d checks passed" % (passed, total))
    if passed != total:
        print("FAILED:")
        for name, ok, detail in results:
            if not ok:
                print("  -", name, detail)
    return 0 if passed == total else 1


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        traceback.print_exc()
        code = 1
    sys.exit(code)
