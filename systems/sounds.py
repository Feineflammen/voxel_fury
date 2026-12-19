"""Geräuschwerk effects, temporary synthesized audio and game-driven loops."""
import math
import random
import threading
from collections import deque
from dataclasses import dataclass
from time import monotonic

from blocks.block_definitions import BLOCK_DEFS, base_content

enabled = True
volume = .75
_backend = None
_worker = None
_ready = False
_paths = {}
_failed = set()
_rng = random.Random()
_voices = []
_loops = {}
_last_sound = {}
_position = None
_stride = 0.
_wet = None
_vehicle = None
_vehicle_state = None
_gear = None
_scan = 0.
_call_timer = 0.
_environment = {}
_power_keys = set()
_warning_keys = set()


@dataclass(frozen=True)
class Playback:
    number: int
    key: str
    variant: int
    sound_id: int
    loop: bool


history = deque(maxlen=200)
_playback_number = 0


def start():
    """Prepare effects off the render thread; the game starts immediately."""
    global _worker
    if _worker is not None or not enabled:
        return
    _worker = threading.Thread(target=_prepare, name='Geräuschwerk', daemon=True)
    _worker.start()


def _prepare():
    global _backend, _ready
    try:
        import geraeuschwerk as gw
        keys = gw.names()
        if not keys:
            return
        _backend = gw
        keys.sort(key=lambda key: 0 if key.startswith('block/') and key.endswith(('/place', '/break', '/hit'))
                  else 1 if key.startswith(('ui/', 'inventory/', 'block/', 'player/')) else 2)
        gw.preload(*keys)
    except Exception as error:
        print('Geräuschwerk:', error)
    finally:
        _ready = True


def _variant(key):
    if _backend is None:
        return None
    ready = _ready
    if key not in _paths or not ready:
        paths = _backend.ready_variants(key)
        if ready:
            _paths[key] = paths
    else:
        paths = _paths[key]
    return _rng.choice(paths) if paths else None


def atmosphere():
    from world import planets
    from world import dimensions
    from systems import vehicles
    if dimensions.is_shadow():
        return True
    if not planets.BODIES[planets.active()][4]:
        return False
    v = vehicles.riding
    return v is None or v.kind != 'rocket' or vehicles.orbit(v, *planets.physics())[0] < 4000


def _spatial(position, radius):
    import player.player_controller as pc
    from ursina import Vec3, camera
    if pc.player is None:
        return 0., 0.
    delta = Vec3(*position) - camera.world_position
    distance = delta.length()
    if distance >= radius:
        return 0., 0.
    pan = delta.normalized().dot(camera.right) if distance > .01 else 0.
    return (1-distance/radius)**2, max(-1., min(1., pan))


def _load(key, level, pitch, loop, pan=0.):
    global _playback_number
    selection = _variant(key)
    if selection is None or key in _failed:
        return None
    variant, path, sound_id = selection
    try:
        from panda3d.core import Filename
        from direct.showbase import ShowBaseGlobal
        clip = ShowBaseGlobal.base.loader.loadSfx(Filename.from_os_specific(str(path)))
        if clip is None or clip.length() <= 0:
            return None
        clip.set_volume(level * volume * .5)
        clip.set_play_rate(pitch)
        clip.set_balance(pan)
        clip.set_loop(loop)
        clip.play()
        _playback_number += 1
        history.append(Playback(_playback_number, key, variant, sound_id, loop))
        return clip
    except Exception as error:
        print('Geräuschwerk playback:', key, error)
        _failed.add(key)
        return None


def play(key, level=.8, *, position=None, radius=30., external=False, cooldown=.05, pitch=1.):
    """Play an optional effect. World sounds attenuate with listener distance."""
    if not enabled or _backend is None or (external and not atmosphere()):
        return
    pan = 0.
    if position is not None:
        gain, pan = _spatial(position, radius)
        level *= gain
    if level < .015:
        return
    now = monotonic()
    if now - _last_sound.get(key, -100.) < cooldown:
        return
    clip = _load(key, level, pitch, False, pan)
    if clip is not None:
        _last_sound[key] = now
        if len(_voices) >= 24:
            _voices.pop(0).stop()
        _voices.append(clip)


def stop_loop(channel):
    current = _loops.pop(channel, None)
    if current is not None:
        current[1].stop()


def _loop(channel, key, level=.5, pitch=1.):
    if not enabled or not key or level < .015:
        stop_loop(channel)
        return
    current = _loops.get(channel)
    if current is not None and current[0] != key:
        stop_loop(channel)
        current = None
    if current is None:
        clip = _load(key, level, pitch, True)
        if clip is not None:
            _loops[channel] = (key, clip)
    else:
        current[1].set_volume(level * volume * .5)
        current[1].set_play_rate(pitch)


