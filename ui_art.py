"""Procedurally generated UI artwork: rounded panels, buttons, fish icons.

Textures are rendered once with PNMImage and cached on disk in
assets/generated so later launches are instant.  Keeping the UI art in code
means the whole game ships with a single consistent, original visual style.
"""

import math
import os
import zlib

from panda3d.core import Filename, PNMImage, Texture

import settings

CACHE_DIR = settings.CACHE_DIR
_memory = {}
# Decoded textures, keyed by file.  _memory caches by artwork parameters,
# which is not enough for the startup loader: the loader has filenames, not
# parameters, so it needs its own table to avoid decoding a file twice.
_files = {}
# Every file decoded this run, in first-use order.  Written to
# PREWARM_FILE so the next boot knows what the menus will ask for.
_used = []
PREWARM_FILE = os.path.join(CACHE_DIR, "prewarm.txt")


def _stable_hash(key, mod=100000):
    """Process-independent hash so cache filenames are stable between runs."""
    return zlib.crc32(repr(key).encode("utf-8")) % mod


def _ensure_dir():
    """Create the cache folder; False when the install is read-only."""
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        return True
    except Exception:
        return False


def _sdf_round_rect(px, py, w, h, r):
    qx = abs(px - w * 0.5) - (w * 0.5 - r)
    qy = abs(py - h * 0.5) - (h * 0.5 - r)
    ox = max(qx, 0.0)
    oy = max(qy, 0.0)
    return math.sqrt(ox * ox + oy * oy) + min(max(qx, qy), 0.0) - r


