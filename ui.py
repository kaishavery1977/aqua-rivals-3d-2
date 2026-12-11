"""Reusable interface pieces: widgets and the gameplay HUD.

The UI lives in Panda3D's aspect2d space.  One design unit is one pixel at the
1280x720 reference resolution, so positions read like a normal layout file.
"""

from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectFrame
from direct.gui.OnscreenText import OnscreenText
from direct.showbase import ShowBaseGlobal
from panda3d.core import MouseButton, TextNode, TransparencyAttrib

import art3d
import mission_manager
import settings
import ui_art
import ui_theme

U = 1.0 / 360.0

_FONT_CACHE = {}
_FONT_INITED = False

C = settings.UI


def blend(root):
    """Turn on alpha blending for a whole 2D overlay."""
    root.setTransparency(TransparencyAttrib.MAlpha)
    root.setDepthTest(False)
    root.setDepthWrite(False)
    return root


# ==========================================================================
# Safe text wrapper
# ==========================================================================

def text(parent, value, x, y, size=22, color=None, font="body", align="center",
         shadow=True, wordwrap=None):
    try:
        return _text_impl(parent, value, x, y, size, color, font, align, shadow, wordwrap)
    except Exception as e:
        print(f"UI.text warning: {e} (value={value!r})")
        return _fallback_text(parent, str(value)[:60], x, y, size, color or C["text"], align)


def _text_impl(parent, value, x, y, size, color=None, font="body", align="center",
         shadow=True, wordwrap=None):
    aligns = {"center": TextNode.ACenter, "left": TextNode.ALeft, "right": TextNode.ARight}
    if color is None:
        color = C["text"]
    try:
        node = OnscreenText(
            text=value, pos=(px(x), px(y)), scale=px(size), fg=rgba(color),
            font=font_obj(font), align=aligns.get(align, TextNode.ACenter),
            mayChange=True, shadow=(0, 0, 0, 0.72) if shadow else None,
            shadowOffset=(0.04, 0.04), parent=parent,
        )
        if wordwrap:
            node.setWordwrap(wordwrap / float(size))
        return node
    except Exception as e:
        print(f"UI._text_impl warning: {e} (value={value!r})")
        raise


def _fallback_text(parent, value, x, y, size, color, align="center"):
    try:
        node = OnscreenText(
            text=value, pos=(px(x), px(y)), scale=px(size),
            fg=rgba(color), mayChange=True, parent=parent,
        )
        if align == "left":
            node.setAlign(TextNode.ALeft)
        elif align == "right":
            node.setAlign(TextNode.ARight)
        return node
    except Exception:
        return None


def px(v):
    return v * U


def rgba(color, alpha=None):
    """Accept 3- or 4-component colours and always return RGBA."""
    if color is None:
        return (1, 1, 1, 1)
    if len(color) == 3:
        return (color[0], color[1], color[2], 1.0 if alpha is None else alpha)
    if alpha is not None:
        return (color[0], color[1], color[2], alpha)
    return (color[0], color[1], color[2], color[3])


def _get_font(kind="body"):
    """Return a TextNode font object, with a robust fallback if art3d.font fails.

    art3d.font() can fail during early import (for example if Panda3D's
    texture subsystem is not fully initialised yet).  This helper catches
    that and returns a real TextNode font so that OnscreenText is never
    passed a `None` font, which is what triggers the
        TypeError: NodePath.set_pos() argument 1 must be LVecBase3f, not tuple
    error from DirectGuiBase.__init__.
    """
    try:
        return art3d.font(kind)
    except Exception:
        from panda3d.core import TextNode as _TN
        tn = _TN("ui_fallback")
        tn.setText("Aa")
        return tn.getFont()


def font_obj(kind="body"):
    """Cached font accessor.  Only resolves real fonts after ShowBase is ready."""
    if not _FONT_INITED:
        return None
    if kind not in _FONT_CACHE:
        _FONT_CACHE[kind] = _get_font(kind) or _get_font("body")
    return _FONT_CACHE.get(kind)


def init_fonts():
    """Call once after ShowBase is ready to enable real font resolution."""
    global _FONT_INITED
    _FONT_INITED = True


# ==========================================================================
# Layout helpers
# ==========================================================================

