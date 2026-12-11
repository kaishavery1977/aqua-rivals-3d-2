# Phase 1 storyboard — phone-mode boot

Goal: a phone-mode desktop debug run where the window opens at phone aspect,
one tank + home menu appear, and the save round-trips, **before** any Android
packaging.

This is a narrative of what happens when the mobile entry point runs, so the
code we write has a target behavior to hit.

## Start

The user runs the mobile entry point from this folder. That entry point is a
small bootstrap, not a copy of the desktop `main.py`. It imports the existing
desktop game modules and configures them for a phone layout.

What it decides up front:
- Single-player vs AI is the default mode, because the phone user has one set
  of thumbs.
- One active 3D camera, not the desktop dual-display split.
- Phone-shaped window, landscape for a side-swimming game.
- Phone-appropriate default quality, lower than the desktop default.
- A mobile save path that is separate from the desktop save path.

## Boot

The game boots through the existing boot queue, tuned for a smaller screen and
a slower cold start than the desktop.

What the user sees:
- A loading bar, not a blank screen.
- The home menu arriving under a transition when the boot queue finishes.
- One tank and the player camera, not two split screens.

The desktop split-screen path stays in the desktop build. The mobile build
never touches it.

## Menu

The home menu works the same way it does on desktop — it already knows about
single-player and AI difficulty — but it is laid out for a phone-shaped screen
and a single camera.

At this stage the menu is functional, not beautified for phone. That comes in
Phase 5. Here the bar is: the menu opens, the options are reachable, and the
game can start from it.

## Gameplay

When the user starts a single-player vs AI game:
- The active camera follows the mobile player.
- The AI fish behave as they do on desktop, because their code is untouched.
- The existing actions still exist; on a phone they come from touch, which is
  Phase 2. In Phase 1 the game is bootable and the camera and menu work; the
  touch controls come next.

## Save

The save round-trips:
- On desktop, the save still goes where it always went.
- On the mobile bootstrap, the save goes to the mobile save path, which is the
  app's private data dir on a real phone. On the phone-mode desktop debug run,
  that path is a local stand-in for the same idea.
- Save load, save, and reset still validate and clamp, because that code is
  untouched.

## End of Phase 1

Phase 1 is done when:
- the mobile entry point opens a phone-shaped window,
- one tank + home menu appear,
- a single-player vs AI game can start and run under one camera,
- the save round-trips through the mobile save path,
- and none of this required editing the desktop build.

At that point we have proven the core game works on a phone scale. Then we add
touch in Phase 2.
