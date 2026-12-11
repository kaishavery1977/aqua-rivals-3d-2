"""Procedural 3D model factory.

Every model in Aqua Rivals 3D is generated from maths at runtime: no external
meshes, no licensing worries, and the whole art style stays consistent.

Coordinate convention: models face +Y, Z is up, and one world unit is roughly
10 cm inside the aquarium.
"""

import math
import os
import random

from panda3d.core import (
    CardMaker,
    ColorBlendAttrib,
    Geom,
    GeomNode,
    GeomTriangles,
    GeomVertexData,
    GeomVertexFormat,
    GeomVertexWriter,
    NodePath,
    PandaNode,
    TextNode,
    TextureStage,
    TransparencyAttrib,
    Vec3,
    Vec4,
)

import settings


# ==========================================================================
# low level mesh construction
# ==========================================================================
class MeshBuilder:
    """Collects smooth-shaded triangles with per-vertex colours."""

    def __init__(self):
        self.positions = []
        self.normals = []
        self.colors = []
        self.tris = []

    def add_vertex(self, pos, normal, color):
        self.positions.append(Vec3(*pos))
        self.normals.append(Vec3(*normal))
        self.colors.append(color if len(color) == 4 else (color[0], color[1], color[2], 1.0))
        return len(self.positions) - 1

    def add_tri(self, a, b, c):
        self.tris.append((a, b, c))

    def add_quad(self, a, b, c, d):
        self.tris.append((a, b, c))
        self.tris.append((a, c, d))

    def build(self, name, double_sided=True):
        data = GeomVertexData(name, GeomVertexFormat.getV3n3c4(), Geom.UHStatic)
        data.setNumRows(len(self.positions))
        vwriter = GeomVertexWriter(data, "vertex")
        nwriter = GeomVertexWriter(data, "normal")
        cwriter = GeomVertexWriter(data, "color")
        for pos, normal, color in zip(self.positions, self.normals, self.colors):
            vwriter.addData3f(pos)
            nwriter.addData3f(normal)
            cwriter.addData4f(*color)
        prim = GeomTriangles(Geom.UHStatic)
        for a, b, c in self.tris:
            prim.addVertices(a, b, c)
        prim.closePrimitive()
        geom = Geom(data)
        geom.addPrimitive(prim)
        node = GeomNode(name)
        node.addGeom(geom)
        np = NodePath(node)
        if double_sided:
            np.setTwoSided(True)
        return np


def flat_shaded(name, faces):
    """faces = [(p0,p1,p2,color), ...] -> flat-shaded NodePath."""
    mb = MeshBuilder()
    for p0, p1, p2, color in faces:
        a = Vec3(*p0)
        b = Vec3(*p1)
        c = Vec3(*p2)
        normal = (b - a).cross(c - a)
        if normal.length() > 1e-8:
            normal.normalize()
        else:
            normal = Vec3(0, 0, 1)
        ia = mb.add_vertex(p0, normal, color)
        ib = mb.add_vertex(p1, normal, color)
        ic = mb.add_vertex(p2, normal, color)
        mb.add_tri(ia, ib, ic)
    np = mb.build(name)
    return np


