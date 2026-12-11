"""Game: application state machine, split-screen 3D cameras, input and levels.



This module ties the whole game together.  It owns the two aquariums, the two

players, the camera rig, the menus and the level/timer flow.  The update task is

the only place where per-frame game logic runs.

"""



import gc

import math

import os

import random

import sys

import time



from panda3d.core import (

    AmbientLight, DirectionalLight, PointLight, Vec3,

    WindowProperties, loadPrcFileData,

)



import save_manager  # noqa: E402

import settings  # noqa: E402





def _initial_samples():

    """Anti-aliasing level for the window, from the quality the player saved.



    It has to be decided before ShowBase creates the window, so the save file

    is read here rather than after the game object exists.

    """

    try:

        quality = save_manager.load()["settings"]["quality"]

    except Exception:

        quality = settings.DEFAULT_SETTINGS["quality"]

    return int(settings.QUALITY.get(quality, settings.QUALITY["high"]).get("samples", 0))





_SAMPLES = _initial_samples()





def _initial_vsync():

    """Saved vsync preference - PRC only applies it while the window is made."""

    try:

        return bool(save_manager.load()["settings"].get("vsync", True))

    except Exception:

        return True





_VSYNC = _initial_vsync()



# Engine preferences must be set before ShowBase builds the window.  The

# window size can be overridden for offscreen capture tools, which cannot

# resize a buffer after creation.

_WIN_W = int(os.environ.get("AQUA_WIN_W", "1280"))

_WIN_H = int(os.environ.get("AQUA_WIN_H", "720"))

loadPrcFileData("", "\n".join([

    "win-size %d %d" % (_WIN_W, _WIN_H),

    "window-title Aqua Rivals 3D",

    "textures-power-2 none",

    "textures-auto-power-2 0",

    "framebuffer-multisample %d" % (1 if _SAMPLES else 0),

    "multisamples %d" % _SAMPLES,

    "sync-video %d" % (1 if _VSYNC else 0),

    "show-frame-rate-meter 0",

    "notify-level-display error",

    "notify-level-glgsg error",

]))



from direct.showbase.ShowBase import ShowBase  # noqa: E402



import aquarium  # noqa: E402

import audio  # noqa: E402

import intro  # noqa: E402

import level_manager  # noqa: E402

import menus  # noqa: E402

import player  # noqa: E402

import score_manager  # noqa: E402

import ui  # noqa: E402

import ui_art  # noqa: E402



ALL_KEYS = (

    [chr(c) for c in range(ord("a"), ord("z") + 1)] +

    [str(d) for d in range(10)] +

    ["arrow_up", "arrow_down", "arrow_left", "arrow_right", "space", "enter", "tab",

     "backspace", "comma", "period", "slash", "semicolon", "apostrophe", "minus",

     "equals", "bracket_left", "bracket_right", "backslash", "grave"] +

    ["f%d" % i for i in range(1, 13)] +

    ["shift", "control", "alt"]

)





