"""Aquarium: the 3D tank environment plus wild-fish and decoration handling.

Each player gets one Aquarium.  The tank contains glass, a deep-water bed, plants,
rocks, caustic light, bubbles and every fish model.  Both aquariums are built
from the same code with different colours, so neither player has a visual or
mechanical advantage.
"""

import math
import random

from panda3d.core import (
    ColorBlendAttrib,
    Fog,
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    NodePath,
    PandaNode,
    TextureStage,
    TransparencyAttrib,
    Vec3,
)

import art3d
import fish
import settings


def _phone_ui():
    """True on the Android build.

    Only the phone drops the wide additive cards that read as panels over the
    menu water; the desktop menu keeps its lifted beams and glass reflections.
    """
    try:
        import platform_save
        if bool(platform_save.is_android()):
            return True
    except Exception:
        pass
    # In the packaged APK the platform module could not always answer, and a
    # silent False here switched every phone-only fix back off: the hard-edged
    # beam cards and the front glass sheet came back while the app still ran on
    # the phone.  mobile_app sets this flag at import, which is the signal that
    # cannot go missing.
    try:
        import os
        if os.environ.get("AQUA_MOBILE") == "1":
            return True
    except Exception:
        pass
    return False


def _vec(x, y, z):
    return Vec3(float(x), float(y), float(z))


# Complete species description used when the rarity pools are empty.  Every
# key Fish.__init__ and the catch/collection code reads is present here, so a
# fallback fish can be caught without raising KeyError.
_FALLBACK_SPEC = {
    "id": "minnow",
    "name": "Sapphire Minnow",
    "rarity": "common",
    "value": 18,
    "speed": 2.7,
    "length": 1.5,
    "height": 1.0,
    "width": 0.5,
    "tail": 1.0,
    "dorsal": 0.3,
    "fin_scale": 1.0,
    "pattern": "stripe",
    "body": (0.24, 0.35, 0.95),
    "belly": (0.74, 0.90, 1.00),
    "fin": (0.70, 0.42, 1.00),
    "pattern_color": (0.35, 0.98, 1.00),
}


class Pellet:
    """A food pellet fish swim towards after being fed."""

    def __init__(self, tank, pos):
        self.pos = Vec3(pos.x, pos.y, pos.z)
        self.node = art3d.make_sphere(0.10, 8, 6, (0.98, 0.72, 0.30))
        self.node.reparentTo(tank.root)
        self.node.setPos(self.pos)
        self.ttl = 8.0
        self.phase = random.uniform(0, 6.28)

    def update(self, dt):
        self.ttl -= dt
        self.pos.z = max(settings.TANK["floor_z"] + 0.12, self.pos.z - dt * 0.20)
        self.node.setPos(self.pos)
        self.node.setScale(1.0 + 0.08 * math.sin(self.phase + self.ttl * 5))
        return self.ttl > 0

    def remove(self):
        if not self.node.isEmpty():
            self.node.removeNode()


class BubbleBatch:
    """Every ambient bubble of one tank, drawn as a single mesh.

    One sprite per bubble meant ~50 extra draw calls per tank, which measured
    about 3 ms of every frame on an Intel UHD 620.  The bubbles still sway and
    rise, but now they cost one draw call per tank.
    """

    CORNERS = ((-1, -1, 0.0, 0.0), (1, -1, 1.0, 0.0),
               (1, 1, 1.0, 1.0), (-1, 1, 0.0, 1.0))

    def __init__(self, parent, bubbles, floor, top):
        self.bubbles = bubbles
        self.floor = floor
        self.top = top
        self.visible = len(bubbles)

        self.data = GeomVertexData("bubble_batch", GeomVertexFormat.getV3c4t2(),
                                   Geom.UHDynamic)
        self.data.setNumRows(len(bubbles) * 4)
        colors = GeomVertexWriter(self.data, "color")
        uvs = GeomVertexWriter(self.data, "texcoord")
        for b in bubbles:
            for _, _, u, v in self.CORNERS:
                uvs.addData2f(u, v)
                colors.addData4f(1.0, 1.0, 1.0, b["alpha"])

        self.geom = Geom(self.data)
        prim = GeomTriangles(Geom.UHStatic)
        for i in range(len(bubbles)):
            base = i * 4
            prim.addVertices(base, base + 1, base + 2)
            prim.addVertices(base, base + 2, base + 3)
        self.geom.addPrimitive(prim)

        node = GeomNode("bubble_batch")
        node.addGeom(self.geom)
        self.node = parent.attachNewNode(node)
        self.node.setTexture(art3d.tex("bubble.png", wrap=False, mip=False))
        self.node.setTransparency(TransparencyAttrib.MAlpha)
        self.node.setAttrib(ColorBlendAttrib.make(
            ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne))
        self.node.setTwoSided(True)
        self.node.setLightOff()
        self.node.setDepthWrite(False)
        self.node.setBin("fixed", 60)

    def set_visible(self, count):
        self.visible = max(0, min(len(self.bubbles), count))

    def update(self, dt, elapsed):
        data = self.geom.modifyVertexData()
        writer = GeomVertexWriter(data, "vertex")
        writer.setRow(0)
        for i, b in enumerate(self.bubbles):
            b["z"] += b["speed"] * dt
            if b["z"] > self.top:
                b["z"] = self.floor
                b["x"] = random.uniform(-8.0, 8.0)
                b["y"] = random.uniform(-2.6, 2.6)
            x = b["x"] + math.sin(elapsed * 1.6 + b["phase"]) * 0.10
            half = b["size"] * 0.5 if i < self.visible else 0.0
            for dx, dy, _, _ in self.CORNERS:
                writer.addData3f(x + dx * half, b["y"], b["z"] + dy * half)


