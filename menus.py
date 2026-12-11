"""Every full-screen menu: title, level select, collection book, how to play,
settings, controls remapping, pause and results.
"""

import math

from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectFrame
from direct.showbase import ShowBaseGlobal

import level_manager
import settings
import ui
import ui_art
from ui import C, px, text, panel, button, icon, slider, toggle, set_toggle

ASC = C["accent"]


def is_mobile():
    """True inside the packaged Android build.

    Used only to trim or re-word desktop-only UI on the phone; every call site
    keeps its desktop branch exactly as it was.
    """
    try:
        import platform_save
        return bool(platform_save.is_android())
    except Exception:
        return False


def _back_button(screen, command):
    """Navigation in the same corner on every phone screen.

    The desktop BACK sits bottom-left, which is the Android back-gesture lane on
    a phone: a downward swipe to go back also stroked the button.  Phones get a
    top-left BACK instead.
    """
    if is_mobile():
        button(screen.root, -636, 300, 150, 46, "BACK", command, 18,
               variant="secondary")
    else:
        button(screen.root, -520, -310, 220, 46, "BACK", command, 19,
               variant="secondary")


def _quality_ladder(kind):
    """The order the matching quality setting cycles through."""
    if kind == "graphics":
        return tuple(settings.GRAPHICS_QUALITY_LEVELS)
    return tuple(settings.QUALITY.keys())


def _quality_value(game, kind):
    st = game.save.get("settings", {})
    if kind == "graphics":
        return settings.graphics_quality_name(st.get("graphics_quality", "medium"))
    return str(st.get("quality", "low"))


def _quality_step(screen, kind, direction):
    """Step a quality row, warning before leaving the phone's LOW preset.

    The phone build starts at LOW because the higher presets stutter.  Raising
    them is allowed (approved mobile rule) but takes two taps: the first arms the
    choice and prints the warning on the row, the second applies it.  A pop-up
    card was tried first and could not be layered over the settings rows in this
    UI, so the warning lives in the screen itself.
    """
    cycle = (screen.game.cycle_graphics_quality if kind == "graphics"
             else screen.game.cycle_quality)
    hint = getattr(screen, "quality_hint", None)

    def _clear_hint():
        screen._pending_quality = None
        if hint is not None:
            ui.set_text(hint, "")

    ladder = _quality_ladder(kind)
    try:
        index = ladder.index(_quality_value(screen.game, kind))
    except ValueError:
        index = 0

    if not is_mobile() or direction < 0 or index + 1 >= len(ladder):
        # Desktop, stepping down, or already at the top: unchanged behaviour.
        _clear_hint()
        cycle(direction)
        screen.refresh()
        return

    target = ladder[index + 1]
    if getattr(screen, "_pending_quality", None) == (kind, target):
        _clear_hint()
        cycle(direction)
        screen.refresh()
        return

    screen._pending_quality = (kind, target)
    if hint is not None:
        ui.set_text(hint, "%s MAY STUTTER ON THIS PHONE  -  TAP + AGAIN TO ACCEPT"
                          % target.upper())


class Screen:
    def __init__(self, game, name):
        self.game = game
        self.name = name
        self.root = ui.blend(ShowBaseGlobal.aspect2d.attachNewNode("screen_" + name))
        self.root.hide()
        self.built = False

    def build(self):
        pass

    def refresh(self):
        pass

    def show(self):
        if not self.built:
            self.build()
            self.built = True
        self.refresh()
        self.root.show()
        ui.reveal(self.root)
        return self

    def hide(self):
        ui.finish_reveal(self.root)
        self.root.hide()


def title(text_value, y, size=64, color=None, parent=None, x=0, align="center"):
    return text(parent or ShowBaseGlobal.aspect2d, text_value, x, y, size, color or C["white"], font="title", align=align, shadow=False)


def species_hint(spec):
    """A hint for an undiscovered card: shape and pattern, never the name."""
    pattern = {"spots": "SPOTTED", "stripe": "STRIPED", "bands": "BANDED",
               "patches": "PATCHED"}.get(spec.get("pattern"), "PLAIN")
    if spec.get("spikes"):
        body = "SPINY"
    elif spec.get("big_fins"):
        body = "BIG FINS"
    elif spec.get("height", 0) >= 1.0:
        body = "DEEP BODY"
    elif spec.get("length", 0) >= 1.9:
        body = "LONG"
    else:
        body = "SLIM"
    return "%s  %s" % (pattern, body)


def backdrop(parent, alpha=0.55, style="gradient"):
    if style == "water":
        tex = ui_art.water_scrim(512, 282, alpha)
    else:
        tex = ui_art.gradient_overlay(
            64, 512, (0.0, 0.03, 0.06), (0.0, 0.02, 0.05), alpha * 0.4, alpha)
    DirectFrame(
        parent=parent, frameTexture=tex,
        frameColor=(1, 1, 1, 1), relief=DGG.FLAT, frameSize=(-2.0, 2.0, -1.1, 1.1))


# ==========================================================================
class MainMenu(Screen):
    def build(self):
        # Left scrim keeps the wordmark and the button panel legible over the
        # water.  It now ends before the middle of the screen; stretching it
        # across the whole width dimmed the left half and left the right half
        # bright, which read as a wash across the tank.  A second, softer
        # scrim closes the right edge so the water recedes there instead of
        # being cut off by the frame.
        self.bg = DirectFrame(
            parent=self.root, relief=DGG.FLAT, frameColor=(1, 1, 1, 1),
            frameTexture=ui_art.side_fade(512, 8, (0.0, 0.02, 0.05), 0.94, 0.0),
            frameSize=(px(-640), px(180), px(-360), px(360)),
        )
        self.bg_right = DirectFrame(
            parent=self.root, relief=DGG.FLAT, frameColor=(1, 1, 1, 1),
            frameTexture=ui_art.side_fade(512, 8, (0.0, 0.02, 0.05), 0.0, 0.58),
            frameSize=(px(400), px(640), px(-360), px(360)),
        )
        # A soft tank-light bloom sits behind the wordmark; it is one baked
        # texture, not a per-frame effect.
        self.title_glow = icon(self.root, ui_art.radial_glow(
            256, (0.30, 0.78, 1.0), 0.45, 2.2), -400, 190, 480, 340)
        title("AQUA", 258, 84, C["white"], self.root, -420)
        title("RIVALS 3D", 190, 58, C["accent"], self.root, -420)
        self.mode_caption = text(self.root, "", -420, 148, 18,
                                 C["muted"], shadow=False)

        # The animated 3D showcase behind the menu is built once by
        # Game._build_showcase() and lives in render space; the menu must not
        # create a second aquarium or parent 3D geometry under aspect2d.

        # Now build the menu panel on top. Left edge stays inside aspect2d
        # (x = -640), so the panel and its buttons never clip off screen.
        panel(self.root, -415, -78, 440, 420, 24, style="glass", alpha=0.84,
              alpha_bottom=0.95, streak=0.06, inner_shadow=0.18,
              bands=[(0.980, 0.988, C["accent"][:3], 0.32)])
        labels = [
            ("SINGLE PLAYER", self.game.start_single_player, "gold"),
            ("LOCAL 2-PLAYER", self.game.start_local_multiplayer, "gold"),
            ("PLAY CAMPAIGN", self.game.continue_campaign, "secondary"),
            ("LEVEL SELECT", self.game.show_level_select, "secondary"),
            ("FISH COLLECTION", self.game.show_collection, "secondary"),
            ("HOW TO PLAY", self.game.show_how_to, "secondary"),
            ("WATCH DEMO", self.game.start_demo, "ghost"),
            ("SETTINGS", self.game.show_settings, "ghost"),
            ("QUIT", self.game.quit_game, "ghost"),
        ]
        y = 99
        for index, (label, command, variant) in enumerate(labels):
            button(self.root, -415, y, 400, 35, label, command, 17,
                   variant=variant)
            y -= 42 if index < 2 else 39

        # Footer rail: baked sunken strip carrying three icon stat chips.
        # y = -304 (rail 40 tall -> -324..-284) keeps the whole strip, and the
        # star text on it, clear of the panel bottom (-288) and fully inside
        # the visible frame even on the saved 1366x697 window, where aspect2d
        # only shows up to about y = -326.  At the old y = -318 the STARS text
        # sat exactly on that cut line and half of the rail was clipped away.
        panel(self.root, 0, -304, 1240, 40, 12, style="sunken", alpha=0.46)
        icon(self.root, ui_art.star_icon(64, True), -596, -304, 20, 20)
        self.chip_stars = text(self.root, "", -578, -304, 16, C["gold"],
                               align="left", shadow=False)
        self.chip_levels = text(self.root, "", 0, -304, 16, C["gold"],
                                align="center", shadow=False)
        icon(self.root, ui_art.fish_icon(settings.FISH_SPECIES[0]), 208, -304, 26, 18)
        self.chip_found = text(self.root, "", 228, -304, 16, C["gold"],
                               align="left", shadow=False)
        mode = "Single Player" if self.game.save["settings"].get("single_player", False) else "local 2-player"
        self.version = text(self.root, f"v1.0  -  Panda3D  -  {mode}",
                            604, -304, 14, C["muted"], align="right",
                            shadow=False)

    def refresh(self):
        save = self.game.save
        stars = level_manager.total_stars(save)
        unlocked = len(save.get("unlocked_levels", [1]))
        found = len(save.get("discoveries", []))
        ui.set_text(self.chip_stars,
                    "STARS %d/%d" % (stars, len(settings.LEVELS) * 3))
        ui.set_text(self.chip_levels, "LEVELS %d/10" % unlocked)
        ui.set_text(self.chip_found,
                    "FISH %d/%d" % (found, len(settings.FISH_SPECIES)))
        single_player = bool(save.get("settings", {}).get("single_player", False))
        ui.set_text(self.mode_caption,
                    "ONE AQUARIUM. YOU VS AI. TEN LEVELS." if single_player else
                    "TWO AQUARIUMS. ONE KEYBOARD. TEN LEVELS.")
        try:
            mode = "Single Player" if single_player else "local 2-player"
            if hasattr(self, "version"):
                self.version.setText(f"v1.0  -  Panda3D  -  {mode}")
        except Exception:
            pass


