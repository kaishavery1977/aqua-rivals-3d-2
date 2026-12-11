"""Audio: generated WAV assets loaded through Panda3D's audio system.

Every sound and both music loops were produced by tools/make_audio.py, so the
game has no third-party audio.  If the machine has no working audio device the
manager simply goes quiet instead of crashing.
"""

import os

from panda3d.core import Filename

import settings

SFX_NAMES = [
    "ui_click", "ui_hover", "coin", "catch", "feed", "grow",
    "mission", "victory", "error", "bubble", "countdown", "unlock",
    "bubbles_loop", "intro_sting", "intro_bubble", "intro_letter",
    "intro_lockup",
    # The intro score: one clip per beat, so the title can own its own sound
    # instead of everything being baked into a single timeline.
    "intro_pump", "intro_bubbles", "intro_title", "intro_ripple",
    "intro_dart", "intro_whoosh", "intro_arrive",
]

# Decoded on first use rather than at boot.  The intro score is only ever
# heard if the intro runs, and six WAVs cost about 25 ms of startup that a
# player who skips straight to the menu never needs.
LAZY = {
    "intro_sting", "intro_pump", "intro_bubbles", "intro_title",
    "intro_ripple", "intro_dart", "intro_whoosh", "intro_arrive",
}

MUSIC = {
    "menu": "music_menu",
    "game": "music_game",
    # There is one ambient loop on disk; keep the old quality keys as aliases
    # instead of pointing at files that do not exist.
    "ambient": "music_ambient",
    "ambient_low": "music_ambient",
    "ambient_medium": "music_ambient",
    "ambient_high": "music_ambient",
    "ambient_ultra": "music_ambient",
}


def _apk_asset_bytes(file_name):
    """Read a bundled WAV straight out of the APK as bytes.

    Panda's virtual filesystem does expose the bundled audio (``loadSfx``
    resolves it), but the mixer cannot always read it back, and a stream from
    the bundle faulted the process while a track was loading.  The APK is a zip
    file the process can open directly, so the asset is copied out as plain
    bytes instead of being streamed in place.

    The APK path comes from ``/proc/self/maps`` because this build does not
    export it in the environment; every mapping that names ``base.apk`` is
    tried in order and the first one containing the sound wins.
    """
    try:
        import zipfile
    except Exception:
        return None
    apks = []
    try:
        with open("/proc/self/maps", "r", encoding="utf-8", errors="replace") as maps:
            for line in maps:
                if "base.apk" not in line:
                    continue
                parts = line.split()
                if parts and parts[-1] not in apks:
                    apks.append(parts[-1])
    except Exception:
        apks = []
    rel = settings.SOUND_DIR.strip("/")
    wanted = ("assets/" + rel + "/" + file_name,
              "assets/assets/" + rel + "/" + file_name)
    for apk in apks:
        try:
            with zipfile.ZipFile(apk) as bundle:
                for name in wanted:
                    try:
                        data = bundle.read(name)
                    except KeyError:
                        continue
                    if data:
                        print("[AQUA-MOBILE] sound from apk %s" % (name,),
                              flush=True)
                        return data
        except Exception:
            continue
    return None


def _music_disabled():
    """True when background music should stay off on this device.

    Long looping tracks are what faulted the OpenAL mixer on the phone, so the
    default phone build plays effects only until that is resolved; a device can
    opt back in with ``audio_mode.txt`` set to ``full``.
    """
    try:
        import platform_save
        return platform_save.is_android() and platform_save.audio_mode() != "full"
    except Exception:
        return False


def _is_null_sound(sound):
    """True for the silence placeholder Panda returns when a load fails.

    ``loader.loadSfx`` does not return None for an unreadable file in a packaged
    build - it returns a NullAudioSound with zero length and zero volume.  That
    is why every effect reported a successful load while the game had no sound.
    """
    try:
        return sound.get_type().get_name() == "NullAudioSound"
    except Exception:
        return False


