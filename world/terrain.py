"""Coordinate-seeded biomes and vegetation; independent of chunk visit order."""
import math
from functools import lru_cache
from blocks.block_definitions import B, WATER_LEVEL, WORLD_MIN_Y, WORLD_HEIGHT_RAISE, SNOW_LAYER_IDS
from world import native_chunks

BIOME_SIZE = 384
BIOMES = ('plains', 'forest', 'desert', 'mountains', 'doner',
          'badlands', 'marsh', 'cherry_grove', 'taiga')
OCEAN_BIOMES = ('coral_reef', 'kelp_forest', 'deep_ocean', 'underwater_volcano')
BIOMES += OCEAN_BIOMES + ('volcanic_peaks',)
ELEVATIONS = tuple(h + WORLD_HEIGHT_RAISE for h in (47, 52, 49, 133, 68, 77, 41, 64, 74))
SNOW_LINE = 98 + WORLD_HEIGHT_RAISE
DEEP_SEA_FLOOR = 2
legacy_center = False


def hash2(x, z, seed):
    n = (x * 374761393 + z * 668265263 + seed * 1274126177) & 0x7fffffff
    n = ((n ^ (n >> 13)) * 1103515245) & 0x7fffffff
    return ((n ^ (n >> 16)) & 0x7fffffff) / 0x7fffffff


@lru_cache(maxsize=16384)
def _noise_corners(x, z, seed):
    return (hash2(x, z, seed), hash2(x + 1, z, seed),
            hash2(x, z + 1, seed), hash2(x + 1, z + 1, seed))


def noise(x, z, seed, scale):
    x, z = x * scale, z * scale
    ix, iz = math.floor(x), math.floor(z)
    fx, fz = x - ix, z - iz
    fx, fz = fx * fx * (3 - 2 * fx), fz * fz * (3 - 2 * fz)
    a, b, c, d = _noise_corners(ix, iz, seed)
    return a + (b - a) * fx + (c - a) * fz + (a - b - c + d) * fx * fz


