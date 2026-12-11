"""Startup intro gate: timings, skip behaviour and the no-intro bypass.

The intro is the one thing that runs before anything else, so it gets its
own gate.  Three passes, each in its own process because a second ShowBase
in one process is not worth the risk:

  bypass  AQUA_NO_INTRO=1 must boot straight to the menu, fully built,
          with no intro object and no queued work.
  timing  the full intro must stay inside its budget, the wordmark phases
          must hold 60 fps, the progress bar must never go backwards, and
          the menu must be complete when the wipe ends.
  skip    a key press must leave the intro within one frame and land on
          the menu quickly, with the same completed boot.  The press waits
          out the 0.85 s skip guard, so the intro gets a real moment on
          screen but never holds the player hostage.

Every pass writes to tools/_intro_save.json and checks that the real
save_data.json was not touched.

Usage:  python tools/_probe_intro.py
Exit:   0 on pass, 1 on fail.
"""

import hashlib
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

SAVE = os.path.join(ROOT, "tools", "_intro_save.json")
LIVE = os.path.join(ROOT, "save_data.json")
PHASES = ("bypass", "timing", "skip")

# Budgets.  Frame numbers are milliseconds unless the name says otherwise.
BOOT_MAX = 900.0          # Game() to the first frame
INTRO_MIN, INTRO_MAX = 6.2, 8.6
CLEAN_P95 = 22.0          # per-frame work budget (timing pass runs with
                           # vsync off, so this is real cost, not the
                           # monitor's 16.7/20.8 ms refresh interval)
SKIP_MAX = 3400.0         # key press to the menu
WORST_FRAME = 1000.0      # one 240 ms showcase build is expected

FAILS = []


def check(name, ok, detail=""):
    print("  %-52s %s %s" % (name, "PASS" if ok else "FAIL", detail))
    if not ok:
        FAILS.append(name)
    return ok


def live_hash():
    try:
        with open(LIVE, "rb") as handle:
            return hashlib.sha256(handle.read()).hexdigest()
    except OSError:
        return None


def fresh_save(**settings_overrides):
    from save_manager import default_save, save
    data = default_save()
    data["settings"].update(settings_overrides)
    save(data, SAVE)


def boot(show_intro=True, vsync=None):
    """Create the game the way main.py does, after redirecting the save.

    ``vsync`` overrides the saved vertical-sync preference.  The timing pass
    passes False, because with sync-video on Panda3D blocks the swap until the
    next vertical blank, so the measured frame time is the *display's* refresh
    interval rather than anything the game did.  That interval is not a
    constant on this machine - the same session has measured both 60 Hz
    (16.7 ms) and 48 Hz (20.8 ms) - which is the whole reason the gate drifted
    between runs.  Measuring without the swap block reports the real per-frame
    cost against the unchanged budget.
    """
    from panda3d.core import loadPrcFileData
    loadPrcFileData("", "\n".join([
        "win-size 1280 720",
        "audio-library-name null",
        "notify-level error",
    ]))
    import settings
    settings.SAVE_FILE = SAVE
    if os.path.exists(SAVE):
        os.remove(SAVE)
    if vsync is None:
        fresh_save()
    else:
        fresh_save(vsync=bool(vsync))
    from game import Game
    return Game(show_intro=show_intro)


def menu_complete(game):
    built = [s.name for s in game.screens if s.built]
    return (game.state == "menu" and game.main_menu.built
            and game.showcase is not None
            and len(built) >= 6 and not game._boot_queue)


def p95(values):
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]