# ==========================================================================
class LevelSelect(Screen):
    COLS = 5
    CARD_W = 224
    CARD_H = 168

    def build(self):
        backdrop(self.root, 0.76, style="water")
        title("CAMPAIGN", 300, 56, C["white"], self.root)
        text(self.root, "Ten levels. Win one to unlock the next. Both players share the "
                        "campaign progress.", 0, 262, 17, C["muted"], shadow=False)
        # One glass board behind the whole grid.  The divider between the two
        # rows is baked into its texture, so the board costs a single draw.
        panel(self.root, 0, 18, 1256, 420, 26, style="glass", alpha=0.62,
              alpha_bottom=0.84, streak=0.04, inner_shadow=0.20,
              bands=[(0.513, 0.520, C["accent"][:3], 0.20)])
        self.cards = []
        for i, level in enumerate(settings.LEVELS):
            col = i % self.COLS
            row = i // self.COLS
            x = -500 + col * 250
            y = 120 - row * 190
            card = DirectFrame(parent=self.root, relief=None, frameColor=(0, 0, 0, 0),
                              frameSize=(px(-112), px(112), px(-80), px(80)),
                              pos=(px(x), 0, px(y)))
            click = button(card, 0, 0, self.CARD_W, self.CARD_H, "",
                           lambda lid=level["id"]: self.game.start_level(lid), 1,
                           radius=18, variant="card")
            num = text(card, "01", -88, 52, 36, C["accent"], "title", align="left")
            # Phone type scale: the desktop 15 px name was ~22 device px, below
            # comfortable reading on a 6.7" screen.
            name = text(card, level["name"].upper(), -88, 20, 19, C["text"], align="left",
                        wordwrap=188)
            stars = []
            for s in range(3):
                stars.append(icon(card, ui_art.star_icon(64, False), -74 + s * 26, -22, 22, 22))
            missions = text(card, "", -88, -50, 15, C["muted"], align="left", wordwrap=188)
            # The locked row replaces the star row, so "LOCKED" never lands
            # on top of the level name.
            # -40, not -22: at 18 px a two-line name reaches the old anchor.
            lock = text(card, "LOCKED", -88, -40, 18, C["muted"], "title",
                        align="left")
            lock_badge = icon(card, ui_art.lock_icon(64), 84, -22, 22, 22)
            lock_badge.hide()
            wins = text(card, "", 88, 56, 14, C["muted"], align="right")
            self.cards.append({"level": level, "frame": card, "num": num,
                               "name": name, "stars": stars, "missions": missions,
                               "lock": lock, "lock_badge": lock_badge,
                               "wins": wins, "click": click})
        _back_button(self, self.game.show_menu)

    def refresh(self):
        save = self.game.save
        unlocked = save.get("unlocked_levels", [1])
        stars = save.get("stars", {})
        wins = save.get("level_wins", {})
        for card in self.cards:
            level = card["level"]
            lid = level["id"]
            is_open = lid in unlocked
            earned = int(stars.get(str(lid), 0))
            card["num"].setText("%02d" % lid)
            card["name"].setText(level["name"].upper())
            card["missions"].setText(level_manager.mission_summary(level))
            for i, star in enumerate(card["stars"]):
                star["frameTexture"] = ui_art.star_icon(64, bool(i < earned))
            w = wins.get(str(lid), {})
            record = ""
            if w.get("p1") or w.get("p2"):
                record = "P1 %d  P2 %d" % (int(w.get("p1", 0)), int(w.get("p2", 0)))
            card["wins"].setText(record)
            if is_open:
                card["lock"].hide()
                card["lock_badge"].hide()
                for star in card["stars"]:
                    star.show()
                card["missions"].show()
                card["click"]["state"] = DGG.NORMAL
                card["click"]["frameColor"] = (1, 1, 1, 1)
                card["num"].setFg(C["accent"])
                card["name"].setFg(C["text"])
            else:
                card["lock"].show()
                card["lock_badge"].show()
                for star in card["stars"]:
                    star.hide()
                card["missions"].hide()
                card["click"]["state"] = DGG.DISABLED
                card["click"]["frameColor"] = (0.45, 0.50, 0.58, 1)
                card["num"].setFg(C["muted"])
                card["name"].setFg(C["muted"])


# ==========================================================================
class Collection(Screen):
    CARD_W = 288
    CARD_H = 142

    def build(self):
        backdrop(self.root, 0.78, style="water")
        title("FISH COLLECTION", 300, 54, C["white"], self.root)
        self.summary = text(self.root, "", 0, 262, 17, C["muted"], shadow=False)
        # One glass board behind the twelve cards.  Twelve species means three
        # rows, so the board is sized for three and carries two baked dividers.
        panel(self.root, 0, -20, 1240, 456, 26, style="glass", alpha=0.60,
              alpha_bottom=0.82, streak=0.035, inner_shadow=0.20,
              bands=[(0.334, 0.342, C["accent"][:3], 0.18),
                     (0.658, 0.666, C["accent"][:3], 0.18)])
        self.cards = []
        for i, spec in enumerate(settings.FISH_SPECIES):
            col = i % 4
            row = i // 4
            x = -462 + col * 308
            y = 128 - row * 148
            card = DirectFrame(parent=self.root, relief=None, frameColor=(0, 0, 0, 0),
                              frameSize=(px(-144), px(144), px(-66), px(66)),
                              pos=(px(x), 0, px(y)))
            rarity_color = settings.RARITY_INFO[spec["rarity"]]["color"][:3]
            bg = panel(card, 0, 0, self.CARD_W, self.CARD_H, 16, style="glass",
                       alpha=0.82, alpha_bottom=0.92, inner_shadow=0.12,
                       bands=[(0.905, 0.960, rarity_color, 0.30)])
            # Portrait on the left, then one tidy left-aligned text column:
            # name / status / rarity, with the value pinned bottom-right.
            pic = icon(card, ui_art.fish_icon(spec, silhouette=True), -90, 0, 100, 67)
            # Phone type scale: 17/13/12 px read as 25/19/18 device px, so the
            # name, status and rarity step up one size each.
            name = text(card, spec["name"], -24, 32, 19, C["text"], align="left",
                        wordwrap=158)
            status = text(card, "NOT CAUGHT", -24, 4, 15, C["muted"], align="left")
            rarity = text(card, settings.RARITY_INFO[spec["rarity"]]["label"],
                          -24, -26, 14, settings.RARITY_INFO[spec["rarity"]]["color"],
                          align="left")
            # The hint gets its own row under the rarity line: sharing y = -30
            # meant the rarity label swapped in place, which at phone size read
            # as a rendering glitch rather than a hint.
            hint = text(card, species_hint(spec), -24, -48, 13, C["accent"],
                        align="left", shadow=False, wordwrap=150)
            hint.hide()
            # The value sits on the status row so a long hint can never
            # collide with it on the row below.
            value = text(card, "VALUE ?", 132, 4, 14, C["muted"], align="right")
            self.cards.append({"spec": spec, "pic": pic, "name": name, "rarity": rarity,
                               "hint": hint, "value": value, "status": status,
                               "panel": bg})
        _back_button(self, self.game.show_menu)

    def refresh(self):
        found = set(self.game.save.get("discoveries", []))
        for card in self.cards:
            spec = card["spec"]
            known = spec["id"] in found
            card["pic"]["frameTexture"] = ui_art.fish_icon(spec, silhouette=not known)
            card["name"].setText(spec["name"] if known else "???")
            card["name"].setFg(C["text"] if known else C["muted"])
            # Unknown cards show a shape/pattern hint where the rarity sits,
            # so the book still reads as a collection to complete.
            card["rarity"].setText(settings.RARITY_INFO[spec["rarity"]]["label"])
            # rarity colours are RGB; setFg wants RGBA
            card["rarity"].setFg(ui.rgba(settings.RARITY_INFO[spec["rarity"]]["color"]))
            if known:
                card["rarity"].show()
                card["hint"].hide()
                card["value"].setText("VALUE %d" % spec["value"])
                card["value"].setFg(C["gold"])
            else:
                card["rarity"].hide()
                card["hint"].show()
                card["value"].setText("VALUE ?")
                card["value"].setFg(C["muted"])
            card["status"].setText("DISCOVERED" if known else "NOT CAUGHT")
            card["status"].setFg(C["good"] if known else C["muted"])
            card["panel"]["frameColor"] = (1, 1, 1, 1) if known else (0.58, 0.64, 0.70, 1)
        self.summary.setText("%d / %d species discovered" % (len(found), len(settings.FISH_SPECIES)))