def panel(parent, x, y, w, h, radius=18, top=None, bottom=None, alpha=None,
          border=None, border_alpha=None, bands=None, style=None,
          highlight=None, highlight_alpha=None, streak=0.0, inner_shadow=0.0,
          inner_rim=None, inner_rim_alpha=None, alpha_bottom=None):
    """A rounded panel.

    ``style`` selects one of :data:`ui_theme.SURFACE` (glass, brass, danger,
    sunken); explicit ``top`` / ``bottom`` / ``border`` arguments still win.
    ``bands`` bakes horizontal group tints and dividers into the same
    texture, so a structured panel costs exactly one draw call.
    """
    spec = ui_theme.SURFACE.get(style or "", {})
    if top is None:
        top = spec.get("top", (0.055, 0.18, 0.28))[:3]
    if bottom is None:
        bottom = spec.get("bottom", (0.015, 0.075, 0.13))[:3]
    if alpha is None:
        alpha = spec.get("top", (0, 0, 0, 0.93))[3] if spec else 0.93
    if border is None:
        border = spec.get("rim", C["stroke"])
    if border_alpha is None:
        border_alpha = border[3] if len(border) > 3 else 0.5
    if highlight is None:
        highlight = spec.get("highlight", (1, 1, 1, 0.0))[:3]
    if highlight_alpha is None:
        highlight_alpha = spec.get("highlight", (1, 1, 1, 0.0))[3] if spec else 0.0
    if inner_rim is None:
        inner_rim = spec.get("inner_rim", (1, 1, 1, 0.0))[:3]
    if inner_rim_alpha is None:
        inner_rim_alpha = spec.get("inner_rim", (1, 1, 1, 0.0))[3] if spec else 0.0
    try:
        tex = ui_art.rounded_texture(w, h, radius, top, bottom, alpha,
                                     border[:3], border_alpha, bands=bands,
                                     inner_highlight=highlight,
                                     inner_highlight_alpha=highlight_alpha,
                                     streak=streak, inner_shadow=inner_shadow,
                                     inner_rim=inner_rim,
                                     inner_rim_alpha=inner_rim_alpha,
                                     alpha_bottom=alpha_bottom)
        return DirectFrame(
            parent=parent, frameTexture=tex, frameColor=(1, 1, 1, 1), relief=DGG.FLAT,
            frameSize=(px(-w / 2), px(w / 2), px(-h / 2), px(h / 2)), pos=(px(x), 0, px(y)),
        )
    except Exception as e:
        print(f"UI.panel warning: {e}")
        return DirectFrame(
            parent=parent, frameColor=rgba(top or (0.05, 0.18, 0.28)), relief=DGG.FLAT,
            frameSize=(px(-w / 2), px(w / 2), px(-h / 2), px(h / 2)), pos=(px(x), 0, px(y)),
        )


def _button_textures(w, h, radius, top, bottom, rim, rim_alpha, variant):
    """Build the normal texture, plus a brighter hover texture for 2.0 kit
    buttons.  Hover is a texture swap, so it costs no extra geometry."""
    def make(t, b, ra, hi, st):
        return ui_art.rounded_texture(w, h, radius, t[:3], b[:3], 0.97,
                                      rim[:3], ra, inner_highlight=(1, 1, 1),
                                      inner_highlight_alpha=hi, streak=st,
                                      inner_rim=(1, 1, 1),
                                      inner_rim_alpha=0.16 + hi * 0.35)

    normal = make(top, bottom, rim_alpha, 0.22, 0.035)
    if variant is None:
        return normal, None
    top_h = ui_theme.mix(top, (1, 1, 1), 0.16)[:3]
    bottom_h = ui_theme.mix(bottom, (1, 1, 1), 0.08)[:3]
    hover = make(top_h, bottom_h, min(1.0, rim_alpha + 0.16), 0.34, 0.06)
    return normal, hover


def button(parent, x, y, w, h, label, command=None, size=22, color=None,
           accent=C["accent"], font="body", enabled=True, radius=None,
           top=None, bottom=None, variant=None):
    spec = ui_theme.BUTTON.get(variant or "")
    if spec:
        top = top or spec["top"]
        bottom = bottom or spec["bottom"]
        accent = spec["rim"]
        if color is None:
            color = spec["text"]
    try:
        color = color or C["text"]
        radius = radius if radius is not None else min(18, int(h * 0.30))
        rim_alpha = accent[3] if (spec and len(accent) > 3) else 0.55
        normal, hover = _button_textures(
            w, h, radius, top or (0.09, 0.28, 0.40),
            bottom or (0.03, 0.13, 0.21), accent, rim_alpha, variant)
        if hover is not None:
            frame_tex = (normal, normal, hover, normal)
            frame_col = ((1, 1, 1, 1), (0.86, 0.90, 0.94, 1),
                         (1, 1, 1, 1), (0.55, 0.60, 0.65, 1))
        else:
            frame_tex = normal
            frame_col = ((1, 1, 1, 1), (0.78, 0.90, 1.0, 1),
                         (0.86, 0.96, 1.0, 1), (0.55, 0.62, 0.68, 1))
        btn = DirectButton(
            parent=parent, frameTexture=frame_tex, relief=DGG.FLAT,
            frameColor=frame_col,
            frameSize=(px(-w / 2), px(w / 2), px(-h / 2), px(h / 2)),
            pos=(px(x), 0, px(y)),
            text=label, text_font=font_obj(font), text_scale=px(size),
            text_fg=rgba(color), text_pos=(0, -px(size * 0.34)),
            command=command if enabled else None,
            rolloverSound=None, clickSound=None,
            state=DGG.NORMAL if enabled else DGG.DISABLED,
            pressEffect=1,
        )
        return btn
    except Exception as e:
        print(f"UI.button warning: {e} (label={label!r})")
        return DirectButton(
            parent=parent, relief=DGG.FLAT,
            frameSize=(px(-w / 2), px(w / 2), px(-h / 2), px(h / 2)),
            pos=(px(x), 0, px(y)),
            text=label, text_scale=px(size), text_fg=rgba(color or C["text"]),
            command=command if enabled else None,
            state=DGG.NORMAL if enabled else DGG.DISABLED,
        )


