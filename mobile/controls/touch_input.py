"""Touch controls for the mobile target.

The desktop `Game` binds every key with ``self.accept(key, self._on_key_down,
[key])`` / ``self.accept(key + "-up", self._on_key_up, [key])`` and reads
movement from ``game.pressed``. So a touch layer never has to patch game code: it
only has to send the same events, e.g. ``messenger.send("w")`` on press and
``messenger.send("w-up")`` on release.

Draws, in ``base.aspect2d`` (converted from pixels on every move):

single player
- a virtual joystick bottom-left        -> w/a/s/d
- two action buttons bottom-right       -> f (catch/feed), g (inspect)
- a pause/back button top-right         -> escape

two players, one phone (split screen)
- P1: joystick bottom-left, buttons toward the centre
- P2: joystick bottom-right, buttons toward the centre
- the pause button moves to the top centre, clear of both HUD panels

Multi-touch: every finger the window reports is tracked independently through
``GraphicsWindow.getPointer(i)``, so two thumbs can swim and catch at the same
time. Pointer 0 keeps mouse semantics (it only counts while a button is down) so
the desktop debug run still behaves; additional pointers count while they are on
the glass.

Controls hide themselves while the game is not in a playable state so they never
cover menus. Pressed controls brighten for feedback.
"""

import math

from direct.task import Task
from direct.showbase.DirectObject import DirectObject
from direct.showbase.MessengerGlobal import messenger

from panda3d.core import (
    CardMaker,
    MouseButton,
    PNMImage,
    Texture,
    TransparencyAttrib,
)


# Window size the pixel-based geometry is laid out in. The discs are drawn in
# aspect2d (the space the HUD is proven to render in), so pixel coordinates are
# converted with this on every move.
_LAYOUT = {"w": 0.0, "h": 0.0}

# Set True for a device investigation: prints the pad centres once per relayout.
VERBOSE_LAYOUT = False


def _to_units(px, py):
    """Pixel position -> aspect2d units (1 unit = half the window height)."""
    half = _LAYOUT["h"] * 0.5
    if half <= 0.0:
        return 0.0, 0.0
    return (px - _LAYOUT["w"] * 0.5) / half, (py - half) / half


def _circle_texture(size=128):
    """Build a soft white circle texture with an alpha edge (no asset files)."""
    image = PNMImage(size, size, 4)
    image.addAlpha()
    image.fill(1.0, 1.0, 1.0)
    centre = (size - 1) / 2.0
    radius = size / 2.0 - 1.0
    for y in range(size):
        for x in range(size):
            dist = math.hypot(x - centre, y - centre)
            if dist <= radius - 1.0:
                alpha = 1.0
            elif dist >= radius:
                alpha = 0.0
            else:
                alpha = radius - dist
            image.setAlpha(x, y, alpha)
    tex = Texture("touch-circle")
    tex.load(image)
    tex.setMagfilter(Texture.FTLinear)
    tex.setMinfilter(Texture.FTLinear)
    return tex


