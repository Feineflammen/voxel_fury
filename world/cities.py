"""Seeded city plans drawn one chunk at a time."""
from dataclasses import dataclass
from functools import lru_cache

from blocks.block_definitions import (B, CHUNK_SIZE, CHAIRS_BY_TURN, DONER_BED_HEAD_ID, DONER_BED_ID,
                                      TABLE_ID, WATER_LEVEL)
from world import terrain

GENERATION = 3
CELL = 512
EDGE = 42
HARBOR_REACH = 84
ROAD = 24
BUS_LANE = 26
CAR_LANE = 22
PAVEMENT = 29


@dataclass(frozen=True)
class City:
    x: int
    y: int
    z: int
    seed: int
    pier: int = 0

    @property
    def arrival(self):
        return self.x+.5, self.y+1, self.z+.5


def enabled():
    from world import dimensions
    import world.world as w
    return dimensions.active == dimensions.OVERWORLD and w.terrain_generation >= GENERATION


def nearby(x, z, seed, radius):
    if not enabled():
        return
    for gx in range(int((x-radius)//CELL), int((x+radius)//CELL)+1):
        for gz in range(int((z-radius)//CELL), int((z+radius)//CELL)+1):
            city = city_in_cell(gx, gz, seed)
            if city and abs(city.x-x) <= radius and abs(city.z-z) <= radius:
                yield city


@lru_cache(maxsize=2048)
def city_in_cell(gx, gz, seed):
    """Centers and footprints stay well inside their own region."""
    from world import structures, villages
    import world.world as w
    if terrain.hash2(gx, gz, seed+12401) > .70:
        return None
    for attempt in range(10):
        salt = seed+12410+attempt*2
        x = gx*CELL+64+int(terrain.hash2(gx, gz, salt)*(CELL-128))
        z = gz*CELL+64+int(terrain.hash2(gx, gz, salt+1)*(CELL-128))
        if not w.world_contains(x, z, EDGE+2):
            continue
        biome, _ = terrain.profile(x, z, seed)
        if biome not in ('plains', 'forest', 'desert', 'taiga', 'cherry_grove', 'doner', 'badlands'):
            continue
        heights = [terrain.profile(x+dx, z+dz, seed)[1]
                   for dx in (-38, -19, 0, 19, 38) for dz in (-38, -19, 0, 19, 38)]
        if min(heights) <= WATER_LEVEL+1 or max(heights)-min(heights) > 11:
            continue
        if villages.reserved(x, z, seed, EDGE+4):
            continue
        overlaps_landmark = False
        for rare, size in structures.LANDMARK_CELLS:
            for lx in range((x-EDGE-8)//size, (x+EDGE+8)//size+1):
                for lz in range((z-EDGE-8)//size, (z+EDGE+8)//size+1):
                    site = structures.landmark(lx, lz, seed, rare)
                    if site and max(abs(x-site.x), abs(z-site.z)) <= EDGE+8:
                        overlaps_landmark = True
        if not overlaps_landmark:
            y = sorted(heights)[len(heights)//2]
            return City(x, y, z, seed, _pier_end(x, y, z, seed))
    return None


def _pier_end(x, y, z, seed):
    """A harbor needs a short, gentle approach and water across the pier."""
    from world import villages, structures
    if y > WATER_LEVEL+17:
        return 0
    for sign in (-1, 1):
        for distance in (60, 68, 76, HARBOR_REACH):
            end = z+sign*distance
            if end//CELL != z//CELL:
                break
            if any(terrain.profile(x+dx, end-sign*dz, seed)[1] >= WATER_LEVEL-1
                   for dx in (-3, 0, 3) for dz in (0, 5)):
                continue
            middle = z+sign*((EDGE+distance)//2)
            margin = (distance-EDGE)//2+6
            if villages.reserved(x, middle, seed, margin):
                break
            obstructed = any(abs(site.x-x) <= 11 and abs(site.z-middle) <= margin+6
                             for rare, size in structures.LANDMARK_CELLS
                             for gx in range((x-11)//size, (x+11)//size+1)
                             for gz in range((middle-margin-6)//size, (middle+margin+6)//size+1)
                             if (site := structures.landmark(gx, gz, seed, rare)))
            if not obstructed:
                return sign*distance
    return 0


# Center, half-width, half-depth, number of floors, wall, floor trim.
BUILDINGS = (
    (-11, -11, 6, 6, 5, 'white_concrete', 'cyan_concrete'),
    (11, 11, 7, 6, 7, 'stone_bricks', 'white_concrete'),
    (-11, 11, 7, 5, 2, 'white_concrete', 'spruce_planks'),
    (11, -11, 5, 5, 1, 'bricks', 'spruce_planks'),
    (-34, -34, 5, 5, 1, 'oak_planks', 'bricks'),
    (34, -34, 5, 5, 1, 'sandstone', 'bricks'),
    (-34, 34, 5, 5, 1, 'bricks', 'oak_planks'),
    (34, 34, 6, 5, 2, 'white_concrete', 'stone_bricks'),
)


def _building_column(data, x, z, y, dx, dz, rx, rz, floors, wall, trim):
    if abs(dx) > rx or abs(dz) > rz:
        return
    edge = abs(dx) == rx or abs(dz) == rz
    data[x, y, z] = B(trim)
    for level in range(1, floors*4+1):
        floor, step = divmod(level, 4)
        if level == floors*4:
            bid = B(trim)
        elif step == 0:
            bid = 0 if 0 <= dx <= 1 and -2 <= dz <= 2 else B(trim)
        elif edge:
            door = floor == 0 and abs(dx) <= 1 and abs(dz) == rz and step <= 2
            corner = abs(dx) == rx and abs(dz) == rz
            window = step in (2, 3) and not corner
            bid = 0 if door else B('glass' if window else wall)
        else:
            bid = 0
        if bid:
            data[x, y+level, z] = bid
    # Alternating flights share an opening. Each starts on a solid landing.
    for floor in range(floors-1):
        if dx == floor % 2:
            step = (dz if floor % 2 == 0 else -dz)+3
            if 1 <= step <= 4:
                data[x, y+floor*4+step, z] = B(trim)
    if not edge and dx in (-rx+1, rx-1) and dz in (-rz+1, rz-1):
        for floor in range(floors):
            data[x, y+floor*4+3, z] = B('lantern')


def _bedroom(x, z):
    """Native bed halves face +Z, just like beds generated in villages."""
    yield x, 1, z, DONER_BED_ID
    yield x, 1, z+1, DONER_BED_HEAD_ID
    yield x+1, 1, z+1, B('crate')


def _lounge(rx, rz):
    for x in range(-rx+1, -1):
        for z in range(0, rz-1):
            yield x, 0, z, B('blue' if x in (-rx+1, -2) or z == 0 else 'cyan_concrete')
    for x in range(-rx+1, -rx+4):
        yield x, 1, rz-2, CHAIRS_BY_TURN[2]
    yield -rx+2, 1, rz-4, TABLE_ID
    yield -rx+1, 1, -rz+1, B('bookshelf')
    yield -rx+1, 2, -rz+1, B('bookshelf')
    yield -rx+2, 1, -rz+1, B('dirt')
    yield -rx+2, 2, -rz+1, B('lavendel')


def _kitchen(rx, rz):
    for offset, material in enumerate(('white_concrete', 'iron_block', 'bricks')):
        yield rx-1, 1, -rz+1+offset, B(material)
    yield rx-1, 2, -rz+1, B('oak_slab')
    yield rx-2, 1, 0, TABLE_ID
    yield rx-2, 1, -1, CHAIRS_BY_TURN[0]
    yield rx-2, 1, 1, CHAIRS_BY_TURN[2]


def _reception(rx, rz):
    yield from _lounge(rx, rz)
    for z in range(-rz+2, -rz+5):
        yield rx-2, 1, z, B('white_concrete')
        yield rx-2, 2, z, B('oak_slab')
    yield rx-1, 1, 1, B('bookshelf')
    yield rx-1, 2, 1, B('bookshelf')
    yield rx-2, 1, rz-2, B('dirt')
    yield rx-2, 2, rz-2, B('rose')


def _office(rx, rz):
    for side in (-1, 1):
        x = side*(rx-2)
        for z in (-2, -1, 1, 2):
            yield x, 1, z, TABLE_ID
        for z in (-3, 0):
            yield x, 1, z, CHAIRS_BY_TURN[0]
        yield side*(rx-1), 1, rz-1, B('bookshelf')
        yield side*(rx-1), 2, rz-1, B('bookshelf')
        yield x, 1, rz-1, B('crate')


@lru_cache(maxsize=16)
def _interior_plan(rx, rz, floors):
    blocks = []
    for floor in range(floors):
        if floor == 0 and floors > 2:
            layout = _reception(rx, rz)
        elif 0 < floor < floors-1:
            layout = _office(rx, rz)
        elif floor == 0 and floors == 2:
            layout = (*_lounge(rx, rz), *_kitchen(rx, rz))
        elif floor == 1 and floors == 2:
            layout = (*_bedroom(2, rz-3), *_bedroom(-rx+1, rz-3),
                      (-rx+1, 1, -rz+1, B('bookshelf')), (rx-1, 1, -rz+1, B('bookshelf')))
        else:
            layout = (*_lounge(rx, rz), *_kitchen(rx, rz), *_bedroom(rx-2, rz-3))
        blocks.extend((x, floor*4+y, z, bid) for x, y, z, bid in layout)
    return tuple(blocks)


def _furnish_chunk_steps(data, city, x0, z0):
    for bx, bz, rx, rz, floors, _, _ in BUILDINGS:
        x, z = city.x+bx, city.z+bz
        if x+rx < x0 or x-rx >= x0+CHUNK_SIZE or z+rz < z0 or z-rz >= z0+CHUNK_SIZE:
            continue
        for index, (dx, dy, dz, bid) in enumerate(_interior_plan(rx, rz, floors)):
            px, pz = x+dx, z+dz
            if x0 <= px < x0+CHUNK_SIZE and z0 <= pz < z0+CHUNK_SIZE:
                data[px, city.y+dy, pz] = bid
            if index % 64 == 63:
                yield


def decorate_chunk_steps(data, heights, cx, cz, seed):
    x0, z0 = cx*CHUNK_SIZE, cz*CHUNK_SIZE
    for city in nearby(x0+8, z0+8, seed, HARBOR_REACH+8):
        for x in range(max(x0, city.x-EDGE), min(x0+CHUNK_SIZE, city.x+EDGE+1)):
            for z in range(max(z0, city.z-EDGE), min(z0+CHUNK_SIZE, city.z+EDGE+1)):
                dx, dz = x-city.x, z-city.z
                ring = max(abs(dx), abs(dz))
                ground = heights[x, z]
                blend = min(1., (EDGE-ring)/3)
                y = round(ground+(city.y-ground)*blend)
                road = ROAD-3 <= ring <= ROAD+3
                pavement = ROAD-5 <= ring <= PAVEMENT
                path = (min(abs(dx), abs(dz)) <= 1 or
                        (abs(abs(dx)-34) <= 1 and abs(dz) >= PAVEMENT))
                surface = B('grass')
                if road:
                    surface = B('white_concrete' if ring == ROAD and min(abs(dx), abs(dz)) % 6 < 3
                                else 'black_concrete')
                elif pavement or path:
                    surface = B('stone_bricks')
                elif ring > EDGE-3:
                    surface = terrain.surface_block(terrain.profile(x, z, seed)[0], ground)
                # Flatten only this column, including the tree halo.
                for by in range(y+1, ground+24):
                    data.pop((x, by, z), None)
                for by in range(ground+1, y):
                    data[x, by, z] = B('stone')
                data[x, y, z] = surface
                for bx, bz, rx, rz, floors, wall, trim in BUILDINGS:
                    _building_column(data, x, z, y, dx-bx, dz-bz, rx, rz, floors, wall, trim)
                if abs(dx) in (30, 32) and abs(dz) == 3:
                    for dy in (1, 2, 3):
                        data[x, y+dy, z] = B('iron_block')
                if 30 <= abs(dx) <= 32 and abs(dz) <= 3:
                    data[x, y+4, z] = B('cyan_concrete')
                if abs(dx) == 32 and abs(dz) <= 2:
                    data[x, y+2, z] = B('glass')
                if abs(dx) == 30 and dz == -4:
                    data[x, y+1, z] = B('cyan_concrete')
                    data[x, y+2, z] = B('white_concrete')
                yield
        yield from _furnish_chunk_steps(data, city, x0, z0)
        if city.pier:
            yield from _pier_steps(data, heights, city, x0, z0)


def _pier_steps(data, heights, city, x0, z0):
    sign = 1 if city.pier > 0 else -1
    end = abs(city.pier)
    start = EDGE-3
    # Reach deck height before the last five blocks, leaving a flat platform.
    for distance in range(start, end+1):
        z = city.z+sign*distance
        if not z0 <= z < z0+CHUNK_SIZE:
            continue
        progress = min(1., (distance-start)/(end-start-5))
        y = round(city.y+(WATER_LEVEL+1-city.y)*progress)
        half_width = 3 if distance >= end-5 else 1
        for dx in range(-half_width, half_width+1):
            x = city.x+dx
            if not x0 <= x < x0+CHUNK_SIZE:
                continue
            ground = heights[x, z]
            for by in range(y+1, max(y+3, ground+24)):
                data.pop((x, by, z), None)
            data[x, y, z] = B('spruce_planks')
            if abs(dx) == half_width and distance % 4 == 0:
                for by in range(ground+1, y):
                    data[x, by, z] = B('spruce_log')
                data[x, y+1, z] = B('oak_fence')
            yield