def toggle(parent, x, y, on=False, command=None, w=104, h=40,
           accent=C["accent"], enabled=True):
    """A pill switch: the knob and both states are baked into the texture."""
    def state_tex(is_on):
        n = ui_art.pill_texture(w, h, is_on, False, accent[:3])
        hov = ui_art.pill_texture(w, h, is_on, True, accent[:3])
        return (n, n, hov, n)

    on_tex, off_tex = state_tex(True), state_tex(False)
    try:
        btn = DirectButton(
            parent=parent,
            frameTexture=on_tex if on else off_tex,
            frameColor=((1, 1, 1, 1), (0.90, 0.94, 1.0, 1),
                        (1, 1, 1, 1), (0.55, 0.60, 0.65, 1)),
            relief=DGG.FLAT,
            frameSize=(px(-w / 2), px(w / 2), px(-h / 2), px(h / 2)),
            pos=(px(x), 0, px(y)), text="",
            command=command if enabled else None,
            rolloverSound=None, clickSound=None,
            state=DGG.NORMAL if enabled else DGG.DISABLED,
            pressEffect=0,
        )
    except Exception as e:
        print(f"UI.toggle warning: {e}")
        return None
    btn.setPythonTag("toggle_on", bool(on))
    btn.setPythonTag("toggle_tex", (on_tex, off_tex))
    return btn


def set_toggle(btn, on):
    if btn is None:
        return
    on = bool(on)
    if btn.getPythonTag("toggle_on") == on:
        return
    btn.setPythonTag("toggle_on", on)
    textures = btn.getPythonTag("toggle_tex")
    if textures:
        btn["frameTexture"] = textures[0] if on else textures[1]


class Slider:
    """A click-and-drag value slider with a baked track and a lit knob.

    ``command(value)`` fires while dragging (preview), and ``on_release``
    fires once when the mouse is let go so callers can persist the value
    without writing the save file on every frame.
    """

    def __init__(self, parent, x, y, w, value=0.0, command=None, on_release=None,
                 height=14, knob_size=30, accent=C["accent"]):
        self.x = x
        self.y = y
        self.w = w
        self.height = height
        self.knob_size = knob_size
        self.command = command
        self.on_release = on_release
        self.value = max(0.0, min(1.0, float(value)))
        self._drag_task = None

        track_h = height + 8
        tex = ui_art.rounded_texture(
            w, track_h, track_h // 2, (0.006, 0.026, 0.042), (0.012, 0.048, 0.072),
            0.96, C["stroke"][:3], 0.30, inner_shadow=0.55,
            inner_rim=(0.35, 0.65, 0.78), inner_rim_alpha=0.20)
        self.track = DirectButton(
            parent=parent, frameTexture=tex,
            frameColor=((1, 1, 1, 1),) * 4, relief=DGG.FLAT,
            frameSize=(px(-w / 2), px(w / 2), px(-track_h / 2), px(track_h / 2)),
            pos=(px(x), 0, px(y)), text="", command=None,
            rolloverSound=None, clickSound=None, pressEffect=0,
        )
        self.fill = DirectFrame(
            parent=self.track, frameColor=rgba(accent), relief=DGG.FLAT,
            frameSize=(0, px(1), px(-height / 2 + 2), px(height / 2 - 2)))
        self.knob = DirectFrame(
            parent=self.track, frameTexture=ui_art.knob_texture(knob_size, accent[:3]),
            frameColor=(1, 1, 1, 1), relief=DGG.FLAT,
            frameSize=(px(-knob_size / 2), px(knob_size / 2),
                       px(-knob_size / 2), px(knob_size / 2)))
        self.track.bind(DGG.B1PRESS, self._press)
        self._layout()

    def _layout(self):
        travel = self.w - self.knob_size
        self.knob.setPos(px(-self.w / 2 + self.knob_size / 2 + travel * self.value), 0, 0)
        left = -self.w / 2 + 3
        right = left + (self.w - 6) * self.value
        if right - left < 0.5:
            self.fill.hide()
        else:
            self.fill.show()
            self.fill["frameSize"] = (px(left), px(right),
                                      px(-self.height / 2 + 2),
                                      px(self.height / 2 - 2))

    def set(self, value, fire=True):
        value = max(0.0, min(1.0, float(value)))
        changed = abs(value - self.value) > 1e-4
        self.value = value
        self._layout()
        if fire and changed and self.command:
            self.command(value)

    def _press(self, event=None):
        base = ShowBaseGlobal.base
        if base is None:
            return
        self._from_mouse()
        if self._drag_task is None:
            self._drag_task = base.taskMgr.add(self._drag, "ui_slider_drag")

    def _from_mouse(self):
        base = ShowBaseGlobal.base
        if base is None or base.mouseWatcherNode is None:
            return
        if not base.mouseWatcherNode.hasMouse():
            return
        m = base.mouseWatcherNode.getMouse()
        centre = px(self.x)
        half = px(self.w) * 0.5
        aspect = base.getAspectRatio() or 1.0
        self.set((m.getX() * aspect - (centre - half)) / max(1e-6, 2.0 * half))

    def _drag(self, task):
        base = ShowBaseGlobal.base
        if base is None or base.mouseWatcherNode is None or \
                not base.mouseWatcherNode.is_button_down(MouseButton.one()):
            self._drag_task = None
            if self.on_release:
                self.on_release(self.value)
            return task.done
        self._from_mouse()
        return task.cont