class _Control:
    """One drawn control plus its hit-test geometry, in pixels.

    A control is a disc with an optional icon (the pause bars) and a base colour
    that brightens while it is held.
    """

    def __init__(self, parent, texture, radius, color, z=0.0):
        maker = CardMaker("touch-card")
        maker.setFrame(-1.0, 1.0, -1.0, 1.0)
        self.np = parent.attachNewNode(maker.generate())
        self.np.setTexture(texture)
        self.np.setTransparency(TransparencyAttrib.MAlpha)
        self.np.setDepthTest(False)
        self.np.setDepthWrite(False)
        self.np.setBin("fixed", 120)
        self.np.setZ(z)

        self.color = color
        self.radius = radius
        self.cx = 0.0
        self.cy = 0.0
        self._active = False
        self._apply_color()
        self._apply()

    # -- geometry -------------------------------------------------------
    def _apply(self):
        x_units, y_units = _to_units(self.cx, self.cy)
        half = _LAYOUT["h"] * 0.5
        self.np.setPos(x_units, 0.0, y_units)
        self.np.setScale((self.radius / half) if half > 0.0 else 0.0)

    def move_to(self, cx, cy, radius=None):
        self.cx, self.cy = cx, cy
        if radius is not None:
            self.radius = radius
        self._apply()

    def contains(self, px, py):
        return math.hypot(px - self.cx, py - self.cy) <= self.radius

    # -- appearance -----------------------------------------------------
    def _apply_color(self):
        if self._active:
            r, g, b, a = self.color
            self.np.setColor(
                min(1.0, r + 0.25), min(1.0, g + 0.25), min(1.0, b + 0.25),
                min(1.0, a + 0.35),
            )
        else:
            self.np.setColor(*self.color)

    def set_active(self, active):
        active = bool(active)
        if active != self._active:
            self._active = active
            self._apply_color()

    def set_visible(self, visible):
        if visible:
            self.np.show()
        else:
            self.np.hide()

    def attach_icon(self):
        """Draw the two bars for the pause disc."""
        self._icon = []
        for _ in (-0.32, 0.32):
            bar = self.np.getParent().attachNewNode(CardMaker("pause-bar").generate())
            bar.setColor(1.0, 1.0, 1.0, 0.9)
            bar.setTransparency(TransparencyAttrib.MAlpha)
            bar.setDepthTest(False)
            bar.setDepthWrite(False)
            bar.setZ(self.np.getZ() + 0.1)
            self._icon.append(bar)
        self.move_icon()
        return self._icon

    def move_icon(self):
        for i, offset in enumerate((-0.32, 0.32)):
            bar = self._icon[i]
            half_w = max(1.0, 0.13 * self.radius)
            half_h = max(1.0, 0.42 * self.radius)
            cx = self.cx + offset * self.radius
            maker = CardMaker("pause-bar")
            maker.setFrame(cx - half_w, cx + half_w, self.cy - half_h, self.cy + half_h)
            bar.removeNode()
            new = self.np.getParent().attachNewNode(maker.generate())
            new.setColor(1.0, 1.0, 1.0, 0.9)
            new.setTransparency(TransparencyAttrib.MAlpha)
            new.setDepthTest(False)
            new.setDepthWrite(False)
            new.setZ(self.np.getZ() + 0.1)
            self._icon[i] = new

    def set_icon_visible(self, visible):
        for bar in getattr(self, "_icon", []):
            bar.show() if visible else bar.hide()


