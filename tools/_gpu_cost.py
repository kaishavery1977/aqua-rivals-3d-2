"""Ablation probe: which intro node is costing the frame?

Freezes the intro in its ``logo`` phase and measures ``taskMgr.step()`` with
different parts of the scene hidden, so the render cost can be attributed to a
specific node instead of guessed at.  Also splits the frame into Python time
versus raw ``graphicsEngine.renderFrame()`` time.

Usage:  python tools/_gpu_cost.py
"""

import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from panda3d.core import loadPrcFileData  # noqa: E402

loadPrcFileData("", "\n".join([
    "win-size 1280 720",
    "audio-library-name null",
    "notify-level error",
]))

import settings  # noqa: E402

SAVE = os.path.join(ROOT, "tools", "_gpu_cost_save.json")
settings.SAVE_FILE = SAVE
if os.path.exists(SAVE):
    os.remove(SAVE)

from save_manager import default_save, save  # noqa: E402

data = default_save()
data["settings"]["intro_seen"] = False
save(data, SAVE)

from game import Game  # noqa: E402

game = Game(show_intro=True)
intro = game.intro

while intro.phase == "black" and not intro.done:
    game.taskMgr.step()
while intro.phase == "logo" and intro.phase_t < 0.6 and not intro.done:
    game.taskMgr.step()

FROZEN_T = 0.60
HOLD = ("phase", "logo")


def freeze():
    """Keep the intro parked in the logo phase for the whole measurement."""
    intro.phase = "logo"
    intro.phase_t = FROZEN_T
    intro.t = FROZEN_T


def measure(n=48, do_render_split=False):
    frames = []
    py = []
    renders = []
    for _ in range(n):
        freeze()
        t0 = time.perf_counter()
        game.taskMgr.step()
        t1 = time.perf_counter()
        freeze()
        frames.append((t1 - t0) * 1000.0)
        if do_render_split:
            # taskMgr.step already rendered; time an extra explicit render so
            # the raw driver/swap cost is visible on its own.
            t2 = time.perf_counter()
            game.graphicsEngine.renderFrame()
            renders.append((time.perf_counter() - t2) * 1000.0)
        py.append(0.0)
    frames.sort()
    renders.sort()
    out = "median %6.2f  p95 %6.2f  max %6.2f" % (
        statistics.median(frames),
        frames[int(len(frames) * 0.95)],
        frames[-1],
    )
    if renders:
        out += "   | extra renderFrame median %6.2f" % statistics.median(renders)
    return out


def rep(label, **kw):
    print("  %-34s %s" % (label, measure(**kw)))


def hide(*nodes):
    for n in nodes:
        if n is not None:
            n.hide()


def show(*nodes):
    for n in nodes:
        if n is not None:
            n.show()


letters = [l for l in intro._letters]
outlines = [l.get("outline") for l in letters if l.get("outline") is not None]
fills = [l["node"] for l in letters]
wordmark = [n for n in (intro.wordmark,) if n is not None]
bubbles = [b["node"] for b in intro._bubbles]
hero = [b["node"] for b in intro._hero_bubbles]

print("Aqua Rivals 3D - intro GPU cost ablation (logo phase, frozen)")
print("vsync(sync-video) on: %s" % getattr(game, "syncVideo", "?"))
print("")
print("  [whole frame: taskMgr.step() incl. render]")
rep("baseline (everything on)")
print("")

print("  [subtractive: hide one group at a time]")
rep("intro.root hidden", **{})
show(intro.root)
hide(intro.back)
rep("backdrop hidden")
show(intro.back)
if getattr(intro, "glow", None) is not None:
    hide(intro.glow)
    rep("glow hidden")
    show(intro.glow)
hide(*outlines, *fills)
rep("wordmark (8 nodes) hidden")
show(*outlines, *fills)
hide(*outlines)
rep("outline layer hidden")
show(*outlines)
hide(*fills)
rep("fill layer hidden")
show(*fills)
hide(*bubbles)
rep("ambient bubbles hidden")
show(*bubbles)
if intro.subtitle is not None:
    hide(intro.subtitle)
    if getattr(intro, "tagline", None) is not None:
        hide(intro.tagline)
    rep("subtitle+tagline hidden")
    show(intro.subtitle)
    if getattr(intro, "tagline", None) is not None:
        show(intro.tagline)
print("")

print("  [additive: what is left if the whole 2D layer is gone]")
hide(intro.root)
rep("intro.root hidden (3D + engine)")
show(intro.root)
print("")

print("  [split: python update vs raw render]")
rep("baseline, with extra renderFrame", do_render_split=True)
hide(intro.root)
rep("intro.root hidden, extra render", do_render_split=True)
show(intro.root)
print("")

print("  [wordmark detail]")
print("  letters: %d   outlines: %d   WORD_SIZE: %s" % (
    len(letters), len(outlines), intro.WORD_SIZE))
print("  clip planes active: outline=%s fill=%s" % (
    intro._outline_plane is not None, intro._fill_plane is not None))
if intro._outline_plane is not None:
    plane_np = intro._outline_plane
    print("  outline plane set on letters: %s" % [
        l["outline"].hasClipPlane(plane_np) for l in letters])
    print("  fill plane set on letters:    %s" % [
        l["node"].hasClipPlane(intro._fill_plane) for l in letters])

# Leave the scene as it was found so later probes are unaffected.
show(intro.root, intro.back, *outlines, *fills, *bubbles)
if getattr(intro, "glow", None) is not None:
    show(intro.glow)
if intro.subtitle is not None:
    show(intro.subtitle)
if getattr(intro, "tagline", None) is not None:
    show(intro.tagline)

game.destroy()
if os.path.exists(SAVE):
    os.remove(SAVE)
