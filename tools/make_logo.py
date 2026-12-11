"""Generate the Aqua Rivals 3D logo.

The mark is built from the game's own ingredients so it belongs to the same
world: the Luckiest Guy wordmark the intro already uses, the UI palette (deep
navy, cyan accent, P1 blue and P2 red) and the two crabs that actually fight
in it, mirrored across the title like a versus screen.

Everything is drawn at 2x and downsampled once, which keeps the edges clean
without depending on anything beyond Pillow.

Run:  python tools/make_logo.py
Output:
  assets/brand/logo_aqua_rivals_3d.png   2048x1152, transparent (intro/print)
  assets/brand/logo_mark.png             1024x1024, transparent (icon)
  assets/brand/logo_preview.png          1920x1080 on the intro backdrop
"""

import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "brand")
TITLE_FONT = os.path.join(ROOT, "assets", "fonts", "LuckiestGuy-Regular.ttf")

S = 2                        # supersample factor
NAVY = (6, 22, 38)
INK = (3, 12, 22)
CYAN = (89, 230, 255)
CYAN_PALE = (206, 248, 255)
WHITE = (255, 255, 255)
P1 = (82, 184, 255)
P1_DARK = (24, 92, 152)
P1_LIGHT = (170, 226, 255)
P2 = (255, 115, 115)
P2_DARK = (156, 48, 56)
P2_LIGHT = (255, 200, 200)


# --------------------------------------------------------------------- helpers
def mask(size):
    return Image.new("L", size, 0)


def layer(size):
    return Image.new("RGBA", size, (0, 0, 0, 0))


def paint(base, mk, color, alpha=255):
    """Paste one flat colour through a mask."""
    if alpha < 255:
        mk = mk.point(lambda v: int(v * alpha / 255.0))
    base.paste(Image.new("RGBA", base.size, tuple(color) + (255,)), (0, 0), mk)


def gradient(size, top, bottom):
    w, h = size
    strip = Image.new("RGB", (1, max(1, h)))
    px = strip.load()
    for y in range(strip.height):
        k = y / max(1, strip.height - 1)
        px[0, y] = tuple(int(top[i] + (bottom[i] - top[i]) * k) for i in range(3))
    return strip.resize((w, h), Image.BILINEAR)


def fill_mask(base, mk, bbox, top, bottom):
    """Fill a glyph mask with a gradient limited to the glyph's own bbox."""
    x0, y0, x1, y1 = bbox
    if x1 <= x0 or y1 <= y0:
        return
    patch = Image.new("RGBA", base.size, (0, 0, 0, 0))
    patch.paste(gradient((x1 - x0, y1 - y0), top, bottom).convert("RGBA"), (x0, y0))
    base.paste(patch, (0, 0), mk)


def expand(mk, radius):
    """Grow a mask by ~radius px (blur + threshold is far cheaper than a
    huge MaxFilter kernel and reads the same at logo scale)."""
    if radius <= 0:
        return mk
    soft = mk.filter(ImageFilter.GaussianBlur(radius * 0.62))
    return soft.point(lambda v: 255 if v > 40 else 0)


def glow(mk, radius, color, alpha=255):
    out = layer(mk.size)
    paint(out, mk.filter(ImageFilter.GaussianBlur(radius)), color, alpha)
    return out


# ------------------------------------------------------------------------ fish
def fish(size, body, dark, light):
    """A low-poly rival fish facing right, matching the in-game models.

    Flat facets instead of gradients: a lit back, a shaded belly and a solid
    rim read as faceted geometry at logo scale, which is exactly how the
    fish in the tanks are built.
    """
    w, h = size
    art = layer(size)

    def pts(seq):
        return [(x * w, y * h) for x, y in seq]

    body_poly = pts(((0.98, 0.50), (0.84, 0.24), (0.60, 0.14), (0.36, 0.24),
                     (0.30, 0.50), (0.36, 0.76), (0.60, 0.86), (0.84, 0.76)))
    tail_poly = pts(((0.36, 0.50), (0.03, 0.16), (0.13, 0.50), (0.03, 0.84)))
    fin_poly = pts(((0.56, 0.16), (0.45, 0.01), (0.33, 0.20)))

    solid = mask(size)
    d = ImageDraw.Draw(solid)
    for poly in (body_poly, tail_poly, fin_poly):
        d.polygon(poly, fill=255)

    # rim first, then the flat fills on top of it
    paint(art, expand(solid, max(2, int(w * 0.010))), INK)
    paint(art, solid, body)

    facets = mask(size)
    fd = ImageDraw.Draw(facets)
    fd.polygon(pts(((0.34, 0.52), (0.60, 0.86), (0.84, 0.76), (0.93, 0.56))), fill=255)
    facets = Image.composite(facets, mask(size), solid)
    paint(art, facets, light, 210)

    back = mask(size)
    bd2 = ImageDraw.Draw(back)
    bd2.polygon(pts(((0.98, 0.50), (0.84, 0.24), (0.60, 0.14), (0.36, 0.24),
                     (0.40, 0.42))), fill=255)
    bd2.polygon(tail_poly, fill=255)
    bd2.polygon(fin_poly, fill=255)
    paint(art, Image.composite(back, mask(size), solid), dark, 235)

    # eye + gill line
    eye = (0.845 * w, 0.415 * h)
    r = h * 0.052
    ImageDraw.Draw(art).ellipse((eye[0] - r, eye[1] - r, eye[0] + r, eye[1] + r),
                                fill=WHITE + (255,))
    pr = r * 0.52
    ImageDraw.Draw(art).ellipse((eye[0] - pr + r * 0.15, eye[1] - pr,
                                 eye[0] + pr + r * 0.15, eye[1] + pr),
                                fill=INK + (255,))
    return art