def slider(parent, x, y, w, value=0.0, command=None, on_release=None,
           height=14, knob_size=30, accent=C["accent"]):
    try:
        return Slider(parent, x, y, w, value, command, on_release,
                      height, knob_size, accent)
    except Exception as e:
        print(f"UI.slider warning: {e}")
        return None


def icon(parent, texture, x, y, w, h=None, color=(1, 1, 1, 1)):
    try:
        h = h if h is not None else w
        return DirectFrame(
            parent=parent, frameTexture=texture, frameColor=rgba(color), relief=DGG.FLAT,
            frameSize=(px(-w / 2), px(w / 2), px(-h / 2), px(h / 2)), pos=(px(x), 0, px(y)),
        )
    except Exception as e:
        print(f"UI.icon warning: {e}")
        return DirectFrame(
            parent=parent, frameColor=rgba(color), relief=DGG.FLAT,
            frameSize=(px(-w / 2), px(w / 2), px(-h / 2), px(h / 2)), pos=(px(x), 0, px(y)),
        )


def bar(parent, x, y, w, h, fraction, fill_color, bg_color=(0.03, 0.09, 0.14, 0.9)):
    try:
        back = DirectFrame(parent=parent, frameColor=bg_color, relief=DGG.FLAT,
                           frameSize=(px(-w / 2), px(w / 2), px(-h / 2), px(h / 2)),
                           pos=(px(x), 0, px(y)))
        fill = DirectFrame(parent=back, frameColor=fill_color, relief=DGG.FLAT,
                           frameSize=(0, px(w - 4), px(-h / 2 + 2), px(h / 2 - 2)),
                           pos=(px(-w / 2 + 2), 0, 0))
        return back, fill
    except Exception as e:
        print(f"UI.bar warning: {e}")
        return None, None


def set_bar(fill, fraction, w, h):
    fraction = max(0.0, min(1.0, fraction))
    size = (0, max(px(0), px((w - 4) * fraction)), px(-h / 2 + 2), px(h / 2 - 2))
    if tuple(fill["frameSize"]) != size:
        fill["frameSize"] = size


def set_text(node, value):
    """setText only when the string changed.  True when it wrote.

    The HUD uses the return value to fire its one-shot pulse animations
    (score, wallet, happiness) without caring about the old text.
    """
    if node and node.getText() != value:
        node.setText(value)
        return True
    return False


def set_fg(node, color):
    color = tuple(color)
    if node and node.getPythonTag("fg") != color:
        node.setPythonTag("fg", color)
        node.setFg(color)


# ==========================================================================
# screen motion
# ==========================================================================

def ease_out(t):
    """Cubic ease-out in [0, 1]: the one shared curve for HUD motion."""
    t = min(1.0, max(0.0, t))
    return 1.0 - (1.0 - t) ** 3


def reveal(root, duration=0.20, rise=12.0):
    """Slide a screen root up into place.

    This only moves an existing NodePath, so it costs no widgets, no textures
    and no draw calls.  ``finish_reveal()`` snaps it to the end for tests and
    documentation screenshots.
    """
    base = ShowBaseGlobal.base
    if base is None or base.taskMgr is None:
        return
    name = "ui_reveal_" + root.getName()
    finish_reveal(root)
    root.setZ(px(-rise))
    state = {"t": 0.0}

    def step(task):
        state["t"] += base.clock.getDt()
        k = min(1.0, state["t"] / max(0.001, duration))
        e = 1.0 - (1.0 - k) ** 3
        root.setZ(px(-rise * (1.0 - e)))
        if k >= 1.0:
            root.setZ(0.0)
            root.setPythonTag("reveal_task", None)
            return task.done
        return task.cont

    root.setPythonTag("reveal_task", name)
    base.taskMgr.add(step, name)


def finish_reveal(root):
    name = root.getPythonTag("reveal_task")
    base = ShowBaseGlobal.base
    if name and base is not None and base.taskMgr is not None:
        base.taskMgr.remove(name)
    root.setPythonTag("reveal_task", None)
    root.setZ(0.0)


# ==========================================================================
# gameplay HUD
# ==========================================================================

class Fader:
    def __init__(self):
        self.frame = DirectFrame(frameColor=(0.0, 0.02, 0.04, 0.0), relief=DGG.FLAT,
                                 frameSize=(-2, 2, -1.2, 1.2), sortOrder=100)
        self.alpha = 0.0
        self.target = 0.0
        self.speed = 3.0
        self.callback = None

    def fade_out(self, callback=None, speed=3.4):
        self.target = 1.0
        self.speed = speed
        self.callback = callback

    def fade_in(self, speed=2.6):
        self.target = 0.0
        self.speed = speed
        self.callback = None

    def update(self, dt):
        if abs(self.alpha - self.target) < 0.001:
            return
        step = self.speed * dt
        if self.alpha < self.target:
            self.alpha = min(self.target, self.alpha + step)
        else:
            self.alpha = max(self.target, self.alpha - step)
        self.frame.setColor(0.0, 0.02, 0.04, self.alpha)
        if self.callback and self.alpha >= 0.999:
            callback = self.callback
            self.callback = None
            callback()

    def finish(self):
        """Snap to the target state (used before screenshots in tests)."""
        self.alpha = self.target
        self.frame.setColor(0.0, 0.02, 0.04, self.alpha)
        if self.callback and self.alpha >= 0.999:
            callback = self.callback
            self.callback = None
            callback()


