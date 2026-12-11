"""Confirm the three live screenshots are still the same PNGs captured earlier.

This is a verification-only helper.  It does not re-run the game.
"""
import hashlib
import os
import sys

FILES = [
    "screenshots/live/01_live_menu.png",
    "screenshots/live/02_live_settings.png",
    "screenshots/live/03_live_level_select.png",
]

EXPECTED_MD5 = {
    "screenshots/live/01_live_menu.png": "d8bc621b12ae0986b281d9761765f7d4",
    "screenshots/live/02_live_settings.png": "16b3e86e73ab4abca7b84ba9a6d51c67",
    "screenshots/live/03_live_level_select.png": "42d0864ea3612deb3f580e62add0a9be",
}


def main():
    missing = []
    bad = []
    changed = []
    for f in FILES:
        if not os.path.exists(f):
            missing.append(f)
            print("%-45s MISSING" % f)
            continue
        data = open(f, "rb").read()
        png = data[:8] == b"\x89PNG\r\n\x1a\n"
        md5 = hashlib.md5(data).hexdigest()
        print("%-45s %9d bytes  PNG:%s  md5=%s" % (f, len(data), "yes" if png else "no", md5))
        if not png:
            bad.append(f)
        elif md5 != EXPECTED_MD5[f]:
            changed.append(f)

    print()
    if missing:
        print("MISSING:", ", ".join(missing))
    if bad:
        print("BAD PNG:", ", ".join(bad))
    if changed:
        print("CHANGED SINCE CAPTURE:", ", ".join(changed))
    if not missing and not bad and not changed:
        print("Confirmed: the three live PNGs on disk match the screenshots from this session.")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