# ==========================================================================
class HowToPlay(Screen):
    def refresh(self):
        """Re-title the board for the selected mode.

        Everything on this screen is built once, so a GAME MODE switch has to
        rewrite the labels here - the panel must read YOU / AI RIVAL with one
        aquarium in single player and PLAYER 1 / PLAYER 2 otherwise.
        """
        if not getattr(self, "built", False):
            return
        single = bool(self.game.save.get("settings", {}).get("single_player", False))

        def key(name):
            return settings.KEY_LABELS.get(name, name.upper())

        if hasattr(self, "mode_caption"):
            self.mode_caption.setText(
                "One full-screen aquarium. Win missions against the AI to earn stars."
                if single else "Both players have their own controls and aquarium.")
        if hasattr(self, "p1_head"):
            self.p1_head.setText("YOU" if single else "PLAYER 1")
        if hasattr(self, "p2_head"):
            self.p2_head.setText("AI RIVAL" if single else "PLAYER 2")
        if hasattr(self, "p2_lines"):
            p2 = settings.DEFAULT_BINDINGS[2]
            if is_mobile() and not single:
                lines = ["JOYSTICK   swim (right thumb)",
                         "CATCH / FEED   right action button",
                         "INSPECT   right tank button"]
            elif single:
                lines = ["AI-controlled opponent", "", ""]
            else:
                lines = [
                    "ARROWS   swim",
                    "%s   action" % key(p2["action"]),
                    "%s   interact" % key(p2["interact"]),
                ]
            for node, line in zip(self.p2_lines, lines):
                node.setText(line)
        if hasattr(self, "p2_note"):
            self.p2_note.show() if single else self.p2_note.hide()

    def build(self):
        backdrop(self.root, 0.82, style="water")
        title("HOW TO PLAY", 306, 54, C["white"], self.root)
        # Two boards instead of one flat sheet: controls on the left, the
        # game loop on the right.  The coloured caps are baked into the panel
        # textures, so the extra structure costs one draw call, not four.
        panel(self.root, -300, 22, 600, 500, 24, style="glass", alpha=0.76,
              alpha_bottom=0.92, streak=0.05, inner_shadow=0.18,
              bands=[(0.980, 0.988, C["p1"][:3], 0.30)])
        panel(self.root, 310, 22, 600, 500, 24, style="glass", alpha=0.76,
              alpha_bottom=0.92, streak=0.05, inner_shadow=0.18,
              bands=[(0.980, 0.988, C["gold"][:3], 0.30)])
        single_player = bool(self.game.save.get("settings", {}).get("single_player", False))
        p1 = settings.DEFAULT_BINDINGS[1]
        p2 = settings.DEFAULT_BINDINGS[2]

        def key(name):
            return settings.KEY_LABELS.get(name, name.upper())

        col = -570
        self.p1_head = text(self.root, "YOU" if single_player else "PLAYER 1",
                            col, 220, 24, C["p1"], "title", align="left",
                            shadow=False)
        if is_mobile():
            # No keys on a phone: name the controls that are actually there.
            lines1 = [
                "JOYSTICK   swim (left thumb)",
                "CATCH / FEED   action button",
                "INSPECT   tank button",
            ]
        else:
            lines1 = [
                "%s %s %s %s   swim" % (key(p1["up"]), key(p1["left"]), key(p1["down"]), key(p1["right"])),
                "%s   action" % key(p1["action"]),
                "%s   interact" % key(p1["interact"]),
            ]
        for i, line in enumerate(lines1):
            text(self.root, line, col, 188 - i * 28, 18, C["text"], align="left", shadow=False)

        col2 = -170
        self.p2_head = text(self.root, "AI RIVAL" if single_player else "PLAYER 2",
                            col2, 220, 24, C["p2"], "title", align="left",
                            shadow=False)
        # Three fixed slots so refresh() can rewrite the column in place when
        # the mode changes; an empty slot simply renders nothing.
        self.p2_lines = [text(self.root, "", col2, 188 - i * 28, 18, C["text"],
                              align="left", shadow=False) for i in range(3)]
        if is_mobile() and not single_player:
            second_lines = [
                "JOYSTICK   swim (right thumb)",
                "CATCH / FEED   right action button",
                "INSPECT   right tank button",
            ]
        elif single_player:
            second_lines = ["AI-controlled opponent"]
        else:
            second_lines = [
                "ARROWS   swim",
                "%s   action" % key(p2["action"]),
                "%s   interact" % key(p2["interact"]),
            ]
        for node, line in zip(self.p2_lines, second_lines):
            node.setText(line)
        # Wrapped inside its own column: unwrapped, the line ran under the first
        # row of the right-hand board.
        self.p2_note = text(self.root, "The AI competes for objectives,\nstars and the win.",
                            col2, 152, 14, C["muted"], align="left", shadow=False,
                            wordwrap=330)
        self.p2_note.hide() if not single_player else self.p2_note.show()
        self.mode_caption = text(
            self.root,
            "One full-screen aquarium. Win missions against the AI to earn stars."
            if single_player else "Both players have their own controls and aquarium.",
            0, 286, 15, C["muted"], shadow=False)

        text(self.root, "ACTION", col, 100, 18, C["accent"], align="left", shadow=False)
        text(self.root, "Catch a wild fish (it joins your shoal, marked in\nyour colour)  /  feed it",
             col + 100, 100, 15, C["muted"], align="left", shadow=False)
        text(self.root, "INTERACT", col, 44, 18, C["accent"], align="left", shadow=False)
        text(self.root, "Inspect nearby decorations and tank features",
             col + 100, 44, 15, C["muted"], align="left", shadow=False)
        text(self.root,
             "The pause button (top right) pauses at any time." if is_mobile()
             else "ESC pauses the game at any time.",
             col, -6, 15, C["muted"], align="left", shadow=False)

        # The panel used to stop here, leaving half of it empty.  These two
        # short sections explain the shoal and the tank settings instead.
        text(self.root, "YOUR SHOAL", col, -48, 18, C["accent"], align="left", shadow=False)
        for i, line in enumerate((
                "A caught fish joins your tank, ringed in your colour.",
                "Feed it three times to grow it; grown fish score more.",
                "Both players build separate shoals from one wild school.")):
            text(self.root, line, col, -74 - i * 22, 14, C["muted"], align="left",
                 shadow=False)
        text(self.root, "THE TANK", col, -152, 18, C["accent"], align="left", shadow=False)
        for i, line in enumerate((
                "Effects Quality drives bubbles, caustics and plants.",
                "Fish Detail trades fins and patterns for frame rate.")):
            text(self.root, line, col, -178 - i * 22, 14, C["muted"], align="left",
                 shadow=False)

        right = 40
        text(self.root, "THE LOOP", right, 220, 24, C["gold"], "title", align="left", shadow=False)
        # The phone runs the full timer (mobile end_level ignores the objective
        # win), so the keyboard-era "instantly" promise is wrong there.
        win_rule = (["5.  The round runs to the timer: most objectives,",
                     "     then highest score, takes it."]
                    if is_mobile() else
                    ["5.  Complete every mission objective first",
                     "     to win the level instantly."])
        steps = [
            "1.  Catch wild fish before your rival does.",
            "2.  Feed a fish three times to grow it.",
            "3.  There is no shop - every fish is one you caught.",
            "4.  Coins come from catches and mission objectives.",
        ] + win_rule
        for i, line in enumerate(steps):
            text(self.root, line, right, 184 - i * 26, 16, C["text"], align="left", shadow=False)

        text(self.root, "SCORING", right, -22, 20, C["accent"], "title", align="left", shadow=False)
        text(self.root, "Catch, feed and grow to build score.\n"
                       "The live scoreboard shows who is ahead.\n"
                       "Three stars = win with every objective and a high score.",
             right, -52, 15, C["muted"], align="left", wordwrap=470, shadow=False)

        text(self.root, "MISSION TYPES", right, -140, 20, C["accent"], "title",
             align="left", shadow=False)
        for i, line in enumerate((
                "Collect / Rare  -  catch fish, including rare species.",
                "Grow / Feed  -  feed a fish until it matures.",
                "Earn  -  bank a coin target before the timer.")):
            text(self.root, line, right, -168 - i * 22, 14, C["muted"], align="left",
                 shadow=False)

        _back_button(self, self.game.show_menu)


