"""Generates every texture used by Aqua Rivals 3D.

All artwork here is generated from maths, so the game ships with original,
license-free assets and can be rebuilt byte-for-byte at any time.

Usage:  python tools/make_textures.py
Output: assets/textures/*.png
"""

import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "textures")


def save(name, arr):
    """arr is float RGB(A) 0..1 -> uint8 PNG."""
    a = np.clip(arr, 0.0, 1.0)
    img = Image.fromarray((a * 255).astype(np.uint8))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name)
    img.save(path)
    print("wrote", os.path.relpath(path, ROOT), img.size)


# --------------------------------------------------------------------------
# Tileable caustics: bright thin ridges where a wandering wave field crosses 0
# --------------------------------------------------------------------------
def caustics(size=512, seed=7):
    rng = np.random.default_rng(seed)
    ys, xs = np.mgrid[0:size, 0:size] / float(size)
    v = np.zeros((size, size), dtype=np.float32)
    layers = [(3, 2), (2, -3), (-4, 5), (5, 4), (1, 7)]
    for i, (fx, fy) in enumerate(layers):
        ph = rng.uniform(0, 2 * math.pi)
        warp = 1.4 + 0.3 * i
        v += (0.95 ** i) * np.sin(
            2 * math.pi * (fx * xs + fy * ys)
            + ph
            + warp * np.sin(2 * math.pi * (fy * xs - fx * ys) + ph * 0.7)
        )
    # zero-crossing ridges -> thin bright web, exactly like water caustics
    ridge = np.exp(-(v ** 2) / 0.045)
    ridge = np.clip(ridge, 0, 1) ** 1.15
    # a broader soft glow so the pattern reads on sand
    glow = np.clip(np.exp(-(v ** 2) / 0.9), 0, 1) * 0.35
    alpha = np.clip(ridge * 0.95 + glow, 0, 1)
    rgb = np.stack(
        [
            0.55 + 0.45 * ridge,
            0.85 + 0.15 * ridge,
            1.0 * np.ones_like(ridge),
        ],
        axis=-1,
    )
    return np.dstack([rgb, alpha[..., None]])


# --------------------------------------------------------------------------
# Back wall: deep-to-light water gradient with soft light shafts
# --------------------------------------------------------------------------
def backwall(w=512, h=512, seed=5):
    rng = np.random.default_rng(seed)
    ys, xs = np.mgrid[0:h, 0:w] / float(h)
    top = np.array([0.10, 0.45, 0.62], dtype=np.float32)
    mid = np.array([0.05, 0.26, 0.44], dtype=np.float32)
    deep = np.array([0.02, 0.12, 0.24], dtype=np.float32)
    t = ys[..., None]
    rgb = np.where(t < 0.45, top + (mid - top) * (t / 0.45), mid + (deep - mid) * ((t - 0.45) / 0.55))
    # light shafts
    shafts = np.zeros((h, w), dtype=np.float32)
    for _ in range(7):
        cx = rng.uniform(0, w)
        wid = rng.uniform(10, 46)
        shafts += np.exp(-((np.arange(w)[None, :] - cx) ** 2) / (2 * wid ** 2)) * rng.uniform(0.15, 0.4)
    shafts *= np.clip(1.2 - ys * 1.5, 0, 1)
    rgb = rgb + shafts[..., None] * np.array([0.5, 0.85, 1.0], dtype=np.float32)
    # sparse floating motes
    for _ in range(220):
        px, py = rng.integers(0, w), rng.integers(0, h)
        rgb[py, px] = np.clip(rgb[py, px] + 0.5, 0, 1)
    return np.dstack([np.clip(rgb, 0, 1), np.ones((h, w), dtype=np.float32)])


# --------------------------------------------------------------------------
# Small utilities: bubble, glow, sparkle, glass streaks, waterline
# --------------------------------------------------------------------------
def bubble(size=64):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([4, 4, size - 4, size - 4], fill=(190, 235, 255, 60), outline=(225, 250, 255, 210), width=2)
    d.ellipse([size * 0.30, size * 0.24, size * 0.53, size * 0.44], fill=(255, 255, 255, 190))
    d.arc([6, 6, size - 6, size - 6], 40, 140, fill=(255, 255, 255, 120), width=2)
    return np.asarray(img, dtype=np.float32) / 255.0


def glow(size=128):
    ys, xs = np.mgrid[0:size, 0:size] / float(size)
    d = np.sqrt((xs - 0.5) ** 2 + (ys - 0.5) ** 2) * 2
    a = np.clip(1.0 - d, 0, 1) ** 2.2
    rgb = np.ones((size, size, 3), dtype=np.float32)
    return np.dstack([rgb, a])


def sparkle(size=64):
    ys, xs = np.mgrid[0:size, 0:size] / float(size)
    dx, dy = xs - 0.5, ys - 0.5
    star = np.exp(-(np.abs(dx) * 34 + np.abs(dy) * 3.0) ** 0.9) + np.exp(
        -(np.abs(dy) * 34 + np.abs(dx) * 3.0) ** 0.9
    )
    a = np.clip(star, 0, 1)
    return np.dstack([np.ones((size, size, 3), dtype=np.float32), a])


def glass(size=256, seed=3):
    rng = np.random.default_rng(seed)
    ys, xs = np.mgrid[0:size, 0:size] / float(size)
    a = np.zeros((size, size), dtype=np.float32)
    for _ in range(4):
        cx = rng.uniform(-0.2, 1.0)
        w = rng.uniform(0.03, 0.11)
        a += np.exp(-((xs - cx - ys * 0.35) ** 2) / (2 * w ** 2)) * rng.uniform(0.2, 0.55)
    a = np.clip(a, 0, 0.5)
    rgb = np.ones((size, size, 3), dtype=np.float32) * np.array([0.75, 0.95, 1.0], dtype=np.float32)
    return np.dstack([rgb, a])


def waterline(w=512, h=128, seed=9):
    """Animated-looking surface band with highlights and foam."""
    ys, xs = np.mgrid[0:h, 0:w] / float(h)
    wave = 0.5 + 0.5 * np.sin(2 * math.pi * (2 * xs + 0.2 * np.sin(2 * math.pi * 3 * ys)))
    foam = np.clip(np.exp(-((ys - 0.25 - 0.12 * wave) ** 2) / 0.006), 0, 1)
    a = np.clip(foam * 0.85 + 0.25 * wave, 0, 1)
    rgb = np.array([0.72, 0.95, 1.0], dtype=np.float32)[None, None, :]
    return np.dstack([np.broadcast_to(rgb, (h, w, 3)), a])


def soft_shadow(size=64):
    ys, xs = np.mgrid[0:size, 0:size] / float(size)
    d = np.sqrt(((xs - 0.5) * 2) ** 2 + ((ys - 0.5) * 2) ** 2)
    a = np.clip(1.0 - d, 0, 1) ** 1.6
    return np.dstack([np.zeros((size, size, 3), dtype=np.float32), a * 0.65])


def main():
    save("caustics.png", caustics())
    save("backwall.png", backwall())
    save("bubble.png", bubble())
    save("glow.png", glow())
    save("sparkle.png", sparkle())
    save("glass.png", glass())
    save("waterline.png", waterline())
    save("shadow.png", soft_shadow())


if __name__ == "__main__":
    random.seed(1)
    main()