def add_box(parent, center, size, color, name="box", h=0.0, p=0.0, r=0.0):
    cx, cy, cz = center
    sx, sy, sz = (s * 0.5 for s in size)
    verts = [
        (cx - sx, cy - sy, cz - sz), (cx + sx, cy - sy, cz - sz),
        (cx + sx, cy + sy, cz - sz), (cx - sx, cy + sy, cz - sz),
        (cx - sx, cy - sy, cz + sz), (cx + sx, cy - sy, cz + sz),
        (cx + sx, cy + sy, cz + sz), (cx - sx, cy + sy, cz + sz),
    ]
    quads = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1),
             (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    mb = MeshBuilder()
    for face in quads:
        base = len(mb.positions)
        p0, p1, p2, p3 = (Vec3(*verts[i]) for i in face)
        normal = (p1 - p0).cross(p3 - p0)
        if normal.length() > 1e-9:
            normal.normalize()
        for pnt in (p0, p1, p2, p3):
            mb.add_vertex((pnt.x, pnt.y, pnt.z), normal, color)
        mb.add_quad(base, base + 1, base + 2, base + 3)
    np = mb.build(name)
    np.reparentTo(parent)
    np.setPosHpr(0, 0, 0, h, p, r)
    return np


def add_cylinder(parent, p0, p1, radius, color, sides=8, name="cyl"):
    """Capped cylinder between two points."""
    a = Vec3(*p0)
    b = Vec3(*p1)
    axis = b - a
    length = axis.length()
    if length < 1e-6:
        return None
    axis.normalize()
    up = Vec3(0, 0, 1)
    if abs(axis.dot(up)) > 0.98:
        up = Vec3(1, 0, 0)
    side = axis.cross(up)
    side.normalize()
    other = axis.cross(side)
    mb = MeshBuilder()
    rings = []
    for i, center in enumerate((a, b)):
        ring = []
        for s in range(sides):
            ang = 2 * math.pi * s / sides
            offset = side * (math.cos(ang) * radius) + other * (math.sin(ang) * radius)
            normal = offset.normalized() if offset.length() > 1e-9 else Vec3(0, 0, 1)
            ring.append(mb.add_vertex(center + offset, normal, color))
        rings.append(ring)
    for s in range(sides):
        n = (s + 1) % sides
        mb.add_quad(rings[0][s], rings[0][n], rings[1][n], rings[1][s])
    # caps
    cap_a = mb.add_vertex(a, -axis, color)
    cap_b = mb.add_vertex(b, axis, color)
    for s in range(sides):
        n = (s + 1) % sides
        mb.add_tri(cap_a, rings[0][n], rings[0][s])
        mb.add_tri(cap_b, rings[1][s], rings[1][n])
    np = mb.build(name)
    np.reparentTo(parent)
    return np


def make_sphere(radius=1.0, segs=12, rings=8, color=(1, 1, 1), scale=(1, 1, 1),
                name="sphere", shade_bottom=None):
    """Smooth-shaded UV sphere with optional vertical colour gradient."""
    mb = MeshBuilder()
    sx, sy, sz = scale
    grid = []
    for r in range(rings + 1):
        theta = math.pi * r / rings
        row = []
        for s in range(segs + 1):
            phi = 2 * math.pi * s / segs
            x = math.sin(theta) * math.cos(phi)
            y = math.sin(theta) * math.sin(phi)
            z = math.cos(theta)
            normal = Vec3(x, y, z)
            col = color
            if shade_bottom is not None:
                t = (z + 1) * 0.5
                col = tuple(color[i] * (0.45 + 0.55 * t) + shade_bottom[i] * (1 - t) * 0.35
                            for i in range(3))
            row.append(mb.add_vertex((x * radius * sx, y * radius * sy, z * radius * sz),
                                     (normal.x / max(sx, 1e-6), normal.y / max(sy, 1e-6),
                                      normal.z / max(sz, 1e-6)), col))
        grid.append(row)
    for r in range(rings):
        for s in range(segs):
            a = grid[r][s]
            b = grid[r + 1][s]
            c = grid[r + 1][s + 1]
            d = grid[r][s + 1]
            mb.add_quad(a, b, c, d)
    return mb.build(name)


# ==========================================================================
# textures
# ==========================================================================
_TEXTURE_CACHE = {}


_TEX_DIR_REGISTERED = False


def _texture_usable(candidate):
    """True when a loaded texture actually holds an image.

    ``Texture.isError()`` does not exist in every Panda build, so validity is
    judged by the image size instead - a failed load yields a 0x0 texture.
    """
    if candidate is None:
        return False
    try:
        return candidate.getXSize() > 0 and candidate.getYSize() > 0
    except Exception:
        return False


def tex(name, wrap=True, mip=True):
    key = (name, wrap, mip)
    if key in _TEXTURE_CACHE:
        return _TEXTURE_CACHE[key]
    from panda3d.core import Filename, Texture, TexturePool, getModelPath
    texture = None
    path = os.path.join(settings.TEX_DIR, name)
    if os.path.exists(path):
        probe = Texture(name=name)
        if probe.read(Filename.fromOsSpecific(path)):
            texture = probe
    if texture is None:
        # Packaged build: the artwork lives inside the app bundle, where the
        # host path in settings.TEX_DIR does not exist.  Publishing the folder
        # on Panda's model path and asking for the bare filename is what makes
        # the bundled fonts load, so textures resolve the same way.  This must
        # not be gated on os.path.exists(), always false for bundled files.
        global _TEX_DIR_REGISTERED
        if not _TEX_DIR_REGISTERED:
            _TEX_DIR_REGISTERED = True
            try:
                getModelPath().appendDirectory(
                    Filename.fromOsSpecific(settings.TEX_DIR))
            except Exception:
                pass
        rel_dir = settings.TEX_DIR.lstrip("/")
        base_dir = os.path.basename(settings.TEX_DIR)
        # The bundle stores textures at assets/assets/<dir>/<name> while the
        # engine's asset mount exposes them at <dir>/<name>; both spellings and
        # the android_asset aliases are tried, because a single miss used to
        # leave the whole menu tank without its caustics layer.
        for candidate in (name,
                          base_dir + "/" + name,
                          rel_dir + "/" + name,
                          "assets/" + rel_dir + "/" + name,
                          "/assets/" + rel_dir + "/" + name,
                          "/android_asset/" + rel_dir + "/" + name,
                          "/android_asset/assets/" + rel_dir + "/" + name,
                          "assets/assets/" + rel_dir + "/" + name,
                          "/assets/assets/" + rel_dir + "/" + name,
                          "assets/" + base_dir + "/" + name,
                          "assets/assets/" + base_dir + "/" + name,
                          "assets/assets/" + name,
                          "assets/" + name):
            try:
                probe = TexturePool.loadTexture(candidate)
            except Exception:
                probe = None
            if _texture_usable(probe):
                texture = probe
                print("[AQUA-MOBILE] tex %s -> %s" % (name, candidate),
                      flush=True)
                break
        if texture is None:
            print("[AQUA-MOBILE] tex %s MISSING (tried %d paths)" % (
                name, len(candidates) if 'candidates' in dir() else 0),
                flush=True)
    if texture is not None:
        if wrap:
            texture.setWrapU(texture.WMRepeat)
            texture.setWrapV(texture.WMRepeat)
        texture.setMinfilter(texture.FTLinearMipmapLinear if mip else texture.FTLinear)
        texture.setMagfilter(texture.FTLinear)
        texture.setAnisotropicDegree(4)
    _TEXTURE_CACHE[key] = texture
    return texture


_fonts = {}

# Glyph rasterisation density per font kind (Panda's default is 40).  The
# title face carries the big intro wordmark and menu headers, so it gets a
# near-1:1 bitmap at 100 px; the body faces stay at the default because they
# are only ever drawn at 11-22 px.
_PIXELS_PER_UNIT = {"title": 84, "body": 40, "regular": 40}

# The design layout is authored for a 720 px tall window, so every design
# pixel is win_h/720 screen pixels.  The title face therefore scales its
# raster density with the window: at 1080p the 100 px wordmark is 150 screen
# px, and 84 ppu would magnify again.  Capped at 168 ppu so a 4K window still
# fits its whole ASCII set in one 2048 page instead of evicting glyphs.
_TITLE_PPU_MAX = 168


def _pixels_per_unit(kind):
    base = _PIXELS_PER_UNIT.get(kind, 40)
    if kind != "title":
        return base
    try:
        from direct.showbase import ShowBaseGlobal
        height = float(ShowBaseGlobal.base.win.getYSize())
    except Exception:
        return base
    if height <= 0:
        return base
    return int(min(base * (height / 720.0), _TITLE_PPU_MAX))


def font(kind="body"):
    if kind in _fonts:
        return _fonts[kind]
    path = {"title": settings.FONT_TITLE, "body": settings.FONT_BODY,
            "regular": settings.FONT_BODY_REGULAR}.get(kind, settings.FONT_BODY)
    from panda3d.core import Filename, FontPool, getModelPath
    f = None
    name = os.path.basename(path)
    try:
        getModelPath().appendDirectory(Filename.fromOsSpecific(settings.FONT_DIR))
        f = FontPool.loadFont(name)
        if f is not None and not f.isValid():
            f = None
    except Exception:
        f = None
    if f is None:
        # Packaged Android build: the assets live in Panda3D's virtual file
        # system, so the host OS path in settings.FONT_DIR does not exist and
        # every label dropped to Panda's default face. The bundle searches
        # $MAIN_DIR/assets, so the same files resolve by relative path.
        for candidate in ("fonts/" + name, "assets/fonts/" + name,
                          "/assets/fonts/" + name):
            try:
                probe = FontPool.loadFont(candidate)
            except Exception:
                probe = None
            if probe is not None and probe.isValid():
                f = probe
                break
    _fonts[kind] = f
    if f is not None:
        # DynamicTextFont packs every glyph of every TextNode that shares it
        # into one texture page.  The 256x256 default fills up after a handful
        # of labelled widgets and Panda starts evicting glyphs, which makes
        # existing labels render with the wrong letters.  A single large page
        # holds the whole ASCII set of all three fonts with room to spare.
        # Glyph sharpness.  Panda's default is 40 px per unit, so the 100 px
        # intro wordmark is drawn from 40 px glyphs blown up 2.5x - that is
        # exactly the blur the logo used to have.  The title face tracks the
        # window size so it stays near 1:1 at 720p, 1080p and 4K alike; body
        # text is 11-22 px and was already oversampled at 40.
        ppu = _pixels_per_unit(kind)
        try:
            f.setPixelsPerUnit(ppu)
        except Exception:
            pass
        try:
            # A denser face needs a bigger glyph page or Panda starts
            # evicting glyphs and labels render with the wrong letters.
            f.setPageSize((2048, 2048) if ppu > 84 else (1024, 1024))
        except Exception:
            pass
    return f


def sprite(parent, texture, size, color=(1, 1, 1, 1), additive=True, name="sprite"):
    cm = CardMaker(name)
    cm.setFrame(-size * 0.5, size * 0.5, -size * 0.5, size * 0.5)
    np = parent.attachNewNode(cm.generate())
    np.setTexture(tex(texture, wrap=False, mip=False))
    np.setColor(color)
    np.setTransparency(TransparencyAttrib.MAlpha)
    np.setLightOff()
    np.setDepthWrite(False)
    if additive:
        np.setBin("fixed", 60)
        np.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd,
                                         ColorBlendAttrib.OIncomingAlpha,
                                         ColorBlendAttrib.OOne))
    np.setBillboardPointEye()
    return np