# ==========================================================================
class Settings(Screen):
    # The rest of the credit sheet (engine, version, release date) lives on
    # DeveloperInfo: the strip under DATA only has room for the name.
    DEV_NAME = settings.DEV_NAME
    CLASS_LABEL = "DEVELOPER"
    _built = False
    PANEL_Y = -10
    PANEL_H = 620
    PANEL_W = 700
    # Header bands must sit exactly on the section labels below: AUDIO 280,
    # VIDEO 140, CONTROLS -154, DATA -226.  The panel cannot grow any taller
    # (its bottom edge is already 6 px from the visible edge in the 1366x697
    # letterbox), so these rows are spaced to fit inside it instead.
    HEADERS = (280, 140, -154, -226)
    EFFECT_SUMMARY = {
        "low": "LIVE - MINIMAL EFFECTS",
        "medium": "LIVE - BUBBLES + PLANTS",
        "high": "LIVE - ANIMATED CAUSTICS",
        "ultra": "LIVE - ALL EFFECTS",
    }

    def build(self):
        backdrop(self.root, 0.78, style="water")
        title("SETTINGS", 314, 54, C["white"], self.root)
        # One glass panel wraps everything.  Group tints and dividers are
        # baked straight into its texture, so the whole frame is still a
        # single draw call.
        bottom = self.PANEL_Y - self.PANEL_H / 2
        bands = []

        def band(y0, y1, color, a):
            lo = (min(y0, y1) - bottom) / self.PANEL_H
            hi = (max(y0, y1) - bottom) / self.PANEL_H
            bands.append((lo, hi, color, a))

        for hy in self.HEADERS:
            band(hy - 16, hy + 14, (0.0, 0.02, 0.04), 0.16)
            band(hy - 16, hy - 14, C["accent"][:3], 0.30)
        band(-309, -282, (0.0, 0.01, 0.02), 0.22)
        self.panel_bg = panel(self.root, 0, self.PANEL_Y, self.PANEL_W,
                              self.PANEL_H, 24, style="glass", alpha=0.86,
                              alpha_bottom=0.96, bands=bands, streak=0.075,
                              inner_shadow=0.16)
        self.rows = {}

        def section(label, y, summary=None):
            text(self.root, label, -326, y, 15, C["accent"], align="left",
                 shadow=False)
            if summary is not None:
                text(self.root, summary, 326, y, 11, C["muted"], align="right",
                     shadow=False)

        def slider_row(label, y, command, release):
            text(self.root, label, -326, y, 18, C["text"], align="left")
            value = text(self.root, "", 326, y, 18, C["accent"], "title",
                         align="right")
            self.rows[label] = slider(self.root, 0, y - 24, 630, 0.0,
                                      command, release)
            return value

        def stepper_row(label, y, minus, plus, small=False):
            # On a phone the small +/- squares were 51x36 device px, well under
            # the 48 dp (72 px here) a thumb needs to hit reliably.
            if small:
                # Compact variant: used for AI DIFFICULTY, which has to fit
                # in the gap between the GAME MODE row and the CONTROLS band.
                text(self.root, label, -326, y, 14, C["text"], align="left")
                value = text(self.root, "", 196, y, 14, C["accent"], "title",
                             align="right")
                if is_mobile():
                    button(self.root, 238, y, 52, 42, "-", minus, 20,
                           variant="secondary", radius=8)
                    button(self.root, 298, y, 52, 42, "+", plus, 20,
                           variant="secondary", radius=8)
                else:
                    button(self.root, 244, y, 34, 24, "-", minus, 17,
                           variant="secondary", radius=8)
                    button(self.root, 292, y, 34, 24, "+", plus, 17,
                           variant="secondary", radius=8)
                return value
            text(self.root, label, -326, y, 19, C["text"], align="left")
            value = text(self.root, "", 196, y, 20, C["accent"], "title",
                         align="right")
            if is_mobile():
                button(self.root, 232, y, 60, 46, "-", minus, 24,
                       variant="secondary", radius=10)
                button(self.root, 300, y, 60, 46, "+", plus, 24,
                       variant="secondary", radius=10)
            else:
                button(self.root, 240, y, 44, 38, "-", minus, 24,
                       variant="secondary", radius=10)
                button(self.root, 296, y, 44, 38, "+", plus, 24,
                       variant="secondary", radius=10)
            return value

        def switch_row(label, y, command):
            text(self.root, label, -326, y, 19, C["text"], align="left")
            value = text(self.root, "", 196, y, 19, C["accent"], "title",
                         align="right")
            sw = toggle(self.root, 272, y, False, command)
            return value, sw

        # ---------------------------------------------------------- audio
        section("AUDIO", 280)
        self.music_value = slider_row(
            "MUSIC VOLUME", 250,
            lambda v: self._preview_volume("music", v),
            lambda v: self._commit_volume("music", v))
        self.music_slider = self.rows["MUSIC VOLUME"]
        self.sfx_value = slider_row(
            "SOUND EFFECTS", 198,
            lambda v: self._preview_volume("sfx", v),
            lambda v: self._commit_volume("sfx", v))
        self.sfx_slider = self.rows["SOUND EFFECTS"]

        # ---------------------------------------------------------- video
        self.effects_summary = text(self.root, "", 326, 140, 11, C["muted"],
                                    align="right", shadow=False)
        section("VIDEO", 140)
        # Phone-only warning line for the quality rows.  It sits in the empty
        # strip between FISH DETAIL and GAME MODE so no layout moves.
        self.quality_hint = (text(self.root, "", 326, 20, 12, C["gold"],
                                  align="right", shadow=False)
                             if is_mobile() else None)
        self.graphics_value = stepper_row(
            "EFFECTS QUALITY", 98,
            lambda: _quality_step(self, "graphics", -1),
            lambda: _quality_step(self, "graphics", 1))
        self.quality_value = stepper_row(
            "FISH DETAIL", 50,
            lambda: _quality_step(self, "detail", -1),
            lambda: _quality_step(self, "detail", 1))
        # The phone build has no windowed mode: the app is always fullscreen, so
        # the row is desktop-only and VSYNC moves up into the space it used.
        try:
            import platform_save
            android = bool(platform_save.is_android())
        except Exception:
            android = False
        if android:
            # Neither row belongs on a phone: the surface is always fullscreen and
            # the display's refresh rate is owned by the OS and the engine, not by
            # the game, so a VSYNC switch could only mislead.
            self.fullscreen_value = None
            self.fullscreen_toggle = None
            self.vsync_value = None
            self.vsync_toggle = None
        else:
            self.fullscreen_value, self.fullscreen_toggle = switch_row(
                "FULLSCREEN", 2, self.game.toggle_fullscreen)
            self.vsync_value, self.vsync_toggle = switch_row(
                "VSYNC", -46, self.game.toggle_vsync)

        # ----------------------------------------------------------- game mode
        self.single_player_value, self.single_player_toggle = switch_row(
            "GAME MODE", -88,
            self.game.toggle_single_player)
        self.difficulty_value = stepper_row(
            "AI DIFFICULTY", -126,
            lambda: self.game.cycle_ai_difficulty(-1),
            lambda: self.game.cycle_ai_difficulty(1), small=True)

        # ------------------------------------------------------- controls
        # A phone player has no keys to remap: the touch pads are fixed.  The
        # row is desktop-only so it cannot lead to a keyboard screen.
        if not is_mobile():
            section("CONTROLS", -154)
            text(self.root, "KEY BINDINGS", -326, -178, 17, C["text"], align="left")
            text(self.root, "Remap both players", -326, -196, 11, C["muted"],
                 align="left", shadow=False)
            button(self.root, 210, -184, 232, 36, "CHANGE KEYS",
                   self.game.show_controls, 15, variant="secondary")

        # ----------------------------------------------------------- data
        # A phone has no CONTROLS block above this one, so DATA and the developer
        # strip move up into that space.  Left where they were, the developer
        # row hung over the panel's bottom edge and into the gesture lane.
        data_y = -184 if android else -224
        section("DATA", data_y)
        text(self.root, "RESET PROGRESS", -326, data_y - 26, 17, C["text"],
             align="left")
        text(self.root, "Delete all saved stars and fish", -326, data_y - 44, 11,
             C["muted"], align="left", shadow=False)
        button(self.root, 210, data_y - 30, 232, 36, "RESET", self.open_reset, 15,
               variant="danger")

        # Developer strip: the name, the way into the credit page and the way
        # out.  The four lines of 8 px print that used to sit here were
        # unreadable in the 1366x697 letterbox, so the detail moved onto its
        # own screen and this row now advertises it instead.
        band(-322, -282, (0.0, 0.02, 0.05), 0.22)
        dev_y = -252 if android else -293
        self.dev_section_label = text(self.root, self.CLASS_LABEL, -326, dev_y,
                                      16 if android else 15,
                                      C["accent"], align="left", shadow=False)
        # The name under the label, not an 8 px footnote: this strip has to be
        # readable at the smallest supported window, which is what killed the
        # old four-line block.  Phone type is one step larger throughout.
        self.dev_info = text(self.root, self.DEV_NAME, -326, dev_y - 17,
                             14 if android else 12,
                             C["muted"], align="left", shadow=False)
        dev_btn_y = dev_y - 10
        self.dev_info_btn = button(self.root, 108, dev_btn_y,
                                   212 if android else 196,
                                   38 if android else 30, "DEVELOPER INFO",
                                   self.game.show_developer_info,
                                   15 if android else 13, variant="secondary")
        self.back_btn = button(self.root, 288 if android else 272, dev_btn_y,
                               120 if android else 100, 38 if android else 30,
                               "BACK", self.back, 16 if android else 14,
                               variant="primary")

        # build() is now complete: allow refresh() to touch the widgets.
        self._built = True
        self.confirm = DirectFrame(parent=self.root, frameColor=(0, 0, 0, 0.62),
                                   relief=DGG.FLAT, frameSize=(-2, 2, -1.1, 1.1))
        panel(self.confirm, 0, 0, 600, 300, 22, style="danger")
        text(self.confirm, "RESET ALL PROGRESS?", 0, 92, 30, C["bad"], "title",
             shadow=False)
        text(self.confirm, "This permanently deletes every saved star you have\n"
                           "earned, every unlocked level, every win, and your\n"
                           "entire fish collection. This cannot be undone.\n"
                           "Use it only when you want a fresh start.",
             0, 34, 18, C["text"], shadow=False)
        text(self.confirm, "Are you absolutely sure?", 0, -52, 18, C["muted"],
             shadow=False)
        button(self.confirm, -115, -100, 170, 46, "YES, RESET", self.do_reset, 17,
               variant="danger")
        button(self.confirm, 115, -100, 170, 46, "CANCEL", self.close_reset, 17,
               variant="secondary")
        self.confirm.hide()

    def _preview_volume(self, which, value):
        """Apply a drag live without touching the save file every frame."""
        self.game.set_volume(which, value, save=False, refresh=False)
        node = self.music_value if which == "music" else self.sfx_value
        node.setText("%d%%" % int(round(value * 100)))

    def _commit_volume(self, which, value):
        self.game.set_volume(which, value, save=True, refresh=True)

    def show(self, return_to="menu"):
        self.return_to = return_to
        super().show()
        self.confirm.hide()

    def open_reset(self):
        self.confirm.show()

    def close_reset(self):
        self.confirm.hide()

    def do_reset(self):
        self.confirm.hide()
        self.game.reset_progress()
        self.refresh()


    def set_single_player(self, enabled):
        if hasattr(self.game, 'set_single_player'):
            self.game.set_single_player(enabled)
        elif hasattr(self.game, 'toggle_single_player'):
            # If toggling, call toggle once
            st = self.game.save.get('settings', {})
            current = bool(st.get('single_player', False))
            if current != bool(enabled):
                self.game.toggle_single_player()
        self.refresh()

    def back(self):
        self.game.close_settings(self.return_to)

    def refresh(self):
        if not getattr(self, "_built", False):
            return          # the screen has not been built yet
        st = self.game.save.get("settings", settings.DEFAULT_SETTINGS)
        music = st["music_volume"]
        sfx = st["sfx_volume"]
        self.music_value.setText("%d%%" % int(round(music * 100)))
        self.sfx_value.setText("%d%%" % int(round(sfx * 100)))
        if self.rows.get("MUSIC VOLUME") is not None:
            self.rows["MUSIC VOLUME"].set(music, fire=False)
        if self.rows.get("SOUND EFFECTS") is not None:
            self.rows["SOUND EFFECTS"].set(sfx, fire=False)
        self.quality_value.setText(settings.QUALITY[st["quality"]]["label"])
        gq = settings.graphics_quality_name(st.get("graphics_quality", "medium"))
        self.graphics_value.setText(settings.GRAPHICS_LABELS.get(gq, gq.upper()))
        self.effects_summary.setText(self.EFFECT_SUMMARY.get(gq, "LIVE"))
        if self.fullscreen_value is not None:
            self.fullscreen_value.setText("ON" if st["fullscreen"] else "OFF")
            set_toggle(self.fullscreen_toggle, bool(st["fullscreen"]))
        if self.vsync_value is not None:
            self.vsync_value.setText("ON" if st.get("vsync", True) else "OFF")
            set_toggle(self.vsync_toggle, bool(st.get("vsync", True)))
        single_player = bool(st.get("single_player", False))
        self.single_player_value.setText("VS AI" if single_player else "LOCAL 2P")
        set_toggle(self.single_player_toggle, single_player)
        difficulty = st.get("ai_difficulty", "normal")
        self.difficulty_value.setText(
            settings.AI_DIFFICULTY_LABELS.get(difficulty,
                                              str(difficulty).upper()))


