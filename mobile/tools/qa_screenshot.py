"""Objective analysis of screenshots captured from the Android emulator.

Judging a phone screenshot by eye is unreliable - especially when the question
is "does the game fill the screen or sit in a letterboxed box". This reports
measurable facts instead: where the non-black content actually is, how much of
the frame is empty, and what colours dominate.

    python Aqua_Rivals_Mobile/tools/qa_screenshot.py dist/qa-01-boot.png
    python Aqua_Rivals_Mobile/tools/qa_screenshot.py dist/qa-*.png
"""

import os
import sys


def analyse(path):
    from PIL import Image

    image = Image.open(path).convert("RGB")
    width, height = image.size
    pixels = image.load()

    # Scan a coarse grid: a 2340 px tall screenshot does not need per-pixel
    # work to answer "where is the content".
    step = max(1, min(width, height) // 240)
    min_x, min_y, max_x, max_y = width, height, -1, -1
    black = 0
    total = 0
    for y in range(0, height, step):
        for x in range(0, width, step):
            r, g, b = pixels[x, y]
            total += 1
            if r < 14 and g < 14 and b < 14:
                black += 1
            else:
                if x < min_x:
                    min_x = x
                if y < min_y:
                    min_y = y
                if x > max_x:
                    max_x = x
                if y > max_y:
                    max_y = y

    black_ratio = black / float(total) if total else 0.0
    if max_x < 0:
        bbox = "no visible content (entirely black)"
        fill = 0.0
    else:
        box_w = max_x - min_x + 1
        box_h = max_y - min_y + 1
        bbox = "x=%d..%d y=%d..%d (w=%d h=%d)" % (
            min_x, max_x, min_y, max_y, box_w, box_h)
        fill = (box_w * box_h) / float(width * height)

    # Dominant non-black colours tell us whether this is the white menu card,
    # the dark aquarium, or a splash frame.
    buckets = {}
    for y in range(0, height, step * 2):
        for x in range(0, width, step * 2):
            r, g, b = pixels[x, y]
            if r < 14 and g < 14 and b < 14:
                continue
            key = (r // 64, g // 64, b // 64)
            buckets[key] = buckets.get(key, 0) + 1
    top = sorted(buckets.items(), key=lambda kv: -kv[1])[:3]
    palette = ["rgb(%d..%d,%d..%d,%d..%d)" % (
        k[0] * 64, k[0] * 64 + 63, k[1] * 64, k[1] * 64 + 63,
        k[2] * 64, k[2] * 64 + 63) for k, _ in top]

    print("%s" % os.path.basename(path))
    print("    size      : %dx%d" % (width, height))
    print("    black     : %.1f%% of frame" % (black_ratio * 100.0))
    print("    content   : %s" % bbox)
    print("    box fill  : %.1f%% of frame" % (fill * 100.0))
    print("    palette   : %s" % (", ".join(palette) or "none"))
    return {
        "size": (width, height),
        "black": black_ratio,
        "fill": fill,
    }


def main(paths):
    if not paths:
        sys.stderr.write(__doc__)
        return 2
    try:
        import PIL  # noqa: F401
    except ImportError:
        sys.stderr.write("Pillow is required: python -m pip install Pillow\n")
        return 1
    for path in paths:
        if not os.path.exists(path):
            print("%s  (missing)" % path)
            continue
        analyse(path)
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