class AudioManager:
    def __init__(self, game, music_volume=0.55, sfx_volume=0.8):
        self.game = game
        self.sfx = {}
        self.music = None
        self.current_music = None
        self.music_volume = music_volume
        self.sfx_volume = sfx_volume
        self.enabled = True
        # 0..1 multiplier applied on top of music_volume while a track fades
        # in.  1.0 means "no fade in progress".
        self._fade = 1.0
        self._fade_time = 0.0
        # Bundled WAVs copied into writable storage: name -> OS path.
        self._sound_cache = {}
        self._load_sfx()

    # ------------------------------------------------------------------
    def _load_sfx(self):
        self._tried = set()
        for name in SFX_NAMES:
            if name in LAZY:
                self.sfx[name] = None
                continue
            self._load_one(name)
        if all(self.sfx.get(name) is None
               for name in SFX_NAMES if name not in LAZY):
            self.enabled = False

    def _cache_sound(self, file_name):
        """Copy a bundled WAV into writable storage and return its OS path.

        OpenAL seeks inside a file to parse the RIFF header, and inside an APK
        the audio only exists in the bundle's virtual filesystem, which is not
        seekable.  The backend therefore refused every effect and handed back a
        NullAudioSound, so the game ran in complete silence while each load
        looked successful.  Copying each file once into the app's private
        directory gives the mixer a real file to open.
        """
        cache = getattr(self, "_sound_cache", None)
        if cache is None:
            cache = self._sound_cache = {}
        if file_name in cache:
            return cache[file_name]
        try:
            import platform_save
            target_dir = os.path.join(
                platform_save.app_private_data_dir(), "sounds")
            os.makedirs(target_dir, exist_ok=True)
        except Exception:
            return None
        dest = os.path.join(target_dir, file_name)
        if os.path.exists(dest) and os.path.getsize(dest) > 1024:
            cache[file_name] = dest
            return dest
        data = None
        rel = settings.SOUND_DIR.lstrip("/")
        sources = (os.path.join(settings.SOUND_DIR, file_name),
                   os.path.join("assets", rel, file_name))
        for source in sources:
            try:
                if os.path.isfile(source) and os.path.getsize(source) > 1024:
                    with open(source, "rb") as handle:
                        data = handle.read()
                    break
            except Exception:
                data = None
        if not data:
            try:
                from panda3d.core import VirtualFileSystem
                vfs = VirtualFileSystem.getGlobalPtr()
                for candidate in ("assets/assets/" + rel + "/" + file_name,
                                  "assets/" + rel + "/" + file_name,
                                  rel + "/" + file_name,
                                  file_name):
                    blob = None
                    try:
                        handle = vfs.openReadFile(Filename(candidate), True)
                        if handle is not None and not handle.is_empty():
                            blob = handle.readFile(True)
                    except Exception:
                        blob = None
                    if blob:
                        data = blob
                        print("[AQUA-MOBILE] sound read from bundle %s" % (
                            candidate,), flush=True)
                        break
            except Exception as exc:
                print("[AQUA-MOBILE] sound read failed %s: %r" % (
                    file_name, exc), flush=True)
        if not data:
            data = _apk_asset_bytes(file_name)
        if not data:
            print("[AQUA-MOBILE] sound source missing %s" % (file_name,),
                  flush=True)
            return None
        if isinstance(data, str):
            data = data.encode("latin-1")
        try:
            with open(dest, "wb") as out:
                out.write(data)
        except Exception as exc:
            print("[AQUA-MOBILE] sound copy failed %s: %r" % (
                file_name, exc), flush=True)
            return None
        cache[file_name] = dest
        try:
            print("[AQUA-MOBILE] sound cached %s (%d bytes)" % (
                file_name, os.path.getsize(dest)), flush=True)
        except Exception:
            pass
        return dest

    def _open_sound(self, file_name):
        """Load one WAV, preferring a real file on disk.

        On a phone the bundled WAV only becomes usable once it has been copied
        out of the APK (see ``_cache_sound``).  A null sound counts as a failed
        load rather than a success, so a silent placeholder can no longer pass
        for a working effect.
        """
        # On a phone every sound is read from the private copy: OpenAL streams
        # from whatever path it is given, and streaming a WAV out of the app
        # bundle faulted the Python thread mid-load.  A real file is also what
        # lets the mixer seek to the RIFF header at all.
        try:
            import platform_save
            android = platform_save.is_android()
        except Exception:
            android = False
        # Effects only by default on a phone: see platform_save.audio_mode.
        try:
            import platform_save
            mode = platform_save.audio_mode()
        except Exception:
            mode = "full"
        if mode == "off":
            return None
        if android:
            cached = self._cache_sound(file_name)
            if not cached:
                return None
            try:
                sound = self.game.loader.loadSfx(Filename.fromOsSpecific(cached))
            except Exception as exc:
                print("[AQUA-MOBILE] sound load failed %s: %r" % (
                    file_name, exc), flush=True)
                return None
            if sound is not None and not _is_null_sound(sound):
                return sound
            print("[AQUA-MOBILE] sound still null %s" % (file_name,),
                  flush=True)
            return None
        paths = [os.path.join(settings.SOUND_DIR, file_name)]
        if not os.path.exists(paths[0]):
            cached = self._cache_sound(file_name)
            if cached:
                paths.append(cached)
        for path in paths:
            if not os.path.exists(path):
                continue
            try:
                sound = self.game.loader.loadSfx(Filename.fromOsSpecific(path))
            except Exception:
                sound = None
            if sound is not None and not _is_null_sound(sound):
                print("[AQUA-MOBILE] sound %s -> %s" % (file_name, path),
                      flush=True)
                return sound
        # Packaged build: the audio lives inside the app bundle, where the
        # host path in settings.SOUND_DIR does not exist.  Publishing the
        # folder on Panda's model path and asking for the bare filename is how
        # the bundled fonts load, so the effects resolve the same way.  This
        # must not be gated on os.path.exists(), always false for bundled
        # files.
        if not getattr(self, "_sound_dir_registered", False):
            self._sound_dir_registered = True
            try:
                from panda3d.core import getModelPath
                getModelPath().appendDirectory(
                    Filename.fromOsSpecific(settings.SOUND_DIR))
            except Exception:
                pass
        rel_dir = settings.SOUND_DIR.lstrip("/")
        # 'assets/<dir>/<file>' is the form the bundle resolves (it is what
        # textures use), so it is tried first and the rest stay as fallbacks.
        for candidate in ("assets/" + rel_dir + "/" + file_name,
                          rel_dir + "/" + file_name,
                          file_name,
                          "assets/" + file_name):
            try:
                sound = self.game.loader.loadSfx(candidate)
            except Exception:
                sound = None
            if sound is not None and not _is_null_sound(sound):
                print("[AQUA-MOBILE] sound %s -> %s" % (file_name, candidate),
                      flush=True)
                return sound
        return None

    def _load_one(self, name):
        """Decode one WAV.  A missing or broken file is remembered as silent."""
        self._tried.add(name)
        sound = self._open_sound(name + ".wav")
        if sound is not None:
            try:
                sound.setVolume(self.sfx_volume)
            except Exception:
                pass
        self.sfx[name] = sound
        return sound

    def get(self, name):
        sound = self.sfx.get(name)
        if sound is None and name in LAZY and name not in self._tried:
            # First rehearsal of the intro pays the decode, not the boot.
            return self._load_one(name)
        return sound

    def play(self, name, pid=None, rate=None):
        """Play a one-shot.  ``rate`` is a playback speed multiplier (pitch).

        Repeated catches used to be bit-identical, which reads as a metronome;
        the caller can now vary the pitch slightly per trigger.
        """
        sound = self.get(name)
        if sound is None:
            return
        try:
            if rate is not None:
                sound.setPlayRate(max(0.5, min(2.0, float(rate))))
            sound.setVolume(self.sfx_volume if pid is None else self.sfx_volume * 0.9)
            if pid == 1:
                sound.setBalance(-0.55)
            elif pid == 2:
                sound.setBalance(0.55)
            else:
                sound.setBalance(0.0)
            sound.play()
        except Exception:
            pass

    def stop(self, name):
        """Stop a one-shot (the intro sting, when the intro is skipped)."""
        sound = self.sfx.get(name)
        if sound is None:
            return
        try:
            if sound.getActive():
                sound.stop()
        except Exception:
            pass
        # The sound stays referenced by self.sfx.  Dropping that reference while
        # the mixer could still be holding the sound left a dangling pointer, and
        # the process faulted a few seconds later (SIGSEGV through [heap] inside
        # libpanda) - exactly the boot crash heard on the phone.

    # ------------------------------------------------------------------
    def play_music(self, key, quality=None, fade=0.0):
        name = MUSIC.get(key)
        if name is None or name == self.current_music:
            return
        if _music_disabled():
            return
        self.stop_music()
        music = self._open_sound(name + ".wav")
        if music is None:
            return
        music.setLoop(True)
        self._fade = 0.0 if fade > 0.0 else 1.0
        self._fade_time = max(0.0, fade)
        music.setVolume(self.music_volume * self._fade)
        music.play()
        self.music = music
        self.current_music = name

    def update(self, dt):
        """Advance a music fade-in.  Called once per frame by the game."""
        if self.music is None or self._fade >= 1.0:
            return
        if self._fade_time <= 0.0:
            self._fade = 1.0
        else:
            self._fade = min(1.0, self._fade + dt / self._fade_time)
        try:
            self.music.setVolume(self.music_volume * self._fade)
        except Exception:
            pass

    def stop_music(self):
        if self.music is not None:
            try:
                if self.music.getActive():
                    self.music.stop()
            except Exception:
                pass
            self.music = None
        self.current_music = None
        self._fade = 1.0

    def set_volumes(self, music_volume=None, sfx_volume=None):
        if music_volume is not None:
            self.music_volume = max(0.0, min(1.0, music_volume))
            if self.music is not None:
                self.music.setVolume(self.music_volume * self._fade)
        if sfx_volume is not None:
            self.sfx_volume = max(0.0, min(1.0, sfx_volume))
            for sound in self.sfx.values():
                if sound is not None:
                    sound.setVolume(self.sfx_volume)

    def shutdown(self):
        self.stop_music()
