"""Persistent parallel worlds and seeded, walk-through border rifts."""
from dataclasses import dataclass
import copy
import math
import random

OVERWORLD = 'overworld'
SHADOW = 'shadow'
DIMENSIONS = (OVERWORLD, SHADOW, 'luna', 'ares', 'frost')
active = OVERWORLD
states = {}
portals = []
local_portals = []
_portal_entities = []
_cooldown = 0.0
_armed = True


@dataclass(frozen=True)
class Portal:
    axis: str
    side: int
    along: float
    bottom: int

    def position(self, half, inset=0.0):
        edge = self.side * (half - inset)
        return (edge, self.bottom, self.along) if self.axis == 'x' else (self.along, self.bottom, edge)


@dataclass(frozen=True)
class LocalPortal:
    core: tuple
    axis: str = 'z'
    side: int = -1

    def position(self, half, inset=0.):
        x, y, z = self.core
        return x+.5, y+1, z+4.5


def is_shadow():
    return active == SHADOW


def reset(data=None):
    global active, states, _cooldown, _armed
    data = data or {}
    active = data.get('dimension', OVERWORLD)
    if active not in DIMENSIONS:
        active = OVERWORLD
    states = copy.deepcopy({key: value for key, value in data.get('dimensions', {}).items()
                            if key in DIMENSIONS and isinstance(value, dict)})
    _cooldown, _armed = 1.5, False
    from systems import sounds
    sounds.play('portal/enter' if is_shadow() else 'portal/exit')
    clear_portals()
    from world import planets
    planets.clear_caches()


def serialized(current):
    result = {key: copy.deepcopy(states.get(key, {})) for key in DIMENSIONS}
    result[active] = copy.deepcopy(current)
    return result


def portal_layout(seed, half):
    import world.world as w
    from blocks.block_definitions import WATER_LEVEL
    rng = random.Random(seed + 782113)
    axis, side = rng.choice(('x', 'z')), rng.choice((-1, 1))
    along = rng.randrange(-half + 3, half - 3) + 0.5
    edge = -half if side < 0 else half - 1
    x, z = (edge, math.floor(along)) if axis == 'x' else (math.floor(along), edge)
    bottom = max(WATER_LEVEL + 1, w.terrain_height(x, z, seed) + 1)
    if rng.random() < 0.5:
        bottom += rng.randint(4, 18)
    return [Portal(axis, side, along, bottom)]


def clear_portals():
    import world.world as w
    for entity in _portal_entities:
        w.enqueue_destroy(entity)
    _portal_entities.clear()
    portals.clear()
    local_portals.clear()


def build_portals():
    import world.world as w
    from ursina import Entity, color
    from ursina.shaders import unlit_shader
    clear_portals()
    if active not in (OVERWORLD, SHADOW):
        return
    portals.extend(portal_layout(w.current_seed, w.WORLD_HALF))
    from blocks.block_definitions import base_content
    for core, bid in w.player_changes.items():
        if base_content(bid) != 613:
            continue
        portal = LocalPortal(core)
        local_portals.append(portal)
        if w.world_root is not None:
            x, y, z = core
            from blocks.rift_shader import rift_shader
            entity = Entity(parent=w.world_root, model='quad', position=(x+.5, y+2.5, z+2.5),
                            scale=(5, 5), shader=rift_shader, color=color.white, double_sided=True,
                            collider=None)
            _portal_entities.append(entity)
    if w.world_border is None:
        return
    for portal in portals:
        x, y, z = portal.position(w.WORLD_HALF, inset=0.015)
        entity = Entity(parent=w.world_border, model='cube', position=(x, y + 1.5, z),
                        scale=(0.035, 3, 1) if portal.axis == 'x' else (1, 3, 0.035),
                        color=color.black, shader=unlit_shader, collider=None)
        _portal_entities.append(entity)


def touching(portal, player, half):
    if isinstance(portal, LocalPortal):
        x, y, z = portal.core
        return (abs(player.x-(x+.5)) < 2.4 and abs(player.z-(z+2.5)) < player.footprint_radius+.15
                and player.y < y+5 and player.y+player.height > y+.1)
    edge = getattr(player, portal.axis)
    along = player.z if portal.axis == 'x' else player.x
    radius = player.footprint_radius
    return (abs(edge - portal.side * half) <= radius + 0.12
            and abs(along - portal.along) < 0.5 + radius
            and player.y < portal.bottom + 3 - 0.05
            and player.y + player.height > portal.bottom + 0.05)


def update(dt, player):
    global _cooldown, _armed
    import world.world as w
    _cooldown = max(0.0, _cooldown - max(0.0, dt))
    for entity in _portal_entities:
        if getattr(entity, 'shader', None) is not None:
            from systems.item_state import play_seconds
            entity.set_shader_input('phase', play_seconds)
    hit = next((p for p in (*local_portals, *portals) if touching(p, player, w.WORLD_HALF)), None)
    if hit is None:
        _armed = True
    elif _armed and _cooldown <= 0:
        travel(hit, player)
        return True
    return False