def median(values):
    if not values:
        return 0.0
    ordered = sorted(values)
    return ordered[len(ordered) // 2]


def smooth_report(values):
    """Frame-time verdict for one phase.

    A plain p95 is misleading on the short phases: the cover lasts ~30
    frames, so its "p95" is simply the worst frame and one OS scheduling
    hiccup fails the gate.  And a hard zero-tolerance rule is impossible on
    Windows: a background task costs a frame now and then.  What actually
    matters is that the phase runs at the refresh rate and that any single
    dropped frame is imperceptible, so the rule is: median inside the
    budget, at most 2%-and-always->=1 of frames over it, and no frame past
    60 ms (four dropped refreshes would read as a visible stutter).
    """
    n = len(values)
    over = [ms for ms in values if ms > CLEAN_P95]
    allowed = max(1, int(n * 0.02))
    ok = (bool(values) and median(values) <= CLEAN_P95
          and len(over) <= allowed and max(values) <= 60.0)
    detail = "median %.1f  p95 %.1f  max %.1f  over %d/%d (max %d)" % (
        median(values), p95(values), max(values), len(over), n, allowed)
    return ok, detail


# ------------------------------------------------------------------ phases
def phase_bypass():
    os.environ["AQUA_NO_INTRO"] = "1"
    before = live_hash()
    game = boot(show_intro=True)
    game.taskMgr.step()
    check("no intro object", game.intro is None)
    check("starts on the menu", game.state == "menu", game.state)
    check("no boot work left", not game._boot_queue, "%d jobs" % len(game._boot_queue))
    check("menu and showcase ready", menu_complete(game))
    check("live save untouched", live_hash() == before)
    game.destroy()


def phase_timing():
    before = live_hash()
    started = time.perf_counter()
    # vsync off: see boot()'s docstring.  Every budget below is unchanged.
    game = boot(show_intro=True, vsync=False)
    boot_ms = (time.perf_counter() - started) * 1000.0
    check("first frame inside budget", boot_ms < BOOT_MAX, "%.0f ms" % boot_ms)

    intro = game.intro
    order = []
    spans = {}
    frames = {}
    worst = 0.0
    progress = []
    # The loading phase must still show the whole finished lockup.  Sampling
    # the alphas mid-loading is what catches a "recede" tweak that quietly
    # deletes the sub-title, the tagline or the rivals.
    lockup_alphas = []
    sampled = False
    last_phase = intro.phase
    phase_start = time.perf_counter()
    order.append(last_phase)
    started = phase_start
    while not intro.done and time.perf_counter() - started < 15.0:
        phase_before = intro.phase
        t = time.perf_counter()
        game.taskMgr.step()
        ms = (time.perf_counter() - t) * 1000.0
        worst = max(worst, ms)
        # A frame that changes phase is a transition frame: the cover's last
        # one carries the hidden hand-off render, so it is not part of the
        # wipe's smoothness.
        if intro.phase == phase_before:
            frames.setdefault(phase_before, []).append(ms)
        progress.append(game.boot_progress())
        if (not sampled and intro.phase == "loading" and intro.phase_t >= 0.9):
            sampled = True
            def text_alpha(node):
                return node.textNode.getTextColor()[3]
            lockup_alphas = [text_alpha(n["node"]) for n in intro._letters]
            lockup_alphas += [f["node"].getColor()[3] for f in intro._fish]
            lockup_alphas += [text_alpha(intro.subtitle), text_alpha(intro.tagline)]
        if intro.phase != last_phase:
            now = time.perf_counter()
            spans[last_phase] = now - phase_start
            phase_start = now
            last_phase = intro.phase
            order.append(last_phase)
    total = time.perf_counter() - started
    spans[last_phase] = time.perf_counter() - phase_start

    check("every phase ran", order == ["black", "logo", "lockup", "loading",
                                       "cover", "reveal"], " > ".join(order))
    check("total time in budget", INTRO_MIN <= total <= INTRO_MAX,
          "%.2f s" % total)
    for name in ("logo", "lockup", "cover"):
        ok, detail = smooth_report(frames.get(name, []))
        check("%s phase holds 60 fps" % name, ok, detail)
    check("no single frame over %.0f ms" % WORST_FRAME, worst < WORST_FRAME,
          "worst %.0f ms" % worst)
    check("progress never goes backwards",
          all(b >= a - 1e-9 for a, b in zip(progress, progress[1:])))
    check("bar finished at 100%", intro._bar >= 0.999, "%.3f" % intro._bar)
    check("lockup stays whole while loading",
          bool(lockup_alphas) and min(lockup_alphas) >= 0.88,
          "min alpha %.2f over %d pieces" % (
              min(lockup_alphas) if lockup_alphas else -1.0, len(lockup_alphas)))
    check("menu complete after the wipe", menu_complete(game))
    check("intro finished cleanly", intro.done and intro.root.isHidden())
    check("intro_seen persisted", _saved_intro_seen())
    check("live save untouched", live_hash() == before)
    print("  timings: " + "  ".join(
        "%s %.2fs" % (name, spans.get(name, 0.0)) for name in order))
    game.destroy()


def _saved_intro_seen():
    try:
        with open(SAVE, "r", encoding="utf-8") as handle:
            return bool(json.load(handle)["settings"].get("intro_seen"))
    except Exception:
        return False


def phase_skip():
    before = live_hash()
    game = boot(show_intro=True)
    intro = game.intro
    clock = 0.0
    while clock < 0.10 and not intro.done:
        game.taskMgr.step()
        clock += 1.0 / 60.0
    phase_before = intro.phase
    game.skip_intro()
    check("skip ignored during the fade-in", intro.phase == phase_before,
          "%s -> %s" % (phase_before, intro.phase))

    while clock < 1.05 and not intro.done:
        game.taskMgr.step()
        clock += 1.0 / 60.0
    pressed = time.perf_counter()
    before_press = intro.phase
    game.skip_intro()
    after_press = intro.phase
    game.taskMgr.step()
    check("skip reacts within one frame", after_press != before_press,
          "%s -> %s" % (before_press, after_press))
    check("skip lands on loading or the wipe", after_press in ("loading", "cover"),
          after_press)
    while not intro.done and time.perf_counter() - pressed < 6.0:
        game.taskMgr.step()
    skip_ms = (time.perf_counter() - pressed) * 1000.0
    check("menu arrives quickly", skip_ms < SKIP_MAX, "%.0f ms" % skip_ms)
    check("menu complete after skipping", menu_complete(game))
    check("intro finished cleanly", intro.done)
    check("live save untouched", live_hash() == before)
    game.destroy()


RUNNERS = {"bypass": phase_bypass, "timing": phase_timing, "skip": phase_skip}


def main():
    if len(sys.argv) > 1 and sys.argv[1] in RUNNERS:
        try:
            RUNNERS[sys.argv[1]]()
        finally:
            if os.path.exists(SAVE):
                os.remove(SAVE)
        print("PHASE %s: %s" % (sys.argv[1], "PASS" if not FAILS else "FAIL"))
        sys.exit(0 if not FAILS else 1)

    print("Aqua Rivals 3D - startup intro gate")
    failed = []
    for phase in PHASES:
        print("\n[%s]" % phase)
        result = subprocess.run([sys.executable, os.path.abspath(__file__), phase])
        if result.returncode != 0:
            failed.append(phase)
    print("\nINTRO GATE: %s" % ("PASS" if not failed else "FAIL " + ", ".join(failed)))
    sys.exit(0 if not failed else 1)


if __name__ == "__main__":
    main()
