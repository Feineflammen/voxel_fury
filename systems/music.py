"""Occasional biome music, with immediate tracks for active kebab powers."""
from pathlib import Path
import random

FOLDER = Path(__file__).resolve().parents[1] / 'Musik'
TRACKS = {
    'overworld': '1_ Hauptmusik _ Erkundung.mp3',
    'night': '2_ Nacht _ Höhlen.mp3',
    'ocean': '3_ Ozean _ Tauchen.mp3',
    'volcano': '4_ Vulkan _neu_.mp3',
    'shadow': '5_ Schattenwelt _ Riss.mp3',
    'flight': '7a_ Döner_Flug _3 Döner_.mp3',
    'speed': '7b_ Döner_Speed _1 Döner_.mp3',
}
volume = .45
enabled = True
_audio = None
_context = None
_pending = None
_stable = 0.
_wait = 8.
_remaining = 0.
_fade = 0.
_failed = set()


def context():
    import math
    import world.world as w
    import player.player_controller as pc
    from world import dimensions, terrain
    from systems import day_night
    if w.current_mode == 'menu':
        return _context or 'overworld'
    if pc.player is None:
        return None
    if pc.doner_flight_active():
        return 'flight'
    if pc.doner_speed_active():
        return 'speed'
    if dimensions.is_shadow():
        return 'shadow'
    x, z = math.floor(pc.player.x), math.floor(pc.player.z)
    biome, height = terrain.profile(x, z, w.current_seed)
    if biome in ('volcanic_peaks', 'underwater_volcano'):
        return 'volcano'
    if pc.player.y + 3 < height:
        return 'night'
    if biome in terrain.OCEAN_BIOMES or pc.player_in_water():
        return 'ocean'
    return 'night' if day_night.is_night() else 'overworld'


def stop():
    global _audio, _context, _pending, _stable, _remaining, _wait, _fade
    if _audio is not None:
        from ursina import destroy
        _audio.stop()
        destroy(_audio)
    _audio = None
    _context = _pending = None
    _stable = _remaining = _fade = 0.
    _wait = 8.


def update(dt, active=True):
    global _audio, _context, _pending, _stable, _remaining, _wait, _fade
    if not enabled:
        if _audio is not None or _context is not None:
            stop()
        return
    desired = context()
    if desired is None:
        if _audio is not None or _context is not None:
            stop()
        return
    if not active:
        if _audio is not None:
            _audio.volume = 0.
        return
    dt = max(0., dt)
    if desired != _pending:
        _pending, _stable = desired, 0.
    _stable += dt
    immediate = desired in ('speed', 'flight') or _context in ('speed', 'flight')
    if desired != _context and (immediate or _stable >= 2.):
        if _audio is not None:
            _audio.volume = max(0., _audio.volume-dt*.7)
            if _audio.volume > 0:
                return
            from ursina import destroy
            _audio.stop()
            destroy(_audio)
            _audio = None
        _context = desired
        _wait = 0. if immediate else random.uniform(3., 12.)
    if _audio is not None:
        _remaining -= dt
        _fade = min(volume, _fade+dt*.3)
        _audio.volume = min(_fade, max(0., _remaining)*.3)
        if _remaining <= 0:
            from ursina import destroy
            _audio.stop()
            destroy(_audio)
            _audio = None
            _wait = random.uniform(35., 85.)
        return
    _wait -= dt
    if _context is None or _wait > 0 or _context in _failed:
        return
    path = FOLDER / TRACKS[_context]
    # A release can use Vorbis tracks without bundling Panda3D's FFmpeg plugin.
    vorbis = path.with_suffix('.ogg')
    if vorbis.is_file():
        path = vorbis
    from ursina import Audio
    from panda3d.core import Filename
    from direct.showbase import ShowBaseGlobal
    clip = ShowBaseGlobal.base.loader.loadSfx(Filename.from_os_specific(str(path))) if path.is_file() else None
    if clip is None:
        _failed.add(_context)
        return
    _audio = Audio(clip, volume=0, loop=_context in ('flight', 'speed'), group='music')
    _remaining = 86400. if _context in ('flight', 'speed') else max(1., _audio.length)
    _fade = 0.