class TouchInput(DirectObject):
    """Virtual joysticks, action buttons and a pause button."""

    MOVE_KEYS = ("w", "s", "a", "d")
    ACTION_KEY = "f"
    INTERACT_KEY = "g"
    P2_KEYS = {"up": "arrow_up", "down": "arrow_down",
               "left": "arrow_left", "right": "arrow_right"}
    P2_ACTION_KEY = "l"
    P2_INTERACT_KEY = "k"

    JOY_RADIUS_FRAC = 0.15   # of min(width, height)
    BTN_RADIUS_FRAC = 0.070
    PAUSE_RADIUS_FRAC = 0.050
    DEADZONE_FRAC = 0.22     # of joystick radius
    AXIS_FRAC = 0.45         # component threshold before a direction engages

    # States where the joystick/action buttons should be on screen. Only actual
    # gameplay: during pause/results the desktop screens have their own buttons,
    # and a joystick over them would steal taps. The pause button stays put.
    PLAY_STATES = ("play", "demo")
    # States in which the pause/back button does something (escape is handled).
    # Menus carry their own BACK button, so the floating disc is hidden there:
    # on the settings card it read as a stray blob over the tank.
    PAUSE_STATES = ("intro", "play", "pause", "demo", "results")

    def __init__(self, task=None):
        super().__init__()
        self._active_keys = {1: set(), 2: set()}
        self._w = 0
        self._h = 0
        self._texture = _circle_texture()
        self._built = False
        self._state_provider = None
        self._mode_provider = None
        self._pause_was_down = False
        self._layout_mode = None
        self._joy_centre = {1: (0.0, 0.0), 2: (0.0, 0.0)}
        self._pointer_report = False
        self._probe_left = 3
        taskMgr.add(self._update, "mobile-touch-update")

    # -- setup ----------------------------------------------------------
    def set_state_provider(self, provider):
        """Supply a callable returning the current game state string."""
        self._state_provider = provider

    def set_mode_provider(self, provider):
        """Supply a callable returning True while the match is single player."""
        self._mode_provider = provider

    def _single_player(self):
        if self._mode_provider is None:
            return True
        try:
            return bool(self._mode_provider())
        except Exception:
            return True

    def _build(self):
        # Draw in aspect2d, the space the HUD already renders in; pixel
        # coordinates are converted by _Control on every move.
        parent = getattr(base, "aspect2d", None)
        if parent is None:
            parent = getattr(base, "pixel2d", None)
        print("[AQUA-PROBE] touch build parent=%r" % (parent,), flush=True)
        p1 = (0.24, 0.62, 1.00, 0.40)
        p2 = (1.00, 0.42, 0.42, 0.40)

        self._joy_base = _Control(parent, self._texture, 10.0,
                                  (0.10, 0.35, 0.50, 0.35), z=0.0)
        self._joy_knob = _Control(parent, self._texture, 5.0,
                                  (0.55, 0.85, 1.00, 0.55), z=1.0)
        self._btn_action = _Control(parent, self._texture, 5.0, p1, z=1.0)
        self._btn_interact = _Control(parent, self._texture, 5.0,
                                      (0.55, 1.00, 0.55, 0.45), z=1.0)

        # Second player gets its own pair of discs and its own joystick so a
        # two-player match on one phone has one thumb per player per side.
        self._joy2_base = _Control(parent, self._texture, 10.0, p2, z=0.0)
        self._joy2_knob = _Control(parent, self._texture, 5.0, p2, z=1.0)
        self._btn2_action = _Control(parent, self._texture, 5.0, p2, z=1.0)
        self._btn2_interact = _Control(parent, self._texture, 5.0, p2, z=1.0)

        self._btn_pause = _Control(parent, self._texture, 5.0,
                                   (0.92, 0.96, 1.00, 0.55), z=1.0)
        self._btn_pause.attach_icon()
        self._built = True

    def _relayout(self, w, h):
        self._w, self._h = w, h
        _LAYOUT["w"], _LAYOUT["h"] = float(w), float(h)
        if not self._built:
            self._build()
        short = min(w, h)
        safe_left = w * 0.05
        safe_right = w * 0.05
        safe_bottom = h * 0.07
        safe_top = h * 0.05

        joy_r = short * self.JOY_RADIUS_FRAC
        btn_r = short * self.BTN_RADIUS_FRAC
        pause_r = short * self.PAUSE_RADIUS_FRAC

        joy_cx = safe_left + joy_r
        joy_cy = safe_bottom + joy_r
        self._joy_base.move_to(joy_cx, joy_cy, joy_r)
        self._joy_knob.move_to(joy_cx, joy_cy, joy_r * 0.42)
        self._joy_centre[1] = (joy_cx, joy_cy)

        # Second cluster mirrors the first on the right edge.
        joy2_cx = w - safe_right - joy_r
        joy2_cy = safe_bottom + joy_r
        self._joy2_base.move_to(joy2_cx, joy2_cy, joy_r)
        self._joy2_knob.move_to(joy2_cx, joy2_cy, joy_r * 0.42)
        self._joy_centre[2] = (joy2_cx, joy2_cy)

        if self._single_player():
            # Single player: action cluster in the bottom-right corner, clear of
            # the joystick, one thumb each side.
            ax = w - safe_right - btn_r
            self._btn_action.move_to(ax, safe_bottom + btn_r, btn_r)
            self._btn_interact.move_to(ax - btn_r * 2.3, safe_bottom + btn_r, btn_r)
        else:
            # Split screen: each player's buttons sit between their joystick and
            # the centre seam, so neither pad reaches into the other's half.
            self._btn_action.move_to(w * 0.40, safe_bottom + btn_r, btn_r)
            self._btn_interact.move_to(w * 0.40 + btn_r * 2.1,
                                       safe_bottom + btn_r, btn_r)
            self._btn2_action.move_to(w * 0.60, safe_bottom + btn_r, btn_r)
            self._btn2_interact.move_to(w * 0.60 - btn_r * 2.1,
                                        safe_bottom + btn_r, btn_r)

        # Pause: the top-centre seam in split screen (where the two panels leave
        # a gap), and just under the right panel in single player.  At the old
        # top-right corner it sat on the AI panel's score row.
        if self._single_player():
            pause_x = w - safe_right - pause_r
            pause_y = h - safe_top - pause_r - (short * 0.30)
        else:
            pause_x = w * 0.5
            pause_y = h - safe_top - pause_r
        self._btn_pause.move_to(pause_x, pause_y, pause_r)
        self._btn_pause.move_icon()
        # Remembered so _update can tell when the mode switched and the pads
        # need re-placing rather than just appearing where they were built.
        self._layout_mode = self._single_player()
        # One line per layout change, for a device test that needs the real pixel
        # centres (this build cannot be inspected from the shell).  Off by
        # default: release APKs carry no probe output.
        if VERBOSE_LAYOUT:
            print("[AQUA-PROBE] touch single=%s pause=%.0f,%.0f joy2=%.0f,%.0f "
                  "action=%.0f,%.0f p2action=%.0f,%.0f"
                  % (self._layout_mode, pause_x, h - safe_top - pause_r,
                     joy2_cx, joy2_cy, self._btn_action.cx, self._btn_action.cy,
                     self._btn2_action.cx, self._btn2_action.cy), flush=True)

    # -- events ---------------------------------------------------------
    def _send(self, pid, key, down):
        active = self._active_keys[pid]
        if down and key not in active:
            active.add(key)
            messenger.send(key)
        elif not down and key in active:
            active.discard(key)
            messenger.send(key + "-up")

    def _release_movement(self, pid=1, dual=False):
        keys = self.MOVE_KEYS if pid == 1 else tuple(self.P2_KEYS.values())
        for key in keys:
            active = self._active_keys[pid]
            if key in active:
                active.discard(key)
                messenger.send(key + "-up")

    def _release_all(self):
        for pid, keys in self._active_keys.items():
            for key in list(keys):
                messenger.send(key + "-up")
            keys.clear()
        self._pause_was_down = False

    # -- pointer sources -------------------------------------------------
    def _pointers(self):
        """Every finger currently on the glass, as pixel coordinates.

        Pointer 0 keeps mouse semantics: it counts only while the primary button
        (or the first finger) is down. Pointers 1..N are touch contacts and count
        while they are inside the window, which is what makes two thumbs work.
        """
        win = getattr(base, "win", None)
        out = []
        if win is None or not win.is_valid():
            return out
        # Primary pointer (mouse, or finger 1).  The position comes from the
        # mouse watcher, which is the one source this build has proven on the
        # device (every ui button and the old touch layer use it):
        # GraphicsWindow.getPointer(0) answerer was not usable here, the pause and
        # action discs never registered a hit.
        try:
            down = bool(base.mouseWatcherNode.is_button_down(MouseButton.one()))
        except Exception:
            down = False
        if down:
            watcher = base.mouseWatcherNode
            if watcher is not None and watcher.hasMouse():
                mouse = watcher.getMouse()
                out.append(((mouse.x + 1.0) * 0.5 * self._w,
                            (mouse.y + 1.0) * 0.5 * self._h))
        for (x, y) in out:
            if self._probe_left > 0:
                self._probe_left -= 1
                print("[AQUA-PROBE] touch pointer0=%.0f,%.0f of %dx%d"
                      % (x, y, self._w, self._h), flush=True)
        # Additional touch contacts.
        try:
            count = win.getNumPointers()
        except Exception:
            count = 1
        for index in range(1, max(1, count)):
            try:
                point = win.getPointer(index)
            except Exception:
                continue
            if point is None or not point.getInWindow():
                continue
            out.append((float(point.getX()), float(point.getY())))
        return out

    # -- per-cluster drive ------------------------------------------------
    def _drive(self, pid, pointers, x_min, x_max):
        joy_base = self._joy_base if pid == 1 else self._joy2_base
        joy_knob = self._joy_knob if pid == 1 else self._joy2_knob
        btn_action = self._btn_action if pid == 1 else self._btn2_action
        btn_interact = self._btn_interact if pid == 1 else self._btn2_interact
        action_key = self.ACTION_KEY if pid == 1 else self.P2_ACTION_KEY
        interact_key = self.INTERACT_KEY if pid == 1 else self.P2_INTERACT_KEY
        keys = self.MOVE_KEYS if pid == 1 else tuple(self.P2_KEYS.values())

        cx, cy = self._joy_centre[pid]
        radius = joy_base.radius
        joy_point = None
        action_down = interact_down = False
        for (x, y) in pointers:
            if x < x_min or x > x_max:
                continue
            if joy_point is None and math.hypot(x - cx, y - cy) <= radius:
                joy_point = (x, y)
            if btn_action.contains(x, y):
                action_down = True
            if btn_interact.contains(x, y):
                interact_down = True

        joy_base.set_active(joy_point is not None)
        btn_action.set_active(action_down)
        btn_interact.set_active(interact_down)

        if joy_point is None:
            for key in keys:
                self._send(pid, key, False)
            joy_knob.move_to(cx, cy)
        else:
            dx, dy = joy_point[0] - cx, joy_point[1] - cy
            dist = math.hypot(dx, dy)
            max_knob = max(1.0, radius - joy_knob.radius)
            if dist > max_knob and dist > 0:
                scale = max_knob / dist
                dx, dy = dx * scale, dy * scale
            joy_knob.move_to(cx + dx, cy + dy)
            dead = radius * self.DEADZONE_FRAC
            axis = radius * self.AXIS_FRAC
            if dist < dead:
                for key in keys:
                    self._send(pid, key, False)
            else:
                raw_dx, raw_dy = joy_point[0] - cx, joy_point[1] - cy
                if pid == 1:
                    self._send(1, "d", raw_dx > axis)
                    self._send(1, "a", raw_dx < -axis)
                    self._send(1, "w", raw_dy > axis)
                    self._send(1, "s", raw_dy < -axis)
                else:
                    self._send(2, self.P2_KEYS["right"], raw_dx > axis)
                    self._send(2, self.P2_KEYS["left"], raw_dx < -axis)
                    self._send(2, self.P2_KEYS["up"], raw_dy > axis)
                    self._send(2, self.P2_KEYS["down"], raw_dy < -axis)

        self._send(pid, action_key, action_down)
        self._send(pid, interact_key, interact_down)

    def _update_pause(self, pointers):
        inside = any(self._btn_pause.contains(x, y) for (x, y) in pointers)
        self._btn_pause.set_active(inside)
        if inside and not self._pause_was_down:
            messenger.send("escape")
        self._pause_was_down = inside

    def _pause_visible(self):
        if self._state_provider is None:
            return True
        try:
            return self._state_provider() in self.PAUSE_STATES
        except Exception:
            return True

    def _controls_visible(self):
        if self._state_provider is None:
            return True
        try:
            return self._state_provider() in self.PLAY_STATES
        except Exception:
            return True

    # -- frame task -----------------------------------------------------
    def _update(self, task):
        win = getattr(base, "win", None)
        if win is None or not win.is_valid():
            return Task.cont
        w, h = win.getXSize(), win.getYSize()
        if (w, h) != (self._w, self._h):
            self._relayout(w, h)

        single = self._single_player()
        if self._w and self._layout_mode != single:
            # The mode changed (settings switch, or the lobby's mode sheet).
            # The clusters have to move, not just show: the second player's
            # pads would otherwise sit at their 10-pixel build stub.
            self._relayout(self._w, self._h)

        visible = self._controls_visible()
        p1_controls = (self._joy_base, self._joy_knob,
                       self._btn_action, self._btn_interact)
        p2_controls = (self._joy2_base, self._joy2_knob,
                       self._btn2_action, self._btn2_interact)
        for control in p1_controls:
            control.set_visible(visible)
        for control in p2_controls:
            control.set_visible(visible and not single)
        for control in p2_controls:
            if hasattr(control, "set_icon_visible"):
                control.set_icon_visible(visible and not single)

        pause_visible = self._pause_visible()
        self._btn_pause.set_visible(pause_visible)
        self._btn_pause.set_icon_visible(pause_visible)

        pointers = self._pointers()
        if not self._pointer_report:
            self._pointer_report = True
            try:
                print("[AQUA-PROBE] touch pointers=%d" % win.getNumPointers(),
                      flush=True)
            except Exception:
                pass

        # The pause tap must work in every state, so handle it first.
        self._update_pause(pointers)

        if not visible:
            self._release_movement(1)
            self._release_movement(2)
            for control in p1_controls + p2_controls:
                control.set_active(False)
            self._joy_knob.move_to(*self._joy_centre[1])
            self._joy2_knob.move_to(*self._joy_centre[2])
            return Task.cont

        if single:
            # One player: the whole screen is theirs, so a thumb on the
            # right-hand buttons still counts as P1. Splitting this into two
            # calls would let the second one release the first one's keys.
            self._drive(1, pointers, 0.0, float(self._w))
        else:
            # One half each, so two thumbs down at once can never drive the
            # same player or steal the other's pads.
            self._drive(1, pointers, 0.0, self._w * 0.5)
            self._drive(2, pointers, self._w * 0.5, float(self._w))
        return Task.cont

    # -- public API -----------------------------------------------------
    def get_pressed(self):
        pressed = set()
        for keys in self._active_keys.values():
            pressed |= keys
        return pressed

    def is_pressed(self, name):
        return any(name in keys for keys in self._active_keys.values())


_touch_instance = None


def install_touch(task=None):
    global _touch_instance
    _touch_instance = TouchInput(task)
    return _touch_instance


def get_touch():
    return _touch_instance
