# Mobile decisions

These are the decisions that shaped the mobile plan. They live here so later
work has a record of why, not just what.

## Desktop stays untouched

The Windows build is a complete, working product. Mobile is a separate target
in its own folder. We do not refactor the desktop game in order to serve
mobile.

## Android-first

Panda3D's Android story is the most real mobile path we have in 2026. iOS is a
later, separate effort if the user asks for it. We do not try to do both at
once.

## Single-player vs AI is the mobile default

A phone user has one set of thumbs, not two keyboards. The existing
`single_player` and `ai_difficulty` settings already model single-player vs AI,
so that is the mobile default. Local two-player on one phone is a later
optional phase.

## Proof before packaging

Phase 1 boots the game on a phone-shaped window with one camera and the home
menu before we touch any Android packaging. Phase 2 makes it playable with
touch before Phase 4. We do not ship an APK that hasn't first booted as a
phone-mode desktop debug run.

## The real gate is Phase 4

The biggest risk is not the game code. It is the Android packaging path. We
treat Phase 4 as a real gate: if it cannot build and boot on a real device, the
mobile deliverable waits on that.

## Mobile is always fullscreen

A phone app has no windowed mode, so fullscreen is not a setting there. The
Android build asks Panda for `fullscreen true`, which p3android turns into
`ANativeActivity_setWindowFlags(AWINDOW_FLAG_FULLSCREEN)`; the manifest theme
(`Theme.NoTitleBar.Fullscreen`) alone stopped hiding the status bar on Android
15/16, which is why the game ran short of the top edge. The settings screen
keeps the FULLSCREEN row on desktop and drops it on Android (VSYNC moves up
into the space), and the stored `fullscreen` flag is written as True on a phone
so nothing downstream can ask for a windowed surface.

## Existing quality knob is our friend

The desktop game already has `QUALITY` and `apply_quality_live`. That is a good
sign for mobile: we do not invent a new performance system; we lean on the
existing one and tune it for phone.