# ==========================================================================
class DeveloperInfo(Screen):
    """The full credit sheet: who made the game and what it is built from.

    Settings used to print this at 8 px in the strip under DATA, where nobody
    could read it.  It is a page of its own now, and every line below is a
    class constant so the copy is edited in one block instead of being hunted
    for among the layout calls.
    """

    SUBTITLE = "THE MAKER, THE BUILD AND THE CREDITS"

    MAKER = (
        ("NAME", "KAIS TABREJ HAVERY"),
        ("ROLE", "DESIGN, CODE & ART"),
        ("TEAM", "SOLO PROJECT"),
        ("COURSE", "S.Y.B.Sc. COMPUTER SCIENCE"),
        ("SEMESTER", "SEM III - A.Y. 2026-2027"),
        ("ROLL NO", "123"),
    )
    # Kept out of MAKER so the long college name takes two lines without
    # stealing a row from the list above it.
    COLLEGE = ("COLLEGE", "SMT. CHANDIBAI HIMATHMAL\n"
                          "MANSUKHANI COLLEGE, ULHASNAGAR")

    BUILD = (
        ("GAME", "AQUA RIVALS 3D"),
        ("ENGINE", "PANDA3D 1.10"),
        ("LANGUAGE", "PYTHON 3.12"),
        ("VERSION", "V1.0 - RELEASE"),
        ("PUBLISHED", "2026-10-29"),
        ("PLATFORM", "WINDOWS PC"),
        ("COPYRIGHT", "2026 - ALL RIGHTS RESERVED"),
    )

    MAKER_NOTE = ("Every tank, fish, UI texture and sound in this build was "
                  "made for this project.")

    BUILD_NOTE = ("Runs on Windows PC, built to hold 60 fps on integrated "
                  "graphics.")

    CREDITS = (
        "PANDA3D 1.10 (PYTHON)  -  ENGINE AND RUNTIME",
        "COMIC NEUE + LUCKIEST GUY  -  FONTS (GOOGLE FONTS, OPEN FONTS LICENCE)",
        "AQUARIUM ART, UI TEXTURES AND AUDIO  -  GENERATED FOR THIS PROJECT",
    )

    PANEL_W = 600
    PANEL_H = 470
    PANEL_Y = 8
    ROW_TOP = 170
    ROW_PITCH = 30
    # Widescreen credit page region outside the lower menu panel.  The page
    # is drawn to cover the whole width so the credit sheet never sits on
    # the bare menubar behind it.
    REGION_X = -600
    REGION_W = 1220
    REGION_Y = -288
    REGION_H = 96

    def build(self):
        # The desktop sheet is the class constants below. A mobile build sets
        # `game.mobile_build_info`, which overrides only the build half, its
        # note and the credits - desktop output stays exactly as it was.
        info = getattr(self.game, "mobile_build_info", None) or {}
        self._subtitle = info.get("subtitle", self.SUBTITLE)
        self._build_rows = info.get("build", self.BUILD)
        self._build_note = info.get("build_note", self.BUILD_NOTE)
        self._credits_lines = info.get("credits", self.CREDITS)
        backdrop(self.root, 0.82, style="water")
        title("DEVELOPER INFO", 314, 54, C["white"], self.root)
        text(self.root, self._subtitle, 0, 274, 15, C["muted"], shadow=False)
        self._sheet(-310, "THE MAKER", C["p1"], self.MAKER, self.COLLEGE,
                    self.MAKER_NOTE)
        self._sheet(310, "THE BUILD", C["gold"], self._build_rows, None,
                    self._build_note)
        self._credits()
        # Main credit-page region: a large glass card wraps the whole credit
        # sheet so the content never sits on the bare menubar behind it.
        self._region = panel(
            self.root, self.REGION_X, self.REGION_Y, self.REGION_W, self.REGION_H,
            24, style="glass", alpha=0.92, alpha_bottom=0.96,
            streak=0.05, inner_shadow=0.14,
            bands=[(0.938, 0.948, C["accent"][:3], 0.22),
                   (0.840, 0.854, (0.0, 0.02, 0.04), 0.12)],
            border=C["accent"], border_alpha=0.35)
        self.back_btn = button(self.root, 500, -288, 180, 44, "BACK",
                               self.back, 17, variant="secondary")

    def _sheet(self, x, heading, color, rows, tail=None, note=None):
        """One half of the page: a glass panel and a label / value list."""
        panel(self.root, x, self.PANEL_Y, self.PANEL_W, self.PANEL_H, 24,
              style="glass", alpha=0.78, alpha_bottom=0.92, streak=0.05,
              inner_shadow=0.18, bands=[(0.962, 0.970, color[:3], 0.30)])
        text(self.root, heading, x - 260, 212, 24, color, "title",
             align="left", shadow=False)
        for i, (label, value) in enumerate(rows):
            y = self.ROW_TOP - i * self.ROW_PITCH
            text(self.root, label, x - 260, y, 14, C["muted"], align="left",
                 shadow=False)
            text(self.root, value, x + 260, y, 17, C["accent"], "title",
                 align="right", shadow=False)
        if tail:
            # A wrapped value: same label slot, smaller type, two lines.
            label, value = tail
            y = self.ROW_TOP - len(rows) * self.ROW_PITCH
            text(self.root, label, x - 260, y, 14, C["muted"], align="left",
                 shadow=False)
            text(self.root, value, x + 260, y, 12, C["text"], align="right",
                 shadow=False)
        if note:
            # Without this the panel's lower half was empty glass.
            text(self.root, note, x - 260, -176, 13, C["muted"], align="left",
                 wordwrap=470, shadow=False)

    def _credits(self):
        panel(self.root, 0, -288, 1220, 96, 18, style="glass", alpha=0.82,
              alpha_bottom=0.94, streak=0.04, inner_shadow=0.16)
        text(self.root, "CREDITS", -590, -258, 14, C["accent"], "title",
             align="left", shadow=False)
        for i, line in enumerate(getattr(self, "_credits_lines", self.CREDITS)):
            text(self.root, line, -590, -282 - i * 20, 11, C["muted"],
                 align="left", shadow=False)

    def back(self):
        self.game.close_developer_info()


