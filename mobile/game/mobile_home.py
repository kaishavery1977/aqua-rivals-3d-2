"""The phone home screen: a minimal HUD over the live aquarium.

The first phone attempt put every action in one big glass block.  On a 6.7"
phone that read as a wall of buttons that hid the tank, which is the best-looking
thing on the screen.  This version follows the shape a phone shooter uses
instead:

* the aquarium fills the screen and stays fully visible -- there is no scrim
  band and no full-width panel anywhere on it,
* bottom left is the only primary cluster: the current mode in a small card and
  one gold START button.  A phone player looks there, one thumb wide,
* tapping the mode card slides a mode sheet up over the water; picking a row
  changes the mode and the sheet closes again,
* everything else is small: a stat line top right and four short links down the
  right edge.  Between them and the two clusters, the tank breathes.

Motion is deliberately light because every frame here is also a game frame on a
phone GPU: the sheet slides and fades on its own task, the START halo pulses
slowly, and the screen still fades in through ``ui.reveal``.

Geometry is in design units where the phone's height is 720 units (one unit is
1.5 physical pixels at 1080x2392), laid out against the phone's 2.22:1 frame and
scaled horizontally to whatever width the window actually has.
"""

import level_manager
import menus
import settings
import ui
import ui_art
from ui import C, button, icon, panel, text

HALF_H = 360.0
REF_HALF_W = 360.0 * 2392.0 / 1080.0

# The status bar is drawn over the app, so nothing important sits above y=300.
STAT_Y = 292.0
# The mode card sits above START in the bottom-left corner, clear of the
# gesture pill, so the whole primary cluster is one thumb from the corner.
MODES_Y = -272.0
MODES_H = 88.0
MODE_CARD_Y = -172.0
START_W = 470.0
START_H = 88.0
SHEET_W = 640.0
SHEET_ROW_H = 88.0

MODES = (
    ("single", "SINGLE PLAYER", "YOU VS AI IN ONE TANK", "start_single_player"),
    ("local", "LOCAL 2-PLAYER", "TWO PLAYERS, ONE SCREEN", "start_local_multiplayer"),
    ("campaign", "CAMPAIGN", "CONTINUE THE TEN LEVELS", "continue_campaign"),
    ("demo", "WATCH DEMO", "LET THE AI PLAY IT OUT", "start_demo"),
)


