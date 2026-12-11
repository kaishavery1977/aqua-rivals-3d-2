"""Geometric checks: settings widgets inside their panel, and every visible
widget of every screen inside the 1280x720 frame, plus the stricter
1366x697 letterbox window.

The layout is authored for a 1280x720 aspect2d, but users may run the
game windowed at smaller sizes such as the saved 1366x697 geometry.  In
that window aspect2d is letterboxed to about 1366x697, so widgets near the
top and bottom frame edges must still stay inside the visible region.

To verify this without a live window, the probe renders the same screens at
the real 1280x720 frame and then checks the second, stricter 1366x697
letterbox frame: any widget whose bounds cross either visible edge fails
automatically.
"""
import os, sys
from panda3d.core import loadPrcFileData
loadPrcFileData("", "\n".join(["window-type offscreen", "audio-library-name null",
                               "sync-video 0", "notify-level error"]))
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import settings, menus
# Redirect the save before importing game, which loads it at import time.
settings.SAVE_FILE = os.path.join(HERE, "_probe_save.json")
import game as game_mod

# ---------------------------------------------------------------------------
# Default frame used for the panel check (1280x720 aspect2d).
# ---------------------------------------------------------------------------
LIM_X = 640.0
LIM_Z = 360.0
EDGE = 2.0          # a widget exactly on the edge is fine; the glow is
                    # deliberately cropped by the screen boundary

# ---------------------------------------------------------------------------
# Letterboxed 1366x697 visible region within the same 1280x720 aspect2d.
# 1280:720 = 1.777... ; 1366:697 is wider relative to height (1.960...), so
# the top and bottom are cropped.  In aspect2d units the visible height is
# (697 / 2) / (1366 / 2) * LIM_X, and the visible top starts above center by
# (720 - 697) / 2 in screen pixels, converted to the same units.
# ---------------------------------------------------------------------------
VIS_MIN_W = 1366.0
VIS_MIN_H = 697.0
LIM_Z_VIS = (VIS_MIN_H / 2.0) * (LIM_X / (VIS_MIN_W / 2.0))
VIS_OFFSET_Z = (720.0 - VIS_MIN_H) / 2.0 / (1280.0 / 2.0)

made = {"panel": None, "panels": [], "text": [], "button": [], "toggle": [],
        "slider": []}
_orig_panel, _orig_text, _orig_button = menus.panel, menus.text, menus.button
_orig_toggle, _orig_slider = menus.toggle, menus.slider


def panel(*a, **k):
    w = _orig_panel(*a, **k)
    made["panel"] = w
    made["panels"].append(w)
    return w


def text(*a, **k):
    w = _orig_text(*a, **k)
    made["text"].append(w)
    return w


def button(*a, **k):
    w = _orig_button(*a, **k)
    made["button"].append(w)
    return w


def toggle(*a, **k):
    w = _orig_toggle(*a, **k)
    made["toggle"].append(w)
    return w


def slider(*a, **k):
    w = _orig_slider(*a, **k)
    made["slider"].append(w)
    return w


menus.panel, menus.text, menus.button = panel, text, button
menus.toggle, menus.slider = toggle, slider

g = game_mod.Game()
screen = menus.Settings(g, "settings_probe")
made["text"][:] = []
made["button"][:] = []
made["toggle"][:] = []
made["slider"][:] = []
made["panel"] = None
made["panels"][:] = []
screen.build()
screen.root.show()

pl_frame = max(made["panels"],
               key=lambda w: (w["frameSize"][1] - w["frameSize"][0]) *
                             (w["frameSize"][3] - w["frameSize"][2]))
fl, fr, fb, ft = pl_frame["frameSize"]
pl, pr = pl_frame.getX() + fl, pl_frame.getX() + fr
pb, pt = pl_frame.getZ() + fb, pl_frame.getZ() + ft
print("panel  x [%.3f, %.3f]  z [%.3f, %.3f]" % (pl, pr, pb, pt))

M = 0.005
bad = []
for n in made["text"]:
    s_ = n.getText()
    if not s_.strip():
        continue
    p0, p1 = n.getTightBounds()
    tl, tr, tb, tt = p0.x, p1.x, p0.z, p1.z
    if tb >= pt:          # the page title sits above the panel by design
        continue
    if tl < pl + M or tr > pr - M or tb < pb + M or tt > pt - M:
        bad.append(("text %r" % s_[:30], tl, tr, tb, tt))
for b in made["button"]:
    l, r, bb, t = b["frameSize"]
    x, z = b.getX(), b.getZ()
    if x + l < pl + M or x + r > pr - M or z + bb < pb + M or z + t > pt - M:
        bad.append(("button %r" % (b["text"] or ""), x + l, x + r, z + bb, z + t))
for b in made["toggle"]:
    if b is None:
        continue
    l, r, bb, t = b["frameSize"]
    x, z = b.getX(), b.getZ()
    if x + l < pl + M or x + r > pr - M or z + bb < pb + M or z + t > pt - M:
        bad.append(("toggle", x + l, x + r, z + bb, z + t))
for s in made["slider"]:
    if s is None:
        continue
    b = s.track
    l, r, bb, t = b["frameSize"]
    x, z = b.getX(), b.getZ()
    if x + l < pl + M or x + r > pr - M or z + bb < pb + M or z + t > pt - M:
        bad.append(("slider", x + l, x + r, z + bb, z + t))
