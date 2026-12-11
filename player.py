"""Player: the crab avatar plus every per-player economy and mission counter.

Both players share one keyboard and one Game, but each owns an independent
aquarium, wallet, collection and mission state.
"""

import math

from panda3d.core import Vec3

import art3d
import mission_manager
import settings


def flat_distance(a, b, weight=0.45):
    """Distance used for catching/feeding: tank depth counts for less."""
    dx = a.x - b.x
    dz = a.z - b.z
    dy = (a.y - b.y) * weight
    return math.sqrt(dx * dx + dz * dz + dy * dy)


class Player:
    def __init__(self, game, pid, tank, is_ai=False):
        self.game = game
        self.pid = pid
        self.tank = tank
        self.colors = settings.PLAYER_COLORS[pid]
        self.node = art3d.build_crab(
            self.colors, label="AI" if is_ai else self.colors["short"])
        self.node.reparentTo(tank.root)
        self.body = self.node.getPythonTag("body")

        self.vel = Vec3(0, 0, 0)
        self.anim_phase = 0.0
        self.snap_timer = 0.0
        self.action_cooldown = 0.0
        self.bubble_timer = 0.0
        self.panel = None
        self.held = set()

        self.owned = []
        self.mission = None
        self.is_ai = is_ai
        self.ai_timer = 0.0
        self.ai_decision_interval = 1.0
        self.ai_catch_timer = 0.0
        self.ai_feed_timer = 0.0
        self.ai_move_timer = 0.0

        # AI-specific state
        self.ai_last_catch_pos = None
        self.ai_last_feed_pos = None
        self.ai_state = "patrol"
        self.ai_state_timer = 0.0
        self.ai_wander_phase = 0.0
        self.ai_target = None
        self.ai_last_decision = 0.0

    # ------------------------------------------------------------------
    def begin_level(self, level):
        for f in self.owned:
            f.remove()
        self.owned = []
        self.level = level
        self.coins = settings.START_COINS
        self.coins_earned = 0
        self.score = 0
        self.fish_caught = 0
        self.rare_caught = 0
        self.legendary_caught = 0
        self.grown_count = 0
        self.fed_count = 0
        self.happiness = 55.0
        self.elapsed = 0.0
        self.vel = Vec3(0, 0, 0)
        self.panel = None
        self.action_cooldown = 0.0
        self.snap_timer = 0.0
        self.node.setPos(-2.5 if self.pid == 1 else 2.5, 0.0, 1.6)
        self.node.setH(180)
        if level is not None:
            self.mission = mission_manager.MissionManager(self, level)
            self.mission.update()
        if self.is_ai:
            self.ai_timer = 0.0
            self.ai_catch_timer = 0.0
            self.ai_feed_timer = 0.0
            self.ai_move_timer = 0.0
            self.ai_state = "patrol"
            self.ai_state_timer = 0.0
            self.ai_wander_phase = 0.0
            self.ai_target = None
            self.ai_last_catch_pos = None
            self.ai_last_feed_pos = None
            self.ai_last_decision = 0.0

    @property
    def capacity(self):
        return settings.BASE_CAPACITY

    def is_full(self):
        return len(self.owned) >= self.capacity

    @property
    def pos(self):
        return self.node.getPos()

    @property
    def name(self):
        return self.colors["name"]

    @property
    def short(self):
        return self.colors["short"]

    # ------------------------------------------------------------------
    def add_coins(self, amount, earned=True):
        amount = int(amount)
        self.coins += amount
        if earned:
            self.coins_earned += max(0, amount)

    def add_score(self, points, silent=False):
        self.score = max(0, self.score + int(points))

    # ------------------------------------------------------------------
    # movement
    # ------------------------------------------------------------------
    def update(self, dt, elapsed, down_keys=None):
        self.elapsed = elapsed
        if self.is_ai:
            self._ai_update(dt)
            return
        down_keys = down_keys or set()
        self.action_cooldown = max(0.0, self.action_cooldown - dt)
        self.snap_timer = max(0.0, self.snap_timer - dt)

        move = Vec3(0, 0, 0)
        if self.panel is None:
            binds = self.game.bindings[self.pid]
            if binds["right"] in down_keys:
                move.x += 1
            if binds["left"] in down_keys:
                move.x -= 1
            if binds["up"] in down_keys:
                move.z += 1
            if binds["down"] in down_keys:
                move.z -= 1

        if move.length() > 0.01:
            move.normalize()
        target = move * settings.PLAYER_SPEED
        blend = min(1.0, dt * 12.0)
        self.vel += (target - self.vel) * blend
        if abs(self.vel.x) < 0.02 and abs(self.vel.z) < 0.02 and move.length() < 0.01:
            self.vel = Vec3(0, 0, 0)

        pos = self.node.getPos()
        pos += self.vel * dt
        b = settings.PLAY_BOUNDS
        pos.x = max(-b["x"], min(b["x"], pos.x))
        pos.z = max(b["z_min"], min(b["z_max"], pos.z))
        pos.y = b["y"]
        self.node.setPos(pos)

        moving = self.vel.length() > 0.5
        self.anim_phase += dt * (1.0 + self.vel.length() * 0.25)
        art3d.animate_crab(self.node, dt, moving, self.snap_timer > 0.05, self.anim_phase)

        # lean into the movement so the crab reads as swimming
        lean_r = max(-22.0, min(22.0, self.vel.x * 1.8))
        lean_p = max(-16.0, min(16.0, -self.vel.z * 1.5))
        self.body.setR(self.body.getR() * 0.85 + lean_r * 0.15)
        self.body.setP(self.body.getP() * 0.85 + lean_p * 0.15)
        self.node.setH(180 - max(-16.0, min(16.0, self.vel.x * 1.2)))

        # bubbles while swimming
        if moving:
            self.bubble_timer -= dt
            if self.bubble_timer <= 0:
                self.bubble_timer = 0.12
                self.tank.bubble_burst(pos + Vec3(0, 0.2, 0.2), 1)
        else:
            self.bubble_timer = 0.0

        self._update_happiness(dt)
        if self.mission is not None:
            self.mission.update()

    def _ai_update(self, dt):
        """Seek fish, catch/feed at human-like range, and patrol when idle."""
        import random

        if self.tank is None:
            return

        # Difficulty preset: how fast it swims, how long it holds a plan,
        # and how often it may try an action (see settings.AI_TUNING).
        difficulty = self.game.save.get("settings", {}).get("ai_difficulty", "normal")
        tune = settings.AI_TUNING.get(difficulty, settings.AI_TUNING["normal"])

        self.ai_timer += dt
        self.action_cooldown = max(0.0, self.action_cooldown - dt)
        self.snap_timer = max(0.0, self.snap_timer - dt)
        self.ai_catch_timer = max(0.0, self.ai_catch_timer - dt)
        self.ai_feed_timer = max(0.0, self.ai_feed_timer - dt)
        self.ai_move_timer = max(0.0, self.ai_move_timer - dt)

        pos = self.pos
        near_wild = self.nearest_wild() if not self.is_full() else None
        wild_target = None
        if not self.is_full() and self.tank.wild:
            wild_target = min(self.tank.wild,
                              key=lambda fish: flat_distance(pos, fish.pos))

        growing_target = None
        growing = [fish for fish in self.owned if not fish.is_mature]
        if growing:
            growing_target = min(growing,
                                 key=lambda fish: flat_distance(pos, fish.pos))

        target = wild_target or growing_target
        if self.action_cooldown <= 0 and near_wild is not None:
            self.on_action()
            self.action_cooldown = max(self.action_cooldown, tune["cooldown"])
            self.ai_catch_timer = tune["cooldown"]
        elif target is not None:
            delta = target.pos - pos
            distance = math.hypot(delta.x, delta.z)
            # Reach has to use the same depth-weighted metric as nearest_wild /
            # nearest_owned, otherwise the AI "presses" on a fish it cannot
            # catch and the player sees a wrong "Swim closer to a fish" toast.
            reach = flat_distance(pos, target.pos)
            action_range = (settings.CATCH_RADIUS if target is wild_target else 3.4)
            if reach <= action_range:
                if self.action_cooldown <= 0:
                    self.on_action()
                    self.action_cooldown = max(self.action_cooldown, tune["cooldown"])
                    self.ai_feed_timer = tune["cooldown"]
            elif distance > 0.01:
                direction = Vec3(delta.x / distance, 0, delta.z / distance)
                self.vel += direction * settings.PLAYER_SPEED * (0.4 * tune["speed"])
                self.ai_target = target
        else:
            # Choose a reachable point occasionally rather than twitching to a
            # new random heading on every frame.
            if self.ai_target is None or self.ai_move_timer <= 0:
                bounds = settings.PLAY_BOUNDS
                self.ai_target = Vec3(
                    random.uniform(-bounds["x"] * 0.8, bounds["x"] * 0.8),
                    bounds["y"],
                    random.uniform(bounds["z_min"] * 0.7, bounds["z_max"] * 0.7),
                )
                self.ai_move_timer = random.uniform(1.5, 3.0) * tune["reaction"]
            delta = self.ai_target - pos
            distance = math.hypot(delta.x, delta.z)
            if distance > 0.7:
                self.vel += Vec3(delta.x / distance, 0, delta.z / distance) * \
                    settings.PLAYER_SPEED * (0.25 * tune["speed"])
            else:
                self.ai_target = None

        # Apply velocity damping and movement
        self.vel *= 0.9
        target_vel = self.vel.length()
        max_speed = settings.PLAYER_SPEED * tune["speed"]
        if target_vel > max_speed:
            self.vel = self.vel.normalized() * max_speed
        
        pos = self.node.getPos()
        pos += self.vel * dt
        b = settings.PLAY_BOUNDS
        pos.x = max(-b["x"], min(b["x"], pos.x))
        pos.z = max(b["z_min"], min(b["z_max"], pos.z))
        pos.y = b["y"]
        self.node.setPos(pos)

        # Update animation
        moving = self.vel.length() > 0.3
        self.anim_phase += dt * (1.0 + self.vel.length() * 0.25)
        try:
            art3d.animate_crab(self.node, dt, moving, self.snap_timer > 0.05, self.anim_phase)
        except Exception:
            pass

        # lean into the movement
        try:
            lean_r = max(-22.0, min(22.0, self.vel.x * 1.8))
            lean_p = max(-16.0, min(16.0, -self.vel.z * 1.5))
            self.body.setR(self.body.getR() * 0.85 + lean_r * 0.15)
            self.body.setP(self.body.getP() * 0.85 + lean_p * 0.15)
            self.node.setH(180 - max(-16.0, min(16.0, self.vel.x * 1.2)))
        except Exception:
            pass

        # bubbles while swimming
        if moving:
            self.bubble_timer -= dt
            if self.bubble_timer <= 0:
                self.bubble_timer = 0.12
                try:
                    self.tank.bubble_burst(pos + Vec3(0, 0.2, 0.2), 1)
                except Exception:
                    pass
        else:
            self.bubble_timer = 0.0

        try:
            self._update_happiness(dt)
        except Exception:
            pass
        if self.mission is not None:
            try:
                self.mission.update()
            except Exception:
                pass

    def _update_happiness(self, dt):
        base = settings.HAPPINESS_BASE + settings.HAPPINESS_PER_FISH * len(self.owned)
        target = min(100.0, base)
        if self.happiness > target:
            self.happiness = max(target, self.happiness - settings.HAPPINESS_DECAY * dt)
        else:
            self.happiness = min(target, self.happiness + 2.0 * dt)

    # ------------------------------------------------------------------
    # context actions
    # ------------------------------------------------------------------
    def nearest_wild(self):
        best, best_d = None, settings.CATCH_RADIUS
        for f in self.tank.wild:
            d = flat_distance(self.pos, f.pos)
            if d < best_d:
                best, best_d = f, d
        return best

    def nearest_owned(self, radius=3.4):
        best, best_d = None, radius
        for f in self.owned:
            d = flat_distance(self.pos, f.pos)
            if d < best_d:
                best, best_d = f, d
        return best

    def get_hint(self):
        """Context hint shown in this player's HUD."""
        if self.panel is not None:
            return None
        # The AI has no keyboard, so its hint never shows a key cap.
        action_key = ("" if self.is_ai else
                      self.game.key_label(self.pid, "action") + "  ")
        near_wild = self.nearest_wild()
        if near_wild is not None:
            return "%sCatch %s" % (action_key, near_wild.spec["name"])
        near_owned = self.nearest_owned()
        if near_owned is not None:
            if near_owned.is_mature:
                return "%sFeed %s (grown)" % (action_key, near_owned.spec["name"])
            return "%sFeed %s  (%d%%)" % (action_key, near_owned.spec["name"],
                                           near_owned.growth_percent)
        return None

    def on_action(self):
        """F / L - context sensitive."""
        if self.panel is not None or self.action_cooldown > 0:
            return
        self.action_cooldown = 0.18
        self.snap_timer = 0.35

        # 2) catch a nearby wild fish
        target = self.nearest_wild()
        if target is not None:
            self.catch_fish(target)
            return

        # 3) feed one of your own fish
        owned = self.nearest_owned()
        if owned is not None:
            self.feed_fish(owned)
            return

        self.game.feedback(self.pid, "Swim closer to a fish", "error")

    def on_interact(self):
        """G / K - interact with tank."""
        if self.action_cooldown > 0:
            return
        self.action_cooldown = 0.18
        if self.panel is not None:
            return
        self.game.feedback(self.pid, "Swim near decorations", "info")

    # ------------------------------------------------------------------
    # collection
    # ------------------------------------------------------------------
    def catch_fish(self, target):
        if self.is_full():
            # The tank has 16 fish in it; the player can still catch more if
            # they release/collect one.  We silently let the click pass through
            # rather than spamming the same error every frame.
            return False
        # Remove from the wild list but keep the node alive: the fish stays in
        # the tank as part of this player's shoal and must remain visible.
        self.tank.remove_wild(target, destroy=False)
        target.set_owner(self.pid)
        self.owned.append(target)
        try:
            target.set_growth(0.0)
        except Exception:
            pass
        self.fish_caught += 1
        rarity = getattr(target, 'rarity', 'common')
        if rarity == "rare":
            self.rare_caught += 1
        elif rarity == "legendary":
            self.legendary_caught += 1
        bounty = 0
        try:
            bounty = settings.RARITY_INFO[rarity]["bounty"]
            self.add_coins(bounty, earned=True)
            self.add_score(settings.RARITY_INFO[rarity]["score"])
        except Exception:
            bounty = 0
        self.game.audio.play("catch", pid=self.pid)
        # Catch visual feedback: bubble burst at catch location
        self.tank.bubble_burst(target.pos, 8, (0.9, 0.8, 1.0))
        # Score chain: if catching multiple quickly, bonus
        chain_bonus = 0
        if self.fish_caught % 3 == 1:
            chain_bonus = 10  # first of every 3 gives bonus
        if chain_bonus:
            self.add_score(chain_bonus)
        self.game.feedback(self.pid, "Caught %s  +%d coins%s" % (target.spec["name"], bounty, "+%d chain bonus" % chain_bonus) if chain_bonus else "Caught %s  +%d coins" % (target.spec["name"], bounty),
                           "good")
        # Create small explosion particles at catch site
        try:
            for i in range(4):
                ang = math.tau * i / 4 + self.elapsed
                particle_pos = target.pos + Vec3(math.cos(ang) * 1.5, 0, math.sin(ang) * 1.5)
                self.tank.bubble_burst(particle_pos, 2, (1.0, 0.9, 0.5))
        except Exception:
            pass
        self.game.on_species_owned(self, target.spec)
        self.mission.update()
        return True

    def feed_fish(self, target):
        if target.is_mature:
            self.game.feedback(self.pid, "%s is already fully grown" % target.spec["name"],
                               "info")
            return False
        grown, accepted = target.feed(settings.FEED_GROWTH)
        if not accepted:
            self.game.feedback(self.pid, "%s is still eating" % target.spec["name"], "error")
            return False
        self.fed_count += 1
        self.add_score(settings.FEED_SCORE)
        self.tank.drop_food(target.pos)
        self.happiness = min(100.0, self.happiness + settings.FEED_HAPPINESS)
        self.game.audio.play("feed", pid=self.pid)
        self.tank.bubble_burst(target.pos, 3, (0.55, 0.95, 0.7))
        if grown:
            self.grown_count += 1
            self.add_score(settings.GROW_SCORE)
            self.game.audio.play("grow", pid=self.pid)
            self.game.feedback(self.pid, "%s is fully grown! (worth %d)" % (
                target.spec["name"], target.value), "good")
        else:
            self.game.feedback(self.pid, "Fed %s  -  %d%% grown" % (
                target.spec["name"], target.growth_percent), "info")
        self.mission.update()
        return True



    # ------------------------------------------------------------------
    def collect_stats(self):
        return {
            "pid": self.pid,
            "coins": self.coins,
            "earned": self.coins_earned,
            "score": self.score,
            "fish": len(self.owned),
            "caught": self.fish_caught,
            "grown": self.grown_count,
            "happiness": int(self.happiness),
            "objectives": self.mission.completed if self.mission else 0,
        }