class Game(ShowBase):

    def __init__(self, headless=False, show_intro=None):

        ShowBase.__init__(self)

        # Panda maps the window the moment it exists, but the screens

        # and the intro take most of a second to build: without this

        # the player looks at an unpainted rectangle, which is the

        # flash at launch.  It is shown again by _reveal_window().

        try:

            self.win.hide()

        except Exception:

            pass

        self.disableMouse()

        self.setBackgroundColor(0.006, 0.028, 0.048, 1.0)

        self.camLens.setNearFar(0.4, 260)

        self.camLens.setFov(settings.CAMERA["fov"])



        self.save = save_manager.load()

        st = self.save["settings"]

        self.single_player = bool(st.get("single_player", False))



        self.state = "menu"

        self.level = None

        self.players = {}

        self.tanks = {}

        self.result = None

        self.time_left = 0.0

        self.elapsed = 0.0

        self.fixed_dt = None

        self.pressed = set()

        self.remap_target = None

        self.level_elapsed = 0.0

        self.spawn_timer = 0.0

        self.ui_timer = 0.0

        self.tip_index = 0

        self.demo = None

        self.showcase = None

        self.window_size = (settings.WIN_W, settings.WIN_H)

        self.cam_pos = {1: Vec3(-13, -25, 2), 2: Vec3(13, -25, 2)}



        self.bindings = {pid: dict(st["bindings"][str(pid)]) for pid in (1, 2)}

        for pid in (1, 2):

            for action, key in self.bindings[pid].items():

                if not isinstance(key, str) or not key:

                    self.bindings[pid][action] = settings.DEFAULT_BINDINGS[pid][action]



        self.audio = audio.AudioManager(self, st["music_volume"], st["sfx_volume"])

        self._build_lights()

        self._setup_cameras()

        self.fader = ui.Fader()

        self.ui_timer = 0.0

        self._font_obj_cache = {}

        ui.init_fonts()

        self.ui = ui.HUD(self)



        self.main_menu = menus.MainMenu(self, "main")

        self.level_select = menus.LevelSelect(self, "levels")

        self.collection = menus.Collection(self, "collection")

        self.how_to = menus.HowToPlay(self, "howto")

        self.settings_screen = menus.Settings(self, "settings")

        self.dev_info_screen = menus.DeveloperInfo(self, "developer")

        self.controls_screen = menus.Controls(self, "controls")

        self.pause_screen = menus.Pause(self, "pause")

        self.results_screen = menus.Results(self, "results")

        self.dev_info_screen = menus.DeveloperInfo(self, "dev_info")

        self.screens = [self.main_menu, self.level_select, self.collection, self.how_to,

                        self.settings_screen, self.dev_info_screen,

                        self.controls_screen, self.pause_screen,

                        self.results_screen]



        self._register_keys()

        self.intro = None

        self._boot_queue = self._make_boot_queue()

        self._boot_total = max(1, len(self._boot_queue))

        if self._wants_intro(show_intro):

            # The intro is the first thing on screen, so the window mode is

            # applied before it starts and the boot work is spread over its

            # loading phase instead of blocking the first frame.

            self.state = "intro"

            self.intro = intro.Intro(self)

            self.intro.prepare()

            self.set_fullscreen(st.get("fullscreen", False), persist=False)

        else:

            self._drain_boot()

            self.set_fullscreen(st.get("fullscreen", False), persist=False)

            self._finish_boot()

        self._reveal_window()

        self.taskMgr.add(self.update, "aqua_update")



    @staticmethod

    def _wants_intro(requested):

        """The startup intro is opt-in, so tools keep the old fast boot.



        Every verification tool constructs ``Game()`` and expects the menu on

        the first frame; an implicit intro would add seconds to each of them.

        ``main.py`` asks for it explicitly, and AQUA_NO_INTRO=1 turns it off

        even there (handy when timing the raw boot).

        """

        if os.environ.get("AQUA_NO_INTRO"):

            return False

        return bool(requested)



    # ==================================================================

    # boot: the same work, either blocking or one job per frame

    # ==================================================================

    def _make_boot_queue(self):

        """Split setup into jobs small enough to run inside one frame.



        A job is one cached-texture decode (~4-70 ms, known up front from

        the PNG header) or one screen build (~40 ms once its textures are

        decoded).  Running them from the intro lets the game finish loading

        while the intro animates, and the loading bar reports real progress

        instead of a timer.  The showcase tank is last because it is the

        only job that cannot be split (~240 ms of geometry); it is built

        while the transition covers the screen.

        """

        queue = []

        try:

            for path in ui_art.prewarm_queue():

                queue.append(("texture", os.path.basename(path),

                              lambda p=path: ui_art.prewarm(p),

                              ui_art.decode_cost(path)))

        except Exception as e:

            print("  boot prewarm list error: %s" % e)

        for screen in (self.level_select, self.collection, self.how_to,

                       self.settings_screen, self.dev_info_screen,

                       self.controls_screen,

                       self.main_menu):

            queue.append(("screen", screen.name,

                          lambda s=screen: self._build_screen(s), 40.0))

        queue.append(("showcase", "showcase", self._build_showcase, 250.0))

        return queue



    def _boot_step(self, index=0):

        """Run one queued boot job.  False once the queue is empty."""

        if not self._boot_queue:

            return False

        label, name, job = self._boot_queue.pop(index)[:3]

        try:

            job()

        except Exception as e:

            print("  boot step %s (%s) failed: %s" % (name, label, e))

        return True



    def _boot_step_batch(self):

        """Run as many queued jobs as fit in this frame's spare time.



        Under vsync a frame is 16.6 ms and the intro itself costs ~4 ms, so

        ~12 ms of work still lands inside one frame.  Jobs that estimate

        under that pair up; a 24 ms panel decode runs alone.  The intro

        reports how much slack the current phase has (``boot_budget``): the

        wordmark phases take one light job, the black and loading screens

        take anything.  Jobs are picked by index so a heavy panel at the

        head of the queue never blocks the cheap work behind it.

        """

        if not self._boot_queue:

            return False

        budget, heavy_ok = 22.0, True

        phase = "cover"

        if self.intro is not None:

            phase = self.intro.phase

            budget, heavy_ok = self.intro.boot_budget()

            # Leave a visible stretch of water for the loading phase: the

            # fill is the showpiece, so most of the boot work waits for the

            # bar instead of finishing invisibly under the wordmark.

            if not heavy_ok and self.boot_progress() >= 0.40:

                return False

        spent = 0.0

        ran = 0

        # One job at a time under the wordmark: a single 9 ms decode plus the

        # ~4 ms render still fits a 16.6 ms frame, two would not.

        limit = 3 if heavy_ok else 1

        while self._boot_queue and ran < limit:

            pick = None

            for i, item in enumerate(self._boot_queue):

                label, name, job, est = item

                # The showcase cannot be split across frames, so it waits

                # for the loading screen's dead time (bar at 100%, nothing

                # left but the minimum display time) or the wipe itself.

                # Building it at the end of the cover froze the wipe for

                # half a second right before the reveal.

                if label == "showcase" and phase not in ("loading", "cover"):

                    continue

                if not heavy_ok and est > budget:

                    continue

                if spent > 0.0 and spent + est > budget:

                    continue

                pick = i

                break

            if pick is None:

                break

            est = self._boot_queue[pick][3]

            started = time.perf_counter()

            if not self._boot_step(pick):

                break

            spent += (time.perf_counter() - started) * 1000.0

            ran += 1

            if spent > budget:

                break

        return ran > 0



    def _drain_boot(self):

        while self._boot_queue:

            self._boot_step()



    def _finish_boot(self):

        """Finish any remaining boot work and open the home screen."""

        self._drain_boot()

        try:

            ui_art.record_prewarm_list()

        except Exception:

            pass

        self.show_menu()

        # A full collection here is invisible - the bar is at 100% or the

        # wipe covers the screen - and keeps a ~25 ms gen-2 pass from landing

        # in the middle of the wipe (measured: it did).  Freezing afterwards

        # leaves the boot heap (fonts, screens, the showcase) out of every

        # later collection, which is the standard startup trick.

        try:

            gc.collect()

            gc.freeze()

        except Exception:

            pass



    def intro_finished(self):

        """Remember that the intro has been seen, for a shorter one next time."""

        st = self.save["settings"]

        if st.get("intro_seen"):

            return

        st["intro_seen"] = True

        self._save()

        self.audio.play_music("menu", self.save["settings"].get("graphics_quality", "medium"), fade=0.6)


    def boot_progress(self):

        """Loading progress in 0..1 for the intro's bar.



        The showcase is excluded from the denominator because it runs behind

        the transition wash: the bar reads 100% when only that job is left.

        """

        total = float(max(1, self._boot_total))

        left = len(self._boot_queue)

        left = max(0, left - 1)

        return min(1.0, max(0.0, 1.0 - left / total))



    def _build_screen(self, screen):

        """Build one menu screen once; safe to call repeatedly."""

        if screen.built:

            return

        try:

            screen.build()

            screen.built = True

        except Exception as e:

            print("  screen prebuild warning (%s): %s" % (screen.name, e))



    def _prebuild_screens(self):

        """Build the menu screens up front so opening one never stalls.



        Each screen costs 45-170 ms to construct because its panels, buttons

        and icons are baked procedurally.  Paying that during boot is

        invisible; paying it on the first click froze the menu for a quarter

        of a second, which read as lag.  Pause and Results are left lazy

        because they need a live match to build against.

        """

        for screen in (self.level_select, self.collection, self.how_to,

                       self.settings_screen, self.dev_info_screen,

                       self.controls_screen,

                       self.main_menu):

            self._build_screen(screen)



    def _build_lights(self):

        ambient = AmbientLight("aqua_ambient")

        ambient.setColor((0.58, 0.70, 0.84, 1))

        self.ambient_np = self.render.attachNewNode(ambient)

        self.render.setLight(self.ambient_np)



        sun = DirectionalLight("aqua_sun")

        sun.setColor((0.58, 0.74, 0.96, 1))

        self.sun_np = self.render.attachNewNode(sun)

        self.sun_np.setPos(8, -20, 16)

        self.sun_np.lookAt(0, 0, 0)

        self.render.setLight(self.sun_np)



    def _setup_cameras(self):

        self.dr1 = self.cam.node().getDisplayRegion(0)

        self.cam2 = self.makeCamera(self.win, camName="cam2", scene=self.render)

        self.dr2 = self.cam2.node().getDisplayRegion(0)

        for cam in (self.cam, self.cam2):

            cam.node().getLens().setFov(settings.CAMERA["fov"])

            cam.node().getLens().setNearFar(0.4, 260)

        self.dr2.setActive(False)

        self.dr1.setDimensions(0, 1, 0, 1)



    def _lens_aspect(self, split):

        width = self.win.getXSize() or settings.WIN_W

        height = self.win.getYSize() or settings.WIN_H

        aspect = (0.5 * width / height) if split else (width / float(height))

        self.cam.node().getLens().setAspectRatio(aspect)

        self.cam2.node().getLens().setAspectRatio(aspect)

        fov = settings.CAMERA["fov"]

        if not split:

            # Full-screen views keep the 16:9 vertical field of view.  The HUD

            # is laid out for 16:9 and scales with height, so a fixed

            # horizontal FOV would show raw background above the tank in

            # taller windows (the old 1024x768 probe measured a 7% bar).

            vfov = 2.0 * math.atan(

                math.tan(math.radians(fov) * 0.5) / (16.0 / 9.0))

            fov = math.degrees(2.0 * math.atan(

                math.tan(vfov * 0.5) * aspect))

        self.cam.node().getLens().setFov(fov)

        self.cam2.node().getLens().setFov(fov)



    def _build_showcase(self):

        """A beauty-shot aquarium living behind the menus."""

        try:

            self.showcase = aquarium.Aquarium(self, 1, self.save["settings"]["quality"],

                                            showcase=True, center=0.0)

        except Exception as e:

            print(f"  Showcase creation error: {e}")

            import traceback; traceback.print_exc()

            return

        try:

            light = PointLight("showcase_light")

            light.setColor((0.95, 1.0, 1.0, 1))

            light.setAttenuation(Vec3(1, 0, 0.0035))

            lnp = self.showcase.root.attachNewNode(light)

            lnp.setPos(0, -1, 6.3)

            self.showcase.root.setLight(lnp)

        except Exception as e:

            print(f"  Showcase light error: {e}")

        # Spawn two schools of 3 fish each: a blue tetra school on the right

        # and a coral angel school on the left, swimming in opposite

        # directions.  The old common-guppy pick painted the whole menu

        # yellow; the showcase now leads with colour.

        try:

            # Right side schools - both colourful species stay in the clear

            # part of the menu tank instead of hiding behind the panel.

            self.showcase._spawn_school(settings.SPECIES_BY_ID["tetra"],

                                        right_side=True, count=4)

            self.showcase._spawn_school(settings.SPECIES_BY_ID["angel"],

                                        right_side=True, count=3)

        except Exception as e:

            print(f"  Showcase school spawn error: {e}")

            import traceback; traceback.print_exc()

        try:

            # Two background schools against the back wall, behind the reef.

            # They swim in their own deeper volume and are scaled down, so

            # they read as distance instead of as fish that escaped from the

            # foreground tank.  The menu water is 2.4x wider than a tank, and

            # without these the wide middle looked empty.

            far_back = {"x": 13.5, "y_min": 2.7, "y_max": 4.1,

                        "z_min": -2.4, "z_max": 5.4}

            far_upper = {"x": 13.5, "y_min": 2.3, "y_max": 3.5,

                         "z_min": 0.6, "z_max": 5.8}

            far_fish = self.showcase._spawn_school(

                settings.SPECIES_BY_ID["danio"], right_side=False, count=4,

                bounds=far_back, size_scale=0.60)

            far_fish += self.showcase._spawn_school(

                settings.SPECIES_BY_ID["minnow"], right_side=True, count=3,

                bounds=far_upper, size_scale=0.68)

            # Water between the camera and a far fish scatters blue into it;

            # one colour scale per fish, applied once, is enough to settle

            # them behind the foreground schools instead of beside them.

            for f in far_fish:

                if f.node is not None and not f.node.isEmpty():

                    f.node.setColorScale(0.70, 0.83, 0.97, 1.0)

        except Exception as e:

            print(f"  Showcase background school error: {e}")

            import traceback; traceback.print_exc()

        self.showcase.add_decoration(settings.DECORATIONS[0])

        self.showcase.add_decoration(settings.DECORATIONS[3])

        self.showcase.add_decoration(settings.DECORATIONS[1])

        try:

            self.showcase.root.show()

        except Exception as e:

            print(f"  Showcase root show error: {e}")



    # ==================================================================

    # input

    # ==================================================================

    def _register_keys(self):

        for key in ALL_KEYS:

            self.accept(key, self._on_key_down, [key])

            self.accept(key + "-up", self._on_key_up, [key])

        self.accept("escape", self._on_escape)

        self.accept("f11", self._on_f11)

        self.accept("f12", self._on_f12)

        self.accept("mouse1", self._on_mouse1)

        self.accept("window-event", self._on_window_event)



    def _on_mouse1(self):

        """A click skips the startup intro; buttons handle themselves later."""

        if self.state == "intro":

            self.skip_intro()



    def skip_intro(self):

        """Cut to the transition.  The remaining boot work runs under the

        wash, so the menu still arrives fully built."""

        if self.intro is not None and self.state == "intro":

            self.intro.skip()



    def _on_key_down(self, key):

        if self.state == "intro":

            self.skip_intro()

            return

        if self.remap_target is not None:

            self._complete_remap(key)

            return

        if self.state not in ("play", "demo", "pause"):

            return

        self.pressed.add(key)

        if self.state != "play":

            return

        for pid in (1, 2):

            action = self._action_for(pid, key)

            if action is None:

                continue

            player_obj = self.players.get(pid)

            if player_obj is None or player_obj.is_ai:

                continue

            if player_obj.panel is not None:

                player_obj.panel.handle(action)

            elif action == "action":

                player_obj.on_action()

            elif action == "interact":

                player_obj.on_interact()



    def _on_key_up(self, key):

        self.pressed.discard(key)



    def _action_for(self, pid, key):

        for action, bound in self.bindings[pid].items():

            if bound == key:

                return action

        return None



    def _on_escape(self):

        if self.state == "intro":

            self.skip_intro()

            return

        if self.remap_target is not None:

            self.remap_target = None

            self.controls_screen.hint.setText("Remap cancelled")

            return

        if self.state == "play":

            self.pause()

        elif self.state == "pause":

            self.resume()

        elif self.state == "demo":

            self.show_menu()

        elif self.state == "developer":

            self.close_developer_info()

        elif self.state == "controls":

            self.close_controls(getattr(self.controls_screen, "return_to", "settings"))

        elif self.state == "results":

            self.show_menu()

        elif self.state == "settings":

            self.close_settings(getattr(self.settings_screen, "return_to", "menu"))



    def _on_f11(self):

        if self.state in ("intro", "play", "demo", "menu", "level_select"):

            self.toggle_fullscreen()



    def key_label(self, pid, action):

        key = self.bindings[pid].get(action, "")

        label = settings.KEY_LABELS.get(key)

        if label:

            return label

        if key.startswith("arrow_"):

            return key[6:].upper()

        return key.upper()



    # ------------------------------------------------------------------

    def begin_remap(self, pid, action, screen):

        self.remap_target = (pid, action, screen)



    def _complete_remap(self, key):

        pid, action, screen = self.remap_target

        self.remap_target = None

        if key in ("escape", "f11"):

            screen.hint.setText("That key is reserved")

            return

        for other_pid in (1, 2):

            for other_action, bound in list(self.bindings[other_pid].items()):

                if bound == key and not (other_pid == pid and other_action == action):

                    self.bindings[other_pid][other_action] = (

                        settings.DEFAULT_BINDINGS[other_pid][other_action] + "_")

        self.bindings[pid][action] = key

        # if the fallback produced an invalid key, restore real defaults

        for other_pid in (1, 2):

            for a in settings.ACTIONS:

                bound = self.bindings[other_pid][a]

                if bound.endswith("_") and bound not in ALL_KEYS:

                    self.bindings[other_pid][a] = settings.DEFAULT_BINDINGS[other_pid][a]

        self._persist_bindings()

        screen.on_key(pid, action, key)

        self.audio.play("ui_click")



    def _persist_bindings(self):

        self.save["settings"]["bindings"] = {

            str(pid): dict(self.bindings[pid]) for pid in (1, 2)}

        save_manager.save(self.save)



    def reset_bindings(self):

        self.bindings = {pid: dict(settings.DEFAULT_BINDINGS[pid]) for pid in (1, 2)}

        self._persist_bindings()

        self.controls_screen.refresh()

        self.controls_screen.hint.setText("Default controls restored")



    # ==================================================================

    # save / settings

    # ==================================================================

    def _save(self):

        save_manager.save(self.save)



    def set_volume(self, which, value, save=True, refresh=True):

        """Set a volume directly.  Sliders preview with ``save=False`` and

        commit once on release, so dragging never writes the save file on

        every frame."""

        st = self.save["settings"]

        key = "music_volume" if which == "music" else "sfx_volume"

        st[key] = max(0.0, min(1.0, round(float(value), 2)))

        self.audio.set_volumes(st["music_volume"], st["sfx_volume"])

        if save:

            self._save()

        if refresh:

            self.settings_screen.refresh()



    def adjust_volume(self, which, delta):

        st = self.save["settings"]

        key = "music_volume" if which == "music" else "sfx_volume"

        self.set_volume(which, st[key] + delta)



    def toggle_vsync(self):

        """VSYNC can only be changed by the window at creation, so the choice

        is stored and picked up by the PRC settings on the next launch."""

        st = self.save["settings"]

        st["vsync"] = not bool(st.get("vsync", True))

        self._save()

        try:

            self.settings_screen.refresh()

        except Exception:

            pass

        message = "VSYNC %s  (applies next launch)" % ("ON" if st["vsync"] else "OFF")

        self.feedback(1, message)

        self.feedback(2, message)



    def cycle_graphics_quality(self, direction):

        """Cycle the effect quality: low -> medium -> high -> ultra -> low."""

        st = self.save["settings"]

        names = settings.GRAPHICS_QUALITY_LEVELS

        cur = settings.graphics_quality_name(st.get("graphics_quality", "medium"))

        idx = (names.index(cur) + direction) % len(names)

        st["graphics_quality"] = names[idx]

        save_manager.save(self.save)

        self.apply_quality_live()

        self.settings_screen.refresh()



    def cycle_quality(self, direction):

        names = list(settings.QUALITY.keys())

        st = self.save["settings"]

        idx = (names.index(st["quality"]) + direction) % len(names)

        st["quality"] = names[idx]

        save_manager.save(self.save)

        self.apply_quality_live()

        self.settings_screen.refresh()



    def apply_quality_live(self):

        """Re-apply bubbles, plants, caustics and fish detail to what is on

        screen, so changing the quality setting does not need a restart."""

        quality = settings.QUALITY.get(self.save["settings"]["quality"],

                                       settings.QUALITY["high"])

        graphics_quality = self.save["settings"].get("graphics_quality", "medium")

        # Map graphics quality to effect levels

        if graphics_quality == "low":

            bubble_count = 12

            plants_enabled = False

            caustics_enabled = False

            fish_wave = False

        elif graphics_quality == "medium":

            bubble_count = 30

            plants_enabled = True

            caustics_enabled = True   # static texture only

            fish_wave = False

        elif graphics_quality == "high":

            bubble_count = 48

            plants_enabled = True

            caustics_enabled = True   # animated

            fish_wave = True

        else:  # ultra

            bubble_count = 120

            plants_enabled = True

            caustics_enabled = True   # full effects

            fish_wave = True



        if self.showcase is not None:

            self.showcase.apply_quality(quality, bubble_count, plants_enabled,

                                        caustics_enabled, fish_wave,

                                        graphics_quality=graphics_quality)

        for tank in self.tanks.values():

            tank.apply_quality(quality, bubble_count, plants_enabled,

                               caustics_enabled, fish_wave,

                               graphics_quality=graphics_quality)

        for player_obj in self.players.values():

            for owned in player_obj.owned:

                owned.set_detail(quality["fish_detail"])

                # also apply graphics-quality fish detail if needed

                if hasattr(owned, 'set_graphics_quality'):

                    owned.set_graphics_quality(graphics_quality)



    def toggle_fullscreen(self):

        # F11 can auto-repeat while held, and some laptops deliver it for

        # Fn key combinations.  Ignore repeats so the window is never resized

        # twice in a row (which is what produced the 1-2 s flash).

        now = time.perf_counter()

        if now - getattr(self, "_last_fs_toggle", 0.0) < 0.4:

            return

        self._last_fs_toggle = now

        self.set_fullscreen(not self.save["settings"]["fullscreen"])



    # A macOS window origin is measured from the top of the desktop, so y=0
    # hides the title bar under the menu bar with nothing left to grab.  The
    # same inset is what a centred window has to clear on the way back.
    TOP_INSET = 28 if sys.platform == "darwin" else 0

    # The menus are laid out for 1440x720 design units; below this a screen is
    # too small to show a usable window at all.
    MIN_WINDOW_W = 640
    MIN_WINDOW_H = 360

    def display_size(self):

        """The desktop size, in the units window properties are measured in.

        Panda reports the pipe's display in physical pixels, while a window
        property is a point on a Retina Mac, so the two differ by the scale
        factor.  The ratio between the framebuffer and the window's own
        reported size is that factor; dividing it out is a no-op on Windows
        and stops a fullscreen window becoming twice the size of the screen.
        """

        try:

            width = self.pipe.getDisplayWidth()

            height = self.pipe.getDisplayHeight()

        except Exception:

            width = height = 0

        if not width or not height:

            width, height = settings.WIN_W, settings.WIN_H

        scale = self._display_scale()

        return max(1, int(width / scale)), max(1, int(height / scale))



    def _display_scale(self):

        """Framebuffer pixels per window point: 1.0 everywhere but Retina."""

        try:

            points = self.win.getProperties().getXSize()

            pixels = self.win.getXSize()

        except Exception:

            return 1.0

        if not points or not pixels:

            return 1.0

        scale = pixels / float(points)

        # Only a fractional backing store is meaningful.  Anything else means
        # these two numbers describe different things on this driver, and 1.0
        # is the safe answer: it is what Windows always wants.
        return scale if 1.4 <= scale <= 3.5 else 1.0



    def windowed_geometry(self):

        """Windowed size and position to restore, centred on the first run."""

        st = self.save["settings"]

        width = int(st.get("window_width") or settings.WIN_W)

        height = int(st.get("window_height") or settings.WIN_H)

        display_w, display_h = self.display_size()

        width = max(self.MIN_WINDOW_W, min(width, display_w))

        height = max(self.MIN_WINDOW_H, min(height, display_h))

        x, y = st.get("window_x"), st.get("window_y")

        if x is None or y is None:

            centred_y = (display_h - height) // 2

            return (width, height, max(0, (display_w - width) // 2),
                    max(self.TOP_INSET, centred_y))

        # A remembered position must leave the window reachable: at least
        # 160 px of title bar inside the desktop, and on macOS never above the
        # menu bar, which is where a window saved on another display lands.
        x = max(160 - width, min(int(x), max(0, display_w - 160)))

        y = max(self.TOP_INSET, min(int(y), max(self.TOP_INSET, display_h - 120)))

        return width, height, x, y



    def capture_window_geometry(self):

        """Remember where the windowed window is, so next launch reopens there."""

        if self.save["settings"]["fullscreen"]:

            return

        try:

            width, height = self.win.getXSize(), self.win.getYSize()

            # On the way out the window can already be torn down or minimised;

            # never persist a degenerate size or the next launch opens tiny.

            if not width or not height or width < 480 or height < 270:

                return

            props = self.win.getProperties()

            st = self.save["settings"]

            # Store window units, not framebuffer pixels.  On a Retina Mac the
            # backing store is twice the window, so restoring 2560 would open
            # a window twice the size of the screen next launch.
            scale = self._display_scale()

            st["window_width"] = max(1, int(round(width / scale)))

            st["window_height"] = max(1, int(round(height / scale)))

            st["window_x"] = int(props.getXOrigin())

            st["window_y"] = int(props.getYOrigin())

        except Exception:

            # offscreen buffers and some drivers do not expose window geometry

            pass



    def userExit(self, hard=True):

        """Save and leave at once.



        Everything that matters (progress, window geometry) is flushed first,

        then the window is hidden and the process ends.  Waiting for Panda's

        full teardown - audio device close, GL context release, hundreds of

        nodes - is what made QUIT sit on a frozen frame for a few seconds.



        ``hard=False`` uses Panda's normal exit instead, which raises

        ``SystemExit`` so the verification tools can print their verdict and

        clean up their scratch files.

        """

        if getattr(self, "_exiting", False):

            return

        self._exiting = True

        try:

            self.capture_window_geometry()

            save_manager.save(self.save)

        except Exception:

            pass

        if not hard:

            ShowBase.userExit(self)

            return

        try:

            self.audio.shutdown()

        except Exception:

            pass

        try:

            # Hide first so the desktop comes back immediately instead of

            # showing a "not responding" window while teardown runs.

            self.win.hide()

            self.graphicsEngine.renderFrame()

        except Exception:

            pass

        try:

            sys.stdout.flush()

            sys.stderr.flush()

        except Exception:

            pass

        os._exit(0)



    def set_fullscreen(self, enabled, persist=True):

        enabled = bool(enabled)

        if enabled and not self.save["settings"]["fullscreen"]:

            self.capture_window_geometry()

        self.save["settings"]["fullscreen"] = enabled

        width, height = self.display_size()

        props = WindowProperties()

        if enabled:

            # Borderless fullscreen, not exclusive fullscreen.

            #

            # Exclusive mode (setFullscreen(True)) hands the display over to

            # the game, so every Windows overlay - the volume/brightness OSD

            # that appears when an Fn key is pressed, UAC, notifications -

            # forces a display-mode round trip and the screen flashes for a

            # second or two.  It also makes leaving the game wait for the

            # desktop mode to come back.  A borderless window at the desktop

            # size looks identical but stays inside the normal desktop, so

            # overlays and Alt+Tab are instant and nothing flickers.

            if sys.platform == "darwin":

                # macOS enters a real fullscreen window of its own accord.
                # Setting the borderless flags as well makes the Cocoa backend
                # treat it as a decorated-less frame parked under the menu
                # bar, so only the fullscreen flag is set here.

                props.setFullscreen(True)

            else:

                props.setUndecorated(True)

                props.setFullscreen(False)

                props.setOrigin(0, 0)

                props.setSize(width, height)

                props.setZOrder(WindowProperties.ZNormal)

                props.setForeground(True)

        else:

            win_w, win_h, win_x, win_y = self.windowed_geometry()

            props.setUndecorated(False)

            props.setFullscreen(False)

            props.setSize(win_w, win_h)

            props.setOrigin(win_x, win_y)

            props.setZOrder(WindowProperties.ZNormal)

        # At boot, main.py has already asked for this mode before Panda

        # created the window, so the window is usually in it already.

        # Restyling a visible window is what makes it flash, so only ask

        # when something would actually change.

        request = True

        if not persist:

            try:

                current = self.win.getProperties()

                request = not (

                    current.getUndecorated() == props.getUndecorated()

                    and current.getFullscreen() == props.getFullscreen()

                    and current.getSize() == props.getSize()

                    and current.getOrigin() == props.getOrigin())

            except Exception:

                request = True

        if request and hasattr(self.win, "requestProperties"):

            self.win.requestProperties(props)

        self._lens_aspect(self.state in ("play", "demo", "pause", "results"))

        if persist:

            self._save()

            self.settings_screen.refresh()



    def _reveal_window(self):

        """Map the window with a frame already rendered into it.



        Rendering does not need the window to be visible, so the intro's

        first frame is drawn while it is still hidden and the window is

        mapped on top of a painted buffer.  Two frames, ~8 ms, and the

        desktop never shows through.

        """

        try:

            self.graphicsEngine.renderFrame()

            self.win.show()

            self.graphicsEngine.renderFrame()

        except Exception:

            pass



    def _on_window_event(self, window):

        if window is self.win:

            self.capture_window_geometry()



    def _sync_window_aspect(self):

        # A fullscreen switch changes the window size a frame or two after the

        # request, so watch it instead of recomputing the aspect too early.

        size = (self.win.getXSize(), self.win.getYSize())

        if size != self.window_size:

            self.window_size = size

            self._lens_aspect(self.state in ("play", "demo", "pause", "results"))



    def reset_progress(self):

        self.save = save_manager.reset()

        self.bindings = {pid: dict(self.save["settings"]["bindings"][str(pid)])

                         for pid in (1, 2)}

        self.audio.set_volumes(self.save["settings"]["music_volume"],

                               self.save["settings"]["sfx_volume"])

        self.feedback(1, "Progress reset", "error")

        self.feedback(2, "Progress reset", "error")



    # ==================================================================

    # menus and state transitions

    # ==================================================================

    def _hide_screens(self):

        for screen in self.screens:

            screen.hide()



    def finish_transition(self):

        """Snap the screen motion and the fader to their end state.



        Tests and documentation screenshots call this so a capture never

        lands halfway through a reveal.

        """

        for screen in self.screens:

            ui.finish_reveal(screen.root)

        self.fader.finish()



    def show_menu(self):

        self._clear_level()

        self.state = "menu"

        self.single_player = bool(self.save["settings"].get("single_player", False))

        self._hide_screens()

        # Teardown the previous HUD before it is replaced. The HUD owns a
        # custom update task and several scene-graph nodes (objective cards,
        # progress fills, toast chips, tip/announce text); without release()
        # they accumulate on every menu -> level -> results -> menu turn and
        # push the native heap past the 64 MB cap on Android.
        self.ui.release()

        self.main_menu.show()

        self._full_screen_camera()

        self.ui.hide()

        # The menu theme swells in under the water wipe instead of starting

        # at full volume the instant the intro ends.

        self.audio.play_music("menu", self.save["settings"].get("graphics_quality", "medium"),

                              fade=0.9)

        self.elapsed = 0.0



    def start_local_multiplayer(self):

        """Start the existing local two-player campaign explicitly."""

        st = self.save["settings"]

        st["single_player"] = False

        self.single_player = False

        self._save()

        if hasattr(self, "main_menu"):

            self.main_menu.refresh()

        self.continue_campaign()



    def show_level_select(self):

        self._clear_level()

        self.state = "level_select"

        self._hide_screens()

        self.level_select.show()

        self._full_screen_camera()

        self.ui.hide()

        self.audio.play_music("menu", self.save["settings"].get("graphics_quality", "medium"))



    def show_collection(self):

        self._clear_level()

        self.state = "collection"

        self._hide_screens()

        self.collection.show()

        self._full_screen_camera()

        self.ui.hide()

        self.audio.play_music("menu", self.save["settings"].get("graphics_quality", "medium"))



    def show_how_to(self):

        self._clear_level()

        self.state = "howto"

        self._hide_screens()

        self.how_to.show()

        self._full_screen_camera()

        self.ui.hide()

        self.audio.play_music("menu", self.save["settings"].get("graphics_quality", "medium"))



    def show_settings(self):

        self.open_settings("menu")



    def open_settings(self, return_to="menu"):

        self.state = "settings"

        self._hide_screens()

        self.settings_screen.show(return_to)

        self.audio.play_music("menu", self.save["settings"].get("graphics_quality", "medium"))


    def close_settings(self, return_to):
        if return_to == "pause" and self.level is not None:
            self.state = "pause"
            self._hide_screens()
            # Tear down the in-level HUD before the pause card appears.
            self.ui.release()
            self.pause_screen.show()
        else:
            self.show_menu()



    def show_developer_info(self):

        self.state = "developer"

        self._hide_screens()

        self.dev_info_screen.show()



    def close_developer_info(self):

        """Back to Settings, honouring whether it came from the menu or a pause."""

        self.state = "settings"

        self._hide_screens()

        self.settings_screen.show(getattr(self.settings_screen, "return_to", "menu"))



    def show_controls(self):

        self.state = "controls"

        self._hide_screens()

        self.controls_screen.show("settings")



    def close_controls(self, return_to):

        self.state = "settings"

        self._hide_screens()

        self.settings_screen.show(return_to)



    def pause_settings(self):

        self.open_settings("pause")



    def continue_campaign(self):

        try:

            unlocked = self.save.get("unlocked_levels", [1])

            completed = self.save.get("completed_levels", [])

            target = 1

            for lid in unlocked:

                if lid not in completed:

                    target = lid

                    break

            else:

                target = max(unlocked) if unlocked else 1

            self.start_level(target)

        except Exception as e:

            print(f"continue_campaign error: {e}")

            import traceback; traceback.print_exc()

            self.show_menu()



    def start_single_player(self):

        """Start a single player campaign against AI opponent."""

        st = self.save["settings"]

        st["single_player"] = True

        self.single_player = True

        save_manager.save(self.save)

        if hasattr(self, "main_menu"):

            self.main_menu.refresh()

        self.continue_campaign()



    def pause(self):

        if self.state != "play":

            return

        self.state = "pause"

        self.pressed.clear()

        self._hide_screens()

        self.pause_screen.show()

        self.audio.play("ui_click")



    def resume(self):

        if self.state != "pause":

            return

        self.state = "play"

        self._hide_screens()



    def toggle_mute(self):

        st = self.save["settings"]

        st["music_volume"] = 0.0 if st["music_volume"] > 0 else 0.55

        st["sfx_volume"] = 0.0 if st["sfx_volume"] > 0 else 0.8

        self.audio.set_volumes(st["music_volume"], st["sfx_volume"])

        self._save()



    def toggle_single_player(self):

        self.set_single_player(not bool(self.save["settings"].get("single_player", False)))



    def set_single_player(self, enabled):

        enabled = bool(enabled)

        self.save["settings"]["single_player"] = enabled

        # Mode changes affect the next match, never mutate active player/tank

        # objects while a match is paused or showing its results.

        if self.state not in ("play", "pause", "results"):

            self.single_player = enabled

        self._save()

        if hasattr(self, "settings_screen"):

            self.settings_screen.refresh()

        if hasattr(self, "main_menu"):

            self.main_menu.refresh()



    def quit_to_menu(self):

        self.show_menu()



    def cycle_ai_difficulty(self, direction=1):

        """Cycle the single-player AI strength: easy -> normal -> hard."""

        st = self.save["settings"]

        current = st.get("ai_difficulty", "normal")

        try:

            index = settings.AI_DIFFICULTIES.index(current)

        except ValueError:

            index = 1

        step = 1 if direction >= 0 else -1

        st["ai_difficulty"] = settings.AI_DIFFICULTIES[

            (index + step) % len(settings.AI_DIFFICULTIES)]

        self._save()

        if hasattr(self, "settings_screen"):

            self.settings_screen.refresh()



    def quit_game(self):

        # userExit() flushes the save, hides the window and ends the process.

        self.userExit()



    # ==================================================================

    # level lifecycle

    # ==================================================================

    def _show_showcase(self, visible):

        """The menu beauty tank is expensive, so it is kept out of the scene

        while a match renders two full aquariums of its own."""

        if self.showcase is None:

            return

        if visible:

            self.showcase.root.show()

        else:

            self.showcase.root.hide()



    def _clear_level(self):

        self._show_showcase(True)

        for pid in (1, 2):

            player_obj = self.players.get(pid)

            if player_obj is not None and player_obj.panel is not None:

                player_obj.panel.destroy()

        for tank in self.tanks.values():

            if tank is not None:

                tank.cleanup()

        self.players = {}

        self.tanks = {}

        self.level = None

        self.demo = None

        self.pressed.clear()





    def start_level(self, level_id):

        level = level_manager.get_level(level_id)

        if level is None:

            return

        self._clear_level()

        self.state = "play"

        self.result = None

        self.level = level

        self.level_elapsed = 0.0

        self.time_left = float(level["timer"])

        self.spawn_timer = 1.2

        self.tip_index = 0

        self.ui_timer = 0.0

        self.pressed.clear()



        single_player = bool(self.save["settings"].get("single_player", False))

        self.single_player = single_player

        quality = self.save["settings"]["quality"]



        # Create aquariums based on mode.

        # Multiplayer: two separate tanks.  Single player: one shared tank.

        if single_player:

            self.tanks = {1: aquarium.Aquarium(self, 1, quality)}

        else:

            self.tanks = {pid: aquarium.Aquarium(self, pid, quality) for pid in (1, 2)}

            for pid, tank in self.tanks.items():

                light = PointLight("tank_light_%d" % pid)

                light.setColor((0.92, 0.99, 1.0, 1))

                light.setAttenuation(Vec3(1, 0, 0.0036))

                lnp = tank.root.attachNewNode(light)

                lnp.setPos(0, -1.0, 6.3)

                tank.root.setLight(lnp)



        # Create players for the chosen mode.

        if single_player:

            # P1 is human, P2 is AI, both share the single tank.

            self.players = {

                1: player.Player(self, 1, self.tanks[1], is_ai=False),

                2: player.Player(self, 2, self.tanks[1], is_ai=True),

            }

        else:

            self.players = {pid: player.Player(self, pid, self.tanks[pid]) for pid in (1, 2)}



        # Initialize players for this level (position, mission, score, etc.).

        for pid in (1, 2):

            self.players[pid].begin_level(level)



        # Setup cameras for the chosen mode.

        # Both cameras need a valid position before _aim_cameras() runs.

        # Multiplayer: each player gets its own tank and camera.  Single player:

        # one shared tank, two player objects, but P2 is AI and only P1 is

        # followed by the single full-screen camera.

        if single_player:

            self._full_screen_camera()

            self.cam_pos = {

                1: Vec3(settings.TANK["center_x"][1], -settings.CAMERA["distance"],

                        settings.CAMERA["height"]),

                2: Vec3(settings.TANK["center_x"][1], -settings.CAMERA["distance"],

                        settings.CAMERA["height"]),

            }

        else:

            self._split_cameras()

            for pid in (1, 2):

                self.cam_pos[pid] = Vec3(

                    settings.TANK["center_x"][pid], -settings.CAMERA["distance"],

                    settings.CAMERA["height"])





        self._aim_cameras(1.0)



        self.ui.set_split_screen(not single_player)

        self.ui.set_level(level)

        self.ui.hide()

        self._hide_screens()

        self.ui.show()

        self.ui.refresh()

        self._show_showcase(False)

        self.apply_quality_live()

        self.audio.play_music("game")

        self.audio.play("unlock")



        for rarity in ("common", "common", "uncommon"):

            for tank in self.tanks.values():

                tank.spawn_wild(rarity)



        self.ui.announce("LEVEL %d  -  %s" % (level["id"], level["name"].upper()),

                         settings.UI["accent"], 2.6)



        self.fader.alpha = 0.85

        self.fader.frame.setColor(0.0, 0.02, 0.04, 0.85)

        self.fader.fade_in(4.0)



    def restart_level(self):

        if self.level is not None:

            self.start_level(self.level["id"])



    def next_level(self):

        if self.level is None:

            return

        nid = level_manager.next_level_id(self.level["id"])

        if nid is not None:

            self.start_level(nid)



    def end_level(self, reason="time"):

        if self.state != "play" or self.level is None:

            return

        self.state = "results"

        self.pressed.clear()

        for p in self.players.values():

            if p.panel is not None:

                p.panel.destroy()

                p.panel = None

        self.result = score_manager.MatchResult(self.level, self.players[1],

                                                self.players[2], reason)

        summary = self.result.apply(self.save)

        self._save()

        self.audio.stop_music()

        self.audio.play("victory" if summary["winner"] else "mission")

        self.ui.announce("", settings.UI["white"], 0.1)

        self._hide_screens()

        self.results_screen.show()
        # Tear down the in-play HUD before the results card takes over.
        self.ui.release()

        self._show_winner_camera()

        self.ui.hide()



    def _show_winner_camera(self):

        self.ui.set_split_screen(False)

        self.dr2.setActive(False)

        self.dr1.setDimensions(0, 1, 0, 1)

        self._lens_aspect(False)

        winner = self.result.winner if self.result else 1

        pid = 2 if winner == 2 else 1

        player_obj = self.players.get(pid)

        tank_pid = player_obj.tank.pid if player_obj and player_obj.tank else pid

        center = settings.TANK["center_x"][tank_pid]

        # Tighter than the gameplay camera: at distance 41 the 44-degree lens

        # sees +-16.6 units, just past the tank's +-16 wall, so the strip past

        # each edge was raw background (1.18% of the results frame).  At 37.5

        # it sees +-15.2 and the tank covers the full window.

        self.cam.setPos(center, -33.0, 2.0)

        self.cam.lookAt(center, 0, 0.4)



    def _split_cameras(self):

        self.ui.set_split_screen(True)

        self.dr1.setDimensions(0, 0.5, 0, 1)

        self.dr1.setActive(True)

        self.dr2.setDimensions(0.5, 1, 0, 1)

        self.dr2.setActive(True)

        self._lens_aspect(True)



    def _full_screen_camera(self):

        if self.state in ("play", "pause", "results"):

            self.ui.set_split_screen(False)

        self.dr1.setDimensions(0, 1, 0, 1)

        self.dr1.setActive(True)

        self.dr2.setActive(False)

        self._lens_aspect(False)



    def _aim_cameras(self, dt):

        single_player_view = (self.single_player and

                              self.state in ("play", "pause", "results"))

        camera_players = (1,) if single_player_view else (1, 2)

        for pid in camera_players:

            player_obj = self.players.get(pid)

            if player_obj is None:

                continue

            cam = self.cam if pid == 1 else self.cam2

            tank_pid = player_obj.tank.pid

            center = settings.TANK["center_x"][tank_pid]

            target_x = center + player_obj.pos.x * settings.CAMERA["follow_x"]

            target_z = settings.CAMERA["height"] + player_obj.pos.z * settings.CAMERA["follow_z"]

            want = Vec3(target_x, -settings.CAMERA["distance"], target_z)

            current = self.cam_pos[pid]

            blend = min(1.0, dt * 4.0)

            current = Vec3(current[0], current[1], current[2])

            current = Vec3(

                current[0] + (want[0] - current[0]) * blend,

                current[1] + (want[1] - current[1]) * blend,

                current[2] + (want[2] - current[2]) * blend,

            )

            cam.setPos(current)

            cam.lookAt(target_x, 1.0,

                       settings.CAMERA["look_z"] + player_obj.pos.z * 0.30)



    # ==================================================================

    # player actions from the world

    # ==================================================================

    def feedback(self, pid, message, kind="info"):

        self.ui.toast(pid, message, kind)



    def on_species_owned(self, player_obj, spec):

        discovered = self.save.setdefault("discoveries", [])

        if spec["id"] in discovered:

            return

        discovered.append(spec["id"])

        discovered.sort()

        player_obj.add_coins(50, earned=True)

        player_obj.add_score(30)

        self.ui.toast(player_obj.pid, "NEW SPECIES: %s  +50 coins" % spec["name"],

                       "coin")

        self.audio.play("unlock", pid=player_obj.pid)







    # ==================================================================

    # demo

    # ==================================================================

    def start_demo(self):

        import demo

        self._clear_level()

        level = settings.LEVEL_BY_ID[5]

        self.state = "demo"

        self.single_player = False

        self.level = level

        self.level_elapsed = 0.0

        self.time_left = 60.0

        self.spawn_timer = 0.6

        self.pressed.clear()

        quality = self.save["settings"]["quality"]

        self.tanks = {pid: aquarium.Aquarium(self, pid, quality) for pid in (1, 2)}

        for pid, tank in self.tanks.items():

            light = PointLight("tank_light_%d" % pid)

            light.setColor((0.92, 0.99, 1.0, 1))

            light.setAttenuation(Vec3(1, 0, 0.0036))

            lnp = tank.root.attachNewNode(light)

            lnp.setPos(0, -1.0, 6.3)

            tank.root.setLight(lnp)

        self.players = {pid: player.Player(self, pid, self.tanks[pid]) for pid in (1, 2)}

        for pid in (1, 2):

            self.players[pid].begin_level(level)

        self._split_cameras()

        self._aim_cameras(1.0)

        self._show_showcase(False)

        self.ui.set_split_screen(True)

        self.ui.set_level(level)

        self._hide_screens()

        self.ui.show()

        self.ui.refresh()

        self.audio.play_music("game")

        for rarity in ("common", "common", "uncommon", "rare"):

            for tank in self.tanks.values():

                tank.spawn_wild(rarity)

        self.demo = demo.DemoDirector(self)



    # ==================================================================

    # per-frame update

    # ==================================================================

    def update(self, task):

        dt = self.fixed_dt if self.fixed_dt else min(0.05, max(0.0, self.clock.getDt()))

        self._sync_window_aspect()

        self.elapsed += dt

        self.fader.update(dt)

        self.audio.update(dt)



        if self.intro is not None and not self.intro.done:

            # Runs through the hand-off too: the water wipe continues after

            # show_menu() has already switched the state to "menu".

            self.intro.update(dt)

        if self.state == "intro":

            # Boot work is spread over the intro: cheap jobs ride along

            # under the wordmark, the heavy ones wait for the loading

            # screen.  The intro decides the budget per phase.

            self._boot_step_batch()

            return task.cont

        if self.state in ("menu", "level_select", "collection", "howto", "settings",

                          "controls"):

            self._update_menu(dt)

        elif self.state == "play":

            self._update_play(dt)

        elif self.state == "demo":

            self._update_demo(dt)

        elif self.state == "pause":

            self._update_world_visuals(dt)

            self._aim_cameras(dt)

        elif self.state == "results":

            self.results_screen.update(dt)

            if self.level is not None:

                for tank in self.tanks.values():

                    tank.update(dt, self.elapsed)

        return task.cont



    def _update_menu(self, dt):

        if self.showcase is None:

            return

        self._show_showcase(True)

        self.showcase.update(dt, self.elapsed)

        for f in list(self.showcase.wild):

            f.update(dt, self.showcase.food, None, 0)

        t = self.elapsed

        orbit = math.sin(t * 0.12) * 1.2

        self.cam.setPos(-1.2 + orbit, -34.0, 2.2 + math.sin(t * 0.23) * 0.4)

        self.cam.lookAt(0.0 + orbit * 0.35, 1.0, 0.2)

        if self.showcase and len(self.showcase.wild) == 0:

            for _ in range(3):

                self.showcase.spawn_wild("common")

        self.ui_timer += dt

        if self.state == "menu" and self.ui_timer > 0.5:

            self.ui_timer = 0.0

            self.main_menu.refresh()



    def _separate_players(self):

        """Keep the two crabs from interpenetrating in the shared tank.



        Single player puts both animals in one aquarium, so the AI can swim

        straight through the human.  A soft half-and-half push apart (clamped

        to the play bounds) keeps the two bodies readable as two creatures.

        """

        p1 = self.players.get(1)

        p2 = self.players.get(2)

        if p1 is None or p2 is None:

            return

        delta = p2.pos - p1.pos

        dist = delta.length()

        min_d = 2.2

        if dist >= min_d:

            return

        if dist < 1e-4:

            delta = Vec3(1.0, 0.0, 0.0)

            dist = 1.0

        push = delta * (0.5 * (min_d - dist) / dist)

        b = settings.PLAY_BOUNDS

        for player_obj, sign in ((p1, -1.0), (p2, 1.0)):

            pos = player_obj.pos + push * sign

            pos.x = max(-b["x"], min(b["x"], pos.x))

            pos.z = max(b["z_min"], min(b["z_max"], pos.z))

            pos.y = b["y"]

            player_obj.node.setPos(pos)



    def _update_world_visuals(self, dt):

        for tank in self.tanks.values():

            tank.update(dt, self.elapsed)



    def _update_play(self, dt):

        self.level_elapsed += dt

        self.time_left -= dt

        if self.time_left <= 0:

            self.time_left = 0.0

            self.end_level("time")

            return



        for tank in self.tanks.values():

            tank.update(dt, self.elapsed)



        for pid, player_obj in self.players.items():

            # In single player mode, P2 is AI and does not receive input keys.

            # In multiplayer mode, both P1 and P2 receive input from self.pressed.

            if self.single_player and pid == 2:

                player_obj.update(dt, self.elapsed, set())

            else:

                player_obj.update(dt, self.elapsed, self.pressed)

            tank = player_obj.tank

            if tank is None:

                continue

            for fish in list(player_obj.owned):

                fish.update(dt, tank.food, player_obj.pos, 0)



        # Both crabs share one tank in single player: nudge them apart when

        # the AI swims into the human so the two bodies never interpenetrate.

        if self.single_player:

            self._separate_players()



        # Every wild fish animates once and flees the closest player in its tank.

        for tank in self.tanks.values():

            owners = [p for p in self.players.values() if p.tank is tank]

            for fish in list(tank.wild):

                try:

                    closest = min(owners, key=lambda p: (fish.pos - p.pos).length())

                    if (fish.pos - closest.pos).length() < 3.3:

                        fish.flee(closest.pos)

                except (ValueError, AttributeError, TypeError):

                    pass

                fish.update(dt, tank.food, owners[0].pos if owners else None, 0)



        self._spawn_wildlife(dt)

        self._check_objectives()

        self._tutorial_tips()

        self._aim_cameras(dt)



        self.ui_timer += dt

        if self.ui_timer > 0.08:

            self.ui_timer = 0.0

            self.ui.refresh()

        self.ui.update(dt)



    def _update_demo(self, dt):

        self.level_elapsed += dt

        self.time_left = max(0.0, self.time_left - dt)

        for tank in self.tanks.values():

            tank.update(dt, self.elapsed)

        if self.demo is not None:

            self.demo.update(dt)

        for pid, player_obj in self.players.items():

            tank = self.tanks[pid]

            keys = self.demo.keys_for(pid) if self.demo else set()

            player_obj.update(dt, self.elapsed, keys)

            for fish in list(player_obj.owned):

                fish.update(dt, tank.food, player_obj.pos, 0)

        for pid, tank in self.tanks.items():

            owner = self.players[pid]

            for fish in list(tank.wild):

                try:

                    if fish.pos is not None and owner.pos is not None:

                        if (fish.pos - owner.pos).length() < 3.3:

                            fish.flee(owner.pos)

                except Exception:

                    pass

                fish.update(dt, tank.food, owner.pos, 0)

        self._spawn_wildlife(dt)

        self._aim_cameras(dt)

        self.ui_timer += dt

        if self.ui_timer > 0.1:

            self.ui_timer = 0.0

            self.ui.refresh()

        self.ui.update(dt)

        if self.demo is not None and self.demo.finished:

            self.show_menu()





    def _spawn_wildlife(self, dt):

        self.spawn_timer -= dt

        if self.spawn_timer > 0:

            return

        level = self.level or {}

        weights = level.get("weights", {"common": 100})

        rarities = list(weights.keys())

        rarity = random.choices(rarities, weights=[weights[r] for r in rarities])[0]

        for tank in self.tanks.values():

            if len(tank.wild) < settings.WILD["max"]:

                tank.spawn_wild(rarity)

        self.spawn_timer = (level.get("spawn", 1.6)) * random.uniform(0.75, 1.25)



    def _check_objectives(self):

        for pid, player_obj in self.players.items():

            if player_obj.mission is None:

                continue

            newly = player_obj.mission.update()

            for obj in newly:

                player_obj.add_coins(settings.OBJECTIVE_COINS, earned=True)

                player_obj.add_score(settings.OBJECTIVE_SCORE)

                self.feedback(pid, "OBJECTIVE: %s  +%d coins" % (

                    obj.label, settings.OBJECTIVE_COINS), "coin")

                self.audio.play("mission", pid=pid)

            if player_obj.mission.all_done:

                self.end_level("objectives")

                return



    def _start_starter_fish(self):

        for rarity in ("common", "common", "uncommon"):

            for tank in self.tanks.values():

                tank.spawn_wild(rarity)



    def _tutorial_tips(self):

        if not self.level or not self.level.get("tutorial"):

            return

        tips = [

            (0.5, ("Swim with  %s %s %s %s  (YOU)" if self.single_player else

                   "Swim with  %s %s %s %s  (P1)   and   ARROW KEYS  (P2)") % (

                self.key_label(1, "up"), self.key_label(1, "left"),

                self.key_label(1, "down"), self.key_label(1, "right"))),

            (5.0, "Swim up to a wild fish and press  %s  to catch it - it joins YOUR shoal" %

             self.key_label(1, "action") if self.single_player else

             "Swim up to a wild fish and press  %s / %s  to catch it - it joins YOUR shoal" %

             (self.key_label(1, "action"), self.key_label(2, "action"))),

            (12.0, "Press  %s  near your own fish to feed it - three feeds = grown" %

             self.key_label(1, "action") if self.single_player else

             "Press  %s / %s  near your own fish to feed it - three feeds = grown" %

             (self.key_label(1, "action"), self.key_label(2, "action"))),

            (18.0, "Use quality settings to adjust bubbles, plants and effects for better performance"),

            (24.0, "Catch fish to add them to YOUR shoal - they join your collection permanently"),

            (30.0, "Watch fish swim in traveling body waves, tails sweeping as they cruise"),

        ]

        if self.tip_index < len(tips) and self.level_elapsed >= tips[self.tip_index][0]:

            self.ui.tip(tips[self.tip_index][1], 8.0)

            self.tip_index += 1



    def _on_f12(self):

        if self.state in ("play", "demo", "menu", "level_select"):

            self.toggle_vsync()