# ------------------------------------------------------------------------ text
def tracked(draw, centre, text, font, tracking):
    widths = [draw.textlength(ch, font=font) for ch in text]
    total = sum(widths) + tracking * (len(text) - 1)
    x = centre[0] - total / 2.0
    for ch, w in zip(text, widths):
        draw.text((x, centre[1]), ch, font=font, fill=255, anchor="lm")
        x += w + tracking
    return total


def wordmark(size, text, font_size, tracking, centre, top, bottom,
             outline_w, glow_color=None, glow_alpha=200):
    w, h = size
    font = ImageFont.truetype(TITLE_FONT, font_size)
    mk = mask(size)
    tracked(ImageDraw.Draw(mk), centre, text, font, tracking)
    bbox = mk.getbbox()
    if bbox is None:
        return layer(size), (0, 0, 0, 0)

    out = layer(size)
    if glow_color is not None:
        out = Image.alpha_composite(
            out, glow(mk, font_size * 0.13, glow_color, glow_alpha))
    if outline_w > 0:
        paint(out, expand(mk, outline_w), INK)
    fill_mask(out, mk, bbox, top, bottom)
    return out, bbox


# ------------------------------------------------------------------------ logo
def build(width=2048, height=1152):
    w, h = width * S, height * S
    canvas = layer((w, h))

    # 1. a cyan bloom so the mark has depth on any background
    bloom = layer((w, h))
    ImageDraw.Draw(bloom).ellipse(
        (w * 0.14, h * 0.06, w * 0.86, h * 0.96), fill=CYAN + (58,))
    canvas = Image.alpha_composite(canvas,
                                   bloom.filter(ImageFilter.GaussianBlur(w * 0.055)))

    # 2. the waterline: light bands fading upward behind the lettering
    band = layer((w, h))
    bd = ImageDraw.Draw(band)
    y0 = h * 0.262
    span = h * 0.080
    for i in range(int(span)):
        a = int(64 * (1.0 - i / span) ** 1.6)
        bd.line((w * 0.08, y0 + i, w * 0.92, y0 + i), fill=CYAN + (a,), width=2)
    canvas = Image.alpha_composite(
        canvas, band.filter(ImageFilter.GaussianBlur(w * 0.007)))

    # 3. AQUA
    aqua, _ = wordmark(
        (w, h), "AQUA", int(h * 0.345), int(h * 0.012), (w / 2, h * 0.430),
        WHITE, (170, 234, 255), int(h * 0.0085), CYAN, 210)
    canvas = Image.alpha_composite(canvas, aqua)

    # 4. RIVALS 3D
    sub, _ = wordmark(
        (w, h), "RIVALS 3D", int(h * 0.118), int(h * 0.020), (w / 2, h * 0.688),
        CYAN_PALE, CYAN, int(h * 0.0048), CYAN, 150)
    canvas = Image.alpha_composite(canvas, sub)

    # 5. the two rivals: same silhouette, opposite sides of the tank
    f_h = int(h * 0.226)
    f_w = int(f_h * 1.62)
    y_fish = int(h * 0.438)
    blue = fish((f_w, f_h), P1, P1_DARK, P1_LIGHT)
    red = fish((f_w, f_h), P2, P2_DARK, P2_LIGHT).transpose(Image.FLIP_LEFT_RIGHT)
    canvas.alpha_composite(blue, (int(w * 0.018), y_fish))
    canvas.alpha_composite(red, (int(w * 0.982) - f_w, y_fish))

    # 6. bubbles rising in the gap between them
    bubbles = layer((w, h))
    bd = ImageDraw.Draw(bubbles)
    for fx, fy, fr in ((0.206, 0.250, 0.0062), (0.794, 0.250, 0.0052),
                       (0.244, 0.545, 0.0125), (0.756, 0.545, 0.0105),
                       (0.262, 0.690, 0.0072), (0.738, 0.690, 0.0060)):
        r = w * fr
        bd.ellipse((w * fx - r, h * fy - r, w * fx + r, h * fy + r),
                   outline=CYAN + (150,), width=max(2, int(r * 0.24)))
        bd.ellipse((w * fx - r * 0.40, h * fy - r * 0.58,
                    w * fx + r * 0.06, h * fy - r * 0.10),
                   fill=(255, 255, 255, 70))
    canvas = Image.alpha_composite(canvas, bubbles)

    return canvas.resize((width, height), Image.LANCZOS)


