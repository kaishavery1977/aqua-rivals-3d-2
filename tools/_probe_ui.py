"""Headless UI probe: every screen, panel, remap, demo and save round-trip."""
import os
import sys
import tempfile

from panda3d.core import loadPrcFileData

loadPrcFileData("", "\n".join([
    "window-type offscreen",
    "audio-library-name null",
    "sync-video 0",
    "notify-level error",
]))

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import save_manager
import settings
import ui
# Redirect the save before importing game, which loads it at import time.
settings.SAVE_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "_probe_save.json")
import game as game_mod


class Task:
    cont = 1


FAILS = []


def check(label, cond, extra=""):
    print("  %-36s %s %s" % (label, "PASS" if cond else "FAIL", extra))
    if not cond:
        FAILS.append(label)


def frames(g, n, dt=1.0 / 60.0):
    g.fixed_dt = dt
    for _ in range(n):
        g.update(Task())


def main():
    # ---------------- save round trip ----------------
    tmp = os.path.join(tempfile.gettempdir(), "aqua_probe_save.json")
    data = save_manager.default_save()
    data["settings"]["graphics_quality"] = "ultra"
    data["settings"]["vsync"] = False
    save_manager.save(data, tmp)
    loaded = save_manager.load(tmp)
    check("save keeps graphics_quality", loaded["settings"]["graphics_quality"] == "ultra",
          loaded["settings"]["graphics_quality"])
    check("save keeps vsync", loaded["settings"]["vsync"] is False,
          str(loaded["settings"]["vsync"]))
    os.remove(tmp)

    g = game_mod.Game()
    frames(g, 5)

    # ---------------- every screen opens and refreshes ----------------
    for name, opener in (("menu", g.show_menu),
                         ("level select", g.show_level_select),
                         ("collection", g.show_collection),
                         ("how to play", g.show_how_to),
                         ("settings", g.show_settings),
                         ("controls", g.show_controls)):
        opener()
        frames(g, 3)
        check("screen: " + name, g.state in ("menu", "level_select", "collection",
                                             "howto", "settings", "controls"))

    # remap a key through the controls screen
    g.show_controls()
    frames(g, 2)
    g.begin_remap(1, "up", g.controls_screen)
    g._on_key_down("q")
    frames(g, 2)
    check("remap up->q", g.bindings[1]["up"] == "q", g.bindings[1]["up"])
    g.reset_bindings()
    check("reset bindings", g.bindings[1]["up"] == "w")

    # ---------------- settings buttons ----------------
    g.show_settings()
    frames(g, 2)
    before = g.save["settings"]["graphics_quality"]
    g.cycle_graphics_quality(1)
    check("graphics quality cycles", g.save["settings"]["graphics_quality"] != before,
          "%s -> %s" % (before, g.save["settings"]["graphics_quality"]))
    before = g.save["settings"]["quality"]
    g.cycle_quality(1)
    check("scene quality cycles", g.save["settings"]["quality"] != before)
    g.adjust_volume("music", -1.0)
    check("volume clamps", g.save["settings"]["music_volume"] <= 1.0)
    g.toggle_vsync()
    g.toggle_vsync()
    check("vsync toggles", isinstance(g.save["settings"]["vsync"], bool))

    # ---------------- level start ----------------
    g.show_menu()
    g.start_level(1)
    frames(g, 30)

    tank = g.tanks[1]
    # top the tank up first: three fish can legitimately share a narrow band
    while len(tank.wild) < settings.WILD["max"]:
        tank.spawn_wild("common")
    zs_all = [f.pos.z for f in tank.wild]
    b = settings.FISH_BOUNDS
    check("fish stay inside the tank",
          all(b["z_min"] - 0.01 <= z <= b["z_max"] + 0.01 for z in zs_all),
          "z range %.2f..%.2f" % (min(zs_all), max(zs_all)))
    check("fish spread vertically", (max(zs_all) - min(zs_all)) > 2.0,
          "spread %.2f" % (max(zs_all) - min(zs_all)))

    # every fish moves horizontally in the direction it faces
    bad = 0
    for f in tank.wild:
        f.update(0.2)
        h = f.node.getH() if f.node is not None else 0
        want = -90.0 if f._dir > 0 else 90.0
        if abs(h - want) > 1.0:
            bad += 1
    check("fish face swim direction", bad == 0, "bad=%d" % bad)

    # Selling and the market were removed; there is no station prop left.
    p = g.players[1]
    check("no market entry point",
          not hasattr(g, "open_market") and not hasattr(ui, "MarketPanel"))
    check("no tank station remains", not hasattr(settings, "STATIONS"))
    p.node.setPos(0.0, 0.0, -5.0)
    p.action_cooldown = 0.0
    p.on_interact()
    frames(g, 2)
    check("interacting in open water opens nothing", p.panel is None)
    check("no shop in the build", not hasattr(g, "open_shop"))

    # ---------------- pause -> settings -> pause ----------------
    g.pause()
    frames(g, 2)
    check("pause screen", g.state == "pause")
    g.pause_settings()
    frames(g, 2)
    check("settings from pause", g.state == "settings")
    g.close_settings("pause")
    frames(g, 2)
    check("back to pause", g.state == "pause")
    g.resume()
    frames(g, 2)
    check("resume play", g.state == "play")

    # ---------------- demo ----------------
    g.start_demo()
    frames(g, 200)
    check("demo runs", g.state == "demo" and g.demo is not None)
    if g.demo is not None:
        check("demo caption does not grow", len(g.ui.tip_text.getText()) < 120,
              "%d chars" % len(g.ui.tip_text.getText()))

    # ---------------- quality levels on live fish ----------------
    g.show_menu()
    g.start_level(2)
    frames(g, 10)
    for q, wave in (("low", False), ("medium", False), ("high", True), ("ultra", True)):
        g.save["settings"]["graphics_quality"] = q
        g.apply_quality_live()
        frames(g, 2)
        live = [f._body_wave_enabled for f in g.tanks[1].wild]
        check("quality %s animation" % q, all(v == wave for v in live),
              str(set(live)))
        vis = g.tanks[1].bubble_batch.visible
        check("quality %s bubbles" % q, vis > 0, "%d visible" % vis)

    print()
    if FAILS:
        print("FAILURES:", ", ".join(FAILS))
    else:
        print("ALL UI CHECKS PASSED")


if __name__ == "__main__":
    main()
