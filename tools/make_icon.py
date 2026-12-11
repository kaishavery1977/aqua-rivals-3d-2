"""Build the Aqua Rivals 3D icon and installer artwork.

The lockup is drawn from the game's own ingredients - the Luckiest Guy
wordmark, the P1 blue and P2 red fish and the navy/cyan palette - so the
installer, the .exe and the in-game title all read as the same product.

Outputs (all under assets/brand/):
    aqua_icon.png        1024x1024 master artwork
    aqua.ico             multi-size icon for the game .exe and the installer
    wizard_image.bmp     164x314 strip shown down the left of Inno Setup
    wizard_small.bmp     55x55 image shown in the top-right corner

Run:  python tools/make_icon.py
"""

import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BRAND = os.path.join(ROOT, "assets", "brand")

FONT_TITLE = os.path.join(ROOT, "assets", "fonts", "LuckiestGuy-Regular.ttf")
FISH_BLUE = os.path.join(BRAND, "fish_blue.png")
FISH_RED = os.path.join(BRAND, "fish_red.png")

NAVY_TOP = (16, 52, 86)
NAVY_BOTTOM = (7, 22, 38)
CYAN = (95, 216, 245)
WHITE = (255, 255, 255)


def _background(size):
    """Vertical navy gradient with a soft centre glow."""
    w, h = size
    column = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        column.putpixel((0, y), tuple(
            int(NAVY_TOP[i] + (NAVY_BOTTOM[i] - NAVY_TOP[i]) * t) for i in range(3)))
    img = column.resize((w, h), Image.BILINEAR).convert("RGB")
    return img


def _fit_font(text, target_width, start=460):
    """Largest font size whose rendered text is at most target_width wide."""
    size = start
    while size > 8:
        font = ImageFont.truetype(FONT_TITLE, size)
        box = font.getbbox(text)
        if box[2] - box[0] <= target_width:
            return font
        size -= 4
    return ImageFont.truetype(FONT_TITLE, 8)


def _word(text, font, fill, stroke, stroke_w):
    """Render one word onto its own transparent layer, cropped to the glyphs."""
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    box = probe.textbbox((0, 0), text, font=font, stroke_width=stroke_w)
    layer = Image.new("RGBA", (box[2] - box[0] + 8, box[3] - box[1] + 8), (0, 0, 0, 0))
    ImageDraw.Draw(layer).text(
        (4 - box[0], 4 - box[1]), text, font=font, fill=fill,
        stroke_width=stroke_w, stroke_fill=stroke)
    return layer


def _fish(path, height, flip=False):
    im = Image.open(path).convert("RGBA")
    ratio = height / im.height
    im = im.resize((max(1, int(im.width * ratio)), height), Image.LANCZOS)
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return im


def build_lockup(size=1024):
    """The wordmark card: fish + AQUA above a larger RIVALS 3D."""
    img = _background((size, size)).convert("RGBA")

    # Proportions follow the reference card: a slim AQUA row flanked by the
    # two fish, and a much larger RIVALS 3D underneath.
    aqua = _word("AQUA", _fit_font("AQUA", int(size * 0.40)), WHITE + (255,),
                 (12, 32, 52, 255), max(2, size // 96))
    rivals = _word("RIVALS 3D", _fit_font("RIVALS 3D", int(size * 0.86)), CYAN + (255,),
                   (8, 34, 56, 255), max(3, size // 72))

    gap = int(size * 0.018)
    fish_h = int(size * 0.145)
    # Shrink the fish until the whole row fits inside 94% of the canvas.
    while True:
        fish_l = _fish(FISH_BLUE, fish_h)
        fish_r = _fish(FISH_RED, fish_h, flip=True)
        row_w = fish_l.width + gap + aqua.width + gap + fish_r.width
        if row_w <= size * 0.94 or fish_h < 24:
            break
        fish_h = int(fish_h * 0.92)

    row_h = max(aqua.height, fish_h)
    gap_v = int(size * 0.045)
    block_h = row_h + gap_v + rivals.height
    top = (size - block_h) // 2

    aqua_y = top + (row_h - aqua.height) // 2
    fish_y = top + (row_h - fish_h) // 2
    row_x = (size - row_w) // 2

    img.alpha_composite(fish_l, (row_x, fish_y))
    img.alpha_composite(fish_r, (row_x + fish_l.width + gap + aqua.width + gap, fish_y))
    img.alpha_composite(aqua, (row_x + fish_l.width + gap, aqua_y))

    rivals_x = (size - rivals.width) // 2
    img.alpha_composite(rivals, (rivals_x, top + row_h + gap_v))

    # A few bubbles keep the mark from reading as a flat sticker.
    draw = ImageDraw.Draw(img, "RGBA")
    for cx, cy, r in ((0.09, 0.14, 0.012), (0.90, 0.10, 0.009),
                      (0.83, 0.86, 0.014), (0.13, 0.80, 0.010)):
        x, y, rr = cx * size, cy * size, r * size
        draw.ellipse([x - rr, y - rr, x + rr, y + rr],
                     outline=(170, 225, 245, 90), width=max(2, size // 340))
    return img


def square_from(img, pad_ratio=0.05):
    """Square canvas with the artwork centred, keeping the navy field."""
    w, h = img.size
    side = int(max(w, h) * (1 + pad_ratio * 2))
    canvas = _background((side, side)).convert("RGBA")
    canvas.alpha_composite(img, ((side - w) // 2, (side - h) // 2))
    return canvas


def save_ico(master, path):
    sizes = [16, 24, 32, 48, 64, 128, 256]
    master.save(path, format="ICO", sizes=[(s, s) for s in sizes])


def wizard_strip(master, size=(164, 314)):
    """Inno Setup's left panel: navy field with the lockup near the top."""
    w, h = size
    strip = _background((w, h)).convert("RGBA")
    # The lockup already carries the name; the strip only frames it.
    mark = square_from(master, 0.0).resize((int(w * 0.94), int(w * 0.94)), Image.LANCZOS)
    strip.alpha_composite(mark, ((w - mark.width) // 2, int(h * 0.06)))
    font = ImageFont.truetype(FONT_TITLE, max(11, int(w * 0.115)))
    draw = ImageDraw.Draw(strip)
    label = "FISH. FEED. WIN."
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    box = probe.textbbox((0, 0), label, font=font)
    draw.text(((w - (box[2] - box[0])) // 2, int(h * 0.55)), label,
              font=font, fill=(150, 205, 230, 255))
    return strip.convert("RGB")


def wizard_small(master, size=(55, 55)):
    return square_from(master, 0.0).resize(size, Image.LANCZOS).convert("RGB")


def main():
    os.makedirs(BRAND, exist_ok=True)
    master = build_lockup()
    master.save(os.path.join(BRAND, "aqua_icon.png"))

    app_icon = square_from(master)
    save_ico(app_icon, os.path.join(BRAND, "aqua.ico"))

    wizard_strip(master).save(os.path.join(BRAND, "wizard_image.bmp"), format="BMP")
    wizard_small(master).save(os.path.join(BRAND, "wizard_small.bmp"), format="BMP")

    print("wrote aqua.ico, aqua_icon.png, wizard_image.bmp, wizard_small.bmp")


if __name__ == "__main__":
    main()
