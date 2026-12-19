"""Reachable celestial bodies with separate terrain, gravity and saved edits."""
import math
from ursina import Vec3

# name, surface gravity, physical radius, terrain salt, atmosphere
BODIES = {
    'overworld': ('Oberwelt', 9.81, 6000., 0, True),
    'luna': ('Krümelmond', 1.62, 1800., 813701, False),
    'ares': ('Rostplanet', 3.71, 3400., 813702, True),
    'frost': ('Frostmond', 1.30, 1500., 813703, False),
}


def active():
    from world import dimensions
    return dimensions.active if dimensions.active in BODIES else 'overworld'


def name(body):
    return BODIES[body][0]


def physics():
    body = BODIES[active()]
    return body[1], body[2]


def clear_caches():
    from world import terrain, structures, underground, villages
    villages._village.cache_clear()
    for function in (terrain.profile, terrain.ocean_profile, terrain._land_profile,
                     terrain.volcano, structures.landmark, underground._tunnel):
        function.cache_clear()


def profile(x, z, seed, body):
    from world.terrain import noise, hash2
    salt = BODIES[body][3]
    height = 80 + round((noise(x, z, seed+salt, .008)-.5)*22
                        + (noise(x, z, seed+salt+1, .06)-.5)*5)
    # Cell-centred craters with smooth rims, clipped consistently at seams.
    gx, gz = math.floor(x/80), math.floor(z/80)
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            cx, cz = gx+dx, gz+dz
            px = cx*80+15+hash2(cx, cz, seed+salt+2)*50
            pz = cz*80+15+hash2(cx, cz, seed+salt+3)*50
            radius = 9+hash2(cx, cz, seed+salt+4)*14
            distance = math.hypot(x-px, z-pz)/radius
            if distance < 1.25:
                height += round(-8*max(0., 1-distance*distance)+3*math.exp(-((distance-1)/.16)**2))
    return body, height


def travel(rocket, destination):
    from world import dimensions, chunks
    from world import save_load as sl
    import world.world as w
    import player.player_controller as pc
    from systems import vehicles, gameplay as gp, weather, day_night, music
    from entities import sheep, hostiles, aliens
    if destination not in BODIES or destination == dimensions.active:
        return False
    altitude, _, _ = vehicles.orbit(rocket, *physics())
    if altitude < 300 or rocket.fuel < 100:
        gp.message('flight_needs_orbit')
        return False
    # The same craft travels: remove it from the origin's snapshot before
    # clearing entities, then carry its remaining fuel/staging into the target.
    carried = vehicles.snapshot()[vehicles.vehicles.index(rocket)]
    carried['fuel'] = rocket.fuel-100
    carried['engine'] = False
    carried['velocity'] = [0, -5, 0]
    carried['rotation'] = [0, 0, 0]
    vehicles.vehicles.remove(rocket)
    if rocket.node is not None:
        w.enqueue_destroy(rocket.node)
    dimensions.states[dimensions.active] = sl.dimension_snapshot(pc.player)
    dimensions.active = destination
    target = dimensions.states.get(destination, {})
    chunks.unload_all_chunks()
    w.clear_world_data()
    sheep.clear_sheep()
    sheep.clear_pickups()
    clear_caches()
    ground = w.terrain_height(0, 0, w.current_seed)+1
    carried['ground'] = ground
    carried['pos'] = [.5, ground+320, .5]
    sl.restore_dimension_terrain(dict(target, player={'pos': carried['pos']}))
    weather.reset(w.current_seed, target.get('weather'))
    day_night.restore_day(target.get('day_index', 0))
    day_night.set_time_of_day(target.get('time_of_day', .25))
    vehicles.restore([*target.get('vehicles', []), carried])
    vehicles.riding = vehicles.vehicles[-1]
    pc.player.position = vehicles.riding.position+Vec3(0, 2, 0)
    pc.player.vertical_velocity = 0.
    pc.player.fall_peak_y = pc.player.y
    pc.player.air_time = 0.
    hostiles.restore(target.get('hostiles', []))
    aliens.restore(target.get('aliens', []))
    from entities import villagers
    villagers.restore(target.get('villagers', []))
    sl._restore_sheep(target.get('sheep', []))
    from systems import boats
    boats.restore(target.get('boats', []))
    dimensions.build_portals()
    chunks._last_player_chunk = None
    for key in chunks.get_chunks_in_range(0, 0, 1):
        chunks.build_chunk_immediate(*key)
    music.stop()
    gp.message('flight_arrival', name=name(destination))
    day_night.apply()
    sl.save_world(pc.player)
    return True