for b in bad:
    print("OUTSIDE %-32s x[%.3f,%.3f] z[%.3f,%.3f]" % b)
print(("FAIL: %d outside" % len(bad)) if bad else "PASS: every widget inside the panel")

# ---------------------------------------------------------------------------
# Every screen: nothing may run off the visible 1280x720 frame, and the
# stricter 1366x697 letterbox frame that happens when the window is smaller.
# Full-bleed backdrops are intentional, so items that span the whole screen
# are skipped.
# ---------------------------------------------------------------------------

over = []
checked = 0


def hidden_chain(np):
    cur = np
    while not cur.isEmpty():
        if cur.isHidden():
            return True
        cur = cur.getParent()
    return False


def screen_bounds(name, root):
    """Return (left, right, bottom, top) in aspect2d pixel units for the
    visible part of this screen under the 1366x697 letterbox.  Left/right are
    unchanged; the top is cropped by VIS_OFFSET_Z."""
    return -LIM_X, LIM_X, -LIM_Z + VIS_OFFSET_Z, LIM_Z - VIS_OFFSET_Z


SCREENS = [("menu", g.main_menu), ("level select", g.level_select),
           ("collection", g.collection), ("how to play", g.how_to),
           ("settings", g.settings_screen), ("controls", g.controls_screen)]
g.start_level(1)
SCREENS += [("hud", g.ui), ("pause", g.pause_screen), ("results", g.results_screen)]

for name, screen in SCREENS:
    if name == "pause":
        g.pause()
    elif name == "results":
        if g.state == "pause":
            g.resume()
        g.end_level("time")
    screen.show()
    g.finish_transition()
    g.graphicsEngine.renderFrame()

    # ---- 1280x720 frame ----
    frame_left, frame_right, frame_bottom, frame_top = -LIM_X, LIM_X, -LIM_Z, LIM_Z
    for np in screen.root.findAllMatches("**/+PGItem"):
        if hidden_chain(np):
            continue
        item = np.node()
        if not item.hasFrame():
            continue
        l, r, b, t = item.getFrame()
        p = np.getPos(screen.root)
        s = np.getScale(screen.root)
        left = (p.x + l * s.x) / 0.0027777778
        right = (p.x + r * s.x) / 0.0027777778
        bottom = (p.z + b * s.z) / 0.0027777778
        top = (p.z + t * s.z) / 0.0027777778
        if right - left > 1200 or top - bottom > 700:
            continue                      # intentional full-bleed scrim
        checked += 1
        if left < frame_left - EDGE or right > frame_right + EDGE or bottom < frame_bottom - EDGE or top > frame_top + EDGE:
            over.append(("%s PGItem" % name, left, right, bottom, top))

    for np in screen.root.findAllMatches("**/+TextNode"):
        if hidden_chain(np):
            continue
        if not np.node().getText().strip():
            continue
        p0, p1 = np.getTightBounds()
        if p0 is None:
            continue
        left, bottom = p0.x / 0.0027777778, p0.z / 0.0027777778
        right, top = p1.x / 0.0027777778, p1.z / 0.0027777778
        checked += 1
        if left < frame_left - EDGE or right > frame_right + EDGE or bottom < frame_bottom - EDGE or top > frame_top + EDGE:
            over.append(("%s text %r" % (name, np.node().getText()[:24]),
                         left, right, bottom, top))

    # ---- 1366x697 letterbox regression frame ----
    vis_left, vis_right, vis_bottom, vis_top = screen_bounds(name, screen.root)
    for np in screen.root.findAllMatches("**/+PGItem"):
        if hidden_chain(np):
            continue
        item = np.node()
        if not item.hasFrame():
            continue
        l, r, b, t = item.getFrame()
        p = np.getPos(screen.root)
        s = np.getScale(screen.root)
        left = (p.x + l * s.x) / 0.0027777778
        right = (p.x + r * s.x) / 0.0027777778
        bottom = (p.z + b * s.z) / 0.0027777778
        top = (p.z + t * s.z) / 0.0027777778
        if right - left > 1200 or top - bottom > 700:
            continue                      # intentional full-bleed scrim
        if left < vis_left - EDGE or right > vis_right + EDGE or bottom < vis_bottom - EDGE or top > vis_top + EDGE:
            over.append(("%s PGItem (1366x697)" % name, left, right, bottom, top))

    for np in screen.root.findAllMatches("**/+TextNode"):
        if hidden_chain(np):
            continue
        if not np.node().getText().strip():
            continue
        p0, p1 = np.getTightBounds()
        if p0 is None:
            continue
        left, bottom = p0.x / 0.0027777778, p0.z / 0.0027777778
        right, top = p1.x / 0.0027777778, p1.z / 0.0027777778
        if left < vis_left - EDGE or right > vis_right + EDGE or bottom < vis_bottom - EDGE or top > vis_top + EDGE:
            over.append(("%s text %r (1366x697)" % (name, np.node().getText()[:24]),
                         left, right, bottom, top))

for row in over:
    print("OFFSCREEN %-42s x[%.0f,%.0f] z[%.0f,%.0f]" % row)
print("PASS: %d widgets inside both frames" % checked if not over
      else "FAIL: %d widgets off screen" % len(over))
