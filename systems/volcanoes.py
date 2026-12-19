"""Timed volcanic eruptions: lava fountains, falling bombs and submarine plumes."""
import math
from ursina import Entity, Vec3, color
from ursina.shaders import unlit_shader
from blocks.block_definitions import LAVA_ID, WATER_ID
from world.terrain import volcano, VOLCANO_CELL, profile, hash2

particles = []
_emit_remaining = 0.
_warnings = set()
BOMB_HORIZONTAL_SPEED = 15.
BOMB_UP_SPEED = 22.
BOMB_GRAVITY = 15.


def reset():
    global _emit_remaining
    import world.world as w
    for p in particles:
        w.enqueue_destroy(p['entity'])
    particles.clear()
    _warnings.clear()
    _emit_remaining = 0.


def eruption_phase(v, seconds, seed):
    period = 120+int(hash2(v[0], v[1], seed+491)*70)
    return (seconds+hash2(v[0], v[1], seed+492)*period) % period, period


def erupt(v):
    import world.world as w
    from systems import water
    if w.world_root is None or len(particles) >= 64:
        return
    x, z, ground, radius, summit, sea = v
    # Emerge above the lava crust; submarine sources cool into solid rock.
    y = profile(x, z, w.current_seed)[1]+2.15
    angle = water._flow_clock*2.39996
    entity = Entity(parent=w.mob_root, model='cube', position=(x+.5, y, z+.5), scale=.35 if not sea else .23,
                    color=color.rgb32(255, 151, 30) if not sea else color.rgb32(143, 202, 209), shader=unlit_shader)
    speed = 3.5 if sea else BOMB_HORIZONTAL_SPEED
    velocity = Vec3(math.sin(angle)*speed, 4.5 if sea else BOMB_UP_SPEED, math.cos(angle)*speed)
    particles.append(dict(entity=entity, velocity=velocity, age=0., sea=sea))
    # Each fountain also spills real lava down one side of the crater.
    dx, dz = round(math.sin(angle)*5), round(math.cos(angle)*5)
    px, pz = x+dx, z+dz
    py = profile(px, pz, w.current_seed)[1]+1
    pos = (px, py, pz)
    if (px//16, pz//16) in w.generated_chunks and w.world.get(pos, 0) in (0, WATER_ID):
        w.set_block(*pos, LAVA_ID)


def update(dt):
    global _emit_remaining
    import world.world as w
    import player.player_controller as pc
    from systems import item_state, gameplay as gp
    dt = min(.1, max(0., dt))
    _emit_remaining -= dt
    if _emit_remaining <= 0:
        _emit_remaining = .35
        gx, gz = math.floor(pc.player.x/VOLCANO_CELL), math.floor(pc.player.z/VOLCANO_CELL)
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                v = volcano(gx+dx, gz+dz, w.current_seed)
                if not v or math.hypot(pc.player.x-v[0], pc.player.z-v[1]) > 90:
                    continue
                phase, period = eruption_phase(v, item_state.play_seconds, w.current_seed)
                cycle = int((item_state.play_seconds+hash2(v[0], v[1], w.current_seed+492)*period)//period)
                key = (v[0], v[1], cycle)
                if phase < 14:
                    erupt(v)
                    if key not in _warnings:
                        gp.message('submarine_eruption' if v[5] else 'volcano_eruption')
                        _warnings.add(key)
                elif phase > period-5 and key not in _warnings:
                    gp.message('volcano_rumbling')
                    _warnings.add(key)
    for p in tuple(particles):
        entity = p['entity']
        p['age'] += dt
        p['velocity'].y -= (1 if p['sea'] else BOMB_GRAVITY)*dt
        entity.position += p['velocity']*dt
        entity.rotation += Vec3(50, 70, 40)*dt
        pos = tuple(math.floor(v) for v in entity.position)
        from blocks.block_definitions import block_is_solid
        hit = block_is_solid(w.world.get(pos, 0))
        if not p['sea'] and (entity.position-pc.player.position).length() < 1.2:
            gp.damage(6, 'volcanic_bomb')
            hit = True
        if hit or p['age'] > (3 if p['sea'] else 5):
            if hit:
                from systems import sounds
                sounds.play('ambient/debris', position=entity.position, external=True, cooldown=.25)
            particles.remove(p)
            w.enqueue_destroy(entity)
    if len(_warnings) > 128:
        _warnings.clear()