def speck_mesh(parent, quads, texture, color=(0.80, 0.95, 1.0, 0.35), name="specks",
               additive=True, seed=0):
    """One batched quad mesh for water specks / plankton.

    ``quads`` is a list of ``(cx, cy, cz, half_size)`` at tank scale, all
    facing +Y like the glass, so the whole layer costs exactly one draw call
    instead of one card each.  ``seed`` jitters per-speek alpha and warmth so
    the layers read as a population, not a pattern.
    """
    rng = random.Random(seed * 77 + 5)
    fmt = GeomVertexFormat.getV3c4t2()
    data = GeomVertexData(name, fmt, Geom.UHStatic)
    data.setNumRows(len(quads) * 4)
    vwriter = GeomVertexWriter(data, "vertex")
    cwriter = GeomVertexWriter(data, "color")
    twriter = GeomVertexWriter(data, "texcoord")
    for i, (cx, cy, cz, s) in enumerate(quads):
        alpha = color[3] * rng.uniform(0.4, 1.15)
        warm = rng.uniform(0.9, 1.0)
        cols = (color[0] * warm + 0.06, color[1], color[2] + (1.0 - warm) * 0.5, max(0.0, min(1.0, alpha)))
        uvs = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
        corners = ((cx - s, cy, cz - s), (cx + s, cy, cz - s),
                   (cx + s, cy, cz + s), (cx - s, cy, cz + s))
        for uvc, corner in zip(uvs, corners):
            vwriter.addData3f(*corner)
            cwriter.addData4f(*cols)
            twriter.addData2f(*uvc)
    prim = GeomTriangles(Geom.UHStatic)
    for q in range(len(quads)):
        b = q * 4
        prim.addVertices(b, b + 1, b + 2)
        prim.addVertices(b, b + 2, b + 3)
        prim.closePrimitive()
    geom = Geom(data)
    geom.addPrimitive(prim)
    node = GeomNode(name)
    node.addGeom(geom)
    np = NodePath(node)
    np.reparentTo(parent)
    if texture is not None:
        np.setTexture(tex(texture))
    np.setColor(1, 1, 1, 1)
    np.setTransparency(TransparencyAttrib.MAlpha)
    np.setLightOff()
    np.setDepthWrite(False)
    np.setTwoSided(True)
    if additive:
        np.setBin("fixed", 60)
        np.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd,
                                           ColorBlendAttrib.OIncomingAlpha,
                                           ColorBlendAttrib.OOne))
    return np