def reset():
    """Stop all sound from the previous world, including in-flight effects."""
    global _position, _stride, _wet, _vehicle, _vehicle_state, _gear, _scan, _call_timer
    for channel in tuple(_loops):
        stop_loop(channel)
    for clip in _voices:
        clip.stop()
    _voices.clear()
    _last_sound.clear()
    _environment.clear()
    _power_keys.clear()
    _warning_keys.clear()
    _position = _wet = _vehicle = _vehicle_state = _gear = None
    _stride = _scan = _call_timer = 0.


def material(bid):
    bd = BLOCK_DEFS.get(base_content(bid))
    name = bd.name if bd else ''
    if 'snow' in name:
        return 'snow'
    if 'ice' in name:
        return 'ice'
    if 'glass' in name:
        return 'glass'
    if 'gravel' in name:
        return 'gravel'
    if name in ('sand', 'red_sand'):
        return 'sand'
    if name in ('grass', 'dirt', 'clay', 'mud', 'farmland'):
        return 'grass' if name == 'grass' else 'dirt'
    if any(part in name for part in ('leaves', 'flower', 'loewenzahn', 'rose', 'lavendel', 'sonnenblume', 'cactus', 'kelp', 'seagrass', 'bush', 'coral')):
        return 'plant'
    if any(part in name for part in ('wood', 'plank', 'log', 'bookshelf', 'crate', 'chest', 'door', 'gate', 'fence', 'chair', 'bed', 'spit', 'sign')):
        return 'wood'
    if any(part in name for part in ('iron_block', 'copper_block', 'gold_block', 'metal', 'electric', 'battery', 'generator', 'motor', 'charger', 'switch', 'steel', 'fuel_pump', 'refinery')):
        return 'metal'
    return 'stone'


def block(action, bid, position=None):
    # These events are feedback from the player's own hands or tools.
    # Keep them audible even with a distant third-person camera.
    if action in ('place', 'break', 'hit'):
        play(f'block/{material(bid)}/{action}', 1.65 if action != 'hit' else .95, cooldown=.025)
    else:
        play(f'block/{material(bid)}/{action}', .68, position=position, external=True, cooldown=.07)


# Feedback for the existing gameplay notifications, fired where an action takes effect.
MESSAGE_SOUNDS = {
    'need_pickaxe': 'ui/error', 'tool_broken': 'tool/break',
    'flashlight_on': 'power/flash_on', 'flashlight_off': 'power/flash_off',
    'flashlight_empty': 'power/empty', 'flashlight_missing': 'ui/error',
    'power_switch_on': 'power/switch_on', 'power_switch_off': 'power/switch_off',
    'generator_needs_coal': 'ui/error', 'refinery_ready': 'craft/success',
    'refinery_needs_power': 'ui/error', 'pump_needs_vehicle': 'ui/error',
    'vehicle_refueled': 'vehicle/refuel', 'vehicle_needs_fuel': 'vehicle/start_fail',
    'vehicle_exit_blocked': 'ui/error', 'tank_needs_ammo': 'ui/error',
    'afterburner_on': 'vehicle/afterburner_on', 'afterburner_off': 'vehicle/afterburner_off',
    'effect_rust': 'doner/rust', 'effect_frost': 'doner/frost', 'effect_crystal': 'doner/crystal',
    'slept': 'bed/wake', 'cache_opened': 'inventory/pickup',
    'volcano_rumbling': 'ambient/rumble', 'volcano_eruption': 'ambient/eruption',
    'submarine_eruption': 'ambient/eruption',
}


def message(key):
    effect = MESSAGE_SOUNDS.get(key)
    if effect:
        play(effect, cooldown=.4, external=effect.startswith('ambient/'))


def _movement(player, riding, wet, air):
    global _position, _stride, _wet
    import world.world as w
    from systems import chairs
    from blocks.block_definitions import WALK_SPEED
    point = tuple(player.position)
    if _wet is not None and wet != _wet:
        play('water/enter' if wet else 'water/exit', .8, external=True)
    _wet = wet
    distance = math.hypot(point[0]-_position[0], point[2]-_position[2]) if _position else 0.
    _position = point
    walking = air and not riding and chairs.seat is None and player.grounded and not wet
    if walking and .001 < distance < 3.:
        _stride += distance
        running = player.speed > WALK_SPEED + .5
        if _stride >= (.95 if running else .8):
            _stride = 0.
            bid = w.world.get((math.floor(player.x), math.floor(player.y-.06), math.floor(player.z)), 0)
            if bid:
                play(f'block/{material(bid)}/{"run" if running else "step"}', .62 if running else .42,
                     external=True)
    else:
        _stride = 0.
    _loop('swim', 'water/swim' if wet and not riding and distance > .015 else None, .35)


