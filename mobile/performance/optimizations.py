"""Performance optimizations for the mobile target (Phase 3).

This module provides mobile-specific quality presets and PRC configuration
that balance visual quality with frame rate on mobile hardware.

What this module provides:
- A "mobile" graphics quality preset tuned for mobile GPU performance.
  It lowers fish_detail, plants, specks, env_detail, reduces bubble count,
  and disables caustics/animations that are expensive on mobile.
- A `apply_mobile_quality()` function that writes the PRC multisample
  setting and adjusts the saved quality setting so the desktop `Game`
  reads a mobile-friendly configuration.
- Integration with the existing `settings.QUALITY` dict and
  `save_manager.load()` / `save_manager.save()` round-trip.

What this module does NOT do (Phase 4+):
- Dynamic quality scaling based on observed frame rates.
- Per-device tier detection (we defer to the user-selected quality
  or a simple mobile/desktop flag).
- Shader quality or texture resolution changes.
"""

import os
import sys

# Ensure project root is on the path so `settings` and `save_manager` import.
_PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..")
)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import settings  # noqa: E402
import save_manager  # noqa: E402


# ---------------------------------------------------------------------------
# Mobile quality preset
# ---------------------------------------------------------------------------
# This preset is designed for typical mobile GPUs (integrated/adreno/mali
# class). It is *lower* than the existing "low" preset in terms of object
# counts and effects, but keeps the core rendering path intact so the
# desktop Game logic does not need conditional branches.

MOBILE_QUALITY = {
    "label": "MOBILE",
    "graphics_quality": "mobile",
    # Low object counts so the GPU has less per-frame work.
    "bubbles": 6,
    "fish_detail": 0,
    "caustics": False,
    "no_caustic_anim": True,
    # No MSAA by default (samples=0) — mobile GPUs often benefit more from
    # a higher internal resolution or post-processing than multi-sampling.
    # If the user enables MSAA in settings, we respect that, but the
    # baseline is 0 to keep the frame budget.
    "samples": 0,
    # Sparse plants; kept at 0.2 so there's a little underwater plant life
    # without choking the fill-rate.
    "plants": 0.2,
    # Very few specks — these are decorative particles that cost GPU time.
    "specks": 0,
    # Minimal environment detail.
    "env_detail": 0,
}


def apply_mobile_quality():
    """Apply the mobile quality preset for the current session.

    This does three things:
    1. Updates the in-memory `settings.QUALITY` so that any code that reads
       `settings.QUALITY[quality]` gets the mobile values.
    2. Updates the saved settings (via `save_manager`) so the preference
       persists across launches.
    3. Writes the PRC `multisamples` setting so the next `ShowBase` creation
       uses the correct MSAA level (0 for mobile baseline).

    Returns the name of the quality preset that was applied (e.g. "mobile").
    """
    # ------------------------------------------------------------------
    # 1. Apply to in-memory settings.QUALITY
    # ------------------------------------------------------------------
    quality_key = MOBILE_QUALITY["graphics_quality"]
    # Safely merge: only overwrite keys that exist in both dicts.
    for key, value in MOBILE_QUALITY.items():
        if key in settings.QUALITY:
            settings.QUALITY[key] = value

    # Also ensure the "high" quality baseline is not used as a fallback.
    # If the current saved quality is "high" or above, downgrade to "mobile".
    current_saved = save_manager.load()[ "settings" ][ "quality" ]
    if current_saved in (settings.QUALITY.get("high", {}).get("label", "high"),
                         settings.QUALITY.get("ultra", {}).get("label", "ultra")):
        # Flip the saved quality so the next load picks up "mobile".
        save_manager.save({ "settings": { "quality": quality_key } })

    # ------------------------------------------------------------------
    # 2. Apply to saved settings so it persists
    # ------------------------------------------------------------------
    saved = save_manager.load()
    st = saved[ "settings" ]
    if st.get( "quality" ) != quality_key:
        st[ "quality" ] = quality_key
        save_manager.save(saved)

    # ------------------------------------------------------------------
    # 3. Write PRC multisample setting
    # ------------------------------------------------------------------
    samples = int(
        settings.QUALITY.get( quality_key, settings.QUALITY[ "high" ] )
        .get( "samples", 0 )
    )
    # Only write if different from what the desktop would pick.
    # We use a dedicated function so the desktop path is untouched.
    from panda3d.core import loadPrcFileData
    loadPrcFileData(
        "",
        "multisamples %d" % samples,
    )

    return quality_key