@lru_cache(maxsize=4096)
def region(gx, gz, seed):
    # Clustering makes the already broad doner regions especially expansive.
    if hash2(gx // 2, gz // 2, seed + 771) < .23:
        return 4
    return min(8, int(hash2(gx, gz, seed + 931) * 9))


@lru_cache(maxsize=65536)
def _land_profile(x, z, seed):
    sx, sz = x / BIOME_SIZE, z / BIOME_SIZE
    gx, gz = math.floor(sx), math.floor(sz)
    fx, fz = sx - gx, sz - gz
    tx, tz = fx * fx * (3 - 2 * fx), fz * fz * (3 - 2 * fz)
    cells = ((gx, gz, (1-tx)*(1-tz)), (gx+1, gz, tx*(1-tz)),
             (gx, gz+1, (1-tx)*tz), (gx+1, gz+1, tx*tz))
    elevation = sum(ELEVATIONS[region(a, b, seed)] * weight for a, b, weight in cells)
    mountain = sum(weight for a, b, weight in cells if region(a, b, seed) == 3)
    biome = BIOMES[region(gx + (fx >= .5), gz + (fz >= .5), seed)]
    broad = noise(x, z, seed, .006) - .5
    detail = noise(x, z, seed + 99, .035) - .5
    ridge = 1 - abs(2 * noise(x, z, seed + 643, .013) - 1)
    height = round(elevation + broad * 19 + detail * (5 + mountain * 13)
                   + mountain * ridge * 27)
    if legacy_center:
        distance = max(abs(x), abs(z))
        if distance < 192:
            old = 40 + WORLD_HEIGHT_RAISE + round((noise(x, z, seed, .035) + noise(x, z, seed+9999, .08)*.4)/1.4*8)
            blend = max(0, min(1, (distance-128)/64))
            height = round(old*(1-blend) + height*blend)
            if distance < 128:
                biome = 'plains'
    return biome, height


@lru_cache(maxsize=65536)
def ocean_profile(x, z, seed):
    if native_chunks.backend is not None and abs(x) <= 1_000_000 and abs(z) <= 1_000_000:
        biome, height = native_chunks.backend.ocean_profile(
            x, z, seed, legacy_center, BIOME_SIZE, WORLD_HEIGHT_RAISE, WATER_LEVEL, DEEP_SEA_FLOOR, ELEVATIONS)
        return BIOMES[biome], height
    biome, height = _land_profile(x, z, seed)
    # Broad basins have continuous shelves; a small starting island preserves
    # familiar spawn locations and gives survival players somewhere to build.
    # Warped, overlapping scales produce branching shelves and long trenches
    # instead of round basins around individual low-frequency noise minima.
    wx = x + (noise(x, z, seed+18031, .0011)-.5)*520
    wz = z + (noise(x, z, seed+18032, .0011)-.5)*520
    sea = (noise(wx, wz, seed+18021, .0016)*.65
           + noise(wx*.7, wz*1.4, seed+18033, .0038)*.25
           + noise(x, z, seed+18034, .009)*.10)
    strength = max(0., min(1., (.46-sea)/.13))
    strength *= max(0., min(1., (max(abs(x), abs(z))-96)/128))
    if legacy_center:
        strength *= max(0., min(1., (max(abs(x), abs(z))-192)/128))
    trench = (noise(wx*.55, wz*1.6, seed+18022, .006)*.7
              + noise(wx, wz, seed+18035, .017)*.3)
    depth = 13 + round(trench*22)
    # Shelves blend continuously into abyssal basins near Y=2, even after
    # raising land and sea level. The deepest floor stays above bedrock.
    abyss = max(0., min(1., (depth-23)/7))
    abyss = abyss*abyss*(3-2*abyss)
    floor = (WATER_LEVEL-depth)*(1-abyss) + DEEP_SEA_FLOOR*abyss
    height = round(height*(1-strength) + floor*strength)
    if height < WATER_LEVEL-3:
        temperature = noise(x, z, seed+18023, .003)
        biome = 'deep_ocean' if height < WATER_LEVEL-25 else ('coral_reef' if temperature > .52 else 'kelp_forest')
    return biome, height


VOLCANO_CELL = 256


@lru_cache(maxsize=8192)
def volcano(gx, gz, seed):
    if hash2(gx, gz, seed+41001) > .19:
        return None
    x = gx*VOLCANO_CELL + 48 + int(hash2(gx, gz, seed+41002)*160)
    z = gz*VOLCANO_CELL + 48 + int(hash2(gx, gz, seed+41003)*160)
    if max(abs(x), abs(z)) < 160:
        return None
    biome, ground = ocean_profile(x, z, seed)
    underwater = biome in OCEAN_BIOMES
    radius = 25 + int(hash2(gx, gz, seed+41004)*14)
    summit = min(WATER_LEVEL-5, ground+16) if underwater else ground+31
    return x, z, ground, radius, summit, underwater


def volcano_at(x, z, seed):
    # Centers stay far enough inside their cell that the cone cannot overlap
    # another cell. This also keeps per-column lookup inexpensive.
    v = volcano(math.floor(x/VOLCANO_CELL), math.floor(z/VOLCANO_CELL), seed)
    return v if v and math.hypot(x-v[0], z-v[1]) <= v[3] else None


@lru_cache(maxsize=65536)
def _profile(x, z, seed, body):
    if body != 'overworld':
        from world import planets
        return planets.profile(x, z, seed, body)
    biome, h = ocean_profile(x, z, seed)
    v = volcano_at(x, z, seed)
    if v:
        vx, vz, ground, radius, summit, sea = v
        distance = math.hypot(x-vx, z-vz)
        cone = ground + (summit-ground)*(1-distance/radius)
        if distance < 5:
            cone = summit-7 + distance*.35
        h = max(h, round(cone))
        biome = 'underwater_volcano' if sea else 'volcanic_peaks'
    return biome, h


def profile(x, z, seed):
    from world import planets
    return _profile(x, z, seed, planets.active())


profile.cache_clear = _profile.cache_clear


def surface_block(biome, height):
    if biome in ('luna', 'ares', 'frost'):
        return B({'luna': 'stone', 'ares': 'red_sand', 'frost': 'ice'}[biome])
    if biome in ('volcanic_peaks', 'underwater_volcano'):
        return B('basalt')
    if biome == 'deep_ocean':
        return B('gravel')
    if height <= WATER_LEVEL:
        return B('sand')
    if height >= SNOW_LINE:
        return B('stone')
    return B({'desert': 'sand', 'badlands': 'red_sand', 'doner': 'doner_soil',
              'marsh': 'grass'}.get(biome, 'grass'))


def snow_layers(x, z, seed):
    biome, h = profile(x, z, seed)
    if h < SNOW_LINE or biome in ('volcanic_peaks', 'underwater_volcano'):
        return 0
    slope = max(abs(profile(x+dx, z+dz, seed)[1] - h)
                for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    # Wind scours steep faces; flatter ledges collect thicker drifts.
    return max(0, min(8, round(2 - slope * 2 + noise(x, z, seed + 19, .08) * 7)))


def tree_kind(x, z, seed):
    biome, height = profile(x, z, seed)
    chance = {'forest': .027, 'taiga': .022, 'cherry_grove': .023,
              'plains': .003, 'marsh': .010, 'doner': .002, 'desert': .001}.get(biome, 0)
    if height <= WATER_LEVEL or height >= SNOW_LINE or hash2(x, z, seed + 77777) >= chance:
        return None
    from world import villages
    if villages.reserved(x, z, seed, 5):
        return None
    kind = {'taiga': 'spruce', 'cherry_grove': 'cherry', 'desert': 'palm',
            'marsh': 'dark'}.get(biome, 'birch' if hash2(x, z, seed+55) < .35 else 'oak')
    from world.underground import carve_streamed_caves_steps
    width = 2 if kind == 'dark' else 1
    heights = {(x+dx, z+dz): profile(x+dx, z+dz, seed)[1]
               for dx in range(width) for dz in range(width)}
    if max(heights.values()) - min(heights.values()) > 2:
        return None
    support = {(bx, h, bz): B('dirt') for (bx, bz), h in heights.items()}
    for _ in carve_streamed_caves_steps(support, heights, seed):
        pass
    if len(support) != len(heights):
        return None
    from world.structures import landmarks_for_chunk
    for s in landmarks_for_chunk(x//16, z//16, seed):
        radius = (6 if s.kind.endswith('sanctum') else 4) + 5
        if abs(s.x-x) <= radius and abs(s.z-z) <= radius:
            return None
    return kind


def tree_blocks(x, z, seed):
    kind = tree_kind(x, z, seed)
    if kind is None:
        return
    ground = profile(x, z, seed)[1]
    h = (12 if kind in ('spruce', 'dark') else 7) + int(hash2(x, z, seed+66) * 5)
    log = B({'spruce': 'spruce_log', 'birch': 'birch_log', 'dark': 'dark_log',
             'cherry': 'cherry_log'}.get(kind, 'wood'))
    leaves = B({'spruce': 'spruce_leaves', 'birch': 'birch_leaves', 'dark': 'dark_leaves',
                'cherry': 'cherry_leaves'}.get(kind, 'leaves'))
    width = 2 if kind == 'dark' else 1
    for dx in range(width):
        for dz in range(width):
            for y in range(profile(x+dx, z+dz, seed)[1]+1, ground+h+1):
                yield (x+dx, y, z+dz), log
    top = ground + h
    if kind == 'palm':
        for side in (-1, 1):
            for d in range(1, 5):
                for dx, dz in ((side*d, 0), (0, side*d)):
                    yield (x+dx, top - (d == 4), z+dz), leaves
        yield (x, top+1, z), leaves
        return
    levels = range(top-8, top+2) if kind == 'spruce' else range(top-3, top+3)
    for y in levels:
        radius = max(0, (top-y+2)//3) if kind == 'spruce' else (4 if kind in ('dark', 'cherry') else 3)
        if kind != 'spruce' and y in (top-3, top+2):
            radius -= 1
        for dx in range(-radius, radius+1):
            for dz in range(-radius, radius+1):
                if dx*dx + dz*dz > (radius+.4)**2 or (dx == dz == 0 and y <= top):
                    continue
                yield (x+dx, y, z+dz), leaves


def generate_chunk_steps(cx, cz, seed):
    from blocks.block_definitions import CHUNK_SIZE, DIRT_DEPTH, FLOWER_IDS
    from world.underground import carve_streamed_caves_steps, generate_ore_veins_steps
    from world import planets
    x0, z0 = cx * CHUNK_SIZE, cz * CHUNK_SIZE
    stone = B('stone')
    fill_water = planets.active() == 'overworld'
    water_id = B('water')
    native = native_chunks.backend
    heights, data = {}, {}
    for x in range(x0, x0+CHUNK_SIZE):
        columns = []
        for z in range(z0, z0+CHUNK_SIZE):
            biome, h = profile(x, z, seed)
            heights[x, z] = h
            surface = surface_block(biome, h)
            subsoil = B('sandstone') if biome == 'desert' else B('dirt')
            if biome in ('luna', 'ares', 'frost'):
                subsoil = B({'luna': 'stone', 'ares': 'sandstone', 'frost': 'ice'}[biome])
            if biome == 'doner':
                subsoil = B('doner_rock')
            if native is not None:
                columns.append((x, z, h, surface, subsoil))
                yield
                continue
            for y in range(WORLD_MIN_Y, h-DIRT_DEPTH+1):
                data[x, y, z] = stone
            for y in range(max(WORLD_MIN_Y, h-DIRT_DEPTH+1), h):
                data[x, y, z] = subsoil
            if h >= WORLD_MIN_Y:
                data[x, h, z] = surface
            if fill_water:
                for y in range(h+1, WATER_LEVEL+1):
                    data[x, y, z] = water_id
            yield
        if native is not None:
            native.fill_columns(data, columns, WORLD_MIN_Y, DIRT_DEPTH, stone, WATER_LEVEL,
                                water_id if fill_water else None)
    yield from carve_streamed_caves_steps(data, heights, seed)
    yield from generate_ore_veins_steps(data, heights, seed)
    for (x, z), h in heights.items():
        if (x, h, z) not in data:
            continue
        layers = snow_layers(x, z, seed)
        if layers:
            data[x, h+1, z] = SNOW_LAYER_IDS[layers-1]
        biome = profile(x, z, seed)[0]
        roll = hash2(x, z, seed+424242)
        if biome in ('volcanic_peaks', 'underwater_volcano'):
            v = volcano_at(x, z, seed)
            if v:
                distance = math.hypot(x-v[0], z-v[1])
                for y in range(max(WORLD_MIN_Y, h-3), h+1):
                    data[x, y, z] = B('sulfur_ore') if roll < .08 else B('basalt')
                if distance < 2.1:
                    data[x, h, z] = B('magma')
                    data[x, h+1, z] = B('lava')
                elif roll < .02:
                    data[x, h, z] = B('pumice')
                if biome == 'underwater_volcano' and 5 < distance < 17 and roll < .025:
                    data[x, h+1, z] = B('hydrothermal_vent')
        elif biome in OCEAN_BIOMES and h < WATER_LEVEL-3:
            if biome == 'coral_reef' and roll < .16:
                coral = ('pink_coral', 'blue_coral', 'golden_coral')[min(2, int(hash2(x, z, seed+85)*3))]
                data[x, h+1, z] = B(coral)
                if roll < .035:
                    data[x, h+2, z] = B(coral)
            elif biome == 'kelp_forest' and roll < .12:
                for y in range(h+1, min(WATER_LEVEL, h+4+int(hash2(x, z, seed+86)*9))):
                    data[x, y, z] = B('kelp')
            elif roll < .065:
                data[x, h+1, z] = B('seagrass')
            if .19 < roll < .197:
                data[x, h+1, z] = B('pearl_cluster')
            elif biome == 'deep_ocean' and .20 < roll < .215:
                data[x, h+1, z] = B('hydrothermal_vent')
        elif data[x, h, z] == B('grass') and roll < .028:
            flower = FLOWER_IDS[min(2, int(hash2(x, z, seed+515151)*3))]
            data[x, h+1, z] = flower
        elif biome == 'desert' and h > WATER_LEVEL and roll < .002:
            for y in range(h+1, h+4):
                data[x, y, z] = B('cactus')
        elif biome == 'doner' and h > WATER_LEVEL and roll < .004:
            # Naturally occurring kebab spires, with pale bread caps.
            for y in range(h+1, h+5):
                data[x, y, z] = B('doner_rock')
            data[x, h+5, z] = B('sandstone')
            data[x, h+6, z] = B('doener_drehspiess')
        yield
    # The halo includes neighbouring tree roots: crowns cross seams identically
    # regardless of which chunk was visited first.
    logs = {B(n) for n in ('wood', 'spruce_log', 'birch_log', 'dark_log', 'cherry_log')}
    for x in range(x0-5, x0+CHUNK_SIZE+5):
        for z in range(z0-5, z0+CHUNK_SIZE+5):
            for pos, bid in tree_blocks(x, z, seed):
                bx, by, bz = pos
                if x0 <= bx < x0+CHUNK_SIZE and z0 <= bz < z0+CHUNK_SIZE:
                    old = data.get(pos)
                    if old is None or (bid in logs and old not in logs and by > heights[bx, bz]):
                        data[pos] = bid
            yield
    from world.structures import decorate_chunk_steps
    yield from decorate_chunk_steps(data, cx, cz, seed)
    from world import villages
    yield from villages.decorate_chunk_steps(data, cx, cz, seed)
    from world import cities
    yield from cities.decorate_chunk_steps(data, heights, cx, cz, seed)
    from world import dragstrips
    yield from dragstrips.decorate_chunk_steps(data, heights, cx, cz, seed)
    return data



def generate_chunk(cx, cz, seed):
    work = generate_chunk_steps(cx, cz, seed)
    while True:
        try:
            next(work)
        except StopIteration as finished:
            return finished.value
