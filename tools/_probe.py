"""Headless probe: build the game offscreen and drive frames to surface errors."""
import sys, os, math, traceback

from panda3d.core import loadPrcFileData

loadPrcFileData("", "\n".join([
    "window-type offscreen",
    "audio-library-name null",
    "sync-video 0",
    "notify-level error",
    "win-size 1280 720",
]))

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import settings
# Point the save at a scratch file BEFORE importing game: game.py reads the
# save at import time and would otherwise rewrite the player's real file.
settings.SAVE_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "_probe_save.json")
import game as game_mod


class Task:
    cont = 1


def frames(g, n, dt=1.0 / 60.0):
    g.fixed_dt = dt
    t = Task()
    for _ in range(n):
        r = g.update(t)
        if r is None or r != 1:
            print("  ! update returned", r)


def report_fish(tank, label):
    print(f"--- {label}: {len(tank.wild)} wild fish ---")
    for f in tank.wild[:10]:
        node_ok = f.node is not None and not f.node.isEmpty()
        p = f.pos
        v = f.vel
        print("  pos=(%.2f,%.2f,%.2f) vel=(%.2f,%.2f,%.2f) node=%s h=%.1f" % (
            p.x, p.y, p.z, v.x, v.y, v.z, node_ok,
            f.node.getH() if node_ok else float("nan")))


def main():
    print("== import ok ==")
    g = game_mod.Game(headless=True)
    print("== constructed ==", "state:", getattr(g, "state", "?"))

    print("== menu frames ==")
    frames(g, 120)
    if g.showcase:
        report_fish(g.showcase, "showcase")
        # track movement over 60 frames
        f = g.showcase.wild[0]
        before = (f.pos.x, f.pos.y, f.pos.z)
        frames(g, 60)
        after = (f.pos.x, f.pos.y, f.pos.z)
        dist = math.dist(before, after)
        print("  fish moved %.3f units in 1s (speed=%.2f)" % (dist, f.speed))
        zs = [x.pos.z for x in g.showcase.wild]
        ys = [x.pos.y for x in g.showcase.wild]
        print("  z range: %.2f..%.2f   y range: %.2f..%.2f" % (min(zs), max(zs), min(ys), max(ys)))

    print("== start level 1 ==")
    try:
        g.start_level(1)
        print("  state:", g.state, "tanks:", len(g.tanks), "players:", len(g.players))
        report_fish(g.tanks[1], "level tank 1")
        frames(g, 240)
        print("  after 4s -> time_left=%.1f wild=%d" % (g.time_left, len(g.tanks[1].wild)))
        report_fish(g.tanks[1], "level tank 1 after")
        if g.tanks[1].wild:
            f = g.tanks[1].wild[0]
            b = (f.pos.x, f.pos.y, f.pos.z)
            frames(g, 60)
            a = (f.pos.x, f.pos.y, f.pos.z)
            print("  swim distance/1s: %.3f" % math.dist(b, a))
    except Exception:
        traceback.print_exc()

    print("== player actions ==")
    try:
        p = g.players[1]
        print("  p1 coins=%s owned=%s pos=%s" % (p.coins, len(p.owned), p.pos))
        frames(g, 60)
        print("  p1 pos after=%.2f,%.2f" % (p.pos.x, p.pos.z))
    except Exception:
        traceback.print_exc()

    print("== quality switching ==")
    for q in ("low", "medium", "high", "ultra"):
        try:
            g.save["settings"]["quality"] = q
            g.save["settings"]["graphics_quality"] = q
            g.apply_quality_live()
            n_live = sum(1 for f in g.tanks[1].wild if f._body_wave_enabled)
            print("  %-7s ok, wave-enabled fish=%d" % (q, n_live))
        except Exception:
            traceback.print_exc()

    print("== menus ==")
    for name, fn in (("settings", g.show_settings), ("levels", g.show_level_select),
                     ("collection", g.show_collection), ("howto", g.show_how_to)):
        try:
            fn()
            frames(g, 3)
            print("  %-10s state=%s" % (name, g.state))
        except Exception:
            print("  %-10s FAILED" % name)
            traceback.print_exc()

    print("== results screen ==")
    try:
        g.show_menu()
        g.start_level(1)
        frames(g, 30)
        g.end_level("time")
        frames(g, 5)
        print("  results state:", g.state, "winner:", g.result.winner if g.result else None)
    except Exception:
        traceback.print_exc()

    print("== done ==")


if __name__ == "__main__":
    main()