def gradient_panel(parent, width, height, pos, hpr, top, bottom, name="panel",
                   rows=8, additive=False, fade_x=0.0):
    """Vertical gradient quad built from vertices (no texture, no UV issues).

    ``fade_x`` adds a middle column and fades the two side columns to zero
    alpha, so a wide additive card (a sun shaft) dissolves into the water
    instead of ending on a hard vertical edge that reads as a glued-on panel.
    Zero keeps the original two-column quad.
    """
    mb = MeshBuilder()
    if fade_x > 0.0:
        xs = (-width * 0.5, 0.0, width * 0.5)
        weights = (0.0, 1.0, 0.0)
    else:
        xs = (-width * 0.5, width * 0.5)
        weights = (1.0, 1.0)
    grid = []
    for r in range(rows + 1):
        v = r / float(rows)
        col = tuple(bottom[i] + (top[i] - bottom[i]) * v for i in range(4))
        y = -height * 0.5 + v * height
        row = []
        for x, weight in zip(xs, weights):
            row.append(mb.add_vertex((x, y, 0), (0, 0, 1),
                                     (col[0], col[1], col[2], col[3] * weight)))
        grid.append(row)
    for r in range(rows):
        for c in range(len(xs) - 1):
            mb.add_quad(grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c])
    np = mb.build(name)
    np.reparentTo(parent)
    np.setPosHpr(*pos, *hpr)
    np.setLightOff()
    np.setTransparency(TransparencyAttrib.MAlpha)
    if additive:
        np.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd,
                                          ColorBlendAttrib.OIncomingAlpha,
                                          ColorBlendAttrib.OOne))
        np.setDepthWrite(False)
        np.setBin("fixed", 5)
    return np


def make_text(text, size=0.7, color=(1, 1, 1, 1), kind="body", shadow=True, name="text"):
    tn = TextNode(name)
    tn.setText(text)
    loaded = font(kind)
    if loaded is not None:
        tn.setFont(loaded)
    tn.setAlign(TextNode.ACenter)
    tn.setTextColor(Vec4(*color))
    tn.setShadow(0.045, 0.045)
    tn.setShadowColor(0, 0, 0, 0.8 if shadow else 0)
    np = NodePath(tn)
    np.setScale(size)
    np.setTransparency(TransparencyAttrib.MAlpha)
    np.setLightOff()
    np.setDepthWrite(False)
    np.setBin("fixed", 65)
    np.setBillboardPointEye()
    return np