# ==========================================================================
class Controls(Screen):
    KEY_SIZE = 38
    KEY_GAP = 6
    def _key_x(self, pid, action):
        return self.game.bindings[pid].get(action, "")
    def _key_color(self, pid):
        return C["p1"] if pid == 1 else C["p2"]
    def build(self):
        self.return_to = "settings"
        self.single_player = False
        backdrop(self.root, 0.85, style="water")
        title("CONTROLS", 300, 54, C["white"], self.root)
        for pid, x in ((1, -300), (2, 300)):
            color = C["p1"] if pid == 1 else C["p2"]
            panel(self.root, x, -2, 600, 560, 24, style="glass", alpha=0.78,
                  alpha_bottom=0.92, streak=0.05, inner_shadow=0.18,
                  bands=[(0.888, 0.896, color[:3], 0.26)])
        self.buttons = {}
        self.headings = {}
        self.p2_key_labels = []
        for pid, x in ((1, -300), (2, 300)):
            color = C["p1"] if pid == 1 else C["p2"]
            self.headings[pid] = text(self.root, "PLAYER %d" % pid, x - 30, 238,
                                      24, color, "title", shadow=False)
            for i, action in enumerate(settings.ACTIONS):
                y = 172 - i * 56
                action_label = text(self.root, settings.ACTION_LABELS[action],
                                    x - 210, y, 17, C["muted"], align="left")
                if pid == 2:
                    self.p2_key_labels.append(action_label)
                btn = button(self.root, x + 150, y, 190, 42,
                             self.game.key_label(pid, action).upper(),
                             lambda p=pid, a=action: self.begin(p, a), 18,
                             variant="secondary")
                self.buttons[(pid, action)] = btn
        self.hint = text(self.root, "", 0, -180, 18, C["accent"])
        button(self.root, -300, -232, 280, 46, "RESET DEFAULTS",
               self.game.reset_bindings, 16, variant="ghost")
        button(self.root, 300, -232, 240, 46, "BACK", self.back, 17,
               variant="secondary")
        self.p2_note = text(self.root,
                            "AI opponent - no controls needed.",
                            90, 148, 14, C["muted"], align="left", shadow=False)
        self.p2_note.hide()

    def show(self, return_to="settings"):
        self.return_to = return_to
        super().show()
        self.hint.setText("")

    def refresh(self):
        self.single_player = bool(
            self.game.save.get("settings", {}).get("single_player", False))
        if not hasattr(self, "buttons"):
            return
        for pid, heading in ((1, "YOU" if self.single_player else "PLAYER 1"),
                             (2, "AI RIVAL" if self.single_player else "PLAYER 2")):
            node = self.headings[pid]
            node.setText(heading)
        for pid, action in self.buttons:
            if pid == 1:
                self.buttons[(pid, action)].show()
        p2_controls = [
            (pid, action) for (pid, action) in self.buttons if pid == 2
        ]
        for pid, action in p2_controls:
            btn = self.buttons[(pid, action)]
            btn.show() if not self.single_player else btn.hide()
        for label in self.p2_key_labels:
            label.hide() if self.single_player else label.show()
        self.p2_note.show() if self.single_player else self.p2_note.hide()

    def begin(self, pid, action):
        self.game.begin_remap(pid, action, self)
        self.hint.setText("Press a key for Player %d - %s" % (
            pid, settings.ACTION_LABELS[action]))

    def on_key(self, pid, action, key):
        self.buttons[(pid, action)].setText(key.upper())
        self.hint.setText("Bound %s to %s" % (settings.ACTION_LABELS[action], key.upper()))

    def refresh_bindings(self):
        for (pid, action), btn in self.buttons.items():
            btn.setText(self.game.key_label(pid, action).upper())

    def back(self):
        self.game.close_controls(self.return_to)