def _vehicle_audio(v, boat, transit, air):
    global _vehicle, _vehicle_state
    from systems import vehicles
    from ursina import held_keys
    current = v or boat or transit
    kind = v.kind if v is not None else 'boat' if boat is not None else ('bus' if transit is not None and transit.bus else 'car')
    running = bool(v and v.engine and v.fuel > 0 and (v.kind != 'rocket' or v.stage > 0 and v.throttle > 0)) or transit is not None
    speed = v.velocity.length() if v else abs(boat.velocity) if boat else transit.speed if transit and transit.wait <= 0 else 0.
    throttle = abs(v.throttle) if v else float(speed > 0)
    stage = v.stage if v else 0
    old = _vehicle_state
    if current is not _vehicle:
        if _vehicle is not None and old:
            old_kind, was_running, *_ = old
            if was_running:
                play(f'vehicle/{old_kind}/stop')
            play('boat/exit' if old_kind == 'boat' else 'vehicle/exit')
        if current is not None:
            play('boat/enter' if boat else 'vehicle/enter')
        old = None
        _vehicle = current
    if current is None:
        _vehicle_state = None
        for key in ('engine', 'tracks', 'wind', 'boat', 'cabin'):
            stop_loop(key)
        return
    if running and (old is None or not old[1]):
        play(f'vehicle/{kind}/start')
    elif old and old[1] and not running:
        play(f'vehicle/{kind}/stop')
        if v and v.fuel <= 0:
            play('vehicle/fuel_empty')
    if old and stage == 2 and old[4] != 2:
        play('vehicle/stage')
    if v and old and running and kind in ('car','truck','bus','tractor','rover','rockcrawler'):
        if throttle > .5 and old[3] < .1:
            play(f'vehicle/{kind}/accelerate', .6, cooldown=.8)
        elif throttle < .1 and old[3] > .5 and speed > 1:
            play(f'vehicle/{kind}/roll', .45, cooldown=.8)
        if held_keys['x'] and not old[5] and speed > 1:
            play(f'vehicle/{kind}/brake')
    if old and v and kind == 'rocket' and air and not old[6] and v.velocity.y < 0:
        play('vehicle/reentry')
    _vehicle_state = (kind, running, speed, throttle, stage, bool(held_keys['x']), air)
    engine = f'vehicle/{kind}/loop' if running else None
    if kind == 'rocket' and running and stage >= 2:
        engine = 'vehicle/rocket_upper'
    _loop('engine', engine, (.38+.28*throttle) if air else .21, .85+.55*throttle+min(.25,speed/150))
    _loop('cabin', 'vehicle/cabin' if kind == 'rocket' else None, .28)
    _loop('tracks', 'vehicle/tracks' if air and kind in ('tank','bulldozer','excavator') and speed > .5 else None, .32)
    _loop('wind', 'vehicle/wind' if air and kind in vehicles.AIRCRAFT and speed > 12 else None, min(.42,speed/140))
    _loop('boat', 'boat/loop' if boat and air else None, .18+min(.3,speed/20))
    if v and v.fuel > 0 and v.fuel < v.capacity*.1:
        if 'fuel' not in _warning_keys:
            play('vehicle/fuel_low')
            _warning_keys.add('fuel')
    else:
        _warning_keys.discard('fuel')