def card(parent, w, h, texture=None, color=(1, 1, 1, 1), name="card",
         pos=(0, 0, 0), hpr=(0, 0, 0), additive=False, uv_repeat=None, lit=False):
    cm = CardMaker(name)
    cm.setFrame(-w * 0.5, w * 0.5, -h * 0.5, h * 0.5)
    np = parent.attachNewNode(cm.generate())
    np.setPosHpr(*pos, *hpr)
    if texture:
        texture = tex(texture, wrap=bool(uv_repeat))
        # A missing artwork file must not take the whole aquarium down with
        # it: the card still reads as a coloured quad.
        if texture is not None:
            np.setTexture(texture)
        if uv_repeat:
            np.setTexScale(TextureStage.getDefault(), uv_repeat[0], uv_repeat[1])
    np.setColor(color)
    np.setTransparency(TransparencyAttrib.MAlpha)
    np.setTwoSided(True)
    if not lit:
        np.setLightOff()
    if additive:
        np.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd,
                                         ColorBlendAttrib.OIncomingAlpha,
                                         ColorBlendAttrib.OOne))
        np.setDepthWrite(False)
        np.setBin("fixed", 40)
    return np


# ==========================================================================
# fish
# ==========================================================================
def _body_profile(t, spec):
    """Radius scale along the body, 0 at nose .. 1 at tail."""
    base = math.sin(math.pi * min(1.0, max(0.0, t))) ** 0.62
    if spec.get("big_fins"):
        base *= 1.04
    return base


def _mix(c1, c2, k):
    return tuple(c1[i] * (1 - k) + c2[i] * k for i in range(3))


def _pattern_color(spec, t, angle, ring, seg):
    """Per-vertex body colour, painting stripes/bands/spots into the mesh."""
    body = tuple(spec["body"])
    belly = tuple(spec["belly"])
    pattern = tuple(spec["pattern_color"])
    up = math.sin(angle)          # +1 top, -1 bottom
    col = _mix(body, belly, max(0.0, -up) * 0.55)
    kind = spec.get("pattern", "none")
    if kind == "stripe":
        # bright lateral stripe running nose to tail
        if abs(up) < 0.30 and 0.10 < t < 0.92:
            col = _mix(col, pattern, 0.85)
    elif kind == "bands":
        band = int(t * 5.0)
        if band % 2 == 0 and 0.06 < t < 0.95:
            col = _mix(col, pattern, 0.75)
    elif kind == "spots":
        h = (ring * 37 + seg * 17 + (ring * seg) % 7) % 11
        if h < 3:
            col = _mix(col, pattern, 0.8)
    elif kind == "patches":
        h = (ring * 13 + (seg * 5) % 3) % 9
        if h < 3:
            col = _mix(col, pattern, 0.9)
    # dark back, light belly for readable silhouettes
    col = _mix(col, (0.05, 0.10, 0.16), max(0.0, up) * 0.10)
    return (col[0], col[1], col[2], 1.0)


# Rings x segments per FISH DETAIL level.  LOD is vertex-only: every detail
# level still draws the same two geoms, so the preset never changes batching.
_FISH_LOD = {0: (8, 10), 1: (10, 13), 2: (11, 14), 3: (12, 16)}

# Fin edges fade toward this pale water tint, which reads as a thin membrane
# without moving the whole fish into the transparency pass.
_FIN_TIP = (0.55, 0.74, 0.80)


def _add_sphere(mb, center, radius, segs, rings, color):
    """Append a smooth UV sphere to an existing MeshBuilder."""
    cx, cy, cz = center
    grid = []
    for r in range(rings + 1):
        theta = math.pi * r / rings
        row = []
        for s in range(segs + 1):
            phi = 2 * math.pi * s / segs
            nx = math.sin(theta) * math.cos(phi)
            ny = math.sin(theta) * math.sin(phi)
            nz = math.cos(theta)
            row.append(mb.add_vertex(
                (cx + nx * radius, cy + ny * radius, cz + nz * radius),
                (nx, ny, nz), color))
        grid.append(row)
    for r in range(rings):
        for s in range(segs):
            mb.add_quad(grid[r][s], grid[r + 1][s], grid[r + 1][s + 1], grid[r][s + 1])


def _add_flat_tri(mb, p0, p1, p2, color):
    """Append one flat-shaded triangle to an existing MeshBuilder."""
    a, b, c = Vec3(*p0), Vec3(*p1), Vec3(*p2)
    normal = (b - a).cross(c - a)
    if normal.length() > 1e-8:
        normal.normalize()
    else:
        normal = Vec3(0, 0, 1)
    mb.add_tri(mb.add_vertex(p0, normal, color),
               mb.add_vertex(p1, normal, color),
               mb.add_vertex(p2, normal, color))