# ==========================================================================
class Pause(Screen):
    def build(self):
        backdrop(self.root, 0.72, style="water")
        panel(self.root, 0, 10, 560, 470, 24, style="glass", alpha=0.84,
              alpha_bottom=0.94, streak=0.05, inner_shadow=0.20,
              bands=[(0.925, 0.934, C["accent"][:3], 0.26)])
        title("PAUSED", 190, 46, C["white"], self.root)
        self.info = text(self.root, "", 0, 130, 18, C["muted"], shadow=False)
        # Quick match stats: score and shoal size for each player, with the
        # remaining time between them.  Pure text, so the pause card still
        # costs the same draws.
        self.stats = {}
        self.stats[1] = text(self.root, "", -250, 106, 14, C["p1"],
                             align="left", shadow=False)
        self.stats[2] = text(self.root, "", 250, 106, 14, C["p2"],
                             align="right", shadow=False)
        self.clock = text(self.root, "", 0, 106, 14, C["muted"], shadow=False)
        button(self.root, 0, 70, 380, 48, "RESUME", self.game.resume, 20,
               variant="gold")
        button(self.root, 0, 8, 380, 48, "RESTART LEVEL", self.game.restart_level, 20,
               variant="secondary")
        button(self.root, 0, -54, 380, 48, "SETTINGS", self.game.pause_settings, 20,
               variant="secondary")
        button(self.root, 0, -116, 380, 48, "QUIT TO MENU", self.game.quit_to_menu, 20,
               variant="ghost")
        # A phone needs one-tap silence without a trip through Settings.
        self.mute_btn = None
        if is_mobile():
            self.mute_btn = button(self.root, 178, -172, 170, 40, "SOUND ON",
                                   self._toggle_mute, 15, variant="ghost")

    def _toggle_mute(self):
        self.game.toggle_mute()
        self.refresh()
        text(self.root,
             "TAP RESUME TO CONTINUE" if is_mobile() else "ESC to resume",
             -190, -196, 15, C["muted"], shadow=False)

    def refresh(self):
        if self.game.level:
            self.info.setText("LEVEL %d  -  %s" % (self.game.level["id"],
                                                  self.game.level["name"].upper()))
            left = int(max(0.0, getattr(self.game, "time_left", 0.0)))
            self.clock.setText("%d:%02d" % (left // 60, left % 60))
            for pid in (1, 2):
                player_obj = self.game.players.get(pid)
                if player_obj is None:
                    self.stats[pid].setText("")
                    continue
                st = player_obj.collect_stats()
                self.stats[pid].setText(
                    "P%d  %d PTS   %d FISH" % (pid, st["score"], st["fish"]))
        else:
            self.info.setText("")
            self.clock.setText("")
            for pid in (1, 2):
                self.stats[pid].setText("")
        if getattr(self, "mute_btn", None) is not None:
            st = self.game.save.get("settings", {})
            muted = (st.get("music_volume", 1) <= 0.0 and
                     st.get("sfx_volume", 1) <= 0.0)
            self.mute_btn["text"] = "SOUND OFF" if muted else "SOUND ON"


# ==========================================================================
class Results(Screen):
    ROW_LABELS = ["SCORE", "OBJECTIVES", "COINS EARNED", "FISH CAUGHT",
                  "FISH GROWN", "HAPPINESS"]
    ROW_Y = [-42 - i * 32 for i in range(6)]
    CARD_W = 330
    CARD_H = 262
    CARD_Y = -80

    def _request_next(self):
        """Ask before jumping into the next level.

        A mistap at the end of a match used to start the next level straight
        away, with no way back to read the result screen.
        """
        if getattr(self, "_next_confirm", None) is None:
            self._build_next_confirm()
        self._next_confirm.show()

    def _build_next_confirm(self):
        root = DirectFrame(parent=self.root, frameColor=(0, 0, 0, 0.62),
                           relief=DGG.FLAT, frameSize=(-2, 2, -1.1, 1.1))
        panel(root, 0, 0, 620, 260, 22, style="glass", alpha=0.96,
              alpha_bottom=0.98, border=C["gold"], border_alpha=0.45)
        text(root, "START THE NEXT LEVEL?", 0, 76, 28, C["white"], "title",
             shadow=False)
        text(root, "Your result is already saved.", 0, 26, 16, C["muted"],
             shadow=False)
        button(root, -150, -70, 230, 50, "STAY HERE", root.hide, 18,
               variant="secondary")
        button(root, 150, -70, 230, 50, "NEXT LEVEL", self.game.next_level, 18,
               variant="gold")
        root.hide()
        self._next_confirm = root

    def build(self):
        mobile = is_mobile()
        backdrop(self.root, 0.86, style="water")
        panel(self.root, 0, 0, 1080, 646, 26, style="glass",
              alpha=0.90, alpha_bottom=0.96, border=C["gold"],
              border_alpha=0.40, streak=0.045, inner_shadow=0.18)

        # On a phone the cards stop just above the action row: at the desktop
        # height their bottom border ran straight through the buttons.
        card_y, card_h = (-65, 230) if mobile else (self.CARD_Y, self.CARD_H)

        # Coloured blooms behind each player's card: the winner's side glows.
        self.card_glows = {}
        for pid, x in ((1, -300), (2, 300)):
            main = settings.PLAYER_COLORS[pid]["main"]
            glow = icon(self.root, ui_art.radial_glow(256, main, 0.55, 1.9),
                        x, card_y + 6, 540, 400)
            glow.setColor(1, 1, 1, 0.0)
            self.card_glows[pid] = glow
        self.star_bloom = icon(self.root, ui_art.radial_glow(192, (1.0, 0.82, 0.30), 0.6, 1.7),
                               0, 134, 430, 220)
        self.star_bloom.setColor(1, 1, 1, 0.0)
        self.headline_glow = icon(self.root, ui_art.radial_glow(192, (1, 1, 1), 0.55, 1.8),
                                  0, 238, 470, 200)
        self.headline_glow.setColor(1, 1, 1, 0.0)

        self.eyebrow = text(self.root, "", 0, 288, 13, C["muted"], shadow=False)
        self.headline = text(self.root, "", 0, 238, 60, C["gold"], "title", shadow=False)
        self.reason = text(self.root, "", 0, 196, 16, C["muted"], shadow=False)

        # two tinted stat cards
        self.cards = {}
        self.crowns = {}
        self.names = {}
        for pid, x in ((1, -300), (2, 300)):
            pc = settings.PLAYER_COLORS[pid]
            self.cards[pid] = panel(self.root, x, card_y, self.CARD_W, card_h, 20,
                                    top=(0.05, 0.15, 0.23), bottom=(0.01, 0.05, 0.09),
                                    alpha=0.72, border=pc["main"], border_alpha=0.45)
            DirectFrame(parent=self.root, relief=DGG.FLAT, frameColor=(1, 1, 1, 0.10),
                        frameSize=(px(x - 125), px(x + 125), px(-27), px(-25)))
            self.names[pid] = text(self.root, pc["name"], x, -6, 21, pc["light"],
                                   "title", shadow=False)
            # On a phone the crown shared the name's line, and a four-figure
            # score reaches into that column: the crown landed on the last
            # digit.  It rides above the name there instead.
            crown_x = x if is_mobile() else x - 72
            crown_y = 26 if is_mobile() else -6
            crown = icon(self.root, ui_art.crown_icon(64), crown_x, crown_y,
                         36, 36)
            crown.hide()
            self.crowns[pid] = crown

        # On a phone the action row landed on top of the last two stat rows:
        # the values read straight through the RETRY button.  The stat rows
        # tighten up, into the shorter card, and the buttons drop below them.
        row_ys = self.ROW_Y
        if mobile:
            row_ys = [-24 - i * 28 for i in range(len(self.ROW_LABELS))]
        self.stat_rows = []
        for i, label in enumerate(self.ROW_LABELS):
            y = row_ys[i]
            size = 30 if label == "SCORE" else 23
            text(self.root, label, 0, y, 16, C["muted"], shadow=False)
            self.stat_rows.append((
                text(self.root, "0", -160, y, size, C["text"], "title",
                     align="right", shadow=False),
                text(self.root, "0", 160, y, size, C["text"], "title",
                     align="left", shadow=False)))

        self.star_row = []
        self.star_halo = []
        for i in range(3):
            x = -108 + i * 108
            halo = icon(self.root, ui_art.radial_glow(128, (1.0, 0.82, 0.30), 0.7, 1.5),
                        x, 134, 170, 170)
            halo.setColor(1, 1, 1, 0.0)
            self.star_halo.append(halo)
            self.star_row.append(icon(self.root, ui_art.star_icon(128, False),
                                      x, 134, 96, 96))

        self.reward_bg = icon(self.root, ui_art.rounded_texture(
            660, 44, 22, (0.24, 0.18, 0.05), (0.08, 0.06, 0.02),
            0.85, (1.0, 0.82, 0.30), 0.75), 0, 64, 660, 44)
        self.reward = text(self.root, "", 0, 64, 18, C["gold"], shadow=False)

        # The phone's gesture pill lives at the very bottom edge, so the action
        # row moves up out of it; the desktop layout keeps its old anchors.
        row_y = -212 if mobile else -250
        menu_y = -266 if mobile else -294
        side_x = 340 if mobile else 350
        side_w = 300 if mobile else 320
        self.next_btn = button(self.root, side_x, row_y, side_w, 52, "NEXT LEVEL",
                               self._request_next if mobile
                               else self.game.next_level,
                               20, variant="gold")
        button(self.root, 0, row_y, side_w, 52, "RETRY LEVEL", self.game.restart_level, 19,
               variant="secondary")
        button(self.root, -side_x, row_y, side_w, 52, "LEVEL SELECT",
               self.game.show_level_select, 18, variant="secondary")
        button(self.root, 0, menu_y, 250, 40, "MAIN MENU", self.game.show_menu, 16,
               variant="ghost")

        # twinkles drifting around the title, animated by update()
        self.sparkles = []
        for i in range(18):
            side = -1 if i % 2 else 1
            x = side * (250 + (i % 6) * 40)
            y = 105 + (i * 53) % 165
            s = 10 + (i % 3) * 4
            node = icon(self.root, ui_art.star_icon(64), x, y, s, s)
            node.setColor(1, 1, 1, 0.0)
            self.sparkles.append({"node": node, "x": x, "y": y,
                                  "phase": (i * 0.37) % 1.0,
                                  "speed": 0.08 + (i % 4) * 0.03})
        self.anim = 0.0
        self.winner = 0
        self.earned = 0

    def refresh(self):
        result = self.game.result
        if result is None:
            return
        self.anim = 0.0
        self.winner = result.winner
        self.earned = result.stars

        versus_ai = bool(getattr(self.game.players.get(2), "is_ai", False))
        if result.winner == 0:
            self.headline.setText("DRAW")
            self.headline.setFg(C["muted"])
            self.headline_glow.setColor(0.30, 0.45, 0.55, 0.16)
        else:
            winner_name = "AI" if versus_ai and result.winner == 2 else "PLAYER %d" % result.winner
            self.headline.setText("%s WINS" % winner_name)
            win_color = C["p1"] if result.winner == 1 else C["p2"]
            self.headline.setFg(win_color)
            self.headline_glow.setColor(win_color[0], win_color[1], win_color[2], 0.34)
        level_id = result.level["id"] if result.level else 0
        self.eyebrow.setText("LEVEL %d COMPLETE" % level_id if level_id else "")
        self.reason.setText(
            ("All objectives completed!" if result.reason == "objectives" else
             ("Time up - your progress is compared with the AI." if versus_ai else
              "Time up - most objectives, then highest score wins.")))
        self.star_bloom.setColor(1, 1, 1, 0.55 if result.stars else 0.18)

        for i, star in enumerate(self.star_row):
            star["frameTexture"] = ui_art.star_icon(128, i < result.stars)

        reward = []
        if result.unlocked_next:
            reward.append("LEVEL %d UNLOCKED" % result.unlocked_next)
        for pid in (1, 2):
            if result.new_best.get(pid):
                reward.append("%s NEW BEST SCORE" % (
                    "AI" if versus_ai and pid == 2 else "P%d" % pid))
        if reward:
            self.reward.setText("   -   ".join(reward))
            self.reward.setFg(C["gold"])
        else:
            self.reward.setText("MATCH COMPLETE")
            self.reward.setFg(C["muted"])

        # the winning card gets a brighter fill and a gold outline + crown
        for pid in (1, 2):
            won = result.winner == pid
            pc = settings.PLAYER_COLORS[pid]
            self.names[pid].setText("AI OPPONENT" if versus_ai and pid == 2 else pc["name"])
            self.cards[pid]["frameTexture"] = ui_art.rounded_texture(
                self.CARD_W, self.CARD_H, 20,
                (0.11, 0.24, 0.34) if won else (0.045, 0.13, 0.20),
                (0.02, 0.08, 0.13) if won else (0.01, 0.05, 0.09),
                0.90 if won else 0.62,
                C["gold"] if won else pc["main"],
                0.95 if won else 0.35,
                inner_highlight=(1, 1, 1), inner_highlight_alpha=0.16 if won else 0.06,
                inner_rim=C["gold"] if won else pc["light"], inner_rim_alpha=0.30 if won else 0.14,
                inner_shadow=0.20)
            self.crowns[pid].show() if won else self.crowns[pid].hide()
            self.names[pid].setFg(C["gold"] if won else pc["main"] + (1.0,))

        stats = [self.game.players[1].collect_stats(), self.game.players[2].collect_stats()]
        p1_mission = self.game.players[1].mission
        p2_mission = self.game.players[2].mission
        p1_total = p1_mission.total if p1_mission else 0
        p2_total = p2_mission.total if p2_mission else 0
        values = [
            (stats[0]["score"], stats[1]["score"]),
            ("%d/%d" % (stats[0]["objectives"], p1_total),
             "%d/%d" % (stats[1]["objectives"], p2_total)),
            (stats[0]["earned"], stats[1]["earned"]),
            (stats[0]["caught"], stats[1]["caught"]),
            (stats[0]["grown"], stats[1]["grown"]),
            ("%d%%" % stats[0]["happiness"], "%d%%" % stats[1]["happiness"]),
        ]
        for i, (a, b) in enumerate(values):
            for pid, value in ((1, a), (2, b)):
                node = self.stat_rows[i][pid - 1]
                node.setText(str(value))
                node.setFg(settings.PLAYER_COLORS[pid]["light"] + (1.0,)
                           if result.winner == pid else C["text"])

        # Ask the save, not this match: replaying an already-unlocked level
        # leaves unlocked_next as None even though the next level is playable.
        nxt = level_manager.next_level_id(result.level["id"])
        has_next = nxt is not None and nxt in self.game.save.get("unlocked_levels", [1])
        if has_next:
            self.next_btn.show()
        else:
            self.next_btn.hide()

    def update(self, dt):
        """Pop the stars in, breathe the winner glow and drift the twinkles."""
        self.anim += dt
        t = self.anim
        for i, star in enumerate(self.star_row):
            k = max(0.0, min(1.0, (t - 0.20 - i * 0.15) / 0.34))
            ease = 1.0 - (1.0 - k) ** 3
            if i < self.earned:
                star.setScale(0.55 + 0.45 * ease + 0.03 * math.sin(t * 2.6 + i))
                self.star_halo[i].setColor(1, 1, 1,
                                           0.16 * ease + 0.05 * math.sin(t * 2.6 + i))
            else:
                star.setScale(0.72 + 0.28 * ease)
                self.star_halo[i].setColor(1, 1, 1, 0.0)

        for pid in (1, 2):
            if self.winner == 0:
                base = 0.08
            else:
                base = 0.34 if self.winner == pid else 0.0
            self.card_glows[pid].setColor(1, 1, 1, base + 0.05 * math.sin(t * 1.7))

        if self.winner:
            color = C["p1"] if self.winner == 1 else C["p2"]
            self.headline_glow.setColor(color[0], color[1], color[2],
                                        0.30 + 0.06 * math.sin(t * 1.3))

        for sp in self.sparkles:
            phase = (t * sp["speed"] * 4.0 + sp["phase"]) % 1.0
            node = sp["node"]
            node.setPos(px(sp["x"]), 0, px(sp["y"] + phase * 34))
            node.setColor(1, 1, 1, 0.34 * math.sin(math.pi * phase))
            node.setR(phase * 120.0)
