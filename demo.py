"""The in-game demonstration.

Rather than a video, the demo runs the real game with two bot-controlled
players.  Everything on screen (catching, feeding, growth, missions, the
scoreboard) is the actual gameplay code, so the demo can never drift out of
sync with the real rules.
"""

import math
import random

import settings


class Bot:
    """A tiny pilot that swims toward a target and presses its action key."""

    def __init__(self, game, player_obj, scripted=False):
        self.game = game
        self.player = player_obj
        self.scripted = scripted
        self.keys = set()
        self.act_timer = 0.0
        self.phase = "catch"
        self.phase_timer = 0.0
        self.wait = 0.0
        self.wander = None
        self.wander_timer = 0.0

    # ------------------------------------------------------------------
    def _bind(self, action):
        return self.game.bindings[self.player.pid][action]

    def _move_to(self, target):
        player_obj = self.player
        dx = target.x - player_obj.pos.x
        dz = target.z - player_obj.pos.z
        if dx > 0.25:
            self.keys.add(self._bind("right"))
        elif dx < -0.25:
            self.keys.add(self._bind("left"))
        if dz > 0.25:
            self.keys.add(self._bind("up"))
        elif dz < -0.25:
            self.keys.add(self._bind("down"))
        return math.hypot(dx, dz)

    def _act(self):
        if self.act_timer <= 0:
            self.act_timer = 0.45
            self.player.on_action()

    # ------------------------------------------------------------------
    def update(self, dt):
        self.keys.clear()
        self.act_timer = max(0.0, self.act_timer - dt)
        self.phase_timer += dt
        player_obj = self.player

        if player_obj.panel is not None:
            self.wait -= dt
            if self.wait <= 0:
                player_obj.panel.handle("interact")
            return

        if self.scripted:
            if self.phase_timer > 12 and self.phase == "catch":
                self.phase, self.phase_timer = "feed", 0.0
            elif self.phase_timer > 10 and self.phase == "feed":
                self.phase, self.phase_timer = "catch", 0.0

        if self.phase == "feed":
            owned = [f for f in player_obj.owned if not f.is_mature]
            if owned:
                target = min(owned, key=lambda f: (f.pos - player_obj.pos).length())
                distance = self._move_to(target.pos)
                if distance < 2.6:
                    self._act()
                return
            self.phase = "catch"
            self.phase_timer = 0.0

        # catch: chase the closest wild fish, otherwise hunt near the middle
        wild = self.game.tanks[player_obj.pid].wild
        if wild:
            target = min(wild, key=lambda f: (f.pos - player_obj.pos).length())
            distance = self._move_to(target.pos)
            if distance < 2.1:
                self._act()
            return
        if self.wander_timer <= 0 or self.wander is None:
            self.wander = settings.FISH_BOUNDS
            self.wander_timer = 2.0
            self.wander_target = None
        if self.wander_target is None:
            self.wander_target = (random.uniform(-5, 5), random.uniform(-2, 4))
        self.wander_timer -= dt
        self._move_to(type("P", (), {"x": self.wander_target[0],
                                     "z": self.wander_target[1]})())
        if self.wander_timer <= 0:
            self.wander_target = None

    # ------------------------------------------------------------------
    # (station helpers removed with the selling feature)

class DemoDirector:
    CAPTIONS = [
        (0.4, "AQUA RIVALS 3D  -  live gameplay demonstration"),
        (3.6, "Player 1 swims with W A S D.  Player 2 uses the arrow keys."),
        (8.0, "Swim up to a wild fish and press F / L to catch it."),
        (12.5, "Caught fish join your shoal - a coloured halo marks them as yours."),
        (18.5, "Feed your own fish three times to grow it to full size."),
        (24.5, "Every fish you catch stays in your tank - build the best shoal."),
        (31.0, "Each level has mission objectives. Complete them first to win the round."),
        (37.5, "Ten levels. Two aquariums. One champion.  ESC to return to the menu."),
    ]

    CAPTIONS_TOUCH = [
        (0.4, "AQUA RIVALS 3D  -  live gameplay demonstration"),
        (3.6, "Left thumb swims.  The right buttons catch and inspect."),
        (8.0, "Swim up to a wild fish and tap CATCH."),
        (12.5, "Caught fish join your shoal - a coloured halo marks them as yours."),
        (18.5, "Feed your own fish three times to grow it to full size."),
        (24.5, "Every fish you catch stays in your tank - build the best shoal."),
        (31.0, "Each level has mission objectives. Complete them first to win the round."),
        (37.5, "Ten levels. Two aquariums. One champion.  Pause to leave the demo."),
    ]

    @staticmethod
    def _is_phone():
        try:
            import platform_save
            return bool(platform_save.is_android())
        except Exception:
            return False

    def __init__(self, game):
        self.game = game
        self.timer = 0.0
        self.caption_index = 0
        self.finished = False
        # A phone player has no keys, so the narrated demo describes thumbs.
        self.captions = (self.CAPTIONS_TOUCH if self._is_phone()
                         else self.CAPTIONS)
        self.bots = {
            1: Bot(game, game.players[1], scripted=True),
            2: Bot(game, game.players[2], scripted=False),
        }
        # give the demo a head start so there is always something to catch
        for tank in game.tanks.values():
            for _ in range(2):
                tank.spawn_wild("common")
        game.ui.tip(self.captions[0][1], 4.0)
        self.caption_index = 1

    def keys_for(self, pid):
        bot = self.bots.get(pid)
        return bot.keys if bot else set()

    def update(self, dt):
        self.timer += dt
        for bot in self.bots.values():
            bot.update(dt)
        while (self.caption_index < len(self.captions)
               and self.timer >= self.captions[self.caption_index][0]):
            self.game.ui.tip(self.captions[self.caption_index][1], 4.5)
            self.caption_index += 1
        caption = self.game.ui.tip_text.getText()
        if caption and not caption.startswith("DEMO"):
            leave = "pause to leave" if self._is_phone() else "ESC to skip"
            self.game.ui.tip_text.setText("DEMO  -  %s    %s" % (leave, caption))
        if self.timer > 42.0:
            self.finished = True