def _add_fin(mb, points, color, tip_color=None, fade=0.55):
    """Append a double-sided fin fan; outer points fade toward `tip_color`."""
    center = Vec3(*points[0])
    maxd = 1e-5
    for p in points[1:]:
        maxd = max(maxd, (Vec3(*p) - center).length())

    def tint(p):
        if tip_color is None:
            return color
        k = min(1.0, (Vec3(*p) - center).length() / maxd) * fade
        return (color[0] * (1 - k) + tip_color[0] * k,
                color[1] * (1 - k) + tip_color[1] * k,
                color[2] * (1 - k) + tip_color[2] * k, 1.0)

    for i in range(1, len(points) - 1):
        a = Vec3(*points[i])
        b = Vec3(*points[i + 1])
        normal = (a - center).cross(b - center)
        if normal.length() > 1e-8:
            normal.normalize()
        else:
            normal = Vec3(1, 0, 0)
        ia = mb.add_vertex(points[0], normal, color)
        ib = mb.add_vertex(points[i], normal, tint(points[i]))
        ic = mb.add_vertex(points[i + 1], normal, tint(points[i + 1]))
        mb.add_tri(ia, ib, ic)


def _add_fish_body(mb, spec):
    detail = int(spec.get("_detail", 1))
    rings, segs = _FISH_LOD.get(detail, _FISH_LOD[1])
    length = spec["length"]
    height = spec["height"]
    width = spec["width"]
    grid = []
    for r in range(rings + 1):
        t = r / float(rings)
        y = length * 0.5 - t * length
        rad = _body_profile(t, spec)
        rx = max(0.012, rad * width * 0.5)
        rz = max(0.012, rad * height * 0.5)
        # tail stock is thinner, head is rounder
        belly = -height * 0.06 * (1.0 - t) * (0.5 + 0.5 * math.sin(math.pi * t))
        row = []
        for s in range(segs + 1):
            ang = 2 * math.pi * s / segs
            x = math.cos(ang) * rx
            z = math.sin(ang) * rz + belly
            # analytic-ish normal from the elliptical cross-section
            nrm = Vec3(math.cos(ang) / max(rx, 1e-4), 0.0, math.sin(ang) / max(rz, 1e-4))
            nrm.normalize()
            col = _pattern_color(spec, t, ang, r, s)
            row.append(mb.add_vertex((x, y, z), nrm, col))
        grid.append(row)
    for r in range(rings):
        for s in range(segs):
            mb.add_quad(grid[r][s], grid[r + 1][s], grid[r + 1][s + 1], grid[r][s + 1])
    # nose cap
    nose = mb.add_vertex((0, length * 0.5 + height * 0.06, 0), Vec3(0, 1, 0),
                         tuple(spec["body"]) + (1.0,))
    for s in range(segs):
        mb.add_tri(nose, grid[0][s], grid[0][s + 1])


