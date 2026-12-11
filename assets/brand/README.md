# Aqua Rivals 3D — brand assets

All three files are generated, never hand-edited. Regenerate with:

```
python tools/make_logo.py
```

| File | Size | Use |
|---|---|---|
| `logo_aqua_rivals_3d.png` | 2048×1152, transparent | Intro lockup, splash screens, store art |
| `logo_mark.png` | 1024×1024, transparent | App icon, launcher, social avatar |
| `logo_preview.png` | 1920×1080 | Review only — the lockup on the intro backdrop |

## The idea

The mark is built from the game's own parts, so it belongs to the same world:

- **Luckiest Guy** is the face the game already uses for titles, so the logo
  and the in-game headers are the same voice.
- **AQUA** is white with an ice-blue gradient and a dark ink outline: it holds
  up on the navy intro, on a photo, or on white paper.
- **RIVALS 3D** is drawn in the UI accent cyan (`89, 230, 255`) with wide
  tracking, which reads as the subtitle and keeps the two names distinct.
- The **two fish** are the in-game low-poly fish in the two player colours:
  P1 blue (`82, 184, 255`) facing right, P2 red (`255, 115, 115`) facing left.
  Mirrored, they say "rivals" without a versus badge — one tank, two sides.
- The **waterline** band and the rising **bubbles** are the same two motifs the
  intro already animates, so the static logo and the animation share a grammar.

## Colour values

```
navy        #061626       (6, 22, 38)
accent cyan #59E6FF      (89, 230, 255)
pale cyan   #CEF8FF      (206, 248, 255)
P1 blue     #52B8FF      (82, 184, 255)
P2 red      #FF7373      (255, 115, 115)
```

## Notes

- Everything is drawn at 2× and downsampled once (Pillow only, no other
  dependency), so the edges stay clean at any output size.
- The lockup has no background: it composites onto the intro's own gradient.
- Keep the clear space around it at least the height of the "R" in RIVALS.
