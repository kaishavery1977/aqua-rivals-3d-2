"""Headless gameplay probe: catch, feed, grow and mission flow."""
import sys, os
import random

from panda3d.core import loadPrcFileData

loadPrcFileData("", "\n".join([
    "window-type offscreen",
    "audio-library-name null",
    "sync-video 0",
    "notify-level error",
]))

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import settings
# Redirect the save before importing game, which loads it at import time.
settings.SAVE_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "_probe_save.json")
import game as game_mod


class Task:
    cont = 1


FAILS = []


def frames(g, n, dt=1.0 / 60.0):
    g.fixed_dt = dt
    for _ in range(n):
        g.update(Task())


def check(label, cond, extra=""):
    print("  %-38s %s %s" % (label, "PASS" if cond else "FAIL", extra))
    if not cond:
        FAILS.append(label)
    return cond


def main():
    g = game_mod.Game()
    frames(g, 10)

    # --- the shop is gone for good
    check("no open_shop method", not hasattr(g, "open_shop"))
    check("no decorative scale remains", not hasattr(settings, "STATIONS"))
    check("shop module removed", not os.path.exists(os.path.join(
        os.path.dirname(HERE), "shop.py")))
    check("no decor objectives",
          all("decor" not in lv["targets"] for lv in settings.LEVELS))

    random.seed(2024)
    g.start_level(1)
    frames(g, 10)

    names = [t.name for t in g.taskMgr.getAllTasks()]
    check("single update task", names.count("aqua_update") == 1, str(names[:6]))

    p1 = g.players[1]
    tank = g.tanks[1]

    check("no purchase API on player",
          not any(hasattr(p1, n) for n in ("buy_fish", "buy_decoration", "buy_upgrade")))
    check("capacity without upgrades", p1.capacity == settings.BASE_CAPACITY,
          str(p1.capacity))

    # --- the tank is bigger
    W = settings.TANK["width"]
    check("tank is wider", W >= 22.0, "width=%.1f" % W)
    check("play area wider", settings.PLAY_BOUNDS["x"] >= 10.0,
          str(settings.PLAY_BOUNDS["x"]))

    # wild fish fill the whole tank (top it up first: three fish can cluster)
    while len(tank.wild) < settings.WILD["max"]:
        tank.spawn_wild("common")
    xs = [f.pos.x for f in tank.wild]
    zs = [f.pos.z for f in tank.wild]
    check("fish spread horizontally", (max(xs) - min(xs)) > 6.0,
          "x range %.2f" % (max(xs) - min(xs)))
    check("fish spread vertically", (max(zs) - min(zs)) > 3.0,
          "z range %.2f" % (max(zs) - min(zs)))

    # --- catch a wild fish next to the player
    f = tank.wild[0]
    f.pos = p1.pos + type(f.pos)(0.6, 0, 0.2)
    coins0 = p1.coins
    p1.on_action()
    frames(g, 5)
    check("catch fish", len(p1.owned) == 1 and p1.coins > coins0,
          "owned=%d coins %d->%d" % (len(p1.owned), coins0, p1.coins))
    if not p1.owned:
        print("  cannot continue without a caught fish")
        return

    owned = p1.owned[0]
    for w in tank.wild:
        w.pos = w.pos.__class__(-settings.FISH_BOUNDS["x"], 0.0,
                                settings.FISH_BOUNDS["z_min"])
    # --- feed three times -> mature
    for i in range(3):
        frames(g, 14)
        owned.eat_timer = 0.0
        owned.pos = p1.pos + type(owned.pos)(0.4, 0, 0)
        p1.on_action()
        frames(g, 2)
    check("fish matures after 3 feeds", owned.is_mature,
          "growth=%.2f" % owned.growth)

    # --- mature fish stay in the tank (selling was removed)
    sx, sz = 0.0, -6.0
    # park every wild fish far away so the action cannot catch one instead
    for w in tank.wild:
        w.pos = type(w.pos)(-settings.PLAY_BOUNDS["x"], 0.0, settings.PLAY_BOUNDS["z_min"])
    p1.node.setPos(sx, 0.0, min(settings.PLAY_BOUNDS["z_max"], sz + 0.9))
    frames(g, 3)
    coins1 = p1.coins
    p1.action_cooldown = 0.0
    p1.on_action()
    frames(g, 3)
    check("mature fish are not sold",
          owned in p1.owned and p1.coins == coins1,
          "owned=%s coins %d->%d" % (owned in p1.owned, coins1, p1.coins))

    # --- open water: interacting opens no panel
    frames(g, 14)
    p1.action_cooldown = 0.0
    p1.on_interact()
    frames(g, 2)
    check("open water opens no market panel", p1.panel is None)
    check("market API is gone", not hasattr(g, "open_market"))

    # --- spawner keeps wild fish alive and moving
    # Every wild fish was just parked at the same spot, so absolute spread
    # only recovers after the 2.5-6 s vertical wander timer fires.  Check
    # actual movement instead; distribution was already proven at spawn.
    before = {id(f): (f.pos.x, f.pos.z) for f in tank.wild}
    frames(g, 180)
    check("wild fish present", len(tank.wild) >= 3, "n=%d" % len(tank.wild))
    moved = sum(1 for f in tank.wild
                if id(f) in before and
                ((f.pos.x - before[id(f)][0]) ** 2 +
                 (f.pos.z - before[id(f)][1]) ** 2) ** 0.5 > 0.5)
    check("wild fish stay active", moved >= max(1, len(tank.wild) * 3 // 4),
          "moved=%d/%d" % (moved, len(tank.wild)))

    # --- quality live switching with fish
    for q in ("low", "medium", "high", "ultra"):
        g.save["settings"]["quality"] = q
        g.save["settings"]["graphics_quality"] = q
        g.apply_quality_live()
        frames(g, 2)
    check("quality switch survives", True)

    # --- pause / resume
    g.pause()
    frames(g, 3)
    check("pause", g.state == "pause")
    g.resume()
    frames(g, 3)
    check("resume", g.state == "play")

    # --- results
    g.end_level("time")
    frames(g, 3)
    check("end level -> results", g.state == "results")

    # --- every level starts cleanly
    g.show_menu()
    frames(g, 5)
    for lid in range(1, 11):
        g.start_level(lid)
        frames(g, 6)
        if g.state != "play" or g.level["id"] != lid:
            check("level %d starts" % lid, False, g.state)
            break
    else:
        check("all ten levels start", True)

    # --- settings buttons (these used to raise AttributeError)
    g.show_settings()
    frames(g, 3)
    for fn in (lambda: g.cycle_graphics_quality(1), lambda: g.cycle_quality(1),
               lambda: g.adjust_volume("music", 0.1), lambda: g.toggle_vsync(),
               lambda: g.toggle_fullscreen(), lambda: g.toggle_fullscreen()):
        try:
            fn()
            frames(g, 2)
        except Exception as exc:
            check("settings button", False, repr(exc))
            break
    else:
        check("settings buttons", True)
    g.settings_screen.refresh()

    print()
    if FAILS:
        print("FAILURES:", ", ".join(FAILS))
    else:
        print("ALL PLAY CHECKS PASSED")


if __name__ == "__main__":
    main()