def activate(core):
    """Only a naturally seeded sanctum with an intact arch accepts the shard."""
    import world.world as w
    from world.structures import sanctum_at
    from blocks.block_definitions import B, ITEM_RIFT_SHARD_ID, base_content, purple_content
    from systems import gameplay as gp
    core = tuple(map(int, core))
    if base_content(w.world.get(core, 0)) == 613:
        gp.message('rift_already_open')
        return False
    if base_content(w.world.get(core, 0)) != 612 or not sanctum_at(core, w.current_seed):
        gp.message('rift_needs_sanctum')
        return False
    x, y, z = core
    arch = [(x+side, y+dy, z+2) for side in (-3, 3) for dy in range(6)]
    arch += [(x+dx, y+5, z+2) for dx in range(-3, 4)]
    for px, py, pz in arch:
        if w.streaming_active:
            w.ensure_chunk_data(px//16, pz//16)
    if any(base_content(w.world.get(pos, 0)) != B('obsidian') for pos in arch):
        gp.message('rift_arch_broken')
        return False
    if not gp.consume(ITEM_RIFT_SHARD_ID):
        return False
    awakened = purple_content(B('awakened_rift_core')) if is_shadow() else B('awakened_rift_core')
    w.set_block(*core, awakened)
    # The matching altar opens in the destination too, guaranteeing a return.
    destination = OVERWORLD if is_shadow() else SHADOW
    changes = states.setdefault(destination, {}).setdefault('changes', [])
    changes[:] = [entry for entry in changes if (entry['x'], entry['y'], entry['z']) != core]
    changes.append(dict(x=x, y=y, z=z, id=B('awakened_rift_core') if is_shadow() else purple_content(B('awakened_rift_core'))))
    build_portals()
    gp.message('rift_opened')
    return True


def travel(portal, player):
    global active, _cooldown, _armed
    from ursina import Vec2, Vec3
    import world.world as w
    import world.chunks as chunks
    import world.save_load as sl
    import entities.sheep as sheep
    import systems.day_night as day_night
    import player.player_controller as pc
    states[active] = sl.dimension_snapshot(player)
    active = OVERWORLD if is_shadow() else SHADOW
    target = states.get(active, {})
    chunks.unload_all_chunks()
    w.clear_world_data()
    sheep.clear_sheep()
    sheep.clear_pickups()
    x, y, z = portal.position(w.WORLD_HALF, inset=1.25)
    terrain_state = dict(target, player={'pos': [x, y, z]})
    sl.restore_dimension_terrain(terrain_state)
    from systems import weather
    weather.reset(w.current_seed, target.get('weather'))
    day_night.restore_day(target.get('day_index', 0))
    day_night.set_time_of_day(target.get('time_of_day', day_night.DEFAULT_TIME_OF_DAY))
    x, y, z = portal.position(w.WORLD_HALF, inset=1.25)
    # A return destination may have been built on since the previous visit.
    radius = player.footprint_radius
    y = max(y, max(w.solid_ground_y(bx, bz)
                   for bx in range(math.floor(x - radius), math.floor(x + radius) + 1)
                   for bz in range(math.floor(z - radius), math.floor(z + radius) + 1)))
    player.position = Vec3(x, y, z)
    player.rotation_y = (270 if portal.side > 0 else 90) if portal.axis == 'x' else (180 if portal.side > 0 else 0)
    player.vertical_velocity, player.air_time, player.grounded = 0.0, 0.0, False
    player.fall_peak_y = player.y
    player.condensate_velocity = Vec3(0, 0, 0)
    import systems.gameplay as gp
    gp.cold_exposure = 0.0
    pc.spawn_xz = Vec2(x, z)
    chunks._last_player_chunk = None
    cx, cz = chunks.pos_to_chunk(x, z)
    for chunk in chunks.get_chunks_in_range(cx, cz, 1):
        chunks.build_chunk_immediate(*chunk)
    chunks.update_chunks(x, z)
    sl._restore_sheep(target.get('sheep', []))
    from entities import hostiles
    hostiles.restore(target.get('hostiles', []))
    from entities import aliens
    aliens.restore(target.get('aliens', []))
    from entities import villagers
    villagers.restore(target.get('villagers', []))
    from systems import boats
    boats.restore(target.get('boats', []))
    from systems import vehicles
    vehicles.restore(target.get('vehicles', []))
    build_portals()
    _cooldown, _armed = 1.5, False
    day_night.apply()
    if w.current_world_name:
        sl.save_world(player)