def _build_fish_model(spec, glow=True):
    """Builds the mesh for one species.  Called through build_fish(), which
    caches the result so spawning a fish is a copy instead of a rebuild.

    One fish is **two geoms**: the body (body, all fins, eyes, spikes and
    teeth merged into a single vertex-coloured mesh) and the tail, which keeps
    its own node so it can sweep.  Before this merge a typical fish carried
    twelve separate geoms (and a puffer thirty), which is what made gameplay
    draw-call bound.  Eye catchlights are baked into the body mesh too.
    """
    root = NodePath(PandaNode("fish_" + str(spec["id"])))
    length = spec["length"]
    height = spec["height"]
    width = spec["width"]
    detail = int(spec.get("_detail", 1))
    fs = max(0.6, min(1.4, float(spec.get("fin_scale", 1.0))))
    fin_color = tuple(spec["fin"]) + (1.0,)
    fin_tip = tuple(_mix(spec["fin"], _FIN_TIP, 0.45)) + (1.0,)
    mb = MeshBuilder()

    # ---- body
    _add_fish_body(mb, spec)

    # ---- dorsal fin (two layers give it a little thickness)
    if spec.get("dorsal", 0) > 0.02:
        d = spec["dorsal"] * height * 1.5
        y0 = length * 0.18
        y1 = -length * 0.28
        top_z = height * 0.48
        dorsal = [
            (0, y0, top_z * 0.85),
            (0, y0 - length * 0.18, top_z + d),
            (0, y1, top_z + d * 0.65),
            (0, y1 - length * 0.10, top_z * 0.75),
            (0, y1, top_z * 0.6),
        ]
        _add_fin(mb, dorsal, fin_color, fin_tip)
        _add_fin(mb, [(width * 0.12, y, z) for (_x, y, z) in dorsal],
                 fin_color, fin_tip)

    # ---- anal fin
    _add_fin(mb, [
        (0, -length * 0.10, -height * 0.42),
        (0, -length * 0.30, -height * (0.55 + spec.get("dorsal", 0.2) * 0.5)),
        (0, -length * 0.42, -height * 0.30),
    ], fin_color, fin_tip)

    # ---- pectoral fins (baked at their rest spread; the tail sweep, body
    #      bob and roll carry the motion now that all fins share one geom)
    for sign in (-1, 1):
        _add_fin(mb, [
            (sign * width * 0.42, length * 0.10, -height * 0.05),
            (sign * (width * 0.42 + length * 0.28 * fs), -length * 0.16, height * 0.05),
            (sign * width * 0.40, -length * 0.10, -height * 0.26),
        ], fin_color, fin_tip)

    # ---- eyes, with a baked catchlight above MEDIUM detail
    eye_r = max(0.055, height * 0.105)
    eye_y = length * 0.33
    eye_z = height * 0.14
    eye_x = width * 0.30
    if detail >= 2:
        white_segs, white_rings, pupil_segs, pupil_rings = 8, 6, 6, 5
    elif detail >= 1:
        white_segs, white_rings, pupil_segs, pupil_rings = 7, 5, 5, 4
    else:
        white_segs, white_rings, pupil_segs, pupil_rings = 6, 4, 4, 3
    for sign in (-1, 1):
        _add_sphere(mb, (sign * eye_x, eye_y, eye_z), eye_r,
                    white_segs, white_rings, (0.97, 0.98, 1.0, 1.0))
        _add_sphere(mb, (sign * (eye_x + eye_r * 0.55),
                         eye_y + eye_r * 0.10, eye_z), eye_r * 0.55,
                    pupil_segs, pupil_rings, (0.03, 0.04, 0.06, 1.0))
        if detail >= 1:
            _add_sphere(mb, (sign * (eye_x + eye_r * 0.70),
                             eye_y + eye_r * 0.34, eye_z + eye_r * 0.30),
                        eye_r * 0.17, 5, 3, (1.0, 1.0, 1.0, 1.0))

    # ---- puffer spikes (16 tiny triangles, baked into the body geom)
    if spec.get("spikes"):
        rng = random.Random(hash(spec["id"]) & 0xFFFF)
        spike_col = tuple(spec["pattern_color"]) + (1.0,)
        for _ in range(16):
            t = rng.uniform(0.15, 0.85)
            ang = rng.uniform(0, 2 * math.pi)
            rad = _body_profile(t, spec)
            base = Vec3(math.cos(ang) * rad * width * 0.5,
                        length * 0.5 - t * length,
                        math.sin(ang) * rad * height * 0.5)
            nrm = Vec3(math.cos(ang), 0, math.sin(ang))
            tip = base + nrm * height * 0.16
            _add_flat_tri(mb, base, base + Vec3(0, 0.06, 0), tip, spike_col)
            _add_flat_tri(mb, base + Vec3(0, 0.06, 0), base + Vec3(0, 0, 0.05),
                          tip, spike_col)

    # ---- dragonfish teeth
    if spec.get("teeth"):
        for i in range(4):
            x = -0.12 + i * 0.08
            _add_flat_tri(mb, (x, length * 0.48, -height * 0.06),
                          (x + 0.035, length * 0.48, -height * 0.06),
                          (x + 0.017, length * 0.46, -height * 0.20),
                          (1, 1, 1, 1))

    body = mb.build("fish_body")
    body.reparentTo(root)

    # ---- tail (its own single geom so it can wag)
    tail = root.attachNewNode("tail")
    tail.setPos(0, -length * 0.5, 0)
    tail_len = spec["tail"] * length * 0.75 * fs
    tail_h = height * 0.85
    tail_mb = MeshBuilder()
    _add_fin(tail_mb, [
        (0, 0.02, 0),
        (0, -tail_len * 0.82, tail_h * 0.62),
        (0, -tail_len, tail_h),
        (0, -tail_len * 0.55, 0.02),
        (0, -tail_len, -tail_h),
        (0, -tail_len * 0.82, -tail_h * 0.62),
    ], fin_color, fin_tip)
    tail_mesh = tail_mb.build("tail_fin")
    tail_mesh.reparentTo(tail)

    # ---- glow sprite for legendaries
    if glow and spec.get("glow"):
        g = spec["glow"]
        halo = sprite(root, "glow.png", spec.get("glow_scale", 2.0) * length * 0.75,
                      (g[0], g[1], g[2], 0.42))
        halo.setPos(0, 0, 0)
        halo.setBin("fixed", 30)
        for i in range(3):
            ang = i * 2 * math.pi / 3
            spark = sprite(root, "sparkle.png", 0.55, (1, 1, 1, 0.9))
            spark.setPos(math.cos(ang) * length * 0.5, math.sin(ang) * 0.28,
                         math.sin(ang * 1.7) * height * 0.9)
            spark.setBin("fixed", 66)

    return root


_FISH_CACHE = {}


