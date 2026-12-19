"""Seeded quarter-mile strips with flat lanes and space to slow down."""
from dataclasses import dataclass
from functools import lru_cache

from blocks.block_definitions import B, CHUNK_SIZE, RACE_LIGHT_ID, WATER_LEVEL
from world import cities, terrain

QUARTER_MILE = 402.336
FINISH = 402
RUNOFF = 54
APPROACH = 18
HALF_WIDTH = 9
CELL = 1024
PAVED_HALF_WIDTH = 7
FLAT_START = -APPROACH+6
FLAT_END = FINISH+RUNOFF-8
ASPHALT = B('black_concrete')
PAINT = B('white_concrete')
SHOULDER = B('stone_bricks')
_UNSUITABLE_BIOMES = frozenset(('mountains', 'volcanic_peaks', *terrain.OCEAN_BIOMES))


@dataclass(frozen=True)
class Strip:
    x: int
    y: int
    z: int
    seed: int

    @property
    def light(self):
        return self.x+6, self.y+2, self.z

    @property
    def arrival(self):
        return self.x+7.5, self.y+1, self.z-9.5


def _survey(x, z0, z1, seed):
    heights = []
    low, high = float('inf'), -float('inf')
    for z in (*range(z0, z1, 25), z1):
        for dx in (-7, 0, 7):
            biome, height = terrain.profile(x+dx, z, seed)
            if biome in _UNSUITABLE_BIOMES or height <= WATER_LEVEL+1:
                return None
            low, high = min(low, height), max(high, height)
            if high-low > 18:
                return None
            heights.append(height)
    heights.sort()
    return heights[len(heights)//2]


@lru_cache(maxsize=1024)
def strip_in_cell(gx, gz, seed):
    from world import structures, villages
    import world.world as w
    for attempt in range(10):
        salt = seed+14137+attempt*2
        x = gx*CELL+32+int(terrain.hash2(gx, gz, salt)*(CELL-64))
        z = gz*CELL+48+int(terrain.hash2(gx, gz, salt+1)*(CELL-FINISH-RUNOFF-80))
        z0, z1 = z-APPROACH, z+FINISH+RUNOFF
        if not (w.world_contains(x, z0, HALF_WIDTH+1) and w.world_contains(x, z1, HALF_WIDTH+1)):
            continue
        height = _survey(x, z0, z1, seed)
        if height is None:
            continue
        mid, radius = (z0+z1)//2, (z1-z0)//2+70
        if any(abs(v.x-x) <= villages.RADIUS+HALF_WIDTH+2 and z0-villages.RADIUS <= v.z <= z1+villages.RADIUS
               for v in villages.nearby(x, mid, seed, radius)):
            continue
        if any(abs(city.x-x) <= cities.EDGE+HALF_WIDTH+3 and
               z0-cities.HARBOR_REACH <= city.z <= z1+cities.HARBOR_REACH
               for city in cities.nearby(x, mid, seed, radius+cities.HARBOR_REACH)):
            continue
        if any(abs(site.x-x) <= HALF_WIDTH+7 and z0-7 <= site.z <= z1+7
               for rare, size in structures.LANDMARK_CELLS
               for sx in range((x-HALF_WIDTH-7)//size, (x+HALF_WIDTH+7)//size+1)
               for sz in range((z0-7)//size, (z1+7)//size+1)
               if (site := structures.landmark(sx, sz, seed, rare))):
            continue
        return Strip(x, height, z, seed)
    return None


def in_box(x0, z0, x1, z1, seed):
    if not cities.enabled():
        return
    for gx in range(x0//CELL, x1//CELL+1):
        for gz in range(z0//CELL, z1//CELL+1):
            strip = strip_in_cell(gx, gz, seed)
            if strip:
                yield strip


def in_player_cell(x, z, seed):
    if cities.enabled():
        return strip_in_cell(int(x//CELL), int(z//CELL), seed)


def pavement_block(offset, along):
    if offset > 5:
        return SHOULDER
    painted = along in (0, FINISH) or (offset == 0 and along % 12 < 6)
    return PAINT if painted else ASPHALT


def decorate_chunk_steps(data, heights, cx, cz, seed):
    x0, z0 = cx*CHUNK_SIZE, cz*CHUNK_SIZE
    x1, z1 = x0+CHUNK_SIZE, z0+CHUNK_SIZE
    for strip in in_box(x0, z0, x1-1, z1-1, seed):
        for x in range(max(x0, strip.x-HALF_WIDTH), min(x1, strip.x+HALF_WIDTH+1)):
            offset = abs(x-strip.x)
            for z in range(max(z0, strip.z-APPROACH), min(z1, strip.z+FINISH+RUNOFF+1)):
                along = z-strip.z
                ground = heights[x, z]
                blend = min(1., (HALF_WIDTH-offset)/2,
                            (along+APPROACH)/6, (FINISH+RUNOFF-along)/8)
                y = round(ground+(strip.y-ground)*blend)
                for by in range(y+1, ground+24):
                    data.pop((x, by, z), None)
                for by in range(ground+1, y):
                    data[x, by, z] = B('stone')
                data[x, y, z] = pavement_block(offset, along) if offset <= PAVED_HALF_WIDTH else B('grass')
                if (x, y+2, z) == strip.light:
                    data[x, y+1, z] = B('iron_block')
                    data[x, y+2, z] = RACE_LIGHT_ID
                if along == FINISH and offset == 6:
                    data[x, y+1, z] = B('white_concrete')
                    data[x, y+2, z] = B('black_concrete')
                    data[x, y+3, z] = B('white_concrete')
                yield
