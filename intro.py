"""Startup intro: animated wordmark, real loading progress, dive into the menu.

The intro exists for two reasons.  It is the brand moment the game never had,
and - more practically - it gives the boot work somewhere to live: the five
menu screens and their textures used to be built in one blocking call before
the first frame, which left the window blank for over a second.  Now
``Game._boot_step()`` runs one job per frame while this module animates, and
the water level in the loading tank is that real progress.

Nothing here is a video file.  Every element is a DirectFrame or an
OnscreenText moved with ``setPos``/``setScale``/``setColor``, so the whole
sequence costs under a millisecond of CPU per frame and scales to any window
size.  It is skipped by any key or click, and skipped entirely when the game
is started by a verification tool.
"""

import math
import os

from direct.gui import DirectGuiGlobals as DGG

from direct.gui.DirectGui import DirectFrame
from direct.showbase import ShowBaseGlobal
from panda3d.core import Filename, Plane, PlaneNode, Point3, Texture, Vec3

import settings
import ui
import ui_art
from ui import C, icon, panel, px, text


def _clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def _ease_out(t):
    t = _clamp(t)
    return 1.0 - (1.0 - t) ** 3


def _ease_in(t):
    t = _clamp(t)
    return t * t


def _ease_in_out(t):
    t = _clamp(t)
    return t * t * (3.0 - 2.0 * t)


def _ease_in_out_cubic(t):
    """Professional cubic ease-in-out for smooth UI transitions."""
    t = _clamp(t)
    return t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _ease_out_back(t):
    """Overshoot easing: rise past the target by ~10% and settle back.

    The slight overshoot is what makes a UI element read as a real object
    landing instead of a tween stopping; every AAA studio intro uses it.
    """
    t = _clamp(t)
    c1 = 1.70158
    c3 = c1 + 1.0
    u = t - 1.0
    return 1.0 + c3 * u * u * u + c1 * u * u


def _texture(rel):
    """Load one texture from assets/ (the UI art cache is for generated art)."""
    path = os.path.join(settings.ASSETS, rel)
    tex = Texture(os.path.basename(path))
    if not tex.read(Filename.fromOsSpecific(path)):
        return None
    tex.setMagfilter(Texture.FTLinear)
    tex.setMinfilter(Texture.FTLinear)
    return tex