def build_mark(size=1024):
    """Square emblem: stacked wordmark, waterline, the two rivals beneath."""
    w = h = size * S
    canvas = layer((w, h))

    bloom = layer((w, h))
    ImageDraw.Draw(bloom).ellipse((w * 0.04, h * 0.04, w * 0.96, h * 0.96),
                                  fill=CYAN + (52,))
    canvas = Image.alpha_composite(canvas,
                                   bloom.filter(ImageFilter.GaussianBlur(w * 0.07)))

    band = layer((w, h))
    bd = ImageDraw.Draw(band)
    y0, span = h * 0.205, h * 0.055
    for i in range(int(span)):
        a = int(62 * (1.0 - i / span) ** 1.6)
        bd.line((w * 0.06, y0 + i, w * 0.94, y0 + i), fill=CYAN + (a,), width=2)
    canvas = Image.alpha_composite(
        canvas, band.filter(ImageFilter.GaussianBlur(w * 0.010)))

    aqua, _ = wordmark((w, h), "AQUA", int(h * 0.300), int(h * 0.010),
                       (w / 2, h * 0.400), WHITE, (170, 234, 255),
                       int(h * 0.0125), CYAN, 210)
    canvas = Image.alpha_composite(canvas, aqua)

    sub, _ = wordmark((w, h), "RIVALS 3D", int(h * 0.112), int(h * 0.026),
                      (w / 2, h * 0.585), CYAN_PALE, CYAN,
                      int(h * 0.0070), CYAN, 150)
    canvas = Image.alpha_composite(canvas, sub)

    f_h = int(h * 0.145)
    f_w = int(f_h * 1.62)
    y_fish = int(h * 0.665)
    blue = fish((f_w, f_h), P1, P1_DARK, P1_LIGHT)
    red = fish((f_w, f_h), P2, P2_DARK, P2_LIGHT).transpose(Image.FLIP_LEFT_RIGHT)
    canvas.alpha_composite(blue, (int(w * 0.120), y_fish))
    canvas.alpha_composite(red, (int(w * 0.880) - f_w, y_fish))

    return canvas.resize((size, size), Image.LANCZOS)


def preview(canvas):
    """Composite the transparent logo on the intro's navy for review."""
    w, h = 1920, 1080
    bg = Image.new("RGB", (w, h), NAVY)
    halo = Image.new("L", (w, h), 0)
    ImageDraw.Draw(halo).ellipse((w * 0.16, h * 0.04, w * 0.84, h * 0.98), fill=80)
    bg = Image.composite(Image.new("RGB", (w, h), (24, 70, 100)), bg,
                         halo.filter(ImageFilter.GaussianBlur(170)))
    scale = min(w / canvas.width, h / canvas.height) * 0.96
    logo = canvas.resize((int(canvas.width * scale), int(canvas.height * scale)),
                         Image.LANCZOS)
    bg.paste(logo, ((w - logo.width) // 2, (h - logo.height) // 2), logo)
    return bg


def export_sprites():
    """The two fish on their own, for the animated intro lockup.

    The intro composes the mark live (font text + these sprites) so it stays
    sharp at any window size instead of scaling one flat bitmap.
    """
    # 640 px wide is ~3x the largest size the intro draws them (107 design px
    # at 1080p), so they stay crisp without decoding a 1 MB PNG at startup.
    f_w, f_h = 640, 395
    fish((f_w, f_h), P1, P1_DARK, P1_LIGHT).save(
        os.path.join(OUT, "fish_blue.png"))
    fish((f_w, f_h), P2, P2_DARK, P2_LIGHT).transpose(
        Image.FLIP_LEFT_RIGHT).save(os.path.join(OUT, "fish_red.png"))
    print("wrote fish_blue.png / fish_red.png")


def main():
    os.makedirs(OUT, exist_ok=True)
    export_sprites()
    logo = build()
    path = os.path.join(OUT, "logo_aqua_rivals_3d.png")
    logo.save(path)
    print("wrote", path, logo.size)

    mark = build_mark()
    mark_path = os.path.join(OUT, "logo_mark.png")
    mark.save(mark_path)
    print("wrote", mark_path, mark.size)

    prev_path = os.path.join(OUT, "logo_preview.png")
    preview(logo).save(prev_path)
    print("wrote", prev_path)


if __name__ == "__main__":
    main()