def build_fish(spec, scale=1.0, glow=True):
    """Full fish model: one merged body geom + one tail geom (+ legendary glow).

    Geometry is built once per species/detail combination and then copied; the
    old code rebuilt the whole mesh for every fish, which cost ~18 ms per spawn
    and showed up as a hitch every couple of seconds during a match.  Copies
    share the Geoms, so they are cheap and still animate independently.
    """
    key = (spec.get("id", "?"), int(spec.get("_detail", 1)), bool(glow))
    template = _FISH_CACHE.get(key)
    if template is None:
        template = _build_fish_model(spec, glow)
        _FISH_CACHE[key] = template
    node = NodePath(template.node().copySubgraph())
    node.setScale(scale)
    return node


# ==========================================================================
# crab (player avatar)
# ==========================================================================
def build_crab(colors, name="crab", label=None):
    root = NodePath(PandaNode(name))
    body = root.attachNewNode("body")

    shell_color = tuple(colors["main"])
    dark = tuple(colors["dark"])
    light = tuple(colors["light"])

    shell = make_sphere(1.0, 18, 12, shell_color, scale=(0.95, 0.70, 0.42),
                        shade_bottom=dark)
    shell.reparentTo(body)
    shell.setPos(0, 0, 0)

    top = make_sphere(0.42, 12, 8, light, scale=(1.0, 0.8, 0.55))
    top.reparentTo(body)
    top.setPos(0, -0.02, 0.24)

    # mouth plate
    add_box(body, (0, 0.36, -0.10), (0.34, 0.18, 0.10), dark)

    # eye stalks
    for sign in (-1, 1):
        base = (sign * 0.22, 0.34, 0.20)
        tip = (sign * 0.28, 0.40, 0.52)
        add_cylinder(body, base, tip, 0.045, dark, 6)
        eyeball = make_sphere(0.105, 10, 8, (0.98, 0.99, 1.0))
        eyeball.reparentTo(body)
        eyeball.setPos(sign * 0.29, 0.42, 0.56)
        pupil = make_sphere(0.055, 8, 6, (0.02, 0.03, 0.05))
        pupil.reparentTo(body)
        pupil.setPos(sign * 0.29, 0.50, 0.58)

    # legs: two-segment paddles
    legs = []
    for side in (-1, 1):
        for i in range(4):
            hip = body.attachNewNode("leg_%d_%d" % (side, i))
            hip.setPos(side * 0.55, 0.20 - i * 0.20, -0.16)
            hip.setHpr(side * (25 + i * 8), 0, 0)
            seg_color = dark if i % 2 else shell_color
            add_cylinder(hip, (0, 0, 0), (side * 0.42, -0.12, -0.20), 0.055, seg_color, 6)
            knee = hip.attachNewNode("knee")
            knee.setPos(side * 0.42, -0.12, -0.20)
            add_cylinder(knee, (0, 0, 0), (side * 0.30, -0.10, -0.22), 0.045, seg_color, 6)
            legs.append((hip, side, i))

    # claws
    claws = []
    for side in (-1, 1):
        arm = body.attachNewNode("arm_%d" % side)
        arm.setPos(side * 0.62, 0.36, -0.02)
        arm.setHpr(side * -18, 0, 0)
        add_cylinder(arm, (0, 0, 0), (side * 0.34, 0.16, 0.16), 0.075, shell_color, 7)
        claw = arm.attachNewNode("claw")
        claw.setPos(side * 0.34, 0.16, 0.16)
        add_box(claw, (side * 0.12, 0.10, 0.02), (0.30, 0.34, 0.16), shell_color)
        jaw = add_box(claw, (side * 0.12, 0.16, -0.10), (0.24, 0.30, 0.07), light)
        claws.append((claw, jaw, side))

    label = make_text(label or colors["short"], size=0.62,
                      color=colors["main"] + (1.0,))
    label.reparentTo(root)
    label.setPos(0, 0, 1.35)
    label.setBillboardPointEye()

    root.setPythonTag("legs", legs)
    root.setPythonTag("claws", claws)
    root.setPythonTag("body", body)
    root.setPythonTag("label", label)
    return root


def animate_crab(root, dt, moving, snap, bob_phase):
    legs = root.getPythonTag("legs")
    claws = root.getPythonTag("claws")
    body = root.getPythonTag("body")
    label = root.getPythonTag("label")
    amp = 1.0 if moving else 0.35
    for hip, side, i in legs:
        phase = bob_phase * (9.0 if moving else 3.0) + i * 0.9 + (0.0 if side < 0 else 0.5)
        hip.setHpr(side * (25 + i * 8), 12 * amp * math.sin(phase), 0)
    for claw, jaw, side in claws:
        swing = 8 * math.sin(bob_phase * 3.0 + (0 if side < 0 else 1.4))
        claw.setHpr(0, swing, 0)
        jaw.setR(-18 if snap else 0)
    if body is not None:
        body.setZ(0.05 * math.sin(bob_phase * 2.0))
        body.setR(3.0 * math.sin(bob_phase * 1.3) * (1.0 if moving else 0.5))
    if label is not None:
        label.setZ(1.35 + 0.04 * math.sin(bob_phase * 2.0))