def rounded_texture(w, h, radius=16, top=(0.04, 0.17, 0.26), bottom=(0.02, 0.10, 0.16),
                    alpha=0.92, border=(0.30, 0.78, 0.95), border_alpha=0.55,
                    sheen=True, bands=None, inner_highlight=None,
                    inner_highlight_alpha=0.0, streak=0.0, inner_shadow=0.0,
                    inner_rim=None, inner_rim_alpha=0.0, alpha_bottom=None):
    """A rounded panel with a vertical gradient, a soft outline and optional
    baked-in depth cues.

    Everything is rendered into the *single* frame texture, so a panel can
    have group bands, a glass reflection, a bright top rim and a dark bottom
    edge without spending extra draw calls.  All extra arguments default to
    the original appearance.
    """
    w = max(4, int(round(w)))
    h = max(4, int(round(h)))
    radius = max(2, min(int(radius), min(w, h) // 2))
    # Only include the new options in the cache key when they are used, so
    # existing artwork keeps its old cache files and still loads instantly.
    extras = []
    if bands:
        norm = tuple((round(float(b0), 4), round(float(b1), 4),
                      tuple(round(float(c), 3) for c in col[:3]), round(float(ba), 3))
                     for b0, b1, col, ba in bands)
        extras.append(("bands", norm))
    if inner_highlight is not None and inner_highlight_alpha:
        extras.append(("hi", tuple(round(float(c), 3) for c in inner_highlight[:3]),
                       round(float(inner_highlight_alpha), 3)))
    if inner_shadow:
        extras.append(("sh", round(float(inner_shadow), 3)))
    if streak:
        extras.append(("st", round(float(streak), 3)))
    if inner_rim is not None and inner_rim_alpha:
        extras.append(("ir", tuple(round(float(c), 3) for c in inner_rim[:3]),
                       round(float(inner_rim_alpha), 3)))
    if alpha_bottom is not None and abs(alpha_bottom - alpha) > 1e-6:
        extras.append(("ab", round(float(alpha_bottom), 3)))
    key = ("panel", w, h, radius, tuple(round(c, 3) for c in top),
           tuple(round(c, 3) for c in bottom), round(alpha, 3),
           tuple(round(c, 3) for c in border), round(border_alpha, 3), sheen) + tuple(extras)
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    name = "panel_%d_%d_%d_%d.png" % (w, h, radius, _stable_hash(key))
    path = os.path.join(CACHE_DIR, name)
    if os.path.exists(path):
        texture = _load(path)
    else:
        img = PNMImage(w, h, 4)
        # Pre-resolve horizontal bands once per row instead of per pixel.
        band_rows = [None] * h
        for b0, b1, col, ba in (bands or ()):
            lo = int(round(b0 * (h - 1)))
            hi = int(round(b1 * (h - 1)))
            if lo > hi:
                lo, hi = hi, lo
            for yy in range(max(0, lo), min(h - 1, hi) + 1):
                band_rows[yy] = (col[0], col[1], col[2], ba)
        hi_col = tuple(inner_highlight[:3]) if inner_highlight is not None else (1.0, 1.0, 1.0)
        a_bottom = alpha if alpha_bottom is None else alpha_bottom
        for y in range(h):
            v = y / float(max(1, h - 1))
            row_alpha = a_bottom + (alpha - a_bottom) * v
            col = [bottom[i] + (top[i] - bottom[i]) * v for i in range(3)]
            if sheen:
                col = [c * (1.0 + 0.10 * math.exp(-((v - 0.92) ** 2) / 0.01)) for c in col]
            band = band_rows[y]
            if band is not None:
                ba = max(0.0, min(1.0, band[3]))
                col = [col[i] * (1.0 - ba) + band[i] * ba for i in range(3)]
            # A thin specular line just inside the top edge, and a dark
            # contact shadow just inside the bottom edge.
            edge_top = (h - 1) - y
            hi_row = 0.0
            if inner_highlight_alpha:
                hi_row = inner_highlight_alpha * math.exp(-((edge_top - 2.0) ** 2) / 3.2)
            sh_row = inner_shadow * math.exp(-((y - 1.5) ** 2) / 4.0) if inner_shadow else 0.0
            for x in range(w):
                d = _sdf_round_rect(x + 0.5, y + 0.5, w, h, radius)
                a = row_alpha * max(0.0, min(1.0, -d / 1.4))
                r, g, b = col
                if hi_row > 0.001:
                    r += (hi_col[0] - r) * hi_row
                    g += (hi_col[1] - g) * hi_row
                    b += (hi_col[2] - b) * hi_row
                if streak > 0.0:
                    # Wide diagonal reflection across the upper half.
                    t = (x / float(max(1, w - 1))) * 0.62 + (y / float(max(1, h - 1))) * 0.38
                    s = streak * math.exp(-((t - 0.74) ** 2) / 0.0045)
                    r += (1.0 - r) * s
                    g += (1.0 - g) * s
                    b += (1.0 - b) * s
                if sh_row > 0.001:
                    r *= (1.0 - sh_row)
                    g *= (1.0 - sh_row)
                    b *= (1.0 - sh_row)
                if -d < 2.0:
                    k = max(0.0, min(1.0, (2.0 + d) / 2.0))
                    r = r * (1 - k) + border[0] * k
                    g = g * (1 - k) + border[1] * k
                    b = b * (1 - k) + border[2] * k
                    a = max(a, row_alpha * border_alpha * max(0.0, min(1.0, (2.0 + d) / 1.6)))
                elif inner_rim_alpha and -d < 4.0:
                    # Thin bevelled line just inside the outer stroke.
                    k = inner_rim_alpha * max(0.0, 1.0 - abs((-d) - 2.9) / 1.3)
                    if k > 0.001:
                        r += ((inner_rim or (1, 1, 1))[0] - r) * k
                        g += ((inner_rim or (1, 1, 1))[1] - g) * k
                        b += ((inner_rim or (1, 1, 1))[2] - b) * k
                img.setXelA(x, y, min(1.0, r), min(1.0, g), min(1.0, b), max(0.0, min(1.0, a)))
        texture = _store(img, name)
    if texture is not None:
        texture.setMagfilter(Texture.FTLinear)
        texture.setMinfilter(Texture.FTLinear)
    _memory[key] = texture
    return texture


def _new_img(w, h):
    img = PNMImage(w, h, 4)
    img.alphaFill(0)
    return img


def _load(path):
    cached = _files.get(path)
    if cached is not None:
        return cached
    texture = Texture(name=os.path.basename(path))
    if not texture.read(Filename.fromOsSpecific(path)):
        return None
    texture.setMagfilter(Texture.FTLinear)
    texture.setMinfilter(Texture.FTLinear)
    _files[path] = texture
    if path not in _used:
        _used.append(path)
    return texture


# ------------------------------------------------------------------ prewarm
# A menu screen asks for 10-20 cached textures and each decode costs about
# 6 ms, so building a screen cold stalls for a sixth of a second.  The
# startup intro spreads those decodes over its loading phase instead: it
# reads this list (written at the end of the previous boot) and decodes one
# texture per frame.  By the time a screen is built its textures are already
# in _files, which drops the build to ~25 ms.
def record_prewarm_list():
    """Save the files this run decoded, so the next boot can prewarm them."""
    names = sorted({os.path.basename(path) for path in _used})
    if not names:
        return False
    try:
        old = None
        if os.path.exists(PREWARM_FILE):
            with open(PREWARM_FILE, "r", encoding="utf-8") as handle:
                old = [line.strip() for line in handle if line.strip()]
        if old == names:
            return False
        _ensure_dir()
        with open(PREWARM_FILE, "w", encoding="utf-8") as handle:
            handle.write("\n".join(names) + "\n")
        return True
    except Exception:
        return False


def prewarm_queue():
    """Cached texture paths worth decoding before the menus are built."""
    try:
        with open(PREWARM_FILE, "r", encoding="utf-8") as handle:
            names = [line.strip() for line in handle if line.strip()]
    except Exception:
        return []
    queue = []
    for name in names:
        path = os.path.join(CACHE_DIR, name)
        if path in _files or not os.path.exists(path):
            continue
        queue.append(path)
    return queue


def prewarm(path):
    """Decode one cached texture into _files (one per frame while loading)."""
    return _load(path)


def decode_cost(path):
    """Rough cost of ``prewarm(path)`` in milliseconds, from the PNG header.

    Measured on the reference machine over all 82 prewarmed textures: a
    decode costs about 4.5 ms of fixed overhead plus one millisecond per
    9000 pixels (a 32x32 icon 4.6 ms, a 512x282 scrim 12 ms, a 1240x456
    panel 71 ms).  The header carries the size in its first 24 bytes, so the
    startup loader can tell a panel from an icon without decoding either.
    It only has to be right enough to keep light jobs inside one frame; the
    measured cost of each job then replaces it for the rest of the run.
    """
    try:
        with open(path, "rb") as handle:
            head = handle.read(24)
        if len(head) == 24 and head[:8] == b"\x89PNG\r\n\x1a\n":
            w = int.from_bytes(head[16:20], "big")
            h = int.from_bytes(head[20:24], "big")
            if w > 0 and h > 0:
                return 4.5 + (w * h) / 9000.0
    except Exception:
        pass
    return 12.0


def _texture_from_image(img, name):
    """A texture built straight from the rendered image, no disk round trip."""
    texture = Texture(name=name)
    texture.load(img)
    texture.setMagfilter(Texture.FTLinear)
    texture.setMinfilter(Texture.FTLinear)
    return texture


def _store(img, name):
    """Cache the image on disk and load it back, or use it directly.

    A packaged build can live in a folder the OS will not let us write to (a
    signed .app inside /Applications, a Program Files install), and the menus
    still have to draw.  The only thing lost is the disk cache.
    """
    if _ensure_dir():
        path = os.path.join(CACHE_DIR, name)
        try:
            if img.write(Filename.fromOsSpecific(path)):
                texture = _load(path)
                if texture is not None:
                    return texture
        except Exception:
            pass
    return _texture_from_image(img, name)


def _write(img, name):
    return _store(img, name)


def _blend_px(img, x, y, color, alpha=1.0):
    w, h = img.getXSize(), img.getYSize()
    if 0 <= x < w and 0 <= y < h:
        old = img.getXelA(x, y)
        old = (old[0], old[1], old[2], old[3])
        a = alpha + old[3] * (1 - alpha)
        if a <= 0:
            return
        r = (color[0] * alpha + old[0] * old[3] * (1 - alpha)) / a
        g = (color[1] * alpha + old[1] * old[3] * (1 - alpha)) / a
        b = (color[2] * alpha + old[2] * old[3] * (1 - alpha)) / a
        img.setXelA(x, y, r, g, b, a)


def _downsample(img, factor):
    """Average factor x factor pixels into a smaller PNG-friendly image."""
    w, h = img.getXSize() // factor, img.getYSize() // factor
    out = PNMImage(w, h, 4)
    inv = 1.0 / (factor * factor)
    for y in range(h):
        for x in range(w):
            r = g = b = a = 0.0
            for dy in range(factor):
                for dx in range(factor):
                    px = img.getXelA(x * factor + dx, y * factor + dy)
                    r += px[0]
                    g += px[1]
                    b += px[2]
                    a += px[3]
            out.setXelA(x, y, r * inv, g * inv, b * inv, a * inv)
    return out


def _fill_ellipse(img, cx, cy, rx, ry, color, alpha=1.0, steps=None):
    if rx <= 0 or ry <= 0:
        return
    for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
        for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
            dx = (x - cx) / rx
            dy = (y - cy) / ry
            if dx * dx + dy * dy <= 1.0:
                _blend_px(img, x, y, color, alpha)


def _fill_tri(img, p0, p1, p2, color, alpha=1.0):
    minx = int(min(p0[0], p1[0], p2[0]))
    maxx = int(max(p0[0], p1[0], p2[0])) + 1
    miny = int(min(p0[1], p1[1], p2[1]))
    maxy = int(max(p0[1], p1[1], p2[1])) + 1

    def sign(a, b, c):
        return (a[0] - c[0]) * (b[1] - c[1]) - (b[0] - c[0]) * (a[1] - c[1])

    for y in range(miny, maxy + 1):
        for x in range(minx, maxx + 1):
            d1 = sign((x, y), p0, p1)
            d2 = sign((x, y), p1, p2)
            d3 = sign((x, y), p2, p0)
            neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
            pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
            if not (neg and pos):
                _blend_px(img, x, y, color, alpha)


def fish_icon(spec, w=192, h=128, silhouette=False):
    """A small side-on fish portrait built from the species' own colours."""
    palette = (spec.get("body"), spec.get("belly"), spec.get("fin"),
               spec.get("pattern"), spec.get("pattern_color"))
    key = ("icon", spec["id"], w, h, silhouette, palette)
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    # The palette hash is part of the filename, so recolouring a species
    # invalidates its old cached portrait instead of silently reusing it.
    tag = "sil" if silhouette else str(_stable_hash(palette, 999999))
    name = "fish_%s_%d_%d_%s.png" % (spec["id"], w, h, tag)
    path = os.path.join(CACHE_DIR, name)
    if os.path.exists(path):
        texture = _load(path)
        _memory[key] = texture
        return texture

    SS = 2
    img = _new_img(w * SS, h * SS)
    body = spec["body"] if not silhouette else (0.16, 0.24, 0.33)
    belly = spec["belly"] if not silhouette else (0.10, 0.16, 0.23)
    fin = spec["fin"] if not silhouette else (0.13, 0.20, 0.28)
    pattern = spec.get("pattern", "none")
    pcolor = spec.get("pattern_color", body) if not silhouette else (0.20, 0.30, 0.40)

    cx, cy = w * SS * 0.56, h * SS * 0.50
    rx, ry = w * SS * 0.26, h * SS * 0.29
    # tail
    _fill_tri(img, (cx - rx * 0.9, cy), (cx - rx * 2.0, cy + ry * 0.85),
              (cx - rx * 1.75, cy - ry * 0.8), fin)
    # dorsal + belly fins
    _fill_tri(img, (cx - rx * 0.3, cy + ry * 0.7), (cx + rx * 0.1, cy + ry * 1.5),
              (cx + rx * 0.5, cy + ry * 0.6), fin)
    _fill_tri(img, (cx - rx * 0.1, cy - ry * 0.7), (cx + rx * 0.2, cy - ry * 1.35),
              (cx + rx * 0.5, cy - ry * 0.65), fin)
    # body
    _fill_ellipse(img, cx, cy, rx, ry, body)
    _fill_ellipse(img, cx - rx * 0.05, cy - ry * 0.38, rx * 0.82, ry * 0.45, belly, 0.85)
    if pattern == "stripe":
        _fill_ellipse(img, cx, cy + ry * 0.05, rx * 0.92, ry * 0.16, pcolor, 0.9)
    elif pattern == "bands":
        for i in range(3):
            _fill_ellipse(img, cx - rx * 0.45 + i * rx * 0.45, cy, rx * 0.10, ry * 0.82,
                          pcolor, 0.85)
    elif pattern == "spots":
        rng = [(0.35, 0.25), (0.0, -0.1), (-0.3, 0.3), (0.15, 0.45), (-0.12, -0.4)]
        for dx, dy in rng:
            _fill_ellipse(img, cx + rx * dx, cy + ry * dy, rx * 0.09, ry * 0.10, pcolor, 0.9)
    elif pattern == "patches":
        _fill_ellipse(img, cx - rx * 0.35, cy + ry * 0.25, rx * 0.28, ry * 0.32, pcolor, 0.9)
        _fill_ellipse(img, cx + rx * 0.35, cy - ry * 0.15, rx * 0.22, ry * 0.26, pcolor, 0.9)
    if not silhouette:
        # eye
        _fill_ellipse(img, cx + rx * 0.62, cy + ry * 0.16, rx * 0.10, rx * 0.10,
                      (0.98, 0.99, 1.0))
        _fill_ellipse(img, cx + rx * 0.65, cy + ry * 0.15, rx * 0.055, rx * 0.055,
                      (0.02, 0.03, 0.05))
        # gill + highlight
        _fill_ellipse(img, cx + rx * 0.36, cy, rx * 0.035, ry * 0.38, (1, 1, 1), 0.20)
        _fill_ellipse(img, cx - rx * 0.1, cy + ry * 0.45, rx * 0.28, ry * 0.12,
                      (1, 1, 1), 0.22)
    img = _downsample(img, SS)
    texture = _write(img, name)
    _memory[key] = texture
    return texture


def coin_icon(size=96):
    key = ("coin", size)
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    path = os.path.join(CACHE_DIR, "coin_%d.png" % size)
    if not os.path.exists(path):
        img = _new_img(size, size)
        c = size * 0.5
        _fill_ellipse(img, c, c, size * 0.46, size * 0.46, (0.62, 0.44, 0.10))
        _fill_ellipse(img, c, c, size * 0.40, size * 0.40, (1.0, 0.80, 0.22))
        _fill_ellipse(img, c - size * 0.03, c + size * 0.03, size * 0.30, size * 0.30,
                      (1.0, 0.90, 0.48), 0.55)
        _fill_ellipse(img, c, c, size * 0.14, size * 0.20, (0.80, 0.58, 0.12), 0.9)
        _write(img, "coin_%d.png" % size)
    texture = _load(path)
    _memory[key] = texture
    return texture


def star_icon(size=96, filled=True):
    key = ("star", size, filled)
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    path = os.path.join(CACHE_DIR, "star_%d_%s.png" % (size, filled))
    if not os.path.exists(path):
        SS = 2
        img = _new_img(size * SS, size * SS)
        c = size * SS * 0.5
        outer = size * SS * 0.46
        inner = outer * 0.44
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            r = outer if i % 2 == 0 else inner
            pts.append((c + math.cos(ang) * r, c + math.sin(ang) * r))
        col = (1.0, 0.80, 0.25) if filled else (0.30, 0.40, 0.48)
        for i in range(1, len(pts) - 1):
            _fill_tri(img, pts[0], pts[i], pts[i + 1], col, 1.0 if filled else 0.55)
        if filled:
            _fill_ellipse(img, c - outer * 0.15, c + outer * 0.1, outer * 0.3, outer * 0.24,
                          (1, 0.95, 0.65), 0.4)
        img = _downsample(img, SS)
        _write(img, "star_%d_%s.png" % (size, filled))
    texture = _load(path)
    _memory[key] = texture
    return texture


def heart_icon(size=64):
    key = ("heart", size)
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    path = os.path.join(CACHE_DIR, "heart_%d.png" % size)
    if not os.path.exists(path):
        SS = 2
        img = _new_img(size * SS, size * SS)
        c = size * SS
        col = (0.55, 0.95, 0.80)
        _fill_ellipse(img, c * 0.34, c * 0.58, c * 0.22, c * 0.22, col)
        _fill_ellipse(img, c * 0.62, c * 0.58, c * 0.22, c * 0.22, col)
        _fill_tri(img, (c * 0.13, c * 0.55), (c * 0.50, c * 0.16), (c * 0.86, c * 0.55), col)
        img = _downsample(img, SS)
        _write(img, "heart_%d.png" % size)
    texture = _load(path)
    _memory[key] = texture
    return texture


def radial_glow(size=256, color=(0.4, 0.9, 1.0), alpha=0.5, power=2.0):
    """Soft round bloom used behind titles, winners and reward badges."""
    key = ("glow", size, tuple(round(c, 3) for c in color), round(alpha, 3), round(power, 2))
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    name = "glow_%d_%d.png" % (size, _stable_hash(key))
    path = os.path.join(CACHE_DIR, name)
    if not os.path.exists(path):
        img = _new_img(size, size)
        centre = (size - 1) * 0.5
        for y in range(size):
            for x in range(size):
                d = math.hypot((x - centre) / centre, (y - centre) / centre)
                if d >= 1.0:
                    continue
                a = alpha * (1.0 - d) ** power
                if a > 0.003:
                    img.setXelA(x, y, color[0], color[1], color[2], min(1.0, a))
        _write(img, name)
    texture = _load(path)
    _memory[key] = texture
    return texture


def crown_icon(size=64, color=(1.0, 0.82, 0.30)):
    """A small gold winner's crown."""
    key = ("crown", size, tuple(round(c, 3) for c in color))
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    path = os.path.join(CACHE_DIR, "crown_%d_%d.png" % (size, _stable_hash(key)))
    if not os.path.exists(path):
        SS = 2
        img = _new_img(size * SS, size * SS)
        s = float(size * SS)
        # base band
        for y in range(int(0.58 * s), int(0.78 * s)):
            for x in range(int(0.16 * s), int(0.84 * s)):
                _blend_px(img, x, y, color)
        # three points
        _fill_tri(img, (0.16 * s, 0.62 * s), (0.10 * s, 0.18 * s), (0.38 * s, 0.52 * s), color)
        _fill_tri(img, (0.34 * s, 0.60 * s), (0.50 * s, 0.06 * s), (0.66 * s, 0.60 * s), color)
        _fill_tri(img, (0.62 * s, 0.52 * s), (0.90 * s, 0.18 * s), (0.84 * s, 0.62 * s), color)
        # pearl tips and a jewel on the band
        hi = tuple(min(1.0, c * 1.25 + 0.18) for c in color)
        _fill_ellipse(img, 0.10 * s, 0.18 * s, 0.055 * s, 0.055 * s, hi)
        _fill_ellipse(img, 0.50 * s, 0.06 * s, 0.060 * s, 0.060 * s, hi)
        _fill_ellipse(img, 0.90 * s, 0.18 * s, 0.055 * s, 0.055 * s, hi)
        _fill_ellipse(img, 0.50 * s, 0.68 * s, 0.050 * s, 0.050 * s, (0.40, 0.82, 1.0))
        img = _downsample(img, SS)
        _write(img, "crown_%d_%d.png" % (size, _stable_hash(key)))
    texture = _load(path)
    _memory[key] = texture
    return texture


def lock_icon(size=64, color=(0.72, 0.80, 0.90)):
    """A small padlock badge for locked level cards."""
    key = ("lock", size, tuple(round(c, 3) for c in color))
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    path = os.path.join(CACHE_DIR, "lock_%d_%d.png" % (size, _stable_hash(key)))
    if not os.path.exists(path):
        SS = 2
        img = _new_img(size * SS, size * SS)
        s = float(size * SS)
        cx, cy = 0.50 * s, 0.42 * s
        r_out, r_in = 0.26 * s, 0.155 * s
        # shackle ring; the body drawn next covers its lower half
        for y in range(int(cy - r_out), int(cy + r_out + 1)):
            for x in range(int(cx - r_out), int(cx + r_out + 1)):
                d = math.hypot(x - cx, y - cy)
                if r_in <= d <= r_out:
                    _blend_px(img, x, y, color)
        # body with a lighter lid band
        top, bot = 0.46 * s, 0.88 * s
        left, right = 0.17 * s, 0.83 * s
        shade = tuple(c * 0.82 for c in color)
        for y in range(int(top), int(bot)):
            col = color if y < top + 0.10 * s else shade
            for x in range(int(left), int(right)):
                _blend_px(img, x, y, col)
        # keyhole: round head plus a narrow slot
        hole = tuple(c * 0.28 for c in color)
        ky = 0.62 * s
        for y in range(int(0.55 * s), int(0.78 * s)):
            half = 0.055 * s if y <= ky else 0.030 * s
            for x in range(int(cx - half), int(cx + half)):
                if y <= ky and math.hypot(x - cx, y - ky) > 0.055 * s:
                    continue
                _blend_px(img, x, y, hole)
        img = _downsample(img, SS)
        _write(img, "lock_%d_%d.png" % (size, _stable_hash(key)))
    texture = _load(path)
    _memory[key] = texture
    return texture


def side_fade(w=512, h=8, color=(0.0, 0.02, 0.05), left_alpha=0.85, right_alpha=0.0):
    """Horizontal scrim: dark on the left, fully clear on the right."""
    key = ("fade", w, h, color, left_alpha, right_alpha)
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    name = "fade_%d_%d_%d_%d.png" % (w, h, int(left_alpha * 99), int(right_alpha * 99))
    path = os.path.join(CACHE_DIR, name)
    if not os.path.exists(path):
        img = PNMImage(w, h, 4)
        for x in range(w):
            t = x / float(max(1, w - 1))
            t = t * t * (3 - 2 * t)                 # smoothstep
            a = left_alpha + (right_alpha - left_alpha) * t
            for y in range(h):
                img.setXelA(x, y, color[0], color[1], color[2], a)
        img.write(Filename.fromOsSpecific(path))
    texture = _load(path)
    _memory[key] = texture
    return texture


def pill_texture(w, h, on=False, hover=False, accent=(0.35, 0.90, 1.0)):
    """A toggle pill with the knob and both states baked into one texture.

    Swapping the two textures is what animates the switch, so the widget
    stays a single PGItem and a single draw call.
    """
    w = max(12, int(round(w)))
    h = max(10, int(round(h)))
    accent = tuple(accent[:3])
    key = ("pill", w, h, bool(on), bool(hover),
           tuple(round(c, 3) for c in accent))
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    name = "pill_%d_%d_%d_%d_%d.png" % (w, h, int(on), int(hover), _stable_hash(key))
    path = os.path.join(CACHE_DIR, name)
    if os.path.exists(path):
        texture = _load(path)
        _memory[key] = texture
        return texture

    img = _new_img(w, h)
    radius = h * 0.5
    if on:
        top = (0.045, 0.300, 0.360)
        bottom = (0.010, 0.110, 0.155)
        rim = accent
    else:
        top = (0.045, 0.098, 0.128)
        bottom = (0.015, 0.045, 0.065)
        rim = (0.26, 0.46, 0.56)
    if hover:
        top = tuple(min(1.0, c * 1.22 + 0.02) for c in top)
        bottom = tuple(min(1.0, c * 1.22 + 0.01) for c in bottom)
    for y in range(h):
        v = y / float(max(1, h - 1))
        col = [bottom[i] + (top[i] - bottom[i]) * v for i in range(3)]
        hi = 0.16 * math.exp(-(((h - 1 - y) - 2.0) ** 2) / 3.2)
        for x in range(w):
            d = _sdf_round_rect(x + 0.5, y + 0.5, w, h, radius)
            a = max(0.0, min(1.0, 0.5 - d))
            if a <= 0.0:
                continue
            r, g, b = col
            if hi > 0.001:
                r += (1.0 - r) * hi
                g += (1.0 - g) * hi
                b += (1.0 - b) * hi
            if -d < 1.6:
                k = max(0.0, min(1.0, 1.0 - (-d) / 1.6))
                r = r * (1 - k) + rim[0] * k
                g = g * (1 - k) + rim[1] * k
                b = b * (1 - k) + rim[2] * k
                a = max(a, min(1.0, a + 0.18 * k))
            img.setXelA(x, y, min(1.0, r), min(1.0, g), min(1.0, b), min(1.0, a))

    # Knob: a soft drop shadow, a lit disc, then a specular cap.
    kr = h * 0.5 - 5.0
    kcx = (h * 0.5 + 3.0) if not on else (w - h * 0.5 - 3.0)
    kcy = h * 0.5
    _fill_ellipse(img, kcx, kcy - 1.5, kr + 0.8, kr + 0.8, (0.0, 0.0, 0.0), 0.30)
    for y in range(max(0, int(kcy - kr) - 2), min(h, int(kcy + kr) + 3)):
        for x in range(max(0, int(kcx - kr) - 2), min(w, int(kcx + kr) + 3)):
            dd = math.hypot(x + 0.5 - kcx, y + 0.5 - kcy) - kr
            ka = max(0.0, min(1.0, 0.5 - dd))
            if ka <= 0.0:
                continue
            t = max(0.0, min(1.0, (y - (kcy - kr)) / (2.0 * kr)))
            col = (0.64 + 0.33 * t, 0.80 + 0.18 * t, 0.90 + 0.09 * t)
            if not on:
                col = (col[0] * 0.80, col[1] * 0.85, col[2] * 0.90)
            if dd > -1.5:
                k = max(0.0, min(1.0, 1.0 - (-dd) / 1.5))
                col = tuple(col[i] * (1 - k) + 1.0 * k for i in range(3))
            _blend_px(img, x, y, col, ka)
    _fill_ellipse(img, kcx - kr * 0.22, kcy + kr * 0.32, kr * 0.40, kr * 0.28,
                  (1, 1, 1), 0.32 if on else 0.20)
    _write(img, name)
    texture = _load(path)
    _memory[key] = texture
    return texture


def knob_texture(size=26, accent=(0.35, 0.90, 1.0)):
    """A round slider handle lit from above."""
    size = max(8, int(round(size)))
    accent = tuple(accent[:3])
    key = ("knob", size, tuple(round(c, 3) for c in accent))
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    name = "knob_%d_%d.png" % (size, _stable_hash(key))
    path = os.path.join(CACHE_DIR, name)
    if os.path.exists(path):
        texture = _load(path)
        _memory[key] = texture
        return texture

    img = _new_img(size, size)
    c = (size - 1) * 0.5
    r = size * 0.5 - 1.6
    top = (min(1.0, accent[0] * 0.55 + 0.55),
           min(1.0, accent[1] * 0.55 + 0.35),
           min(1.0, accent[2] * 0.55 + 0.30))
    bottom = (accent[0] * 0.20 + 0.03, accent[1] * 0.20 + 0.08, accent[2] * 0.20 + 0.10)
    for y in range(size):
        for x in range(size):
            d = math.hypot(x + 0.5 - c, y + 0.5 - c) - r
            a = max(0.0, min(1.0, 0.5 - d))
            if a <= 0.0:
                continue
            t = max(0.0, min(1.0, (y - (c - r)) / (2.0 * r)))
            col = [bottom[i] + (top[i] - bottom[i]) * t for i in range(3)]
            if d > -1.4:
                k = max(0.0, min(1.0, 1.0 + d / 1.4))
                col = [col[i] * (1 - k) + 1.0 * k for i in range(3)]
            _blend_px(img, x, y, col, a)
    _fill_ellipse(img, c - r * 0.22, c + r * 0.34, r * 0.38, r * 0.26,
                  (1, 1, 1), 0.35)
    _write(img, name)
    texture = _load(path)
    _memory[key] = texture
    return texture


def water_scrim(w=512, h=282, alpha=0.78):
    """Dark water tint for menu screens with a cyan and a gold light bloom.

    Baking the two blooms into the scrim keeps the depth of a lit aquarium
    without adding a single overlay draw call per screen.
    """
    w = max(8, int(round(w)))
    h = max(8, int(round(h)))
    key = ("scrim", w, h, round(alpha, 3))
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    name = "scrim_%d_%d_%d.png" % (w, h, _stable_hash(key))
    path = os.path.join(CACHE_DIR, name)
    if os.path.exists(path):
        texture = _load(path)
        _memory[key] = texture
        return texture

    img = PNMImage(w, h, 4)
    for y in range(h):
        v = y / float(max(1, h - 1))          # 0 bottom, 1 top
        a = alpha * (0.55 + 0.45 * (1.0 - v))
        base_g = 0.018 + 0.010 * v
        base_b = 0.030 + 0.022 * v
        for x in range(w):
            u = x / float(max(1, w - 1))
            r, g, b = 0.0, base_g, base_b
            ga = a
            d = math.hypot((u - 0.30) / 0.52, (v - 0.70) / 0.42)
            gl = max(0.0, 1.0 - d)
            gl = gl * gl * (3.0 - 2.0 * gl)
            r += 0.10 * gl
            g += 0.30 * gl
            b += 0.38 * gl
            ga *= (1.0 - 0.35 * gl)
            d = math.hypot((u - 0.86) / 0.46, (v - 0.26) / 0.36)
            go = max(0.0, 1.0 - d)
            go = go * go * (3.0 - 2.0 * go)
            r += 0.16 * go
            g += 0.11 * go
            b += 0.03 * go
            ga *= (1.0 - 0.20 * go)
            d = math.hypot((u - 0.5) / 0.72, (v - 0.5) / 0.72)
            ga = min(1.0, ga + 0.22 * max(0.0, d - 0.55) ** 1.5)
            img.setXelA(x, y, min(1.0, r), min(1.0, g), min(1.0, b),
                        max(0.0, min(1.0, ga)))
    img.write(Filename.fromOsSpecific(path))
    texture = _load(path)
    if texture is not None:
        texture.setMagfilter(Texture.FTLinear)
        texture.setMinfilter(Texture.FTLinear)
    _memory[key] = texture
    return texture


def gradient_overlay(w=64, h=512, top=(0.0, 0.0, 0.0), bottom=(0.0, 0.0, 0.0),
                     top_alpha=0.0, bottom_alpha=0.8):
    """A vertical gradient that darkens the 3D background behind menus.

    On the intro wipe the texture is only 8 px wide, so it makes no sense to
    vary the content across width: every column is identical and the texture
    is stretched over 1440 design px.  The new *shimmer* flag still varies
    across width so the wipe's leading edge reads as a thin watery front
    instead of a perfectly flat curtain.
    """
    key = ("grad", w, h, top, bottom, top_alpha, bottom_alpha)
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    name = "grad_%d_%d_%d_%d.png" % (w, h, int(top_alpha * 99), int(bottom_alpha * 99))
    path = os.path.join(CACHE_DIR, name)
    if not os.path.exists(path):
        img = PNMImage(w, h, 4)
        for y in range(h):
            v = y / float(h - 1)
            a = top_alpha + (bottom_alpha - top_alpha) * (1 - v)
            r = top[0] + (bottom[0] - top[0]) * (1 - v)
            g = top[1] + (bottom[1] - top[1]) * (1 - v)
            b = top[2] + (bottom[2] - top[2]) * (1 - v)
            for x in range(w):
                img.setXelA(x, y, r, g, b, a)
        img.write(Filename.fromOsSpecific(path))
    texture = _load(path)
    if texture is not None:
        texture.setMagfilter(Texture.FTLinear)
        texture.setMinfilter(Texture.FTLinear)
    _memory[key] = texture
    return texture


def gradient_overlay_shimmer(w=64, h=512, top=(0.0, 0.0, 0.0), bottom=(0.0, 0.0, 0.0),
                             top_alpha=0.0, bottom_alpha=0.8,
                             shimmer=0.06):
    """Same as :func:`gradient_overlay`, but with a faint horizontal
    variation across the width so a stretched 8-pixel texture does not look
    like a flat curtain.

    ``shimmer`` is the peak extra alpha a single bright column adds on top of
    the base gradient.  Keep it small (under ~0.08) so the effect reads as
    light moving through water rather than a striped pattern.
    """
    key = ("grad_shimmer", w, h, top, bottom, top_alpha, bottom_alpha, round(shimmer, 4))
    if key in _memory:
        return _memory[key]
    _ensure_dir()
    name = "grad_shimmer_%d_%d_%d_%d_%d.png" % (
        w, h, int(top_alpha * 99), int(bottom_alpha * 99), int(shimmer * 1000))
    path = os.path.join(CACHE_DIR, name)
    if not os.path.exists(path):
        img = PNMImage(w, h, 4)
        for y in range(h):
            v = y / float(h - 1)
            base_a = top_alpha + (bottom_alpha - top_alpha) * (1 - v)
            r = top[0] + (bottom[0] - top[0]) * (1 - v)
            g = top[1] + (bottom[1] - top[1]) * (1 - v)
            b = top[2] + (bottom[2] - top[2]) * (1 - v)
            for x in range(w):
                # A slow, soft variation across the width: a few slightly
                # brighter columns separated by darker ones, never a hard
                # stripe, so the stretched result looks like moving water.
                t = x / float(max(1, w - 1))
                band = math.sin(t * 22.0) * math.sin(t * 7.0 + 1.3) * 0.5 + 0.5
                a = base_a + shimmer * band
                img.setXelA(x, y, r, g, b, max(0.0, min(1.0, a)))
        img.write(Filename.fromOsSpecific(path))
    texture = _load(path)
    if texture is not None:
        texture.setMagfilter(Texture.FTLinear)
        texture.setMinfilter(Texture.FTLinear)
    _memory[key] = texture
    return texture
