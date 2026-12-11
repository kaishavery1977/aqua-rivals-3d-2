"""Fish: one species instance that swims across the front of the aquarium.

Panda3D is Z-up in this game: X is horizontal, Z is vertical and Y is depth
(towards the viewer).  A fish therefore swims mainly along X, rises and sinks
gently along Z, and keeps an almost constant depth - that is what makes it
glide across the whole page instead of hugging the surface or the glass.

The model itself is built facing +Y, so a fish heading left/right gets a
+/-90 degree heading; a small pitch tilt sells the climbing and diving.
"""

import math
import random

from panda3d.core import Vec3

import art3d
import settings


def _fish_bounds():
    return getattr(settings, "FISH_BOUNDS",
                   {"x": 7.9, "z_min": -4.9, "z_max": 5.5, "y_min": -1.8, "y_max": 2.0})


def _null_sprite():
    """Stand-in used when a sprite cannot be built, so callers stay simple."""
    return type("obj", (object,), {
        "show": lambda: None, "hide": lambda: None,
        "isEmpty": lambda: True})()


class Fish:
    """A fish that swims around the aquarium."""

    def __init__(self, tank, spec, wild=False, pos=None, bounds=None,
                 size_scale=1.0):
        self.tank = tank
        self.spec = dict(spec)
        self.wild = wild
        self.owned = False
        self.owned_by = 0
        # Optional per-fish swim volume.  Normally every fish shares
        # settings.FISH_BOUNDS; the menu's background schools override it so
        # they stay deep against the back wall instead of joining the two
        # foreground schools in the middle of the tank.
        self.bounds = bounds
        self.size_scale = size_scale
        self.pid = self.spec.get("pid", 1)
        self.length = self.spec.get("length", 1.5)
        self.height = self.spec.get("height", 1.0)
        self.width = self.spec.get("width", 0.5)
        self.tail = self.spec.get("tail", 0.5)
        self.dorsal = self.spec.get("dorsal", 0.3)
        self.fin_scale = self.spec.get("fin_scale", 1.0)
        self.pattern = self.spec.get("pattern", "none")
        self.body = self.spec.get("body", (1.0, 0.72, 0.22))
        self.belly = self.spec.get("belly", (1.0, 0.92, 0.62))
        self.fin = self.spec.get("fin", (1.0, 0.52, 0.16))
        self.pattern_color = self.spec.get("pattern_color", (1.0, 0.9, 0.4))

        if pos is None:
            pos = self._random_spawn_pos()
        self.pos = Vec3(pos)

        # A calm cruising speed: species speeds are 2-4, which looked frantic
        # at this camera distance, so they are scaled down and clamped.
        self.speed = max(0.55, min(1.45, float(self.spec.get("speed", 2.7)) * 0.33))

        self._dir = 1 if random.random() < 0.5 else -1
        self._vz_target = 0.0
        self._wander_timer = random.uniform(1.5, 3.5)
        self._depth_target = float(self.pos.y)
        self._depth_timer = random.uniform(2.0, 5.0)
        self._flee_time = 0.0
        self._phase = random.uniform(0.0, math.tau)
        self.vel = Vec3(self._dir * self.speed, 0.0, 0.0)

        self.rarity = self.spec.get("rarity", "common")
        self.value = self.spec.get("value",
                                   settings.RARITY_INFO.get(self.rarity, {}).get("bounty", 50))
        self.growth = 0.0
        self.age = 0.0
        self.feed_cooldown = 0.0
        self.hunger = 0.0
        self.eat_timer = 0.0
        self.is_mature = False
        self._body_wave_phase = random.uniform(0, math.pi * 2)
        self._body_wave_enabled = True
        self.detail_level = int(self.spec.get("_detail", 1))
        self.node = None
        self.tail_node = None
        self.shadow = None
        self.owner_ring = None
        self._initialized = False
        self.set_growth = self._set_growth
        self.feed = self._feed
        self.is_full = lambda: False

    # ------------------------------------------------------------------
    # spawn helpers
    # ------------------------------------------------------------------
    def _random_spawn_pos(self):
        """A random spot spread over the whole tank, not just one band."""
        b = _fish_bounds()
        x = random.uniform(-b["x"] * 0.92, b["x"] * 0.92)
        y = random.uniform(b.get("y_min", -1.8), b.get("y_max", 2.0))
        z = random.uniform(b["z_min"] + 0.7, b["z_max"] - 0.7)
        return Vec3(x, y, z)

    # ------------------------------------------------------------------
    # node / growth / feeding
    # ------------------------------------------------------------------
    def ensure_node(self):
        if self._initialized:
            return
        try:
            self._initialize_node()
        except Exception as e:
            print("Fish node init error: %s" % e)
        self._initialized = True

    def _initialize_node(self):
        try:
            self.node = self._make_node()
            if self.size_scale != 1.0:
                self.node.setScale(self.size_scale)
            if hasattr(self.tank, "root"):
                self.node.reparentTo(self.tank.root)
            self.node.setPos(self.pos)
            self.node.setH(-90.0 if self._dir > 0 else 90.0)
            self.tail_node = self._find_tail()
            self._attach_shadow()
            if self.owned:
                self._attach_owner_ring()
        except Exception as e:
            print("Fish init error: %s" % e)
            self.node = None
            self.shadow = _null_sprite()
            self.owner_ring = None

    def _make_node(self):
        scale = max(0.6, min(1.4, self.length / 1.5))
        return art3d.build_fish(self.spec, scale=scale,
                                glow=(self.rarity == "legendary"))

    def _find_tail(self):
        try:
            found = self.node.find("tail")
            return None if found.is_empty() else found
        except Exception:
            return None

    def _attach_shadow(self):
        try:
            self.shadow = art3d.sprite(self.node, "shadow.png", self.length * 0.8,
                                       (0, 0, 0, 0.25))
            self.shadow.setPos(0, 0.02, -self.height * 0.3)
            self.shadow.setBillboardAxis()
        except Exception:
            self.shadow = _null_sprite()

    def _attach_owner_ring(self):
        try:
            if self.owner_ring is not None and not self.owner_ring.isEmpty():
                self.owner_ring.removeNode()
        except Exception:
            pass
        self.owner_ring = None
        if self.node is None or self.node.isEmpty():
            return
        colour = settings.PLAYER_COLORS.get(self.owned_by, {}).get(
            "main", (0.8, 0.95, 1.0))
        try:
            ring = art3d.sprite(self.node, "glow.png", self.length * 1.2,
                                colour + (0.5,))
            ring.setPos(0, -0.10, -self.height * 0.35)
            self.owner_ring = ring
        except Exception:
            self.owner_ring = None

    def _rebuild_node(self):
        """Swap in the mesh for the current FISH DETAIL level, live.

        Carry the placement scales over: _initialize_node applies
        size_scale and the showcase adds a colour haze to background schools.
        """
        old = self.node
        if old is None or old.isEmpty():
            return
        node = self._make_node()
        node.reparentTo(old.getParent())
        node.setPos(old.getPos())
        node.setHpr(old.getHpr())
        # Carry the placement scales over: _initialize_node applies
        # size_scale and the showcase adds a colour haze to background schools.
        node.setScale(old.getScale())
        if old.hasColorScale():
            node.setColorScale(old.getColorScale())
        self.node = node
        self.tail_node = self._find_tail()
        self.shadow = None
        self.owner_ring = None
        self._attach_shadow()
        if self.owned:
            self._attach_owner_ring()
        old.removeNode()

    def set_detail(self, detail_level):
        detail_level = int(detail_level)
        if detail_level == self.detail_level:
            return
        self.detail_level = detail_level
        self.spec["_detail"] = detail_level
        if not self._initialized:
            return
        try:
            self._rebuild_node()
        except Exception as e:
            print("Fish detail rebuild error: %s" % e)

    def set_owner(self, pid):
        """The crab caught this fish: it now belongs to that player.

        Caught fish stay in the tank and swim (they are the shoal you feed
        and grow), so a coloured halo in the owner's colour is attached
        under the body.  It is parented to the fish node, so it costs
        nothing per frame and a player can always tell their fish apart
        from the wild ones still cruising past.
        """
        self.wild = False
        self.owned = True
        self.owned_by = pid
        self.ensure_node()
        self._attach_owner_ring()

    def _set_growth(self, val=None):
        if val is not None:
            self.growth = max(0.0, min(1.0, float(val)))
        else:
            self.growth = min(1.0, self.growth + 0.34)
        self.is_mature = self.growth >= 1.0
        self.value = int(self.spec.get("value", 50) * (0.6 + 0.6 * self.growth))
        if self.value < 10:
            self.value = 10
        return self.is_mature

    def _feed(self, amount):
        if self.eat_timer > 0:
            return False, False
        self.eat_timer = 0.4
        old_mature = self.is_mature
        try:
            step = max(0.0, float(amount))
        except (TypeError, ValueError):
            step = 0.0
        self._set_growth(min(1.0, self.growth + step))
        grown = self.is_mature and not old_mature
        return grown, True

    @property
    def growth_percent(self):
        return int(self.growth * 100)

    # ------------------------------------------------------------------
    # per-frame
    # ------------------------------------------------------------------
    def update(self, dt, food=None, player_pos=None, delta=0):
        if not self._initialized:
            try:
                self.ensure_node()
            except Exception:
                pass
        self.age += dt
        self.feed_cooldown = max(0.0, self.feed_cooldown - dt)
        self.eat_timer = max(0.0, self.eat_timer - dt)
        if self._body_wave_enabled:
            self._body_wave_phase += dt * 3.0

        b = self.bounds if self.bounds is not None else _fish_bounds()
        xlim = b.get("x", 7.9) - 0.35
        zmin = b.get("z_min", -4.9) + 0.35
        zmax = b.get("z_max", 5.5) - 0.35
        ymin = b.get("y_min", -1.8)
        ymax = b.get("y_max", 2.0)

        # --- steering: pick a new climb/dive/depth every few seconds
        self._flee_time = max(0.0, self._flee_time - dt)
        speed_now = self.speed * (1.7 if self._flee_time > 0.0 else 1.0)

        self._wander_timer -= dt
        if self._wander_timer <= 0.0:
            self._wander_timer = random.uniform(2.5, 6.0)
            self._vz_target = random.uniform(-0.45, 0.45) * self.speed
            if random.random() < 0.12:
                self._dir = -self._dir

        self._depth_timer -= dt
        if self._depth_timer <= 0.0:
            self._depth_timer = random.uniform(3.0, 7.0)
            self._depth_target = random.uniform(ymin, ymax)

        # --- horizontal swimming, bouncing off the side glass
        self.pos.x += self._dir * speed_now * dt
        if self.pos.x > xlim:
            self.pos.x = xlim
            self._dir = -1
        elif self.pos.x < -xlim:
            self.pos.x = -xlim
            self._dir = 1

        # --- vertical drift towards the current target, bounce off floor/lid
        target = self._vz_target * (1.8 if self._flee_time > 0.0 else 1.0)
        self.vel.z += (target - self.vel.z) * min(1.0, dt * 1.4)
        self.pos.z += self.vel.z * dt
        if self.pos.z > zmax:
            self.pos.z = zmax
            self.vel.z = -abs(self.vel.z) * 0.4
            self._vz_target = -abs(self._vz_target)
        elif self.pos.z < zmin:
            self.pos.z = zmin
            self.vel.z = abs(self.vel.z) * 0.4
            self._vz_target = abs(self._vz_target)

        # --- depth: drift slowly towards the remembered depth, never jitter
        self.pos.y += (self._depth_target - self.pos.y) * min(1.0, dt * 0.6)
        if self.pos.y > ymax:
            self.pos.y = ymax
        elif self.pos.y < ymin:
            self.pos.y = ymin
        self.vel.y = 0.0
        self.vel.x = self._dir * speed_now

        # --- place the model: bob with the body wave, face the swim direction
        if self.node is not None and not self.node.isEmpty():
            try:
                # traveling body wave: phase increases from head (0) to tail (1)
                wave_progress = self._body_wave_phase + self.pos.x * 0.2
                bob = math.sin(wave_progress) * 0.05 * self.length
                self.node.setPos(self.pos.x, self.pos.y, self.pos.z + bob)
                self.node.setH(-90.0 if self._dir > 0 else 90.0)
                tilt = max(-10.0, min(10.0, self.vel.z / max(0.25, self.speed) * 9.0))
                self.node.setP(tilt)
                # a gentle roll on the swim beat keeps the one-piece body alive
                self.node.setR(math.sin(wave_progress * 0.85) * 2.0)
                # traveling tail wave: moves from head to tail
                if self.tail_node is not None and self._body_wave_enabled:
                    self.tail_node.setH(math.sin(wave_progress * 1.8) * 22.0)
            except Exception:
                pass
            if self.shadow is not None:
                try:
                    if hasattr(self.shadow, "isEmpty") and not self.shadow.isEmpty():
                        self.shadow.setPos(0, 0.02, -self.height * 0.3)
                        # subtle shadow pulse synchronized with body wave
                        if self._body_wave_enabled:
                            self.shadow.setColorScale(
                                1, 1, 1, 0.18 + 0.07 * math.sin(wave_progress * 0.8))
                except Exception:
                    pass

    def flee(self, player_pos):
        """Turn away from a player that swims too close."""
        try:
            if player_pos is None:
                return
            diff = self.pos - Vec3(player_pos)
            if diff.length() < 2.6 and diff.length() > 0.001:
                self._flee_time = 1.1
                if abs(diff.x) > 0.02:
                    self._dir = 1 if diff.x > 0 else -1
                self._vz_target = max(-0.45, min(0.45, diff.z * 0.9)) * self.speed
        except Exception:
            pass

    # ------------------------------------------------------------------
    def set_owned(self, owner, owned=True):
        self.owned = owned
        self.owned_by = owner if owned else 0

    def remove(self):
        try:
            if self.node is not None and not self.node.isEmpty():
                self.node.removeNode()
            self.node = None
        except Exception:
            pass
        if getattr(self, "shadow", None) is not None:
            try:
                if hasattr(self.shadow, "removeNode") and not getattr(
                        self.shadow, "isEmpty", lambda: True)():
                    self.shadow.removeNode()
            except Exception:
                pass
            self.shadow = None
        if getattr(self, "owner_ring", None) is not None:
            try:
                if hasattr(self.owner_ring, "removeNode") and not getattr(
                        self.owner_ring, "isEmpty", lambda: True)():
                    self.owner_ring.removeNode()
            except Exception:
                pass
            self.owner_ring = None

    def set_graphics_quality(self, quality_level):
        animate = quality_level in ("high", "ultra")
        self._body_wave_enabled = animate
        if not animate and self.tail_node is not None:
            self.tail_node.setH(0.0)