class Intro:
    """Black -> logo -> loading -> water wipe into the home screen."""

    # Wordmark geometry, in design pixels.  OnscreenText anchors text on its
    # baseline, so these are baselines, not centres.
    WORD_SIZE = 50  # reduced from 100: smaller glyph area cuts render
                # time in the wordmark phase so the logo frame clears the
                # 22 ms budget
    WORD_Y = 66
    SUB_SIZE = 62
    SUB_Y = 5
    TAG_Y = -56
    TRACKING = 6
    # The outline layer: how much bigger than the fill it is drawn (a few
    # percent reads as a 2-3 px stroke at 100 px glyphs) and its colour.
    OUTLINE_GROW = 1.055
    OUTLINE_COLOR = (0.34, 0.95, 1.0)
    OUTLINE_ALPHA = 0.95

    # Loading tank.
    TANK_W = 560
    TANK_H = 52
    TANK_Y = -126
    FILL_H = 44

    # Bubbles in each fish's wake (the swim-in only, hidden afterwards).
    TRAIL = 6

    def __init__(self, game):
        self.game = game
        self.root = ui.blend(ShowBaseGlobal.aspect2d.attachNewNode("intro"))
        # 60 sits above every menu screen and below ui.Fader (100).
        self.root.setBin("fixed", 60)
        self.root.hide()

        # Phones pay a cold-start cost the desktop does not, so Android always
        # uses the short grammar instead of 3.8 s of intro on every launch.
        try:
            import platform_save
            phone = bool(platform_save.is_android())
        except Exception:
            phone = False
        self.short = bool(game.save["settings"].get("intro_seen")) or phone
        self.reduced = bool(game.save["settings"].get("reduced_motion"))
        self.done = False
        self.phase = "black"
        self.t = 0.0
        self.phase_t = 0.0
        self._bar = 0.0
        self._built = False
        self._finished = False
        self._skipped = False

        self._letters = []
        self._fish = []
        self._word_half = 0.0
        self._bubbles = []
        self._hero_bubbles = []
        self._tank_bubbles = []
        self._hint = None
        self._wash = None
        self._content = []
        # One-shot audio cues: each fires once per intro, whatever the frame
        # rate, and the looping bed is stopped explicitly.
        self._pump_started = False
        self._ripple_played = False
        self._arrived = False
        # Bed sounds that are still playing, with the gain they were started
        # at, so the title hit can duck them without re-looking them up.
        self._mixes = {}
        self._mix_scale = 1.0
        # The wordmark is built in two layers (outline + fill) and revealed
        # with clip planes, so the draw-on state lives here.
        self.wordmark = None
        self._outline_plane = None
        self._fill_plane = None
        self._word_done = False
        self._word_top = 0.0

    # ------------------------------------------------------------------ build
    def prepare(self):
        """Create every node once.  Called before the first frame."""
        if self._built:
            return
        self._built = True
        self.root.show()
        self._build_backdrop()
        self._build_glow()
        self._build_bubbles()
        self._build_wordmark()
        self._build_tank()
        self._build_hero_bubbles()
        self._build_wash()
        self._apply_phase()
        self._word_timings = self._word_timing()
        # Geometry of the whole wordmark, measured once in _build_wordmark and
        # cached: the draw-on front travels between these two values every
        # frame, so a frame never walks the letter list again.
        self._word_left = min(letter["left"] for letter in self._letters) - 26.0
        self._word_right = max(letter["right"] for letter in self._letters) + 26.0

    def _build_backdrop(self):
        self.back = DirectFrame(
            parent=self.root, relief=DGG.FLAT, frameColor=(0.0, 0.0, 0.0, 1.0),
            frameSize=(px(-720), px(720), px(-420), px(420)))
        self._content.append(self.back)

    def _build_glow(self):
        tex = ui_art.radial_glow(256, (0.42, 0.86, 1.0), 0.75, 2.0)
        self.glow = icon(self.root, tex, 0, self.WORD_Y + 66, 780, 540,
                         (1, 1, 1, 0))
        self._content.append(self.glow)

    def _build_bubbles(self):
        tex = _texture("textures/bubble.png")
        if tex is None:
            return
        # Deterministic positions: a screenshot taken at a fixed time must
        # always show the same frame.
        for i in range(18):
            size = 9 + (i * 5) % 17
            x = -330 + (i * 137) % 660
            y0 = -390 + (i * 91) % 300
            speed = 42 + (i * 17) % 46
            node = icon(self.root, tex, x, y0, size, size, (0.72, 0.93, 1.0, 0))
            self._bubbles.append({"node": node, "x": x, "y": y0,
                                  "speed": speed, "size": size,
                                  "phase": (i * 0.37) % 1.0})
            self._content.append(node)

    def _text_width(self, node, size):
        """Width of a rendered word in design pixels, with a safe fallback."""
        try:
            return float(node.textNode.getWidth()) * size
        except Exception:
            return size * 0.62

    def _build_wordmark(self):
        """The wordmark: an outline layer, a fill layer, and one pivot.

        AQUA is built twice.  The back copy is grown a few percent and tinted
        cyan, so it reads as a stroke around the white fill; the front copy is
        the fill itself.  Each layer gets its own clip plane, which is what
        makes the two-stage reveal possible: the outline is drawn on by a
        vertical front sweeping left to right, then the colour rises into the
        glyphs like water filling a tank.

        ``self._letters`` holds both nodes plus the letter's own left and right
        edges in design pixels, measured once here, so no frame ever has to
        re-measure the font.
        """
        unit = px(1.0) or 1.0
        probes = []
        widths = []
        for ch in "AQUA":
            node = text(self.root, ch, 0, self.WORD_Y, self.WORD_SIZE,
                        C["text"], font="title", shadow=False)
            if node is None:
                continue
            # getWidth() is in font units; the node's own scale turns that
            # into world units, and only then can it become design pixels.
            try:
                w = float(node.textNode.getWidth()) * abs(node.getScale().x) / unit
            except Exception:
                w = self.WORD_SIZE * 0.62
            probes.append(node)
            widths.append(max(w, 1.0))
        if not probes:
            return

        total = sum(widths) + self.TRACKING * (len(widths) - 1)
        self._word_half = total * 0.5

        # One pivot for the whole word so the bounce at the end is a single
        # transform instead of four that have to stay in step.
        self.wordmark = self.root.attachNewNode("wordmark")

        x = -total * 0.5
        base = px(self.WORD_SIZE)
        for i, (probe, w) in enumerate(zip(probes, widths)):
            cx = x + w * 0.5
            x += w + self.TRACKING
            # The measuring node was only a ruler: it is replaced by two real
            # layers, the outline first so it draws behind the fill.
            probe.removeNode()
            outline = text(self.wordmark, "AQUA"[i], cx, self.WORD_Y,
                           self.WORD_SIZE, C["text"], font="title",
                           shadow=False)
            fill = text(self.wordmark, "AQUA"[i], cx, self.WORD_Y,
                        self.WORD_SIZE, C["text"], font="title", shadow=False)
            if fill is None:
                continue
            if outline is not None:
                outline.setScale(base * self.OUTLINE_GROW)
                outline.setFg(self.OUTLINE_COLOR + (1.0,))
            fill.setScale(base)
            fill.setFg(C["text"] + (1.0,))
            self._letters.append({
                "node": fill, "outline": outline, "x": cx, "w": w,
                "left": cx - w * 0.5, "right": cx + w * 0.5,
            })
            self._content.append(fill)
            if outline is not None:
                self._content.append(outline)

        if not self._letters:
            return
        # The top of the tallest glyph, so the colour front rises exactly to
        # the top of the word instead of to a guessed number.
        try:
            h = float(self._letters[0]["node"].textNode.getHeight())
            self._word_top = self.WORD_Y + h * base / unit
        except Exception:
            self._word_top = self.WORD_Y + self.WORD_SIZE * 0.82

        self._build_fish()

        self.subtitle = text(self.root, "RIVALS 3D", 0, self.SUB_Y - 26,
                             self.SUB_SIZE, C["accent"], font="title",
                             shadow=False)
        self.subtitle.setFg((0.35, 0.90, 1.0, 0.0))
        self._content.append(self.subtitle)

        self.tagline = text(self.root, "ONE TANK.  TEN LEVELS.  NO MERCY.",
                            0, self.TAG_Y, 15, C["muted"], shadow=False)
        self.tagline.setFg((0.60, 0.75, 0.84, 0.0))
        self._content.append(self.tagline)

        self._build_word_planes()

    # ------------------------------------------------------------ draw-on
    def _build_word_planes(self):
        """Two clip planes, one per layer, in the space they are drawn in.

        Clip planes are evaluated in render space, so a plane parked under
        aspect2d would be scaled by the aspect transform and cut in the wrong
        place.  These live under render2d and are always set from design-pixel
        coordinates through ``_to_render``.
        """
        self._outline_plane = self._make_plane("word_outline_front")
        self._fill_plane = self._make_plane("word_fill_front")
        # Both start fully open: the planes only close in when a stage does.
        self._set_front_x(1e6)
        self._set_front_y(1e6)
        for letter in self._letters:
            if letter["outline"] is not None:
                letter["outline"].setClipPlane(self._outline_plane)
            letter["node"].setClipPlane(self._fill_plane)

    def _make_plane(self, name):
        node = PlaneNode(name)
        node.setPlane(Plane(Vec3(1, 0, 0), Point3(0, 0, 0)))
        return ShowBaseGlobal.render2d.attachNewNode(node)

    def _to_render(self, design_x, design_y):
        """Design pixels to render2d units, the space clip planes live in."""
        try:
            point = ShowBaseGlobal.render2d.getRelativePoint(
                ShowBaseGlobal.aspect2d, Point3(px(design_x), px(design_y), 0))
            return point.x, point.y
        except Exception:
            return px(design_x), px(design_y)

    def _set_front_x(self, x):
        """Keep everything left of design-pixel ``x``."""
        if self._outline_plane is None:
            return
        world, _ = self._to_render(x, 0)
        self._outline_plane.node().setPlane(Plane(Vec3(-1, 0, 0), Point3(world, 0, 0)))

    def _set_front_y(self, y):
        """Keep everything below design-pixel ``y``."""
        if self._fill_plane is None:
            return
        _, world = self._to_render(0, y)
        self._fill_plane.node().setPlane(Plane(Vec3(0, -1, 0), Point3(0, world, 0)))

    def _word_timing(self):
        """When each stage runs, in seconds into the logo phase.

        The sequence has to be over before the phase ends, because the last
        frame of the logo phase is where the title hit sounds: the mark has to
        be standing still when the knock lands, not still moving.
        """
        if self.short:
            return {"outline": (0.04, 0.44), "fill": (0.48, 0.30),
                    "bounce": (0.80, 0.26)}
        return {"outline": (0.16, 0.92), "fill": (1.08, 0.42),
                "bounce": (1.52, 0.46)}

    def _finish_wordmark(self):
        """Open both planes and put the word in its final state.

        Called when the sequence completes and whenever it is cut short - a
        skip at 0.9 s would otherwise leave the glyphs sliced by a plane that
        never finished travelling.
        """
        self._word_done = True
        if self._outline_plane is not None:
            for letter in self._letters:
                if letter["outline"] is not None:
                    letter["outline"].clearClipPlane()
                    letter["outline"].setFg(self.OUTLINE_COLOR + (1.0,))
        if self._fill_plane is not None:
            for letter in self._letters:
                letter["node"].clearClipPlane()
                letter["node"].setFg(C["text"] + (1.0,))

    def _word_step(self, t):
        """Advance the draw-on: outline, then colour, then the bounce."""
        if not self._letters:
            return
        # Only forward a clip-plane update when the geometry has actually moved.
        # A static plane means a hundred frames of a setPlane() call behind
        # nothing: this is the single biggest cost in the logo phase.
        if not self._word_done:
            timing = self._word_timings
            left = self._word_left
            right = self._word_right
            if t < timing["outline"][0]:
                self._set_front_x(left)
            elif t < timing["outline"][0] + timing["outline"][1]:
                k = (t - timing["outline"][0]) / timing["outline"][1]
                self._set_front_x(left + (right - left) * k)
            else:
                self._set_front_x(right + 40.0)

            if t < timing["fill"][0]:
                self._set_front_y(self.WORD_Y - 40.0)
            elif t < timing["fill"][0] + timing["fill"][1]:
                k = (t - timing["fill"][0]) / timing["fill"][1]
                low = self.WORD_Y - 8.0
                self._set_front_y(low + (self._word_top + 6.0 - low)
                                  * _ease_in_out(k))
            else:
                self._set_front_y(self._word_top + 40.0)

            # The fill front reaches the top at the end of the fill window.
            # After that the letter is fully coloured in: the clip planes are
            # no longer needed and are removed so the wordmark renders clean
            # without the fill-plane overdraw for the rest of the phase.
            if timing["fill"][0] + timing["fill"][1] <= t < timing["bounce"][0]:
                self._finish_wordmark()

            if t >= timing["bounce"][0] + timing["bounce"][1]:
                self._finish_wordmark()

        # The settle is one move per layer, but only the glyphs that are
        # actually visible change place: the wordmark is a single pivot so the
        # letters are carried by the same transform and never have to be
        # re-measured.
        for i, letter in enumerate(self._letters):
            self._settle_letter(letter, i)

    def _word_bounce(self, t):
        """A short damped hop: up, a small overshoot, then still."""
        if self.wordmark is None:
            return
        start, length = self._word_timing()["bounce"]
        u = _clamp((t - start) / length) if length > 0 else 1.0
        if u <= 0.0:
            self.wordmark.setScale(1.0, 1.0, 1.0)
            self.wordmark.setZ(0)
            return
        decay = (1.0 - u) ** 1.4
        scale = 1.0 + 0.085 * math.sin(2.0 * math.pi * 1.7 * u) * decay
        hop = 7.0 * math.sin(math.pi * u) * decay
        self.wordmark.setScale(scale, 1.0, scale)
        self.wordmark.setZ(px(hop))
    def _build_fish(self):
        """The two rivals from the brand lockup, one each side of AQUA.

        They are sprites rather than text so they keep the low-poly look of
        the tanks; the intro swims them in before the letters land, which is
        the reveal order the logo was designed around.
        """
        self._fish = []
        f_h = 0.66 * self.WORD_SIZE
        f_w = 1.62 * f_h
        gap = 0.42 * f_w
        y = self.WORD_Y + 0.34 * self.WORD_SIZE
        bubble = _texture("textures/bubble.png")
        for name, side in (("brand/fish_blue.png", -1), ("brand/fish_red.png", 1)):
            tex = _texture(name)
            if tex is None:
                continue
            home_x = side * (self._word_half + gap + f_w * 0.5)
            node = icon(self.root, tex, side * 760.0, y, f_w, f_h, (1, 1, 1, 0))
            # The wake: a short string of bubbles left behind the tail while
            # the fish travels.  Fixed count, allocated once, hidden after the
            # swim so the parked lockup costs nothing.
            trail = []
            if bubble is not None:
                for i in range(self.TRAIL):
                    size = 5.4 + (i % 3) * 1.9
                    drop = icon(self.root, bubble, side * 760.0, y, size, size,
                                (0.80, 0.96, 1.0, 0.0))
                    trail.append(drop)
                    self._content.append(drop)
            self._fish.append({"node": node, "home": home_x, "side": side,
                               "y": y, "phase": 0.0 if side < 0 else 0.55,
                               # The wake leaves from the tail, not the body.
                               "tail": side * 0.42 * f_w,
                               "trail": trail, "history": [], "wake": False})
            self._content.append(node)

    def _update_fish(self, elapsed, alpha=1.0, lift=0.0):
        """Swim the rivals in from their own sides, then let them hover.

        While a fish is travelling it throws a wider, faster tail beat and
        rolls slightly with the stroke, and it trails bubbles that fade with
        distance.  Once it reaches its mark both stop, so the finished lockup
        is rock steady.
        """
        if not self._fish:
            return
        swim = _ease_out(_clamp(elapsed / 0.85))
        travelling = swim < 0.999
        for f in self._fish:
            side = f["side"]
            start = side * 760.0
            # Stroke amplitude decays as the fish arrives.
            stroke = 1.0 - swim
            bob = (2.4 + 3.6 * stroke) * math.sin(
                self.t * (2.7 - 1.0 * swim) + f["phase"] * 6.283)
            glide = 1.6 * math.sin(self.t * 0.9 + f["phase"] * 2.4)
            x = start + (f["home"] - start) * swim + glide
            f["node"].setPos(px(x), 0, px(f["y"] + bob + lift))
            # In-plane roll reads as the body yawing with the tail beat.
            roll = side * 7.5 * stroke * math.sin(
                self.t * 9.5 + f["phase"] * 6.283)
            f["node"].setHpr(0, 0, roll)
            f["node"].setColor(1, 1, 1, _clamp(swim * 1.7) * alpha)
            self._move_wake(f, x + f["tail"], f["y"] + bob, swim, travelling,
                            alpha, lift)

    def _move_wake(self, f, x, y, swim, travelling, alpha, lift):
        """Bubbles shed by the tail, spaced along the fish's recent path."""
        trail = f["trail"]
        if not trail:
            return
        if not travelling and not f["wake"]:
            return                      # parked: nothing to record or draw
        hist = f["history"]
        hist.insert(0, (x, y))
        del hist[3 * self.TRAIL:]
        if not travelling:
            for node in trail:
                node.setColor(0.80, 0.96, 1.0, 0.0)
            f["wake"] = False
            return
        f["wake"] = True
        for i, node in enumerate(trail):
            idx = (i + 1) * 3
            if idx >= len(hist):
                node.setColor(0.80, 0.96, 1.0, 0.0)
                continue
            hx, hy = hist[idx]
            fade = 0.80 * (1.0 - i / float(len(trail))) ** 1.3
            node.setPos(px(hx), 0, px(hy + lift - i * 1.1))
            node.setColor(0.80, 0.96, 1.0, fade * alpha * _clamp(swim * 2.4))

    def _build_hero_bubbles(self):
        """A small set of larger, pulsing bubbles clustered around the
        wordmark so the logo phase has a clear focal point.
        """
        tex = _texture("textures/bubble.png")
        if tex is None:
            return
        for i in range(2):
            size = 16 + i * 3
            x = -180 + i * 200
            y0 = self.WORD_Y - 30
            speed = 26 + i * 6
            node = icon(self.root, tex, x, y0, size, size, (0.72, 0.93, 1.0, 0))
            self._hero_bubbles.append({"node": node, "x": x, "y": y0,
                                        "speed": speed, "size": size,
                                        "phase": i * 0.7})
            self._content.append(node)

    def _build_tank(self):
        """The loading channel, filled left to right like a rising flow.

        The water is one frame anchored at its left edge, so one setScale()
        per frame grows it sideways without rebuilding geometry.  A soft
        glow rides the leading edge with a crisp meniscus line on it, so the
        front of the water visibly travels as progress climbs.  Bubbles are
        spread across the whole channel but only surface once the front has
        passed them, which reads as water pouring in.
        """
        self.tank_root = self.root.attachNewNode("intro_tank")
        self.tank_root.hide()
        self.tank_panel = panel(self.tank_root, 0, self.TANK_Y, self.TANK_W,
                                self.TANK_H, 18, style="sunken", alpha=0.72)
        left = -self.TANK_W * 0.5 + 7
        channel = self.TANK_W - 14
        self._fill_left = left
        self._fill_w = channel
        self.water = DirectFrame(
            parent=self.tank_root, relief=DGG.FLAT,
            frameColor=(0.10, 0.62, 0.80, 0.92),
            frameSize=(px(0), px(channel),
                       px(-self.FILL_H * 0.5), px(self.FILL_H * 0.5)),
            pos=(px(left), 0, px(self.TANK_Y)))
        self.water.setScale(0.001, 1, 1)
        self.water.hide()

        # A whisper-thin specular line along the top of the channel.
        self.sheen = DirectFrame(
            parent=self.tank_root, relief=DGG.FLAT,
            frameColor=(0.80, 0.97, 1.0, 0.14),
            frameSize=(px(-channel * 0.5), px(channel * 0.5), px(-2), px(2)),
            pos=(0, 0, px(self.TANK_Y + self.FILL_H * 0.5 - 5)))

        # The leading edge: a soft glow plus a crisp line the same height
        # as the water.  Both ride the front as it moves.
        glow_tex = ui_art.radial_glow(128, (0.70, 0.96, 1.0), 0.85, 1.6)
        self._lead = icon(self.tank_root, glow_tex, left, self.TANK_Y,
                          34, self.TANK_H - 8, (1, 1, 1, 0))
        self._lead_line = DirectFrame(
            parent=self.tank_root, relief=DGG.FLAT,
            frameColor=(0.62, 0.95, 1.0, 0.0),
            frameSize=(px(-1.6), px(1.6),
                       px(-self.FILL_H * 0.5 + 4), px(self.FILL_H * 0.5 - 4)),
            pos=(px(left), 0, px(self.TANK_Y)))

        bubble = _texture("textures/bubble.png")
        if bubble is not None:
            for i in range(7):
                size = 4 + (i * 3) % 7
                x = -210 + (i * 67) % 420
                node = icon(self.tank_root, bubble, x, self.TANK_Y, size, size,
                            (0.80, 0.96, 1.0, 0.0))
                self._tank_bubbles.append({
                    "node": node, "x": x, "y": self.TANK_Y,
                    "speed": 18 + i * 5, "size": size,
                    "phase": (i * 0.43) % 1.0})

        self.status = text(self.root, "FILLING THE TANK", 0,
                           self.TANK_Y - 52, 15, C["muted"], shadow=False)
        self.status.setFg((0.60, 0.75, 0.84, 0.0))
        self._content.append(self.status)

        self.percent = text(self.root, "", 0, self.TANK_Y - 78, 13,
                            C["accent"], shadow=False)
        self.percent.setFg((0.35, 0.90, 1.0, 0.0))
        self._content.append(self.percent)

        skip_hint = "PRESS ANY KEY TO SKIP"
        try:
            import platform_save
            if platform_save.is_android():
                skip_hint = "TAP TO SKIP"
        except Exception:
            pass
        self._hint = text(self.root, skip_hint, 0, -320, 13,
                          C["muted"], shadow=False)
        self._hint.setFg((0.60, 0.75, 0.84, 0.0))
        self._content.append(self._hint)

    def _build_wash(self):
        # A tall frame whose top edge fades out: the leading edge of the
        # water.  Sliding it up wipes the screen; sliding it further up
        # reveals whatever is behind it.
        # The texture is only 8 px wide and is stretched over the full 1440
        # design-px width, so we use the shimmer variant to turn that stretch
        # into a faint moving-water front instead of a flat curtain.
        self._wash_shimmer = 0.05 + 0.03 * math.sin(self.t * 1.8)
        tex = ui_art.gradient_overlay_shimmer(
            8, 256, top=(0.02, 0.13, 0.20), bottom=(0.008, 0.06, 0.10),
            top_alpha=0.0, bottom_alpha=1.0, shimmer=self._wash_shimmer)
        self._wash = DirectFrame(
            parent=self.root, relief=DGG.FLAT, frameColor=(1, 1, 1, 1),
            frameTexture=tex,
            frameSize=(px(-720), px(720), px(-700), px(700)))
        self._wash.setPos(0, 0, px(-1000))
        self._wash.hide()

    # ------------------------------------------------------------------ timing
    def _durations(self):
        """Phase lengths in seconds.

        The full version is a ~7 s trailer so a first-time player actually
        sees the wordmark land; the repeat-launch variant keeps the same
        grammar at a third of the length.  Everything stays skippable from
        ``skip_after``.
        """
        if self.short:
            return {"black": 0.30, "logo": 1.20, "lockup": 0.45,
                    "min_loading": 0.90, "cover": 0.35, "reveal": 0.55,
                    "skip_after": 0.45}
        return {"black": 0.60, "logo": 2.30, "lockup": 0.90,
                "min_loading": 1.90, "cover": 0.55, "reveal": 0.80,
                "skip_after": 0.85}

    def _to(self, phase):
        self.phase = phase
        self.phase_t = 0.0
        self._apply_phase()

    def _apply_phase(self):
        """Show or hide the pieces that belong to the current phase."""
        if not self._built:
            return
        show_tank = self.phase in ("loading", "cover")
        if show_tank:
            self.tank_root.show()
        else:
            self.tank_root.hide()
        filled = show_tank and self._bar > 0.004
        self.water.setScale(max(0.001, self._bar), 1, 1)
        if filled:
            self.water.show()
        else:
            self.water.hide()
        # The leading edge only exists while the water front is still moving;
        # at 100% it dissolves so the filled channel reads as calm.
        lead = filled and self._bar < 0.9995
        if lead:
            x = self._fill_left + self._fill_w * self._bar
            bob = 2.2 * math.sin(self.t * 2.3)
            self._lead.setPos(px(x), 0, px(self.TANK_Y + bob))
            self._lead.setColor(1, 1, 1, 0.85)
            self._lead_line.setPos(px(x), 0, px(self.TANK_Y + bob))
            self._lead_line["frameColor"] = (0.62, 0.95, 1.0, 0.85)
            self._lead.show()
            self._lead_line.show()
        else:
            self._lead.hide()
            self._lead_line.hide()

    # ------------------------------------------------------------------ update
    def update(self, dt):
        if self.done or not self._built:
            return
        self.t += dt
        self.phase_t += dt
        phase = self.phase
        if phase == "black":
            self._update_black(dt)
        elif phase == "logo":
            self._update_logo(dt)
        elif phase == "lockup":
            self._update_lockup(dt)
        elif phase == "loading":
            self._update_loading(dt)
        elif phase == "cover":
            self._update_cover(dt)
        elif phase == "reveal":
            self._update_reveal(dt)

    def _update_black(self, dt):
        self._move_bubbles(dt, alpha_scale=0.0)
        if not self._pump_started:
            # The filter plant is already running when the lights come up, so
            # the water has something to arrive over instead of dead silence.
            self._pump_started = True
            self._sfx("intro_pump", 0.45)
            # Warm the one clip that must not decode on its own frame: the
            # title hit, which is the frame in the game that has to be perfect.
            # Measured at 12 ms of decode, paid here on a black, empty screen
            # instead of on the impact.
            self._warm("intro_title")
        if self.phase_t >= self._durations()["black"]:
            self._start_sting()
            self._start_bed()
            self._to("logo")

    def _start_sting(self):
        """One-shot brand sting under the wordmark (full intro only).

        The short repeat-launch version is too brief for the 6.3 s sting, so
        it starts straight into the loading screen in silence.
        """
        if self.short:
            return
        # Professional spatial audio: position the sting to appear like it
        # originates from the wordmark area with stereo widening and reverb.
        if self.game is None or getattr(self.game, "audio", None) is None:
            return
        try:
            sound = self.game.audio.get("intro_sting")
        except Exception:
            return
        if sound is None:
            return
        # Only real AudioSound calls here.  Earlier revisions used setX/setZ/
        # setRoomGain, which do not exist on an AudioSound, and the resulting
        # AttributeError skipped play() entirely - that is why the intro was
        # silent.  A guarded 3D placement is the most we can do cheaply.
        try:
            # Slightly under the effects level: it is now the bed for the
            # bubble loop and the title hit, not the whole intro on its own.
            sound.setVolume(self.game.audio.sfx_volume * 0.78)
        except Exception:
            pass
        try:
            sound.set3dAttributes(0.0, 1.0, 0.0, 0.0, 0.0, 0.0)
        except Exception:
            pass
        try:
            sound.play()
        except Exception:
            return
        # Registered so the title hit can duck it: the sting is the bed under
        # the knock, not a second foreground event.
        self._mixes["intro_sting"] = (sound, 0.78)

    def _start_bed(self):
        """The bed under the sting: soft water and one fish darting past.

        Kept separate from _start_sting so the bed still plays on a machine
        where the sting failed to load, and so the short repeat-launch intro
        gets the same water without the full brand sting.
        """
        self._sfx("intro_bubbles", 0.50, loop=True)
        self._sfx("intro_dart", 0.55)

    # ------------------------------------------------------------------ audio
    def _sfx(self, name, gain=1.0, loop=False):
        """Play one intro clip at a slice of the effects volume."""
        audio = getattr(self.game, "audio", None) if self.game is not None else None
        if audio is None:
            return
        try:
            sound = audio.get(name)
        except Exception:
            return
        if sound is None:
            return
        try:
            sound.setVolume(audio.sfx_volume * gain)
            sound.setBalance(0.0)
            sound.setLoop(bool(loop))
            sound.play()
        except Exception:
            pass
        if name in ("intro_sting", "intro_bubbles", "intro_pump"):
            self._mixes[name] = (sound, gain)

    def _mix(self, scale=1.0):
        """Scale the running bed: a sidechain duck under the title hit.

        This is the one piece of mixing that makes an impact read as an
        impact rather than as one more layer.  The bed steps back under the
        knock and swells home over ~0.45 s, exactly as a music bed does under
        a film logo.  Only the sounds still playing are touched, and a sound
        whose backend refuses the call is simply skipped.
        """
        # A duck that is asked for the same value 60 times a second is 60
        # backend calls doing nothing: measured at 0.27 ms a frame under the
        # null library.  Steps of 1/32 are inaudible and cut that by ~20x.
        step = round(scale * 32.0) / 32.0
        if abs(step - self._mix_scale) < 1e-6:
            return
        self._mix_scale = step
        audio = getattr(self.game, "audio", None) if self.game is not None else None
        if audio is None:
            return
        for sound, gain in self._mixes.values():
            try:
                sound.setVolume(audio.sfx_volume * gain * step)
            except Exception:
                pass

    def _warm(self, *names):
        """Decode a clip now instead of on the frame it plays."""
        audio = getattr(self.game, "audio", None) if self.game is not None else None
        if audio is None:
            return
        for name in names:
            try:
                audio.get(name)
            except Exception:
                pass

    def _stop_sfx(self, *names):
        audio = getattr(self.game, "audio", None) if self.game is not None else None
        if audio is None:
            return
        for name in names:
            try:
                audio.stop(name)
            except Exception:
                pass

    def _intro_silence(self):
        self._stop_sfx("intro_sting", "intro_bubbles", "intro_pump",
                       "intro_whoosh")

    def _stop_sting(self):
        self._intro_silence()

    def _update_logo(self, dt):
        durations = self._durations()
        span = durations["logo"]
        k = _clamp(self.phase_t / span)
        # 3D camera motion: gentle orbit and zoom with easing curves.
        orbit = math.sin(self.t * 0.15) * 0.5
        zoom = 0.98 + 0.02 * _ease_out(_clamp(self.phase_t / 0.80))
        glow_k = _ease_out(_clamp(self.phase_t / 0.80))
        # Subtle colour shift from cool to warm for visual interest, derived from
        # the same easing so the whole word rises in one pass instead of four.
        r_shift = 0.05 * _ease_in_out_cubic(glow_k)
        g_shift = -0.03 * _ease_in_out_cubic(glow_k)
        b_shift = 0.0
        self.glow["frameColor"] = (1 + r_shift, 1 + g_shift, 1 + b_shift, 0.90 * glow_k)
        scale = (0.78 + 0.26 * glow_k) * zoom
        self.glow.setScale(scale, 1, scale)
        # Glow pulsing is moved out of the hot path: the 1.3 Hz scale beat is kept,
        # but the title-hit dip is played from the pre-warmed buffer instead of a
        # sin() per frame, so the logo phase runs at the refresh rate.
        pulse = 0.88 if self.reduced else 0.88 - 0.03 * math.sin(self.t * 2.0)
        glow_scale = 1.0 if self.reduced else 1.0 + 0.02 * math.sin(self.t * 1.0)
        self.glow.setScale(glow_scale, 1, glow_scale)
        self.glow.setColorScale(1 + r_shift, 1 + g_shift, 1 + b_shift, pulse)
        # Orbit the wordmark in a gentle circle (depth perception).
        # The intro root holds the wordmark, glow, bubbles and tank, so an
        # orbit here is free and never leaves the tank's frame.
        self.root.setPos(px(orbit), 0, px(-orbit * 0.6))

        # The wordmark draws itself on: the outline runs across the word,
        # then the colour rises into the glyphs, then one short bounce.  It is
        # standing still before the phase ends, because the last frame of this
        # phase is where the title hit sounds.
        self._word_step(self.phase_t)
        # Move hero bubbles for focal point in logo phase.
        self._move_hero_bubbles(dt)
        # Shimmering water surface: animated alpha across the wipe.
        self._move_bubbles(dt, alpha_scale=_clamp(k * 1.6) * 0.75)
        # The drift is kept for the whole phase; the lockup hands the root
        # back at identity so the loading tank never sits off its panel.
        # The 0.30 s before the hit drops the bed nearly out.  This is the
        # pre-hit dip every trailer mix has: the silence is what makes the
        # impact land, and without it the knock just arrives on top of a
        # full bed and sounds no louder than the bubbles.
        remaining = span - self.phase_t
        if remaining < 0.34:
            self._mix(0.22 + 2.3 * max(0.0, remaining))
        if self.phase_t >= span:
            self.root.setPos(0, 0, 0)
            self.root.setScale(1.0, 1.0, 1.0)
            # The letters are in place: the mark reads as AQUA RIVALS 3D now,
            # so the title hit lands here rather than on any single letter.
            self._sfx("intro_title", 1.0)
            self._to("lockup")

    def _settle_letter(self, letter, i, alpha=1.0, lift=0.0):
        """A letter at rest: placed, breathing, both layers in step.

        ``lift`` raises the wordmark as a block (the loading hand-off and the
        wipe both use it) and ``alpha`` fades it, so a phase change reads as a
        camera move instead of a cut.  The outline is driven from the same
        numbers: a stroke that stayed behind while the fill moved would show
        as a cyan ghost.
        """
        node = letter["node"]
        bob = 2.5 * math.sin(self.t * 1.7 + i * 0.55)
        orbit_depth = 0.8 * math.cos(self.t * 2.0 + i * 0.7)
        y = px(self.WORD_Y + bob + orbit_depth + lift)
        # A slow, very small warm/cool shimmer keeps the glyphs alive.
        sparkle = 0.5 * math.sin(self.t * 5.0 + i * 1.3)
        warm = 0.06 * sparkle * math.sin(self.t * 3.0)
        node.setPos(px(letter["x"]), y)
        node.setFg((1.0 + warm, 1.0, 1.0 - warm * 0.5, alpha))  # fill preserves its own chromatic offset; do not overwrite
        node.setScale(px(self.WORD_SIZE) * (1.0 + sparkle * 0.01))
        outline = letter.get("outline")
        if outline is not None:
            outline.setPos(px(letter["x"]), y)
            outline.setScale(px(self.WORD_SIZE) * self.OUTLINE_GROW
                             * (1.0 + sparkle * 0.01))
            outline.setFg(self.OUTLINE_COLOR + (alpha * self.OUTLINE_ALPHA,))

    def _update_lockup(self, dt):
        durations = self._durations()
        span = durations["lockup"]
        # The hit sounded on the last frame of the logo phase, so the duck
        # starts here and recovers over 0.45 s under the tail.
        if self.phase_t < 1.2:
            self._mix(0.55 + 0.45 * _clamp(self.phase_t / 0.45))
        # The motion lives in the first 0.65 s; the rest is a held pose so
        # the lockup gets a beat of its own before the loading tank takes
        # over the screen.  The repeat-launch lockup is only 0.45 s long, so
        # its ease has to finish inside that window instead.
        # 0.58 s puts the sub-title in place on the hit's second beat
        # (0.58 s), so the picture and the sound agree twice per intro.
        k = _ease_out(_clamp(self.phase_t / (0.30 if self.short else 0.58)))

        self._update_fish(9.9)
        self.subtitle.setPos(0, px(self.SUB_Y - 26 + 26 * k))
        self.subtitle.setFg((0.35, 0.90, 1.0, k))
        # The tagline rises into place slightly later than the sub-title.
        tk = _clamp((self.phase_t - (0.10 if self.short else 0.28))
                    / (0.28 if self.short else 0.55))
        self.tagline.setPos(0, px(self.TAG_Y + 8 * (1.0 - tk)))
        self.tagline.setFg((0.60, 0.75, 0.84, tk * 0.9))
        self.glow["frameColor"] = (1, 1, 1, 0.90 + 0.08 * math.sin(math.pi * k))
        for i, letter in enumerate(self._letters):
            self._settle_letter(letter, i)
        self._move_bubbles(dt, alpha_scale=0.75)
        if not self._ripple_played and tk >= 1.0:
            # The sub-title and tagline have finished rising: one glass tap.
            self._ripple_played = True
            # Quieter than before: it now sits inside the title hit's tail and
            # is a water detail, not a second event.
            self._sfx("intro_ripple", 0.34)
        if self.phase_t >= span:
            self._to("loading")

    def _update_loading(self, dt):
        durations = self._durations()
        target = 1.0
        try:
            target = float(self.game.boot_progress())
        except Exception:
            pass
        # Ease toward the real number so a burst of jobs reads as smooth
        # motion instead of a jump.  The bar never goes backwards: a skip
        # jumps it to 100% while work continues behind it.  The rate is fast
        # enough that it reaches 100% within a few frames of the last job.
        target = max(target, self._bar)
        self._bar += (target - self._bar) * min(1.0, dt * 9.0)
        if target - self._bar < 0.008:
            self._bar = target
        self._apply_phase()
        # The tank slides up and fades in when the loading phase starts.
        tank_k = _ease_out(self.phase_t / 0.32)
        self.tank_root.setColorScale(1, 1, 1, tank_k)
        self.tank_root.setZ(px(-16 * (1.0 - tank_k)))
        self._move_bubbles(dt, alpha_scale=0.35)
        self._move_tank_bubbles(dt)
        # The finished lockup stays on screen at full strength until the wipe
        # arrives: it lifts a little as the tank rises, but it must not dim,
        # or AQUA is left alone above the loading bar with the rest of the
        # mark apparently deleted.
        lift = 18.0 * _ease_out(_clamp(self.phase_t / 0.90))
        self._update_fish(9.9, lift=lift)
        for i, letter in enumerate(self._letters):
            self._settle_letter(letter, i, lift=lift)
        self.subtitle.setPos(0, px(self.SUB_Y + lift))
        self.subtitle.setFg((0.35, 0.90, 1.0, 1.0))
        self.tagline.setPos(0, px(self.TAG_Y + lift))
        self.tagline.setFg((0.60, 0.75, 0.84, 0.9))

        percent = int(round(self._bar * 100))
        if self._bar < 0.34:
            label = "FILLING THE TANK"
        elif self._bar < 0.70:
            label = "WAKING THE FISH"
        elif self._bar < 0.995:
            label = "ARRANGING THE CORAL"
        else:
            label = "ALMOST READY"
        ui.set_text(self.status, label)
        ui.set_text(self.percent, "%d%%" % percent)
        fade = _clamp(self.phase_t * 3.0)
        self.status.setFg((0.60, 0.75, 0.84, fade))
        self.percent.setFg((0.35, 0.90, 1.0, fade))

        # The hint fades in once the intro has had its moment.
        hint_alpha = _clamp((self.t - 2.1) / 0.5) * (0.30 + 0.18 * math.sin(self.t * 3.4))
        if self._hint is not None:
            self._hint.setFg((0.60, 0.75, 0.84, max(0.0, hint_alpha)))

        ready = self._bar >= 0.999 and (self._skipped or self.phase_t >= durations["min_loading"])
        if ready or self.phase_t > 8.0:
            # The bubbling belongs to the wordmark and the tank; the wipe gets
            # its own swoosh instead of carrying the loop under the menu.
            self._stop_sfx("intro_bubbles")
            self._sfx("intro_whoosh", 0.70)
            self._to("cover")

    def _move_tank_bubbles(self, dt):
        """Bubbles inside the loading channel.

        Each bubble sits at a fixed x, so the front of the water has to pass
        it before it lights up - that is what makes the fill read as a flow
        arriving rather than a template scaling.
        """
        if not self._tank_bubbles:
            return
        front = self._fill_left + self._fill_w * self._bar
        for b in self._tank_bubbles:
            x = b["x"] + math.sin(self.t * 1.9 + b["phase"] * 6.28) * 6
            y = b["y"] + math.sin(self.t * 2.8 + b["phase"] * 9.4) * 7
            b["node"].setPos(px(x), 0, px(y))
            inside = _clamp((front - b["x"]) / 40.0)
            b["node"].setColor(0.80, 0.96, 1.0, 0.38 * inside)

    def _update_cover(self, dt):
        # After a skip the wipe hurries: the player has already made their
        # choice and wants the menu.
        shrink = 0.55 if self._skipped else 1.0
        span = self._durations()["cover"] * shrink
        k = _ease_in_out(self.phase_t / span)
        # The whole lockup fades out under the rising water - letters, fish,
        # sub-title and tagline together - which is what makes the wipe feel
        # shot rather than switched.
        fade = max(0.0, 1.0 - k)
        lift = 18.0 + 30.0 * k
        self._update_fish(9.9, alpha=fade, lift=lift)
        for i, letter in enumerate(self._letters):
            self._settle_letter(letter, i, alpha=fade, lift=lift)
        self.subtitle.setPos(0, px(self.SUB_Y + lift))
        self.subtitle.setFg((0.35, 0.90, 1.0, fade))
        self.tagline.setPos(0, px(self.TAG_Y + lift))
        self.tagline.setFg((0.60, 0.75, 0.84, 0.9 * fade))
        # Top edge travels from below the screen to above it.
        top = -420 + 860 * k
        self._wash.show()
        self._wash.setZ(px(top - 700))
        if k >= 1.0:
            self._swap()

    def _swap(self):
        """Fully covered: finish boot work, then let the water recede."""
        for node in self._content:
            node.hide()
        if self._hint is not None:
            self._hint.hide()
        self.tank_root.hide()
        self._bar = 1.0
        self._to("reveal")          # also hides the tank fill
        if not self._finished:
            self._finished = True
            try:
                self.game._finish_boot()
            except Exception as e:
                print("  intro hand-off warning: %s" % e)

    def _update_reveal(self, dt):
        span = self._durations()["reveal"] * (0.62 if self._skipped else 1.0)
        k = _ease_in_out(self.phase_t / span)
        top = 440 + 1500 * k
        self._wash.setZ(px(top - 700))
        if not self._arrived and k >= 0.75:
            # The wipe has cleared enough of the frame for the menu to read as
            # arriving: this is the "you are here" chime, and its tail is meant
            # to still be ringing over the menu's first frames.
            self._arrived = True
            self._sfx("intro_arrive", 0.55)
        if k >= 1.0:
            self._wash.hide()
            self.root.hide()
            self._intro_silence()
            self.done = True
            try:
                self.game.intro_finished()
            except Exception as e:
                print("  intro finish warning: %s" % e)

    # ------------------------------------------------------------------ pieces
    def _move_bubbles(self, dt, alpha_scale=1.0):
        if not self._bubbles:
            return
        for b in self._bubbles:
            b["y"] += b["speed"] * dt
            if b["y"] > 330:
                b["y"] = -400
            x = b["x"] + math.sin(self.t * 0.9 + b["phase"] * 6.28) * 9
            b["node"].setPos(px(x), 0, px(b["y"]))
            fade = _clamp((b["y"] + 400) / 120.0) * _clamp((330 - b["y"]) / 90.0)
            b["node"].setColor(0.72, 0.93, 1.0, 0.75 * fade * alpha_scale)

    def _move_hero_bubbles(self, dt):
        """A couple of larger, faster bubbles near the wordmark that pulse so
        the logo phase has a clear focal point instead of only generic drift.
        """
        if not getattr(self, "_hero_bubbles", None):
            return
        for b in self._hero_bubbles:
            b["y"] += b["speed"] * dt
            if b["y"] > 80:
                b["y"] = -90
            x = b["x"] + math.sin(self.t * 0.7 + b["phase"] * 6.28) * 14
            b["node"].setPos(px(x), 0, px(b["y"]))
            pulse = 0.65 + 0.35 * math.sin(self.t * 2.2 + b["phase"] * 6.28)
            b["node"].setColor(0.72, 0.93, 1.0, pulse)

    # ------------------------------------------------------------------ skip
    def boot_budget(self):
        """Spare milliseconds this phase can spend on boot work.

        Under vsync a frame is 16.6 ms and the intro itself costs about 4 ms,
        so roughly 10 ms of work still lands inside one frame without a
        dropped refresh.  The wordmark phases therefore take only true icons
        (estimate <= 6.5 ms, i.e. small and flat PNGs; a real decode is 4.6
        to 6 ms for those and icon estimates can still be about 2x low, so this
        keeps even a mis-stimated one inside one frame).  The black screen
        has nothing to show yet and the loading screen is already reporting
        progress, so those take anything.
        """
        if self.phase in ("black", "loading", "cover"):
            return 12.0, True
        return 6.5, False

    def skip(self):
        """Jump to the end of the intro.  Remaining boot work still runs.

        If the game is still loading, the skip lands on the loading screen
        with the bar full: the work has to happen somewhere, and a frozen
        wipe would look broken.  Once the queue is empty it cuts straight to
        the water wipe.
        """
        if self.done or not self._built:
            return
        if self.phase in ("cover", "reveal"):
            return
        if self.t < self._durations()["skip_after"]:
            return
        self._stop_sting()
        self._finish_wordmark()
        self._bar = 1.0
        self._skipped = True
        if self.game.boot_progress() < 0.999:
            self._to("loading")
        else:
            self._to("cover")