class Aquarium:
    def __init__(self, game, pid, quality="high", showcase=False, center=None):
        self.game = game
        self.pid = pid
        self.showcase = showcase
        self.center = settings.TANK["center_x"][pid] if center is None else center
        self.quality = settings.QUALITY.get(quality, settings.QUALITY["high"])
        self.root = game.render.attachNewNode("tank_%d" % pid)
        self.root.setPos(self.center, 0, 0)

        self.wild = []
        self.decorations = []
        self.decor_nodes = []
        self.fx_nodes = {}
        self.caustic_stage = TextureStage("caustic%d" % pid)
        self.caustic_stage2 = TextureStage("caustic2_%d" % pid)
        self.streak_stage1 = TextureStage("streak1_%d" % pid)
        self.streak_stage2 = TextureStage("streak2_%d" % pid)
        self.water_stage = TextureStage("water%d" % pid)
        self.shaft_stage = TextureStage("shaft%d" % pid)
        self.plant_nodes = []      # everything that sways (plants and coral)
        self.scalable_plants = []  # only the plants the detail setting hides
        self.soft_shafts = []      # phone showcase light: soft, edge-free
        self.bubbles = []          # ambient bubbles, drawn as one mesh
        self.bubble_batch = None
        self.bursts = []           # short-lived sprites from catches and feeding
        self.speck_layers = []     # batched water specks, one mesh per layer
        self.glass_streaks = []    # (node, stage, speed) sliding reflections
        self.food = []

        self._build_environment()
        self._make_bubbles()

    # ------------------------------------------------------------------
    # environment
    # ------------------------------------------------------------------
    def _build_environment(self):
        W = settings.TANK["width"]
        H = settings.TANK["height"]
        D = settings.TANK["depth"]
        floor_z = settings.TANK["floor_z"]
        top_z = settings.TANK["top_z"]
        back_y = settings.TANK["back_y"]

        # underwater haze: slightly clearer than before so the new reef and
        # silhouettes read as real depth layers
        fog = Fog("tank_fog_%d" % self.pid)
        fog.setColor(0.06, 0.26, 0.40)
        fog.setExpDensity(0.0062)
        self.root.setFog(fog)

        # The menu is one full-bleed slice of water with no visible tank edges,
        # so its environment is built wider than the tank.  Without this the
        # 16:9 menu camera sees about +-15 units while the wall stops at +-12,
        # and the strip past the right wall is the raw window background - the
        # flat black slab on the right of the home screen.
        if self.showcase:
            span = W * 2.4
            hood_top = stand_bottom = None
        else:
            # Split screen: each player's camera sees about +-15 units at the
            # back wall, and the two tanks sit 16 units apart.  Building each
            # tank out to the midpoint between them (2 * |center|) fills the
            # whole half-screen while both environments stop exactly at x = 0,
            # so they can never overlap in world space and z-fight.  A shared
            # bezel drawn by the HUD then keeps the halves reading as two
            # separate screens rather than one tank.
            span = max(W, 2.0 * abs(self.center))
            # The half-screen view is far taller than the tank: measured on
            # the build, the band above the lid was 71% background and the
            # band below the stand was 90%.  The tank's own hood and stand are
            # extended to the edge of the view instead, so those margins read
            # as furniture rather than as a hole in the world.
            hood_top = 20.0
            stand_bottom = -18.0

        # everything static is built under one node and flattened at the end of
        # this method: each small box was its own draw call, and this GPU is
        # draw-call bound (775 geoms -> ~21 ms/frame).
        static = NodePath(PandaNode("static_env"))

        # per-tank colour grade: p1 leans cool cyan, p2 leans green/teal.
        # baked into the vertex gradients, so grading costs nothing.
        if self.pid == 2:
            wall_top, wall_bottom = (0.15, 0.55, 0.63), (0.025, 0.12, 0.20)
            bed_front, bed_back = (0.006, 0.040, 0.052), (0.028, 0.125, 0.145)
        else:
            wall_top, wall_bottom = (0.18, 0.53, 0.71), (0.025, 0.11, 0.21)
            bed_front, bed_back = (0.006, 0.035, 0.070), (0.030, 0.120, 0.175)
        # LOW keeps the tank deliberately simple: no reef pieces, no extra
        # silhouettes or glass garnish.  Base rocks, shafts and the sliding
        # streaks are always on.
        rich = int(self.quality.get("env_detail", 1)) > 0

        # --- back wall (vertex-colour gradient, no texture seams) -------
        art3d.gradient_panel(static, span + 0.2, H + 0.2, (0, back_y, 0), (0, -90, 0),
                             top=wall_top + (1.0,), bottom=wall_bottom + (1.0,),
                             name="backwall", rows=12)
        # baked wall AO: the wall sinks into shadow at the bottom of the water
        # column; the faint blue glow above it is the last light reaching the
        # deep bed, not a sand line
        art3d.gradient_panel(static, span + 0.2, 1.4, (0, back_y + 0.01, floor_z + 0.7),
                             (0, -90, 0), top=(0.012, 0.06, 0.11, 0.0),
                             bottom=(0.004, 0.025, 0.055, 0.82), name="wall_ao", rows=4)
        art3d.gradient_panel(static, span + 0.2, 2.6, (0, back_y - 0.02, floor_z + 1.4),
                             (0, -90, 0), top=(0.10, 0.34, 0.48, 0.0),
                             bottom=(0.14, 0.44, 0.60, 0.14), name="wall_glow", rows=4,
                             additive=True)

        # Rock shelf.  Every stone stays behind the swimming layer (fish run
        # y = -2.2 .. 2.4) so nothing can clip through it.  Two smaller stones
        # sit in front of the big mounds to give the reef real depth layers.
        rocks = [
            (-8.4, 3.4, floor_z + 0.6, 2.8, (0.28, 0.28, 0.27), 18),
            (8.8, 3.6, floor_z + 0.5, 2.4, (0.25, 0.27, 0.28), -34),
            (0.5, 3.9, floor_z + 0.3, 3.2, (0.31, 0.29, 0.26), 62),
            (-3.6, 3.1, floor_z - 0.10, 1.45, (0.33, 0.30, 0.26), 84),
            (4.4, 3.2, floor_z + 0.05, 1.15, (0.29, 0.29, 0.27), -46),
        ]
        if rich:
            rocks += [
                (-12.6, 4.3, floor_z + 0.2, 2.2, (0.19, 0.22, 0.23), 12),
                (12.2, 4.4, floor_z - 0.1, 1.8, (0.18, 0.21, 0.22), -58),
                (10.6, 3.0, floor_z - 0.30, 1.05, (0.25, 0.26, 0.25), 130),
                (-10.2, 2.9, floor_z - 0.35, 1.25, (0.26, 0.26, 0.24), -110),
            ]
        for x, y, z, s, c, ang in rocks:
            rock = self._make_rock(s, c, detail=0, seed=int(abs(x) * 7 + s * 3))
            rock.reparentTo(static)
            # The stone lighting is baked into the vertices; real-time lights
            # would tint it back to the water's blue.
            rock.setLightOff()
            rock.setPos(x, y, z)
            rock.setH(ang)
            # Soft contact shadow on the bed: without it the stones read as
            # flat shapes pasted onto the water rather than objects resting
            # on the bottom.
            art3d.card(static, s * 2.6, s * 1.5, "shadow.png", (0, 0, 0, 0.60),
                       name="rock_shadow",
                       pos=(x, y - 0.35, floor_z + 0.05), hpr=(0, -90, 0))

        if rich:
            # soft out-of-focus foreground silhouettes just in front of the
            # glass: only the outer frame edges, so they read as messy depth
            for i, (x, bright) in enumerate(((10.2, 0.55), (-10.4, 0.5))):
                plant = self._make_plant(
                    (0.10 * bright, 0.20 * bright, 0.12 * bright),
                    height=5.4 - i, blades=5, seed=99 + i + self.pid * 3)
                plant.reparentTo(static)
                plant.setPos(x, settings.TANK["front_y"] - 1.4 - i, floor_z)
                plant.setScale(1.25, 1.0, 1.3)

        # --- sun shafts -------------------------------------------------
        # Every shaft is a full-height additive card, which is the most
        # expensive thing a phone GPU draws (fillrate, not draw calls), so the
        # tier decides how many stay visible.  They are all built because a
        # quality change in the settings screen only toggles visibility.
        # On a phone the menu water has to read as one continuous surface: a
        # full-height additive card over it ends on a hard vertical edge and
        # looks like a panel glued to the back wall, so the showcase drops the
        # beams entirely and the in-tank ones fade out sideways instead.
        on_phone = _phone_ui()
        soft = 0.5 if on_phone else 0.0
        shaft_cols = (-8.4, -2.0, 4.6, 9.8)
        shaft_keep = int(self.quality.get("shafts", len(shaft_cols)))
        if on_phone and self.showcase:
            shaft_keep = 0
        if self.showcase:
            print("[AQUA-MOBILE] beams: phone=%s keep=%d soft=%.1f" % (
                on_phone, shaft_keep, soft), flush=True)
        for i, x in enumerate(shaft_cols):
            shaft = art3d.gradient_panel(
                self.root, 3.6 + i * 0.5, H * 1.25, (x, back_y - 0.25, 0.6), (0, -90, 0),
                top=(0.62, 0.92, 1.0, 0.16), bottom=(0.18, 0.55, 0.85, 0.0),
                name="shaft", rows=6, additive=True, fade_x=soft)
            self.fx_nodes.setdefault("shafts", []).append(shaft)
            if i >= shaft_keep:
                shaft.hide()

        # The phone drops those cards entirely, which left the lobby water
        # dead still.  This is the replacement: tall glow sprites, additive and
        # with an alpha that reaches zero on all four sides, so there is no
        # edge anywhere for the eye to catch.  update() drifts and breathes
        # them, which is the light moving through the water.
        if on_phone and self.showcase:
            for x, w, h, speed, phase in ((-7.6, 5.4, H * 2.6, 0.030, 0.0),
                                          (-1.4, 6.6, H * 2.9, -0.024, 1.9),
                                          (5.2, 4.8, H * 2.4, 0.019, 3.4),
                                          (9.4, 6.0, H * 2.7, -0.028, 5.1)):
                node = art3d.card(self.root, w, h, "glow.png",
                                  (0.62, 0.90, 1.0, 0.20), name="soft_shaft",
                                  pos=(x, back_y - 0.3, 0.9), hpr=(0, -90, 0),
                                  additive=True)
                node.setDepthWrite(False)
                node.setBin("fixed", 4)
                self.soft_shafts.append((node, x, speed, phase))

        # --- deep-water bed ---------------------------------------------
        # There is no sand and no painted ground.  A vertex-coloured plane
        # at the bottom fades from near-black at the glass to the wall's
        # blue at the back, so the tank reads as one continuous water
        # column.  It merges into the static batch after flattenStrong().
        art3d.gradient_panel(static, span, D, (0, 0, floor_z + 0.02),
                             (0, 0, 0), top=bed_back + (1.0,),
                             bottom=bed_front + (1.0,), name="deep_bed", rows=8)

        # --- caustics on the water bed ---------------------------------
        if self.quality["caustics"]:
            # One broad, cool layer on the dark bed keeps the bottom alive
            # without painting a surface texture on it.
            caustic = art3d.card(self.root, span - 0.4, D - 0.4, None,
                                 (0.16, 0.52, 0.78, 0.14), name="caustics",
                                 pos=(0, 0, floor_z + 0.06), hpr=(0, -90, 0),
                                 additive=True)
            # A missing texture must not take the whole tank down with it: the
            # card still reads as a soft tint without the ripples.
            caustic_tex = art3d.tex("caustics.png")
            if caustic_tex is not None:
                caustic.setTexture(self.caustic_stage, caustic_tex)
                caustic.setTexScale(self.caustic_stage, 1.2, 1.2)
                caustic.setDepthWrite(False)
                caustic.setBin("fixed", 12)
            else:
                print("[AQUA-MOBILE] caustics.png missing: bed layer unttextured",
                      flush=True)
            self.fx_nodes["caustic"] = caustic

        # --- waterline: a soft bright band at the top of the water ------
        waterline = art3d.gradient_panel(
            self.root, span + 0.1, 1.6, (0, back_y - 0.05, top_z - 0.9), (0, -90, 0),
            top=(0.72, 0.97, 1.0, 0.55), bottom=(0.35, 0.75, 0.95, 0.0),
            name="waterline", rows=5, additive=True)
        self.fx_nodes["surface"] = waterline
        # underside of the water surface: caustics seen from below
        if self.quality["caustics"]:
            surface = art3d.card(self.root, span - 0.2, D - 0.2, None,
                                 (0.65, 0.92, 1.0, 0.20), name="surface_caustics",
                                 pos=(0, 0, top_z - 0.55), hpr=(0, -90, 0),
                                 additive=True)
            surface_tex = art3d.tex("caustics.png")
            if surface_tex is not None:
                surface.setTexture(self.caustic_stage2, surface_tex)
                surface.setTexScale(self.caustic_stage2, 2.0, 1.0)
                surface.setDepthWrite(False)
                surface.setBin("fixed", 15)
            self.fx_nodes["caustic_surface"] = surface

        # --- glass ------------------------------------------------------
        # The menu is not looking through a pane: its glass sheet is a large
        # translucent rectangle whose edges land as a seam across the water, so
        # the phone showcase goes without it (front sheet, baked streaks and
        # sliding reflections alike).  Player tanks keep the glass.
        show_glass = not (on_phone and self.showcase)
        glass_tex = art3d.tex("glass.png")
        self.glass_nodes = []
        if show_glass:
            front = art3d.card(self.root, span, H, None, (0.62, 0.90, 1.0, 0.10), name="glass_front",
                               pos=(0, settings.TANK["front_y"] + 0.03, 0), hpr=(0, 0, 0))
            self.glass_nodes = [front]
            front.setTexture(glass_tex)
            front.setTwoSided(True)
            front.setDepthWrite(False)
            front.setBin("fixed", 22)
            # Side panes are not built: the frame posts already close the tank,
            # and a camera-facing side pane read as a grey sheet over the water.
            # thin specular streaks baked onto the front glass (part of static:
            # zero extra draw calls)
            for x, scale in ((-7.4, 0.6), (8.1, 0.5)):
                art3d.card(static, 1.6 * scale + 0.6, H * 0.95, "glass.png",
                           (0.8, 0.97, 1.0, 0.055), name="streak",
                           pos=(x, settings.TANK["front_y"] + 0.05, 0), hpr=(0, 0, 0), additive=True)
        # light pooling at the tank corners was a rich-only panel pair; it
        # projected past the back wall on the near glass and read as a grey
        # slab outside the water, so the clean glass streaks carry the look.
        # two reflections that slowly slide, so the glass never looks frozen
        self.glass_streaks = []
        streak_keep = int(self.quality.get("streaks", 2)) if show_glass else 0
        for i, (x, stage, name, speed) in enumerate(
                ((-2.6, self.streak_stage1, "glass_streak1", 0.008),
                 (6.4, self.streak_stage2, "glass_streak2", -0.013))):
            slider = art3d.card(self.root, 2.8, H * 0.92, None, (0.62, 0.88, 1.0, 0.30),
                                name=name, pos=(x, settings.TANK["front_y"] + 0.07, 0),
                                hpr=(0, 0, 0), additive=True)
            slider.setTexture(stage, art3d.tex("glass.png"))
            slider.setTexScale(stage, 1.0, 1.0)
            self.fx_nodes[name] = slider
            self.glass_streaks.append((slider, stage, speed))
            if i >= streak_keep:
                slider.hide()

        # --- frame and furniture ---------------------------------------
        metal = (0.055, 0.09, 0.13)
        trim = (0.10, 0.22, 0.30)
        art3d.add_box(static, (0, 0, floor_z - 0.22), (span + 0.5, D + 0.5, 0.4), metal, "base")
        art3d.add_box(static, (0, 0, top_z + 0.22), (span + 0.5, D + 0.5, 0.4), metal, "lid")
        if hood_top is not None:
            z0 = top_z + 0.42                     # top face of the lid box
            art3d.add_box(static, (0, 0, (z0 + hood_top) * 0.5),
                          (span + 0.5, D + 0.5, hood_top - z0), metal, "hood")
        # The corner posts only exist on a framed tank.  With the showcase
        # water running past the frame they would read as two dark poles
        # floating in open water, so the menu omits them.
        if not self.showcase:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    art3d.add_box(static, (sx * (W * 0.5 + 0.1), sy * (D * 0.5 + 0.1), 0),
                                  (0.32, 0.32, H + 0.6), trim, "post")
        for sy in (-1, 1):
            art3d.add_box(static, (0, sy * (D * 0.5 + 0.1), top_z + 0.1),
                          (span + 0.5, 0.28, 0.28), trim, "rail")
            art3d.add_box(static, (0, sy * (D * 0.5 + 0.1), floor_z - 0.1),
                          (span + 0.5, 0.28, 0.28), trim, "rail")
        # hood light strip: mounted on the front of the hood in split screen,
        # because the extended hood would otherwise bury the old strip
        if self.showcase:
            art3d.add_box(static, (0, 1.2, top_z + 0.55), (W * 0.7, 0.8, 0.25),
                          (0.85, 0.95, 1.0), "hood_light")
        else:
            art3d.add_box(static, (0, -(D + 0.5) * 0.5 - 0.06, top_z + 0.85),
                          (span * 0.7, 0.14, 0.30), (0.85, 0.95, 1.0), "hood_light")
        # cabinet under the tank
        if stand_bottom is None:
            cab_z, cab_h = floor_z - 1.6, 2.4
            door_z, door_h = floor_z - 1.6, 1.8
        else:
            z0 = floor_z - 0.42                   # bottom face of the base box
            cab_h = z0 - stand_bottom
            cab_z = (z0 + stand_bottom) * 0.5
            door_z, door_h = cab_z, cab_h * 0.55
        art3d.add_box(static, (0, 0, cab_z), (span + 0.3, D + 0.2, cab_h),
                      (0.035, 0.075, 0.115), "cabinet")
        # the door sits proud of the cabinet face: at its old depth it was
        # buried inside the box and never drawn
        art3d.add_box(static, (0, -(D + 0.2) * 0.5 - 0.02, door_z),
                      (W * 0.8, 0.1, door_h), (0.055, 0.12, 0.17), "cabinet_door")

        # --- rocks and plants -----------------------------------------
        # Warm/cool stone variants keep the reef from reading as one blue
        # mass; the contact shadow under each boulder anchors it to the bed.
        rock_colors = [(0.34, 0.32, 0.29), (0.29, 0.29, 0.29),
                       (0.37, 0.31, 0.25), (0.31, 0.31, 0.27),
                       (0.26, 0.26, 0.27)]
        rock_spots = [(-9.6, -2.7, 0.65), (9.8, -1.8, 0.55), (-6.1, 1.1, 0.42),
                      (6.9, 2.5, 0.6), (0.3, -3.1, 0.3)]
        for i, (x, y, size) in enumerate(rock_spots):
            color = rock_colors[i % len(rock_colors)]
            rock = self._make_rock(size, color, detail=1, seed=i + self.pid * 7)
            rock.reparentTo(static)
            rock.setLightOff()
            rock.setPos(x, y, floor_z + size * 0.55)
            art3d.card(static, size * 3.6, size * 2.4, "shadow.png",
                       (0, 0, 0, 0.45), name="rock_shadow",
                       pos=(x, y - 0.15, floor_z + 0.04), hpr=(0, -90, 0))

        # Loose pebbles break the straight bed line and add foreground scale.
        pebbles = [(-3.8, -0.7, 0.17), (-7.9, 0.4, 0.13), (4.2, 0.1, 0.18),
                   (8.4, 0.9, 0.12), (-1.2, 1.9, 0.11)]
        for i, (x, y, size) in enumerate(pebbles):
            color = rock_colors[(i + 2) % len(rock_colors)]
            rock = self._make_rock(size, color, detail=0,
                                   seed=60 + i + self.pid * 5)
            rock.reparentTo(static)
            rock.setLightOff()
            rock.setPos(x, y, floor_z + size * 0.5)
            art3d.card(static, size * 3.4, size * 2.2, "shadow.png",
                       (0, 0, 0, 0.38), name="pebble_shadow",
                       pos=(x, y - 0.05, floor_z + 0.03), hpr=(0, -90, 0))

        # Every plant is a green now: the old teal entry read as blue grass
        # against the water.  Deeper and lighter greens layer the bed.
        plant_count = 8
        plant_spots = [(-10.4, 0.4), (-8.0, 2.9), (-2.9, 3.4), (2.7, 3.5),
                       (7.7, 2.8), (10.3, 0.2), (-4.8, -2.0), (5.1, -2.4),
                       (-9.1, 1.9), (9.2, 1.7)]
        plant_colors = [(0.13, 0.55, 0.28), (0.20, 0.72, 0.40),
                        (0.30, 0.82, 0.46), (0.48, 0.62, 0.16)]
        for i in range(plant_count):
            x, y = plant_spots[i % len(plant_spots)]
            color = plant_colors[i % len(plant_colors)]
            plant = self._make_plant(color, height=random.uniform(2.4, 4.6),
                                     blades=random.randint(4, 7), seed=i + self.pid * 11)
            plant.reparentTo(self.root)
            plant.setPos(x, y, floor_z)
            self.plant_nodes.append(plant)
            self.scalable_plants.append(plant)

        # Low green ground cover fills the gaps between the big clumps.
        cover_spots = [(-6.9, 2.3), (-0.6, 2.5), (4.5, 2.4),
                       (8.8, 2.1), (-3.7, -2.6), (2.1, -2.9)]
        for i, (x, y) in enumerate(cover_spots):
            color = plant_colors[(i + 1) % len(plant_colors)]
            plant = self._make_plant(color, height=random.uniform(1.0, 1.9),
                                     blades=3, seed=80 + i + self.pid * 9)
            plant.reparentTo(self.root)
            plant.setPos(x, y, floor_z)
            self.plant_nodes.append(plant)
            self.scalable_plants.append(plant)

        # a couple of fixed coral pieces so the tank never looks bare
        for x, y, color in ((-6.7, 3.8, (0.95, 0.45, 0.55)), (6.1, 3.9, (0.85, 0.5, 0.9))):
            coral = self._make_coral(color, seed=int(x * 10))
            coral.setLightOff()
            coral.reparentTo(self.root)
            coral.setPos(x, y, floor_z)
            self.plant_nodes.append(coral)

        # The showcase water now runs well past the viewport, so the outer
        # thirds need their own furniture or they read as flat blue.  These
        # sit behind the swimming layer (fish stay inside +-11) and are only
        # built for the menu, never for a player's tank.
        if self.showcase:
            # A distant ridge along the back of the wide menu water.  Without
            # it the extra water is a flat blue field; the ridge gives the
            # eye a horizon to read depth against.  Darker than the near
            # reef so it sits behind it.
            ridge = [(-25.0, 2.6), (-21.6, 1.9), (-18.4, 2.4), (-15.0, 1.6),
                     (-11.8, 2.2), (-8.6, 1.5), (-5.2, 2.1), (-1.6, 1.7),
                     (2.0, 2.3), (5.4, 1.6), (8.8, 2.2), (12.2, 1.7),
                     (15.6, 2.4), (19.0, 1.8), (22.4, 2.2), (25.6, 1.6)]
            for i, (x, size) in enumerate(ridge):
                rock = self._make_rock(size, (0.105, 0.205, 0.295), detail=0,
                                       seed=int(abs(x) * 9 + size * 11 + 3))
                rock.reparentTo(static)
                rock.setLightOff()
                rock.setPos(x, 4.25, floor_z + size * 0.52)
                rock.setH(18 + i * 27)
                rock.setScale(1.0, 0.9, 0.85)
            for x, size, ang in ((12.4, 2.3, 24), (14.9, 1.6, -40),
                                 (-12.8, 2.4, 68), (-14.6, 1.5, -18)):
                rock = self._make_rock(size, (0.095, 0.195, 0.285), detail=0,
                                       seed=int(abs(x) * 5 + size * 7))
                rock.reparentTo(static)
                rock.setLightOff()
                rock.setPos(x, 3.0, floor_z + size * 0.35)
                rock.setH(ang)
                art3d.card(static, size * 2.6, size * 1.5, "shadow.png",
                           (0, 0, 0, 0.55), name="rock_shadow",
                           pos=(x, 2.7, floor_z + 0.05), hpr=(0, -90, 0))
            for x, h, col, seed in ((13.6, 5.6, (0.10, 0.38, 0.22), 21),
                                    (11.2, 4.2, (0.07, 0.28, 0.17), 44),
                                    (-13.9, 5.0, (0.09, 0.33, 0.20), 33)):
                plant = self._make_plant(col, height=h, blades=5, seed=seed)
                plant.reparentTo(static)
                plant.setPos(x, 3.4, floor_z)

        # water specks are built by apply_quality() from the quality preset

        static.reparentTo(self.root)
        static.flattenStrong()

    def _build_specks(self):
        """(Re)build the two batched water-speck layers, one draw call each.

        The near layer hides brighter, larger specks just behind the glass;
        the far layer fills the middle of the tank with a fainter cloud.
        """
        for layer in self.speck_layers:
            layer.removeNode()
        self.speck_layers = []
        count = int(self.quality.get("specks", 0))
        if count <= 0:
            return
        rng = random.Random(self.pid * 31 + 7)
        W = settings.TANK["width"]
        floor_z = settings.TANK["floor_z"]
        top_z = settings.TANK["top_z"]
        # The menu water is 2.4x wider than a tank, so the same speck count
        # spread over it would look half as dense.  More quads in the same two
        # batched meshes keep the density and the draw-call count identical.
        if self.showcase:
            W *= 2.4
            count = int(count * 1.8)
        near = count * 55 // 100
        quads_near = [(rng.uniform(-W * 0.44, W * 0.44),
                       rng.uniform(-3.6, -1.0),
                       rng.uniform(floor_z + 1.0, top_z - 1.0),
                       rng.uniform(0.05, 0.11)) for _ in range(near)]
        quads_far = [(rng.uniform(-W * 0.44, W * 0.44),
                      rng.uniform(-0.6, 3.4),
                      rng.uniform(floor_z + 1.0, top_z - 1.0),
                      rng.uniform(0.03, 0.08)) for _ in range(count - near)]
        self.speck_layers = [
            art3d.speck_mesh(self.root, quads_near, "sparkle.png",
                             (0.85, 0.97, 1.0, 0.30), "water_specks_near",
                             seed=self.pid * 2),
            art3d.speck_mesh(self.root, quads_far, "sparkle.png",
                             (0.75, 0.92, 1.0, 0.20), "water_specks_far",
                             seed=self.pid * 2 + 1),
        ]

    # ------------------------------------------------------------------
    def _make_rock(self, radius, color, detail=1, seed=0):
        """A jittered boulder with baked key, fill and bed-occlusion light.

        Shading comes from the face normal against a warm key light at the
        upper front left, a weaker cool fill from the right and a height-based
        ambient-occlusion term.  Together with per-face grain this gives the
        stone a lit crown, a shadowed base and mottled facets instead of one
        flat blue shape.
        """
        rng = random.Random(seed * 91 + 13)
        mb = art3d.MeshBuilder()
        segs = 14 if detail else 10
        rings = 9 if detail else 7
        key = Vec3(-0.46, -0.58, 0.68)
        key.normalize()
        fill = Vec3(0.62, -0.30, 0.34)
        fill.normalize()
        # The boulder is an ellipsoid baked straight into the vertices (rather
        # than applied with setScale) so the facet normals below stay exact.
        sx, sy, sz = 1.5, 1.0, 0.85 * 1.2

        def shade(n, h, grain):
            lambert = max(0.0, n.dot(key))
            bounce = max(0.0, n.dot(fill))
            up = n.z * 0.5 + 0.5
            # Lifted ambient + thicker occlusion: shadowed sides stay readable
            # instead of collapsing into black, and the base still darkens.
            value = (0.30 + 0.75 * lambert + 0.20 * bounce) * (0.72 + 0.28 * up)
            value *= 0.70 + 0.30 * max(0.0, min(1.0, h))
            value = max(0.0, value + grain)
            moss = max(0.0, n.z) ** 2 * 0.52
            # Shadowed facets cool slightly toward the water; lit facets keep
            # the stone's own hue, which separates rock from background.
            shadow = 1.0 - min(1.0, lambert * 1.9)
            return (min(1.0, color[0] * value + 0.045 * moss + 0.018 * shadow),
                    min(1.0, color[1] * value + 0.105 * moss + 0.035 * shadow),
                    min(1.0, color[2] * value + 0.060 * moss + 0.045 * shadow),
                    1.0)

        grid = []
        for r in range(rings + 1):
            theta = math.pi * r / rings
            row = []
            for s in range(segs):
                phi = 2 * math.pi * s / segs
                jitter = (1.0 + rng.uniform(-0.20, 0.20)
                          + 0.09 * math.sin(theta * 3 + phi * 2)
                          + 0.05 * math.sin(theta * 5 - phi * 3)
                          + 0.035 * math.sin(phi * 7 + theta * 4))
                x = math.sin(theta) * math.cos(phi) * jitter
                y = math.sin(theta) * math.sin(phi) * jitter
                z = math.cos(theta) * jitter
                row.append(Vec3(x * radius * sx, y * radius * sy, z * radius * sz))
            grid.append(row)

        # Flat-shaded facets: every quad gets its own normal, so the stone
        # reads as cut rock with a lit side and a shadowed side instead of a
        # smooth blue blob.  A little per-face grain breaks up the facets.
        for r in range(rings):
            for s in range(segs):
                n = (s + 1) % segs
                a, b, c, d = grid[r][s], grid[r + 1][s], grid[r + 1][n], grid[r][n]
                normal = (b - a).cross(c - a)
                if normal.length() < 1e-9:
                    continue
                normal.normalize()
                h = (((a.z + b.z + c.z + d.z) * 0.25) / (radius * sz) + 1.0) * 0.5
                col = shade(normal, h, rng.uniform(-0.035, 0.035))
                mb.add_quad(mb.add_vertex(a, normal, col),
                            mb.add_vertex(b, normal, col),
                            mb.add_vertex(c, normal, col),
                            mb.add_vertex(d, normal, col))
        return mb.build("rock")

    def _make_plant(self, color, height=3.4, blades=6, seed=1):
        rng = random.Random(seed * 37 + 5)
        plant = NodePath(PandaNode("plant"))
        for b in range(blades):
            mb = art3d.MeshBuilder()
            segments = 6
            base_ang = rng.uniform(0, math.tau)
            offset_x = math.cos(base_ang) * rng.uniform(0.05, 0.35)
            offset_y = math.sin(base_ang) * rng.uniform(0.05, 0.25)
            width = rng.uniform(0.12, 0.22)
            lean = rng.uniform(-0.9, 0.9)
            twist = rng.uniform(0, math.pi)
            h = height * rng.uniform(0.65, 1.15)
            prev = None
            for s in range(segments + 1):
                t = s / float(segments)
                px = offset_x + lean * (t ** 2) + math.sin(t * 3.2 + twist) * 0.16
                py = offset_y + math.cos(t * 2.4 + twist) * 0.10
                pz = t * h
                w = width * (1.0 - 0.85 * t)
                col = (color[0] * (0.70 + 0.70 * t), color[1] * (0.70 + 0.70 * t),
                       color[2] * (0.70 + 0.65 * t), 1.0)
                left = mb.add_vertex((px - w, py, pz), (0, 1, 0), col)
                right = mb.add_vertex((px + w, py, pz), (0, 1, 0), col)
                if prev is not None:
                    mb.add_quad(prev[0], prev[1], right, left)
                prev = (left, right)
            blade = mb.build("blade")
            blade.reparentTo(plant)
            blade.setH(rng.uniform(-35, 35))
            blade.setLightOff()
        plant.flattenStrong()
        return plant

    def _make_coral(self, color, seed=0):
        rng = random.Random(seed + 31)
        coral = NodePath(PandaNode("coral"))
        art3d.add_cylinder(coral, (0, 0, 0), (0, 0, 1.3), 0.10, color, 6)
        for i in range(7):
            ang = i * 0.9 + rng.uniform(-0.2, 0.2)
            start = (math.cos(ang) * 0.1, math.sin(ang) * 0.08, 1.1 + rng.uniform(0, 0.3))
            end = (math.cos(ang) * rng.uniform(0.5, 1.05), math.sin(ang) * 0.4,
                   1.8 + rng.uniform(0, 0.9))
            art3d.add_cylinder(coral, start, end, 0.052, color, 5)
            tip = art3d.make_sphere(0.10, 7, 5, tuple(min(1.0, c * 1.35) for c in color))
            tip.reparentTo(coral)
            tip.setPos(*end)
        coral.flattenStrong()
        return coral

    # ------------------------------------------------------------------
    def _make_bubbles(self):
        top = settings.TANK["top_z"] - 0.5
        floor = settings.TANK["floor_z"] + 0.4
        W = settings.TANK["width"] * 0.46
        for i in range(120):
            self.bubbles.append({"speed": random.uniform(0.35, 1.1),
                                 "x": random.uniform(-W, W),
                                 "y": random.uniform(-3.2, 3.2),
                                 "z": random.uniform(floor, top),
                                 "phase": random.uniform(0, 6.28),
                                 "size": random.uniform(0.12, 0.34),
                                 "alpha": random.uniform(0.35, 0.8)})
        self.bubble_batch = BubbleBatch(self.root, self.bubbles, floor, top)
        self.apply_quality(self.quality)

    def _spawn_school(self, spec, right_side=True, count=3, bounds=None,
                      size_scale=1.0):
        """Spawn a small school on one side, swimming across the tank."""
        return fish.spawn_school(self, spec, right_side=right_side, count=count,
                                 bounds=bounds, size_scale=size_scale)

    def _free_pos(self):
        """A random spawn position spread over the whole tank."""
        b = settings.FISH_BOUNDS
        return Vec3(random.uniform(-b["x"] * 0.92, b["x"] * 0.92),
                    random.uniform(b.get("y_min", -1.8), b.get("y_max", 2.0)),
                    random.uniform(b["z_min"] + 0.7, b["z_max"] - 0.7))

    # ------------------------------------------------------------------
    def apply_quality(self, quality, bubble_count=None, plants_enabled=None,
                          caustics_enabled=None, fish_wave=None,
                          graphics_quality=None):
        if isinstance(quality, dict):
            self.quality = quality
        else:
            self.quality = settings.QUALITY.get(quality, settings.QUALITY["high"])
        # Bubbles: explicit count wins, otherwise follow the quality preset
        if bubble_count is None:
            bubble_count = self.quality.get("bubbles")
        if self.bubble_batch is not None and bubble_count is not None:
            self.bubble_batch.set_visible(bubble_count)
        # Caustics: enable/disable and add animation in HIGH/ULTRA
        caustic = self.fx_nodes.get("caustic")
        if caustic is not None:
            if caustics_enabled is not None:
                if caustics_enabled:
                    caustic.show()
                else:
                    caustic.hide()
            # Also respect the quality dict's caustics setting
            elif self.quality["caustics"]:
                caustic.show()
            else:
                caustic.hide()
            # Add animated caustic scrolling effect in HIGH/ULTRA
            if not self.quality.get("no_caustic_anim", False):
                try:
                    t = self.game.elapsed if self.game else 0
                    caustic.setTexOffset(self.caustic_stage, 
                                        -t * 0.05, 0)
                except Exception:
                    pass
        # the wall projection and water underside ride the same switch as
        # the bed caustic
        layers_on = caustics_enabled if caustics_enabled is not None \
            else self.quality["caustics"]
        for name in ("caustic_surface",):
            node = self.fx_nodes.get(name)
            if node is None:
                continue
            node.show() if layers_on else node.hide()
        # Sun shafts and glass streaks are full-height additive cards: the tier
        # decides how many are visible so a lower tier stops paying for their
        # fillrate.  The nodes stay built, so switching back is instant.
        shafts = self.fx_nodes.get("shafts", [])
        keep_shafts = int(self.quality.get("shafts", len(shafts)))
        if self.showcase and _phone_ui():
            keep_shafts = 0
        for i, node in enumerate(shafts):
            node.show() if i < keep_shafts else node.hide()
        keep_streaks = int(self.quality.get("streaks", len(self.glass_streaks)))
        for i, (node, stage, speed) in enumerate(self.glass_streaks):
            node.show() if i < keep_streaks else node.hide()
        # water specks: build once on demand, then just toggle visibility
        want_specks = int(self.quality.get("specks", 0)) > 0
        if want_specks and not self.speck_layers:
            self._build_specks()
        for layer in self.speck_layers:
            layer.show() if want_specks else layer.hide()
        # Plants: enable/disable and control keep count
        plants = self.scalable_plants
        if plants_enabled is not None:
            for plant in plants:
                plant.show() if plants_enabled else plant.hide()
        # If plants_enabled is None, use the quality setting
        if plants_enabled is None:
            keep = len(plants)
            if plants:
                keep = max(1, int(round(len(plants) * self.quality["plants"])))
            for i, plant in enumerate(plants):
                if i < keep:
                    plant.show()
                else:
                    plant.hide()
        # Fish detail from quality dict
        for f in list(self.wild):
            f.set_detail(self.quality["fish_detail"])
        # Apply graphics quality to all fish (enables/disables animations)
        if graphics_quality is None:
            graphics_quality = self.quality.get("graphics_quality", "high")
        for f in list(self.wild):
            f.set_graphics_quality(graphics_quality)
        # Graphics quality specific adjustments
        if fish_wave is not None:
            # Enable/disable body wave animation on fish
            for f in list(self.wild):
                f._body_wave_enabled = fish_wave

    def add_decoration(self, decor):
        if len(self.decorations) >= len(settings.DECOR_SPOTS):
            return False
        index = len(self.decorations)
        x, y, z = settings.DECOR_SPOTS[index]
        node = self._build_decoration(decor)
        node.reparentTo(self.root)
        node.setPos(x, y, z)
        node.setHpr(random.uniform(-25, 25), 0, 0)
        self.decorations.append(decor)
        self.decor_nodes.append(node)
        return True

    def _build_decoration(self, decor):
        color = tuple(decor.get("color", (1, 0.5, 0.7)))
        kind = decor.get("kind", "fan")
        node = NodePath(PandaNode("decor_" + decor.get("id", "x")))
        if kind == "fan":
            for i in range(7):
                ang = -0.9 + i * 0.3
                start = (0, 0, 0)
                end = (math.sin(ang) * 1.0, 0.1 + i * 0.02, 0.9 + math.cos(ang) * 0.7)
                art3d.add_cylinder(node, start, end, 0.05, color, 5)
                tip = art3d.make_sphere(0.09, 6, 4, tuple(min(1, c * 1.3) for c in color))
                tip.reparentTo(node)
                tip.setPos(*end)
            art3d.add_box(node, (0, 0, 0.05), (1.2, 0.7, 0.14), (0.5, 0.3, 0.35), "base")
        elif kind == "kelp":
            for i in range(5):
                h = 2.2 + i * 0.35
                blade = self._make_plant(color, height=h, blades=2, seed=40 + i)
                blade.reparentTo(node)
                blade.setPos((i - 2) * 0.32, 0, 0)
            glow = art3d.sprite(node, "glow.png", 2.2, color + (0.3,))
            glow.setPos(0, 0, 1.4)
        elif kind == "shell":
            for i in range(3):
                ang = i * 2.1
                shell = art3d.make_sphere(0.35, 10, 6, color,
                                          scale=(1.0, 1.0, 0.42),
                                          shade_bottom=(0.7, 0.5, 0.35))
                shell.reparentTo(node)
                shell.setPos(math.cos(ang) * 0.5, math.sin(ang) * 0.35, 0.16)
                shell.setHpr(math.degrees(ang), 15, 0)
            art3d.add_box(node, (0, 0, 0.04), (1.2, 0.9, 0.08), (0.9, 0.75, 0.55), "base")
        else:  # treasure chest
            art3d.add_box(node, (0, 0, 0.35), (1.25, 0.8, 0.65), (0.35, 0.22, 0.12), "chest")
            art3d.add_box(node, (0, 0, 0.72), (1.3, 0.85, 0.18), (0.42, 0.28, 0.14), "lid")
            for sx in (-0.4, 0.4):
                art3d.add_box(node, (sx, 0, 0.42), (0.12, 0.86, 0.7), (0.95, 0.78, 0.30), "trim")
            art3d.add_box(node, (0, -0.42, 0.45), (0.22, 0.08, 0.25), (1.0, 0.85, 0.35), "lock")
            glow = art3d.sprite(node, "glow.png", 2.0, (1.0, 0.85, 0.35, 0.35))
            glow.setPos(0, 0, 0.8)
        node.flattenStrong()
        return node

    def spawn_wild(self, rarity=None, spec=None, pos=None):
        try:
            if spec is None:
                if rarity is None:
                    rarity = "common"
                pool = (settings.SPECIES_BY_RARITY.get(rarity)
                        or settings.SPECIES_BY_RARITY.get("common")
                        or [])
                if pool:
                    # Pick random species from rarity pool for variety
                    spec = random.choice(list(pool))
                else:
                    spec = dict(_FALLBACK_SPEC)
                spec = dict(spec)
                spec.setdefault("rarity", rarity)
            else:
                spec = dict(spec)
            spec["_detail"] = self.quality["fish_detail"]
        except Exception as e:
            print(f"spawn_wild spec error: {e}")
            rarity = rarity or "common"
            spec = dict(_FALLBACK_SPEC)
            spec["rarity"] = rarity
            spec["_detail"] = self.quality.get("fish_detail", 1)
        if pos is None:
            try:
                pos = self._free_pos()
            except Exception:
                b = settings.FISH_BOUNDS
                pos = Vec3(random.uniform(-b["x"], b["x"]),
                           random.uniform(b.get("y_min", -1.8), b.get("y_max", 2.0)),
                           random.uniform(b["z_min"] + 0.7, b["z_max"] - 0.7))
        try:
            new_fish = fish.Fish(self, spec, wild=True, pos=pos)
            new_fish.ensure_node()
        except Exception as e:
            print(f"spawn_wild error: {e}")
            return None
        self.wild.append(new_fish)
        try:
            self.min_wild = max(getattr(self, 'min_wild', 0), 5)
        except Exception:
            pass
        return new_fish

    def remove_wild(self, target, destroy=True):
        if target in self.wild:
            self.wild.remove(target)
        if destroy:
            target.remove()

    def nearest_wild(self, pos, radius):
        best = None
        best_d = radius
        for f in self.wild:
            d = (f.pos - pos).length()
            if d < best_d:
                best_d = d
                best = f
        return best

    def drop_food(self, pos):
        self.food.append(Pellet(self, pos))
        if len(self.food) > 12:
            old = self.food.pop(0)
            old.remove()

    # ------------------------------------------------------------------
    def update(self, dt, elapsed):
        # caustics drift across the tank bottom like sunlight rippling through
        # water; every extra layer rides the same stages at its own rate
        caustic = self.fx_nodes.get("caustic")
        if caustic is not None:
            u = (elapsed * 0.03) % 1.0
            v = (elapsed * 0.025) % 1.0
            caustic.setTexOffset(self.caustic_stage, u, v)
            underside = self.fx_nodes.get("caustic_surface")
            if underside is not None:
                underside.setTexOffset(self.caustic_stage2,
                                       (elapsed * 0.021) % 1.0,
                                       (elapsed * 0.005) % 1.0)
        # sliding glass reflections (hidden tiers cost nothing, not even a
        # texture-stage update)
        for node, stage, speed in self.glass_streaks:
            if node.isHidden():
                continue
            node.setTexOffset(stage, (elapsed * speed) % 1.0,
                              (elapsed * speed * 0.6) % 1.0)
        # the two speck layers sway very slowly, opposite phase per tank side
        for i, layer in enumerate(self.speck_layers):
            phase = 0.31 + i * 1.7 + self.pid
            layer.setPos(math.sin(elapsed * 0.19 + phase) * 0.55,
                         0.0, math.sin(elapsed * 0.13 + phase * 1.9) * 0.45)
        waterline = self.fx_nodes.get("surface")
        if waterline is not None:
            waterline.setColorScale(1, 1, 1, 0.75 + 0.25 * math.sin(elapsed * 1.3))
        for shaft in self.fx_nodes.get("shafts", []):
            if shaft.isHidden():
                continue
            shaft.setColorScale(1, 1, 1, 0.75 + 0.25 * math.sin(elapsed * 0.8 + shaft.getX()))
        # phone showcase light: the glow columns drift sideways and breathe,
        # and the bed caustics brighten and dim under them
        for node, x, speed, phase in self.soft_shafts:
            node.setX(x + math.sin(elapsed * speed * 3.0 + phase) * 1.5)
            node.setColorScale(1, 1, 1,
                               0.55 + 0.45 * math.sin(elapsed * 0.45 + phase))
        if caustic is not None:
            caustic.setColorScale(1, 1, 1,
                                  0.82 + 0.18 * math.sin(elapsed * 0.6))

        # food pellets sink slowly and then disappear
        for pellet in list(self.food):
            if not pellet.update(dt):
                pellet.remove()
                self.food.remove(pellet)

        # rising bubbles: one batched mesh, plus the short-lived bursts
        if self.bubble_batch is not None:
            self.bubble_batch.update(dt, elapsed)
        top = settings.TANK["top_z"] - 0.4
        for b in list(self.bursts):
            b["temp"] -= dt
            if b["temp"] <= 0 or b["z"] > top:
                b["node"].removeNode()
                self.bursts.remove(b)
                continue
            b["z"] += b["speed"] * dt
            wobble = math.sin(elapsed * 1.6 + b["phase"]) * 0.10
            b["node"].setPos(b["x"] + wobble, b["y"], b["z"])

        # plant sway
        for i, plant in enumerate(self.plant_nodes):
            plant.setR(2.6 * math.sin(elapsed * 0.9 + i * 0.7))
            plant.setP(1.4 * math.sin(elapsed * 0.6 + i * 1.3))

        # ---- animated water ripple: slide the glass texture to suggest movement ---
        # (the panels are cached: a per-frame "**/glass_front" search cost ~1.7 ms)
        phase = math.sin(elapsed * 1.5) * 0.04
        for i, glass in enumerate(self.glass_nodes):
            sign = 1 if i % 2 == 0 else -1
            glass.setTexScale(TextureStage.getDefault(),
                              1.0 + phase * sign,
                              1.0 - phase * sign)
        # ------------------------------------------------------------

    def bubble_burst(self, pos, count=4, color=(0.85, 0.97, 1.0)):
        for i in range(count):
            node = art3d.sprite(self.root, "bubble.png", random.uniform(0.1, 0.24),
                                color + (0.7,))
            node.setPos(pos + Vec3(random.uniform(-0.5, 0.5), random.uniform(-0.3, 0.3),
                                   random.uniform(-0.2, 0.2)))
            self.bursts.append({"node": node, "speed": random.uniform(0.8, 1.8),
                                "x": node.getX(), "y": node.getY(), "z": node.getZ(),
                                "phase": random.uniform(0, 6.28), "temp": 2.5})

    def cleanup(self):
        for b in self.bursts:
            if not b["node"].isEmpty():
                b["node"].removeNode()
        self.bursts = []
        if not self.root.isEmpty():
            self.root.removeNode()
        self.wild = []