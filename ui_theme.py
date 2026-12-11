"""One source of truth for the visual language of every screen.

Sizes are design units: one unit is one pixel at the 1280x720 reference, which
is what ``ui.px()`` expects.  Everything sits on an 8-unit grid so panels,
buttons and text line up without eyeballing each screen.

Colours derive from ``settings.UI`` so the base palette keeps a single owner;
the extra entries here are the surface and button ramps the 2.0 UI kit needs.
"""

import settings

BASE = settings.UI

# ------------------------------------------------------------------ geometry
GRID = 8

SPACE = {
    "xxs": GRID,          # 8   - inside a chip
    "xs": GRID * 2,       # 16  - label to value
    "sm": GRID * 3,       # 24  - panel padding
    "md": GRID * 4,       # 32  - between groups
    "lg": GRID * 6,       # 48  - screen margin
    "xl": GRID * 8,       # 64  - header to content
}

RADIUS = {
    "chip": 8,
    "card": 14,
    "panel": 20,
    "screen": 26,
}

# Font sizes at the 1280x720 reference.  Nothing below "micro" is allowed.
FONT_SIZE = {
    "micro": 13,
    "caption": 15,
    "body": 18,
    "label": 19,
    "value": 24,
    "subtitle": 28,
    "title": 44,
    "hero": 84,
}

OPACITY = {
    "scrim": 0.82,
    "panel": 0.93,
    "card": 0.92,
    "disabled": 0.45,
    "hover": 0.16,
    "glow": 0.35,
}

# ------------------------------------------------------------------ motion
MOTION = {
    "fast": 0.12,        # hover / press
    "normal": 0.20,      # screen crossfade
    "slow": 0.35,        # reward pop
}


# ------------------------------------------------------------------ colour maths
def mix(a, b, t, alpha=None):
    """Linear blend of two colours; ``alpha`` overrides the result's alpha."""
    t = max(0.0, min(1.0, t))
    out = tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
    a_alpha = a[3] if len(a) > 3 else 1.0
    b_alpha = b[3] if len(b) > 3 else 1.0
    if alpha is None:
        alpha = a_alpha + (b_alpha - a_alpha) * t
    return out + (alpha,)


def shade(color, factor, alpha=None):
    """Scale RGB by ``factor`` (1.0 keeps the colour, 0.5 darkens)."""
    out = tuple(max(0.0, min(1.0, c * factor)) for c in color[:3])
    if alpha is None:
        alpha = color[3] if len(color) > 3 else 1.0
    return out + (alpha,)


def with_alpha(color, alpha):
    return tuple(color[:3]) + (alpha,)


# ------------------------------------------------------------------ surfaces
# A surface is a vertical gradient plus a rim and a drop shadow.  ``panel()``
# takes ``top`` / ``bottom`` directly, so these values drop straight in.
SURFACE = {
    "glass": {
        "top": (0.075, 0.215, 0.315, OPACITY["panel"]),
        "bottom": (0.018, 0.085, 0.140, OPACITY["panel"]),
        "rim": (0.30, 0.78, 0.95, 0.55),
        "inner_rim": (0.60, 0.93, 1.0, 0.22),
        "highlight": (0.55, 0.88, 1.0, 0.14),
        "shadow": (0.0, 0.0, 0.0, 0.45),
    },
    "brass": {
        "top": (0.30, 0.235, 0.110, 0.95),
        "bottom": (0.115, 0.085, 0.040, 0.95),
        "rim": (1.0, 0.82, 0.30, 0.65),
        "inner_rim": (1.0, 0.94, 0.70, 0.26),
        "highlight": (1.0, 0.92, 0.62, 0.18),
        "shadow": (0.0, 0.0, 0.0, 0.50),
    },
    "danger": {
        "top": (0.31, 0.085, 0.085, 0.94),
        "bottom": (0.130, 0.030, 0.035, 0.94),
        "rim": (1.0, 0.45, 0.42, 0.55),
        "inner_rim": (1.0, 0.72, 0.68, 0.20),
        "highlight": (1.0, 0.66, 0.62, 0.14),
        "shadow": (0.0, 0.0, 0.0, 0.50),
    },
    "sunken": {
        "top": (0.018, 0.070, 0.110, 0.92),
        "bottom": (0.030, 0.115, 0.165, 0.92),
        "rim": (0.18, 0.45, 0.58, 0.45),
        "inner_rim": (0.30, 0.60, 0.72, 0.18),
        "highlight": (0.0, 0.0, 0.0, 0.0),
        "shadow": (0.0, 0.0, 0.0, 0.35),
    },
}

# ------------------------------------------------------------------ buttons
BUTTON = {
    "primary": {
        "top": (0.115, 0.400, 0.590, 0.97),
        "bottom": (0.030, 0.145, 0.245, 0.97),
        "rim": (0.42, 0.86, 1.0, 0.70),
        "text": BASE["white"],
        "glow": (0.35, 0.90, 1.0, 0.35),
    },
    "secondary": {
        "top": (0.080, 0.190, 0.270, 0.96),
        "bottom": (0.022, 0.075, 0.120, 0.96),
        "rim": (0.30, 0.68, 0.84, 0.55),
        "text": BASE["text"],
        "glow": (0.35, 0.90, 1.0, 0.28),
    },
    "card": {
        "top": (0.070, 0.180, 0.250, 0.94),
        "bottom": (0.018, 0.062, 0.100, 0.94),
        "rim": (0.28, 0.66, 0.82, 0.48),
        "text": BASE["text"],
        "glow": (0.35, 0.90, 1.0, 0.24),
    },
    "gold": {
        "top": (1.0, 0.82, 0.34, 1.0),
        "bottom": (0.72, 0.45, 0.08, 1.0),
        "rim": (1.0, 0.95, 0.72, 0.85),
        "text": (0.10, 0.055, 0.005, 1.0),
        "glow": (1.0, 0.82, 0.30, 0.45),
    },
    "danger": {
        "top": (0.560, 0.145, 0.145, 0.97),
        "bottom": (0.230, 0.045, 0.055, 0.97),
        "rim": (1.0, 0.55, 0.50, 0.60),
        "text": BASE["white"],
        "glow": (1.0, 0.45, 0.42, 0.35),
    },
    "ghost": {
        "top": (0.060, 0.150, 0.210, 0.40),
        "bottom": (0.020, 0.060, 0.095, 0.40),
        "rim": (0.30, 0.68, 0.84, 0.35),
        "text": BASE["muted"],
        "glow": (0.35, 0.90, 1.0, 0.18),
    },
}

# ------------------------------------------------------------------ text
TEXT = {
    "hero": BASE["white"],
    "title": BASE["white"],
    "subtitle": BASE["accent"],
    "body": BASE["text"],
    "muted": BASE["muted"],
    "value": BASE["accent"],
    "gold": BASE["gold"],
    "good": BASE["good"],
    "bad": BASE["bad"],
    "disabled": with_alpha(BASE["muted"], OPACITY["disabled"]),
}


def player(pid, tone="main"):
    """Player accent as RGBA: tone is main / dark / light / soft."""
    info = settings.PLAYER_COLORS[pid]
    if tone == "soft":
        return with_alpha(info["main"], 0.25)
    return tuple(info[tone]) + (1.0,)