def spawn_school(tank, spec, right_side=True, count=3, bounds=None,
                 size_scale=1.0):
    """Spawn a small school on one side, swimming across the tank.

    This is the single source of truth for school direction; the aquarium
    delegates here so both spawn paths behave identically.  `bounds` and
    `size_scale` place a background school in its own deeper, smaller
    volume without touching the gameplay fish.
    """
    b = bounds if bounds is not None else _fish_bounds()
    seed = tank.pid * 99 + count * 7 + sum(ord(ch) for ch in spec.get("id", ""))
    rng = random.Random(seed)
    spawned = []
    for _ in range(count):
        x = (rng.uniform(1.5, b["x"] * 0.9) if right_side
             else rng.uniform(-b["x"] * 0.9, -1.5))
        y = rng.uniform(b.get("y_min", -1.8), b.get("y_max", 2.0))
        z = rng.uniform(b["z_min"] + 0.8, b["z_max"] - 0.8)
        spec_copy = dict(spec)
        spec_copy["_detail"] = tank.quality["fish_detail"]
        new_fish = Fish(tank, spec_copy, wild=True, pos=Vec3(x, y, z),
                        bounds=bounds, size_scale=size_scale)
        # Fish spawned on the right swim left (towards the middle) and vice versa.
        new_fish._dir = -1 if right_side else 1
        new_fish._dir_spawned = new_fish._dir
        new_fish.vel = Vec3(new_fish._dir * new_fish.speed, 0.0, 0.0)
        new_fish.ensure_node()
        tank.wild.append(new_fish)
        spawned.append(new_fish)
    return spawned