class HUD:
    """Scoreboard, objectives, wallet and message feed for both players.

    Every player owns one half of the screen, so each panel is anchored to its
    own outer edge and never crosses the split in the middle.
    """

    PANEL_W = 600
    PANEL_H = 186
    PANEL_Y = 242
    PANEL_X = {1: -332, 2: 332}
    OBJECTIVE_TOP = 266
    OBJECTIVE_STEP = 19
    MAX_OBJECTIVES = 5
    TOAST_TOP = -140
    TOAST_STEP = 24
    MAX_TOASTS = 3
    TOAST_TTL = 3.2
    BAR_W = 380
    BAR_H = 3
    HEADER_BAND = (0.756, 0.772)
    PULSE_T = 0.35          # = MOTION["slow"]: one shared timing family

    TOAST_COLORS = {
        "good": C["good"],
        "error": C["bad"],
        "coin": C["gold"],
        "info": C["text"],
    }

    def __init__(self, game):
        self.game = game
        self.root = blend(ShowBaseGlobal.aspect2d.attachNewNode("hud_root"))
        self.root.hide()
        self.visible = False
        self.objective_rows = {1: [], 2: []}
        self.tick_state = {1: {}, 2: {}}
        self.progress = {1: {}, 2: {}}
        self.feed = []
        self.feed_labels = []
        self.wallets = {}
        self.player_panels = {}
        self.pulse = {1: {}, 2: {}}
        self.prev = {1: {}, 2: {}}
        self.level = None
        self.tip_time = 0.0
        self.announce_time = 0.0
        self.announce_state = {"t": 0.0, "alpha": 1.0, "fading": False,
                               "color": rgba(C["accent"])}
        self.chip_tex = None
        self._timer_base = 0.0
        self._time_low = False
        self._elapsed = 0.0
        self._build_static()

    # ------------------------------------------------------------------
    # construction
    # ------------------------------------------------------------------
    def _build_static(self):
        # Draw the centre separator only in split-screen matches. It otherwise
        # cuts a dark stripe through the single-player full-screen aquarium.
        # Built first so timer/announcement text remains above it.
        self.split_bezel = []
        for x0, x1, color in (
            (-9, 9, rgba((0.014, 0.036, 0.058), 1.0)),
            (-9, -7, rgba(tuple(0.72 * c for c in C["p1"][:3]), 1.0)),
            (7, 9, rgba(tuple(0.72 * c for c in C["p2"][:3]), 1.0)),
        ):
            self.split_bezel.append(DirectFrame(
                parent=self.root, relief=DGG.FLAT, frameColor=color,
                frameSize=(px(x0), px(x1), px(-360), px(360))))
        self.set_split_screen(not bool(self.game.save.get("settings", {}).get("single_player", False)))
        self._timer_label = text(self.root, "", 0, 348, 16, C["muted"],
                                 shadow=False)
        self._timer_base = px(16)
        self.announce_text = text(self.root, "", 0, 20, 44, C["accent"],
                                  "title", shadow=False)
        self.announce_text.hide()
        self._announce_base = px(44)
        self.tip_text = text(self.root, "", 0, -330, 17, C["muted"],
                             shadow=False)
        self.tip_text.hide()
        for pid in (1, 2):
            color = C["p1"] if pid == 1 else C["p2"]
            x = self.PANEL_X[pid]
            # Glass with the player colour baked into the rim and the baked
            # divider under the header rows: one draw call per panel.
            panel(self.root, x, self.PANEL_Y, self.PANEL_W, self.PANEL_H, 18,
                  style="glass", alpha=0.55, alpha_bottom=0.88,
                  border=color, border_alpha=0.50, streak=0.05,
                  inner_shadow=0.15,
                  bands=[(self.HEADER_BAND[0], self.HEADER_BAND[1],
                          color[:3], 0.30)])
            title_node = text(self.root, "PLAYER %d" % pid, x - 272,
                              self.PANEL_Y + 76, 20, color, "title",
                              align="left", shadow=False)
            score = text(self.root, "0", x + 272, self.PANEL_Y + 76, 24,
                         C["white"], "title", align="right", shadow=False)
            coins = icon(self.root, ui_art.coin_icon(), x - 272,
                         self.PANEL_Y + 50, 13)
            wallet = text(self.root, "", x - 259, self.PANEL_Y + 50, 15,
                          C["gold"], align="left", shadow=False)
            fish = text(self.root, "", x + 150, self.PANEL_Y + 50, 15,
                        C["muted"], align="right", shadow=False)
            heart = icon(self.root, ui_art.heart_icon(), x + 216,
                         self.PANEL_Y + 50, 12)
            happy = text(self.root, "", x + 272, self.PANEL_Y + 50, 15,
                         C["good"], align="right", shadow=False)
            hint = text(self.root, "", x, self.PANEL_Y - 80, 15,
                        C["muted"], shadow=False)
            self.player_panels[pid] = {
                "title": title_node,
                "score": score,
                "wallet": wallet,
                "coins": coins,
                "fish": fish,
                "happy": happy,
                "heart": heart,
                "hint": hint,
            }
            self.pulse[pid] = {"score": 0.0, "coins": 0.0, "happy": 0.0}
            self.prev[pid] = {"score": None, "coins": None, "bucket": None}

    def _toast_chip_texture(self):
        """Texture cache for the little toast chip (one draw call per toast)."""
        if self.chip_tex is None:
            self.chip_tex = ui_art.rounded_texture(
                328, 26, 13, (0.055, 0.18, 0.28), (0.015, 0.075, 0.13),
                0.86, (0.18, 0.45, 0.58), 0.40, streak=0.04, inner_shadow=0.12)
        return self.chip_tex

    # ------------------------------------------------------------------
    # visibility
    # ------------------------------------------------------------------
    def hide(self):
        """Hide the HUD root node."""
        if self.visible:
            self.root.hide()
            self.visible = False

    def show(self):
        """Show the HUD root node."""
        if not self.visible:
            self.root.show()
            self.visible = True

    def toggle(self):
        """Toggle HUD visibility."""
        if self.visible:
            self.hide()
        else:
            self.show()

    # ------------------------------------------------------------------
    # level setup
    # ------------------------------------------------------------------
    def set_split_screen(self, enabled):
        for node in self.split_bezel:
            node.show() if enabled else node.hide()

    def set_level(self, level):
        """Rebuild the objective rows for a new level."""
        self.level = level
        for pid in (1, 2):
            for row in self.objective_rows[pid]:
                if row[3] is not None:
                    row[3].removeNode()
            for track in self.progress[pid].values():
                if track["fill"] is not None:
                    track["fill"].removeNode()
            self.objective_rows[pid] = []
            self.progress[pid] = {}
            self.tick_state[pid] = {}
        self._clear_feed()
        self.tip("", 0.0)
        self.announce("", None, 0.0)
        if not level:
            return
        for pid in (1, 2):
            targets = list(level.get("targets", {}).items())[:self.MAX_OBJECTIVES]
            for i, (key, target) in enumerate(targets):
                label = mission_manager.OBJECTIVES.get(key, (key, None))[0]
                label = label.replace("{n}", str(target))
                row_y = self.OBJECTIVE_TOP - i * self.OBJECTIVE_STEP
                node = text(self.root, "\u2022 " + label,
                            self.PANEL_X[pid] - 272, row_y,
                            15, C["muted"], align="left", shadow=False)
                self.objective_rows[pid].append((key, target, label, node))
                self.tick_state[pid][key] = False
                # One thin progress tack per objective: an existing frame
                # stretched from its left anchor, so it costs one draw call.
                px_x = self.PANEL_X[pid] - 272
                fill = DirectFrame(
                    parent=self.root, frameColor=rgba(
                        (C["p1"] if pid == 1 else C["p2"]), 0.62),
                    relief=DGG.FLAT,
                    frameSize=(px(0), px(self.BAR_W), px(-self.BAR_H / 2),
                               px(self.BAR_H / 2)),
                    pos=(px(px_x), 0, px(row_y - 9)),
                )
                fill.setScale(0.001, 1, 1)
                self.progress[pid][key] = {"fill": fill, "frac": 0.0,
                                           "target": 0.0, "done": False}

    # ------------------------------------------------------------------
    # periodic refresh
    # ------------------------------------------------------------------
    def _ai_difficulty_label(self):
        """One-line snapshot of the current single-player AI difficulty."""
        return settings.AI_DIFFICULTY_LABELS.get(
            self.game.save.get("settings", {}).get("ai_difficulty", "normal"),
            "NORMAL",
        )

    def refresh(self):
        """Update every changing label. Safe to call before a level starts."""
        game = self.game
        players = getattr(game, "players", None) or {}

        left = max(0.0, getattr(game, "time_left", 0.0))
        minutes, seconds = divmod(int(math.ceil(left)), 60)
        set_text(self._timer_label, "TIME  %d:%02d" % (minutes, seconds))
        set_fg(self._timer_label, C["bad"] if left <= 10.0 else C["muted"])
        low = left <= 10.0
        if low != self._time_low and not low and self._timer_label is not None:
            self._timer_label.setScale(self._timer_base)
        self._time_low = low

        for pid in (1, 2):
            player_obj = players.get(pid)
            if player_obj is None:
                continue
            data = self.player_panels.get(pid)
            if data and data.get("title") is not None:
                if game.single_player:
                    name = "YOU" if pid == 1 else "AI RIVAL %s" % self._ai_difficulty_label()
                else:
                    name = "PLAYER %d" % pid
                set_text(data["title"], name)
            if not data:
                continue
            score = int(player_obj.score)
            coins = int(player_obj.coins)
            score_text = "%d" % score
            if set_text(data["score"], score_text) and \
                    self.prev[pid]["score"] not in (None, score):
                self.pulse[pid]["score"] = self.PULSE_T
            wallet_text = "%d coins" % coins
            if (set_text(data["wallet"], wallet_text)
                    and self.prev[pid]["coins"] not in (None, coins)):
                self.pulse[pid]["coins"] = self.PULSE_T
            set_text(data["fish"], "%d/%d fish" % (
                len(player_obj.owned), player_obj.capacity))
            bucket = 0 if player_obj.happiness >= 75.0 else (
                1 if player_obj.happiness >= 40.0 else 2)
            happy_color = (C["good"], C["gold"], C["bad"])[bucket]
            if set_text(data["happy"], "%d%%" % int(player_obj.happiness)):
                set_fg(data["happy"], happy_color)
            if bucket != self.prev[pid]["bucket"] and self.prev[pid]["bucket"] is not None:
                set_fg(data["happy"], happy_color)
                self.pulse[pid]["happy"] = 0.35
            self.prev[pid]["score"] = score
            self.prev[pid]["coins"] = coins
            self.prev[pid]["bucket"] = bucket
            self.prev[pid]["color"] = happy_color
            hint_text = player_obj.get_hint() or ""
            set_text(data["hint"], hint_text)
            self.wallets[pid] = player_obj.coins

            for key, target, label, node in self.objective_rows[pid]:
                value = mission_manager.compute_value(player_obj, key)
                done = value >= target
                self.tick_state[pid][key] = done
                set_text(node, "%s %s  (%d/%d)" % (
                    "\u2022" if done else "\u00b7", label,
                    min(value, target), target))
                set_fg(node, C["good"] if done else C["muted"])
                track = self.progress[pid].get(key)
                if track and not track["done"]:
                    track["done"] = done
                    frac = float(min(value, target)) / float(target)
                    track["target"] = 1.0 if done else frac
                    track["fill"]["frameColor"] = rgba(
                        C["good"] if done else C["p1"] if pid == 1 else C["p2"],
                        0.85 if done else 0.62)

    # ------------------------------------------------------------------
    # timed pieces
    # ------------------------------------------------------------------
    def update(self, dt):
        self._elapsed += dt

        state = self.announce_state
        if self.announce_time > 0.0:
            self.announce_time -= dt
            state["t"] += dt
            # pop-in while the level intro is on screen
            e = ease_out(min(1.0, state["t"] / 0.20))
            self.announce_text.setScale(self._announce_base * (0.90 + 0.10 * e))
            if self.announce_time <= 0.0 and not state["fading"]:
                state["fading"] = True
        elif state["fading"]:
            state["alpha"] = max(0.0, state["alpha"] - dt / 0.14)
            if state["alpha"] <= 0.0:
                self.announce_text.hide()
                state["fading"] = False
            else:
                color = state["color"]
                self.announce_text.setFg((color[0], color[1], color[2],
                                          state["alpha"]))

        if self.tip_time > 0.0:
            self.tip_time -= dt
            if self.tip_time <= 0.0 and self.tip_text is not None:
                self.tip_text.hide()

        # low-time pulse: breathe the existing timer label 1.00..1.05
        if self._time_low and self._timer_label is not None:
            s = 1.0 + 0.05 * (0.5 + 0.5 * math.sin(self._elapsed * 8.0))
            self._timer_label.setScale(self._timer_base * s)
            set_fg(self._timer_label, C["bad"])

        # one-shot pulses on score / wallet / happiness
        for pid in (1, 2):
            data = self.player_panels.get(pid)
            if not data:
                continue
            for key, node, base in (
                    ("score", data["score"], px(24)),
                    ("coins", data["coins"], px(13)),
                    ("coins", data["wallet"], px(15)),
                    ("happy", data["happy"], px(15)),
                    ("happy", data["heart"], px(12))):
                t = self.pulse[pid].get(key)
                if t is None or node is None:
                    continue
                if t > 0.0:
                    t = max(0.0, t - dt)
                    self.pulse[pid][key] = t
                    # OnscreenText scales in 2D only: one uniform factor
                    s = 1.0 + 0.16 * math.sin(math.pi * (1.0 - t / self.PULSE_T))
                    node.setScale(base * s)
                elif node.getScale()[0] != base:
                    node.setScale(base)

        # objective tacks ease toward their target fraction
        for pid in (1, 2):
            for track in self.progress[pid].values():
                if track["frac"] != track["target"]:
                    track["frac"] += (track["target"] - track["frac"]) * min(1.0, dt * 9.0)
                    if abs(track["frac"] - track["target"]) < 0.004:
                        track["frac"] = track["target"]
                    track["fill"].setScale(max(0.001, track["frac"]), 1, 1)

        # toast feed: intro slide, reflow ease, end-of-life fade
        for entry in list(self.feed):
            chip = entry["chip"]
            text_node = entry["node"]
            if entry["intro"] < 1.0:
                entry["intro"] = min(1.0, entry["intro"] + dt / 0.12)
                e = ease_out(entry["intro"])
                chip.setPos(px(entry["x"]), 0,
                            px(entry["yc"] - 8.0 * (1.0 - e)))
                alpha = 0.25 + 0.75 * e
                chip["frameColor"] = (1, 1, 1, alpha)
            elif entry["yc"] != entry["target"]:
                entry["yc"] += (entry["target"] - entry["yc"]) * min(1.0, dt * 12.0)
                chip.setPos(px(entry["x"]), 0, px(entry["yc"]))
            entry["ttl"] -= dt
            if entry["ttl"] <= 0.0:
                self._remove_feed(entry)
                break
            if entry["ttl"] < 0.7:
                color = entry["color"]
                alpha = max(0.0, entry["ttl"] / 0.7)
                text_node.setFg((color[0], color[1], color[2], alpha))
                chip["frameColor"] = (1, 1, 1, alpha)

    def toast(self, pid, message, kind="info"):
        """Push a chip-backed message under one player's panel."""
        color = self.TOAST_COLORS.get(kind, C["text"])
        chip = DirectFrame(
            parent=self.root, frameTexture=self._toast_chip_texture(),
            frameColor=(1, 1, 1, 0.0), relief=DGG.FLAT,
            frameSize=(px(-164), px(164), px(-14), px(14)),
            pos=(px(self.PANEL_X[pid]), 0, px(self.TOAST_TOP)),
        )
        if chip is None:
            return
        text_node = text(chip, message, 0, 0, 15, color, shadow=False)
        if text_node is None:
            chip.removeNode()
            return
        entry = {"pid": pid, "chip": chip, "node": text_node,
                 "ttl": self.TOAST_TTL, "color": color, "intro": 0.0,
                 "x": self.PANEL_X[pid], "yc": float(self.TOAST_TOP),
                 "target": float(self.TOAST_TOP)}
        self.feed.append(entry)
        while sum(1 for e in self.feed if e["pid"] == pid) > self.MAX_TOASTS:
            oldest = next(e for e in self.feed if e["pid"] == pid)
            self._remove_feed(oldest)
        self._reflow_feed(pid)

    def tip(self, value, duration=6.0):
        """Centre-bottom hint line. The demo reads it back via tip_text."""
        if not value:
            self.tip_time = 0.0
            if self.tip_text is not None:
                self.tip_text.hide()
            return
        self.tip_text.setText(value)
        self.tip_text.show()
        self.tip_time = float(duration)

    def announce(self, value, color=None, duration=2.5):
        """Large centre banner used for the level intro."""
        self.announce_state["t"] = 0.0
        self.announce_state["alpha"] = 1.0
        self.announce_state["fading"] = False
        if not value:
            self.announce_time = 0.0
            if self.announce_text is not None:
                self.announce_text.hide()
            return
        fg = color if color is not None else C["accent"]
        self.announce_state["color"] = rgba(fg)
        self.announce_text.setText(value)
        self.announce_text.setFg(rgba(fg))
        self.announce_text.setScale(self._announce_base)
        self.announce_text.show()
        self.announce_time = float(duration)

    # ------------------------------------------------------------------
    # feed bookkeeping
    # ------------------------------------------------------------------
    def _reflow_feed(self, pid):
        rows = [e for e in self.feed if e["pid"] == pid]
        for i, entry in enumerate(rows):
            entry["target"] = float(self.TOAST_TOP - i * self.TOAST_STEP)

    def _remove_feed(self, entry):
        if entry in self.feed:
            self.feed.remove(entry)
        chip = entry.get("chip")
        if chip is not None:
            chip.removeNode()
        self._reflow_feed(entry["pid"])

    def _clear_feed(self):
        for entry in list(self.feed):
            self._remove_feed(entry)
        self.feed = []
    def release(self):
        """Reclaim all HUD nodes and stop its update task.

        This is the definitive teardown for a state's HUD: running it between
        plays guarantees no card/chip text node survives in the scene graph and
        that the one realtime task the HUD owns is cancelled, so the heap
        cannot grow across menu -> level -> results -> menu transitions.
        """
        if getattr(self, "_released", False):
            return
        self._released = True
        # Cancel the custom update task (installed by _apply_mobile_ux /
        # intro.py) so this object stops being referenced while its nodes go.
        if hasattr(self, "_update_task") and self._update_task is not None:
            try:
                base.taskMgr.remove(self._update_task)
            except Exception:
                pass
            self._update_task = None
        # Tear down every live objective row node.
        for pid in (1, 2):
            for row in list(self.objective_rows.get(pid, [])):
                node = row[3] if len(row) > 3 else None
                if node is not None:
                    try:
                        node.removeNode()
                    except Exception:
                        pass
            for track in list(self.progress.get(pid, {}).values()):
                fill = track.get("fill") if isinstance(track, dict) else None
                if fill is not None:
                    try:
                        fill.removeNode()
                    except Exception:
                        pass
        # Clear the toast feed and tear down every live chip + text node.
        for entry in list(self.feed):
            chip = entry.get("chip")
            if chip is not None:
                try:
                    chip.removeNode()
                except Exception:
                    pass
            node = entry.get("node")
            if node is not None:
                try:
                    node.removeNode()
                except Exception:
                    pass
        self.feed = []
        self.objective_rows = {1: [], 2: []}
        self.progress = {1: {}, 2: {}}
        self.tick_state = {1: {}, 2: {}}
        for attr in ("announce_text", "tip_text"):
            node = getattr(self, attr, None)
            if node is None:
                continue
            try:
                node.hide()
            except Exception:
                pass
