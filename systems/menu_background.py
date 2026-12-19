"""A disposable panorama using the game's biome, terrain and tree generators."""
import random
from ursina import camera, scene, Vec3
from blocks.block_definitions import B, WATER_LEVEL, SNOW_LAYER_IDS, FLOWER_IDS

body = 'overworld'
biome = 'plains'
_active = False
_rng = random.Random()


def choose_scene(selected_body=None):
    from world import terrain, dimensions
    global body, biome
    body = selected_body or _rng.choice(('overworld',)*7+('luna', 'ares', 'frost'))
    dimensions.active = body
    seed = _rng.randrange(1, 2**30)
    desired = _rng.choice(terrain.BIOMES) if body == 'overworld' else body
    center = (0, 0)
    for _ in range(1200):
        center = (_rng.randrange(-1400, 1400)//16*16, _rng.randrange(-1400, 1400)//16*16)
        if terrain.profile(*center, seed)[0] == desired:
            break
    biome = terrain.profile(*center, seed)[0]
    return seed, center


def show(selected_body=None, refresh=False):
    global _active
    import world.world as w
    from world import chunks, terrain
    from systems import day_night, weather, water
    if _active and w.world and not refresh:
        return
    chunks.unload_all_chunks()
    w.clear_world_data()
    terrain.legacy_center = False
    terrain._land_profile.cache_clear()
    terrain.ocean_profile.cache_clear()
    terrain.profile.cache_clear()
    seed, (cx, cz) = choose_scene(selected_body)
    w.current_seed = seed
    # Only surface layers are needed for a panorama. They use the exact world
    # height/material/vegetation rules without generating unseen caves and ores.
    low_x, low_z = cx-48, cz-48
    for x in range(low_x, cx+48):
        for z in range(low_z, cz+48):
            region, height = terrain.profile(x, z, seed)
            surface = terrain.surface_block(region, height)
            depth = max(5, height-min(terrain.profile(x+dx, z+dz, seed)[1]
                                    for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)))+1)
            for y in range(height-depth, height+1):
                w.world[x, y, z] = surface if y == height else B('stone')
            if body == 'overworld' and height < WATER_LEVEL:
                w.world[x, WATER_LEVEL, z] = B('water')
            layers = terrain.snow_layers(x, z, seed)
            if layers:
                w.world[x, height+1, z] = SNOW_LAYER_IDS[layers-1]
            if surface == B('grass') and terrain.hash2(x, z, seed+424242) < .028:
                w.world[x, height+1, z] = FLOWER_IDS[int(terrain.hash2(x, z, seed+515151)*3)]
    logs = {B(n) for n in ('wood', 'birch_log', 'spruce_log', 'dark_log', 'cherry_log')}
    for x in range(low_x-5, cx+53):
        for z in range(low_z-5, cz+53):
            for pos, bid in terrain.tree_blocks(x, z, seed):
                if low_x <= pos[0] < cx+48 and low_z <= pos[2] < cz+48:
                    if pos not in w.world or bid in logs:
                        w.world[pos] = bid
    water.initialize_sources(pos for pos, bid in w.world.items() if bid == B('water'))
    w.rebuild_solid_column_tops()
    w.rebuild_chunk_block_index()
    for key in tuple(w.chunk_block_data):
        w.rebuild_chunk(*key)
    camera.parent = scene
    height = max(max(terrain.profile(cx+dx, cz+dz, seed)[1], WATER_LEVEL if body == 'overworld' else 0)
                 for dx in range(-3, 4) for dz in range(-3, 4))
    canopy = max((w.solid_column_tops.get((cx+dx, cz+dz), height) for dx in range(-4, 5)
                  for dz in range(-4, 5)), default=height)
    camera.position = Vec3(cx+.5, max(height+7, canopy+4), cz+.5)
    camera.rotation = (10, _rng.randrange(360), 0)
    if w.ground_plane is not None:
        w.ground_plane.enabled = False
    weather.reset(seed)
    day_night.set_time_of_day(.27)
    _active = True


def hide():
    global _active
    _active = False
    import world.world as w
    if w.ground_plane is not None:
        w.ground_plane.enabled = True


def update(dt):
    camera.rotation_y += max(0., dt)*2


def cycle_body():
    from world import planets
    bodies = tuple(planets.BODIES)
    show(bodies[(bodies.index(body)+1)%len(bodies)], refresh=True)