class MobileHomeMenu(menus.Screen):
    """The phone home screen. Same commands as menus.MainMenu."""

    def __init__(self, game, name="main"):
        super().__init__(game, name)
        self._mode = 0
        self._sheet_open = False
        self._sheet_t = 0.0
        self._sheet_task = None
        self._pulse = 0.0

    # ------------------------------------------------------------------
    # layout helpers
    # ------------------------------------------------------------------
    def _half_width(self):
        # On Android the surface is the phone screen, so the authored phone
        # aspect is already exact - and asking the window for its size goes
        # through ANativeWindow_getWidth, which can fault while the surface is
        # being attached.  The build therefore skips that query entirely there.
        try:
            import platform_save
            if platform_save.is_android():
                return REF_HALF_W
        except Exception:
            pass
        try:
            from direct.showbase import ShowBaseGlobal
            aspect = ShowBaseGlobal.base.getAspectRatio() or 1.0
        except Exception:
            aspect = REF_HALF_W / HALF_H
        return max(320.0, aspect * HALF_H)

    # ------------------------------------------------------------- wordmark
    # Mirrors intro.Intro: the same words, the same two-layer stroke and the
    # same proportion between the small AQUA and the larger RIVALS 3D.  Only
    # the anchor changed, from the middle of the screen to the top-left corner.
    LOCKUP = "AQUA"
    LOCKUP_SUB = "RIVALS 3D"
    LOCKUP_SIZE = 48.0
    LOCKUP_SUB_SIZE = 56.0
    LOCKUP_TRACKING = 6.0
    # Kept inside the safe area: a landscape camera cutout sits exactly on the
    # left edge, and the wordmark used to start 3 % from the glass.
    LOCKUP_X = -716.0
    LOCKUP_Y = 244.0
    LOCKUP_SUB_Y = 178.0
    OUTLINE_GROW = 1.055
    OUTLINE_COLOR = (0.34, 0.95, 1.0)
    SUB_COLOR = (0.35, 0.90, 1.0)

    def _confirm_quit(self):
        """Ask before closing the app (the phone has no close button)."""
        try:
            self.game.confirm_quit()
        except Exception as exc:
            print("[AQUA-MOBILE] quit confirm failed: %r" % (exc,), flush=True)

    def _build_lockup(self, root, X):
        """Draw the intro wordmark in the top-left corner.

        Each letter is an OnscreenText anchored on its centre, because that is
        what makes the grown outline copy expand evenly around the fill instead
        of only to the right.  Widths come from the font once, here, so the
        letters sit on the same tracking the intro uses.
        """
        try:
            unit = float(ui.px(1.0)) or 1.0
        except Exception:
            unit = 1.0
        base = unit * self.LOCKUP_SIZE

        probes = []
        widths = []
        for ch in self.LOCKUP:
            node = text(root, ch, 0, 0, self.LOCKUP_SIZE, C["text"], "title",
                        shadow=False)
            if node is None:
                continue
            try:
                w = float(node.textNode.getWidth()) * base / unit
            except Exception:
                w = self.LOCKUP_SIZE * 0.62
            probes.append(node)
            widths.append(max(w, 1.0))
        if not probes:
            return

        # Both lines share one centre axis.  Left-aligning them at the same x
        # left a short AQUA hanging off the corner of a long RIVALS 3D, which
        # read as two labels rather than one lockup; the block's left edge
        # stays on the safe-area margin either way.
        sub_probe = text(root, self.LOCKUP_SUB, 0, 0, self.LOCKUP_SUB_SIZE,
                         self.SUB_COLOR, "title", shadow=False)
        sub_w = 0.0
        if sub_probe is not None:
            try:
                sub_w = float(sub_probe.textNode.getWidth()) * self.LOCKUP_SUB_SIZE
            except Exception:
                sub_w = self.LOCKUP_SUB_SIZE * 0.5 * len(self.LOCKUP_SUB)
            sub_probe.removeNode()
        total = sum(widths) + self.LOCKUP_TRACKING * (len(widths) - 1)
        centre = X(self.LOCKUP_X) + max(sub_w, total) * 0.5

        # A soft cyan bloom under the lockup: one baked quad, no per-frame cost.
        icon(root, ui_art.radial_glow(256, (0.42, 0.86, 1.0), 0.60, 2.0),
             centre, self.LOCKUP_SUB_Y + 34,
             max(sub_w * 1.15, X(320)), 190, (1, 1, 1, 0.30))

        x = centre - total * 0.5
        for ch, probe, w in zip(self.LOCKUP, probes, widths):
            probe.removeNode()
            cx = x + w * 0.5
            x += w + self.LOCKUP_TRACKING
            outline = text(root, ch, cx, self.LOCKUP_Y, self.LOCKUP_SIZE,
                           self.OUTLINE_COLOR, "title", shadow=False)
            fill = text(root, ch, cx, self.LOCKUP_Y, self.LOCKUP_SIZE,
                        C["text"], "title", shadow=False)
            if fill is None:
                continue
            if outline is not None:
                outline.setScale(base * self.OUTLINE_GROW)
                outline.setFg(self.OUTLINE_COLOR + (1.0,))
            fill.setFg(C["text"] + (1.0,))

        text(root, self.LOCKUP_SUB, centre, self.LOCKUP_SUB_Y,
             self.LOCKUP_SUB_SIZE, self.SUB_COLOR, "title", align="center",
             shadow=False)

    def build(self):
        root = self.root
        game = self.game
        scale = (self._half_width() - 10.0) / REF_HALF_W

        def X(value):
            return value * scale

        def W(value):
            return value * scale

        # ---- top left: the intro's wordmark, reused here ---------------
        # A plain 22 px label read as empty next to the tank, so the top-left
        # now wears the same stacked lockup the intro assembles: AQUA over
        # RIVALS 3D, every glyph a white fill with a cyan copy grown behind it
        # as a stroke.
        self._build_lockup(root, X)
        icon(root, ui_art.star_icon(64, True), X(430), STAT_Y, 22, 22)
        self.chip_stars = text(root, "", X(448), STAT_Y, 22, C["gold"],
                               align="left", shadow=False)
        icon(root, ui_art.fish_icon(settings.FISH_SPECIES[0], 192, 128),
             X(556), STAT_Y, W(30), 20)
        self.chip_fish = text(root, "", X(576), STAT_Y, 22, C["gold"],
                              align="left", shadow=False)
        self.chip_levels = text(root, "", X(680), STAT_Y, 22, C["accent"],
                                align="left", shadow=False)

        # The desktop menu asks for the theme itself; this menu replaces it, so
        # the phone home screen has to start the music or the whole menu stays
        # silent no matter how well the audio backend works.
        try:
            game.audio.play_music(
                "menu",
                game.save["settings"].get("graphics_quality", "medium"),
                fade=0.8)
        except Exception as exc:
            print("[AQUA-MOBILE] menu music failed: %r" % (exc,), flush=True)

        # ---- bottom left: current mode + START ------------------------
        # The halo is baked once and pulsed by scaling it, so the only cost
        # per frame is one transform on one quad.
        self.halo = icon(root, ui_art.radial_glow(
            256, (1.0, 0.82, 0.30), 0.55, 2.0), X(-500), MODES_Y,
            W(START_W * 1.5), START_H * 2.6)

        self.mode_card = button(root, X(-500), MODE_CARD_Y, W(470), MODES_H,
                                "", self._toggle_sheet, 1, radius=20,
                                variant="card")
        text(root, "MODE", X(-712), MODE_CARD_Y + 20, 16, C["muted"],
             align="left", shadow=False)
        self.mode_label = text(root, "", X(-712), MODE_CARD_Y - 12, 28,
                               C["white"], "title", align="left")

        button(root, X(-500), MODES_Y, W(START_W), START_H, "START",
               self._start_selected, 40, variant="gold")

        # ---- right edge: the short list -------------------------------
        links = (
            ("LEVELS", game.show_level_select),
            ("FISH", game.show_collection),
            ("HOW TO PLAY", game.show_how_to),
            ("SETTINGS", game.show_settings),
            ("INFO", game.show_developer_info),
            ("QUIT", self._confirm_quit),
        )
        # Six pills now, so the rail starts a little higher and steps tighter;
        # otherwise the last one reaches the version line.
        y = 158.0
        for label, command in links:
            button(root, X(676), y, W(190), 74, label, command, 22,
                   variant="ghost")
            y -= 82.0

        self.version = text(root, "v1.0", X(740), -336, 16, C["muted"],
                            align="right", shadow=False)

        self._build_sheet()

    def _build_sheet(self):
        """The mode sheet: hidden until the mode card is tapped."""
        scale = (self._half_width() - 10.0) / REF_HALF_W

        def X(value):
            return value * scale

        def W(value):
            return value * scale

        root = ui.blend(self.root.attachNewNode("mode_sheet"))
        self.sheet_root = root

        # The sheet lives in the band above the primary cluster.  At its old
        # centre it covered the MODE card and START, and its bottom edge ran
        # well past the last row; the height now hugs the rows plus a header.
        height = SHEET_ROW_H * len(MODES) + 80.0
        top = 110.0
        panel(root, X(-250), top, W(SHEET_W + 60), height, 28, style="glass",
              alpha=0.90, alpha_bottom=0.97, streak=0.05, inner_shadow=0.22)
        header_y = top + height / 2 - 42
        text(root, "SELECT MODE", X(-540), header_y, 26, C["accent"],
             "title", align="left")
        button(root, X(10), header_y, W(150), 52, "CLOSE",
               self._close_sheet, 20, variant="ghost")
        self.sheet_rows = []
        self.sheet_texts = []
        y = top + height / 2 - 94
        for index, (_key, label, blurb, _cmd) in enumerate(MODES):
            row = button(root, X(-250), y - 38, W(SHEET_W), SHEET_ROW_H - 12, "",
                         lambda i=index: self._pick_mode(i), 1, radius=16,
                         variant="card")
            label_node = text(root, label, X(-540), y - 18, 28, C["text"], "title",
                              align="left")
            blurb_node = text(root, blurb, X(-540), y - 52, 18, C["muted"],
                              align="left", shadow=False)
            self.sheet_rows.append(row)
            self.sheet_texts.append((label_node, blurb_node))
            y -= SHEET_ROW_H

        self.sheet_root.hide()

    # ------------------------------------------------------------------
    # mode sheet behaviour
    # ------------------------------------------------------------------
    def _toggle_sheet(self):
        if self._sheet_open:
            self._close_sheet()
        else:
            self._open_sheet()

    def _open_sheet(self):
        self._sheet_open = True
        self.sheet_root.show()
        self._slide_sheet(1)

    def _close_sheet(self):
        if not self._sheet_open:
            return
        self._sheet_open = False
        self._slide_sheet(0)

    def _slide_sheet(self, direction):
        """Slide the sheet from below the frame and fade it in on one task."""
        from panda3d.core import Point3
        if self._sheet_task is not None:
            try:
                self.game.taskMgr.remove(self._sheet_task)
            except Exception:
                pass
            self._sheet_task = None
        # Hidden means well below the frame, not 90 units down: the sheet is
        # taller than that band and would have stayed on screen.
        end = 0.0 if direction else -620.0
        begin = self.sheet_root.getPos().z / (1.0 / 360.0)

        def _step(task):
            dt = self.game.clock.getDt()
            step = min(1.0, dt / 0.16)
            value[0] = min(1.0, value[0] + step)
            ease = 1.0 - (1.0 - value[0]) ** 3
            z = begin + (end - begin) * ease
            self.sheet_root.setPos(Point3(0, 0, ui.px(z)))
            if value[0] >= 1.0:
                self._sheet_task = None
                if not direction:
                    self.sheet_root.hide()
                return task.done
            return task.cont

        value = [0.0]
        self._sheet_task = self.game.taskMgr.add(_step, "aqua-mode-sheet")

    def _pick_mode(self, index):
        self._mode = index % len(MODES)
        self.refresh()
        self._close_sheet()

    def _start_selected(self):
        _key, _label, _blurb, command_name = MODES[self._mode]
        command = getattr(self.game, command_name, None)
        if command is None:
            return
        if command_name == "continue_campaign":
            # CONTINUE used to jump straight in with no hint of which level it
            # would be; on a phone that is a surprise start.
            self._confirm_campaign()
            return
        print("[AQUA-MOBILE] start mode=%s" % (_key_of(self._mode),), flush=True)
        command()

    # ----------------------------------------------------- campaign confirm
    def _confirm_campaign(self):
        nxt = _next_campaign_level(self.game.save)
        if nxt is None or getattr(self, "_campaign_panel", None) is None:
            self._build_campaign_panel()
            nxt = _next_campaign_level(self.game.save)
        if nxt is None:
            self.game.continue_campaign()
            return
        ui.set_text(self._campaign_text,
                    "LEVEL %d  %s" % (nxt["id"], nxt["name"].upper()))
        self._campaign_panel.show()

    def _build_campaign_panel(self):
        from direct.gui import DirectGuiGlobals as DGG
        from direct.gui.DirectGui import DirectFrame
        root = ui.blend(self.game.aspect2d.attachNewNode("campaign_confirm"))
        root.setBin("fixed", 80)
        DirectFrame(parent=root, relief=DGG.FLAT, frameColor=(0, 0, 0, 0.74),
                    frameSize=(-2, 2, -1.1, 1.1))
        panel(root, 0, 0, 660, 320, 24, style="glass", alpha=0.95,
              alpha_bottom=0.97, border=C["gold"], border_alpha=0.45)
        text(root, "CONTINUE CAMPAIGN?", 0, 102, 30, C["white"], "title",
             shadow=False)
        self._campaign_text = text(root, "", 0, 54, 26, C["accent"], shadow=False)
        text(root, "Your progress is saved. The next unfinished level starts now.",
             0, 12, 16, C["muted"], shadow=False)
        button(root, -155, -92, 250, 56, "CANCEL", root.hide, 19,
               variant="secondary")
        button(root, 155, -92, 250, 56, "BEGIN", self._begin_campaign, 19,
               variant="gold")
        root.hide()
        self._campaign_panel = root

    def _begin_campaign(self):
        if getattr(self, "_campaign_panel", None) is not None:
            self._campaign_panel.hide()
        self.game.continue_campaign()

    # ------------------------------------------------------------------
    def refresh(self):
        save = self.game.save
        stars = level_manager.total_stars(save)
        unlocked = len(save.get("unlocked_levels", [1]))
        found = len(save.get("discoveries", []))
        total_levels = len(settings.LEVELS)
        total_fish = len(settings.FISH_SPECIES)

        ui.set_text(self.chip_stars, "%d/%d" % (stars, total_levels * 3))
        ui.set_text(self.chip_fish, "%d/%d" % (found, total_fish))
        ui.set_text(self.chip_levels, "LVL %d/%d" % (unlocked, total_levels))
        # The mode card has to show the mode a tap on START will actually use.
        # Settings changes it too (GAME MODE switch), so read the save here
        # instead of trusting the last pick on the sheet: START used to reset a
        # phone player back to single player without saying so.
        if self._mode in (0, 1):
            single = bool(save.get("settings", {}).get("single_player", True))
            self._mode = 0 if single else 1
        _key, label, _blurb, _cmd = MODES[self._mode]
        ui.set_text(self.mode_label, label)
        # The sheet has to say what CONTINUE will actually do: the campaign row
        # used to promise "the ten levels" no matter where the player was.
        texts = getattr(self, "sheet_texts", None)
        if texts and len(texts) > 2:
            nxt = _next_campaign_level(save)
            if nxt is not None:
                ui.set_text(texts[2][1], "CONTINUE - LEVEL %d  %s"
                            % (nxt["id"], nxt["name"].upper())
                            if not _campaign_finished(save) else "TEN LEVELS CLEARED")

    def update(self, dt):
        """Pulse the START halo.  Driven by the game's own frame task."""
        self._pulse += dt
        if getattr(self, "halo", None) is None:
            return
        import math
        amount = 0.90 + 0.10 * math.sin(self._pulse * 2.2)
        try:
            self.halo.setScale(amount)
        except Exception:
            pass


def _next_campaign_level(save):
    """The level CONTINUE would start, so the sheet can name it."""
    unlocked = save.get("unlocked_levels", [1]) or [1]
    completed = save.get("completed_levels", []) or []
    for lid in unlocked:
        if lid not in completed:
            return level_manager.get_level(lid)
    return level_manager.get_level(unlocked[-1])


def _campaign_finished(save):
    """True when every unlocked level has been completed."""
    unlocked = save.get("unlocked_levels", [1]) or [1]
    completed = save.get("completed_levels", []) or []
    return all(lid in completed for lid in unlocked) and len(unlocked) >= len(settings.LEVELS)


def _key_of(index):
    return MODES[index % len(MODES)][0]


def install(menus_module=None):
    """Point ``menus.MainMenu`` at the phone screen.

    ``game.py`` builds its menu with ``menus.MainMenu(self, "main")`` and looks
    the name up on the module when it runs, so replacing it swaps the home
    screen without touching a desktop file and without a second menu path.
    """
    menus_module = menus_module or menus
    if getattr(menus_module, "_mobile_home_installed", False):
        return True
    menus_module.MainMenu = MobileHomeMenu
    menus_module._mobile_home_installed = True
    return True