def _scan_environment(player, air, wet):
    import world.world as w
    from world import dimensions, terrain, planets
    from systems import day_night, weather, power, ocean
    from blocks.block_definitions import base_content, LAVA_ID
    from ursina import camera
    x, y, z = (math.floor(n) for n in player.position)
    biome, height = terrain.profile(x, z, w.current_seed)
    cave = y+3 < height
    submerged = ocean.camera_submerged(camera.world_position)
    if not air:
        ambient = None
    elif submerged:
        ambient = 'ambient/underwater'
    elif dimensions.is_shadow():
        ambient = 'ambient/shadow'
    elif planets.active() != 'overworld':
        ambient = 'ambient/thin'
    elif cave:
        ambient = 'ambient/cave'
    elif biome in terrain.OCEAN_BIOMES:
        ambient = 'ambient/ocean'
    elif day_night.is_night():
        ambient = 'ambient/night'
    else:
        ambient = 'ambient/forest' if biome in ('forest', 'plains', 'taiga', 'cherry_grove') else 'ambient/wind'
    rain = air and not submerged and not dimensions.is_shadow() and weather.rain_amount > .1
    _environment['ambient'] = (ambient, .28, 1.)
    _environment['weather'] = ('ambient/rain' if weather.exposed(x,y+1,z) else 'ambient/rain_roof', .34*weather.rain_amount, 1.) if rain else (None, 0., 1.)
    _environment['storm'] = ('ambient/storm' if rain and weather.kind == 'storm' else None, .26, 1.)
    lava = air and (biome in ('volcanic_peaks','underwater_volcano') or any(base_content(w.world.get((x+dx,y+dy,z+dz))) == LAVA_ID for dx in (-2,0,2) for dy in (-1,0,1) for dz in (-2,0,2)))
    _environment['lava'] = ('ambient/lava' if lava else None, .25, 1.)
    # Use one nearby audible source per machine type, independent of network size.
    nearby = {}
    if air:
        for pos, bid in power.nodes.items():
            distance = math.dist(pos, tuple(player.position))
            if distance >= 12.: continue
            base = base_content(bid)
            if base == 653 and power.states.get(pos, {}).get('fuel', 0) > 0:
                key = 'generator'
            elif base in (656,659) and power.powered.get(pos, 0) > 0:
                key = 'charge' if base == 656 else 'motor'
            else:
                continue
            nearby[key] = max(nearby.get(key, 0.), .55*(1-distance/12)**2)
    for key in ('generator','motor','charge'):
        _environment[key] = ('power/'+key if key in nearby else None, nearby.get(key,0.), 1.)
    for key, start_sound, end_sound in [('generator','generator_start','generator_stop'),('charge','charge_start','charge_end')]:
        if key in nearby and key not in _power_keys:
            play('power/'+start_sound, nearby[key])
        elif key not in nearby and key in _power_keys:
            play('power/'+end_sound, .3)
    _power_keys.clear()
    _power_keys.update(nearby)


def _creature_call(player):
    from entities import sheep, hostiles, aliens, aquatic
    groups = [(sheep.sheep_list, lambda a: 'mob/sheep'),
              (hostiles.hostile_list, lambda a: 'mob/bat' if a.kind == 'bat' else 'mob/zombie' if a.kind == 'zombie' else 'mob/fuse' if a.fuse > 0 else None),
              (aliens.aliens, lambda a: 'mob/goat'),
              (aquatic.aquatic_list, lambda a: 'mob/splash')]
    candidates = [(a, key(a)) for group, key in groups for a in group if math.dist(tuple(a.position), tuple(player.position)) < 18]
    if candidates:
        animal, key = _rng.choice(candidates)
        if key:
            play(key, .55, position=animal.position, radius=22., external=True)


def update(dt, active):
    global _position, _stride, _scan, _gear, _call_timer
    if not enabled or not active:
        for channel in tuple(_loops):
            stop_loop(channel)
        _position = None
        _stride = 0.
        return
    if _backend is None:
        return
    from panda3d.core import AudioSound
    _voices[:] = [clip for clip in _voices if clip.status() == AudioSound.PLAYING]
    import player.player_controller as pc
    from systems import airgear, boats, vehicles, city_traffic, gameplay as gp, ocean
    player = pc.player
    if player is None:
        return
    air = atmosphere()
    wet = pc.player_in_water()
    _movement(player, vehicles.riding is not None or boats.riding is not None or city_traffic.riding is not None, wet, air)
    _vehicle_audio(vehicles.riding, boats.riding, city_traffic.riding, air)
    gear = 'parachute' if airgear.deployed else 'glide' if airgear.gliding else None
    if gear and gear != _gear:
        play('gear/'+gear, .8, external=True)
    _gear = gear
    _loop('gear', ('gear/flutter' if gear == 'parachute' else 'vehicle/wind') if gear and air else None, .45)
    _scan -= dt
    if _scan <= 0:
        _scan = .4
        _scan_environment(player, air, wet)
    for channel, (key, level, pitch) in _environment.items():
        _loop(channel, key, level, pitch)
    _call_timer -= dt
    if _call_timer <= 0:
        _call_timer = _rng.uniform(4., 8.)
        if air:
            _creature_call(player)
            if _environment.get('ambient', (None,))[0] == 'ambient/cave':
                play('ambient/drip', .3)
    for key, condition in [('hunger', gp.survival() and gp.hunger < 4), ('air', gp.survival() and ocean.air < 1.5)]:
        if condition and key not in _warning_keys:
            play('player/'+key)
            _warning_keys.add(key)
        elif not condition:
            _warning_keys.discard(key)
