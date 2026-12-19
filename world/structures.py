"""Seeded landmarks with chunk-clipped footprints and no visit-order effects."""
from dataclasses import dataclass
from functools import lru_cache
from blocks.block_definitions import B, CHAIRS_BY_TURN, CHUNK_SIZE, TABLE_ID, WATER_LEVEL
from world.terrain import hash2, profile

LANDMARK_CELLS = ((False, 192), (True, 1024))


@dataclass(frozen=True)
class Structure:
    kind: str
    x: int
    y: int
    z: int

    @property
    def core(self):
        return self.x, self.y+1, self.z


@lru_cache(maxsize=8192)
def landmark(gx, gz, seed, rare=False):
    from world import planets
    if planets.active() != 'overworld':
        return None
    size = LANDMARK_CELLS[rare][1]
    salt = 72001 if rare else 71001
    if hash2(gx, gz, seed+salt) > (.16 if rare else .42):
        return None
    x = gx*size + 24 + int(hash2(gx, gz, seed+salt+1)*(size-48))
    z = gz*size + 24 + int(hash2(gx, gz, seed+salt+2)*(size-48))
    biome, h = profile(x, z, seed)
    if biome in ('volcanic_peaks', 'underwater_volcano'):
        return None
    sea = h < WATER_LEVEL-5
    if not sea and h <= WATER_LEVEL+1:
        return None
    if rare:
        kind = 'sunken_sanctum' if sea else 'rift_sanctum'
    elif sea:
        kind = 'shipwreck' if hash2(gx, gz, seed+salt+3) < .55 else 'ocean_ruins'
    else:
        kind = 'desert_shrine' if biome == 'desert' else ('watchtower' if hash2(gx, gz, seed+salt+3) < .5 else 'abandoned_cabin')
    heights = [profile(x+dx, z+dz, seed)[1] for dx in (-6, 0, 6) for dz in (-6, 0, 6)]
    if max(heights)-min(heights) > 11:
        return None
    return Structure(kind, x, max(heights)+1, z)


def landmarks_for_chunk(cx, cz, seed):
    # Every footprint fits within its center's cell, including its border halo.
    for rare, size in LANDMARK_CELLS:
        for gx in range((cx*CHUNK_SIZE-9)//size, ((cx+1)*CHUNK_SIZE+9)//size+1):
            for gz in range((cz*CHUNK_SIZE-9)//size, ((cz+1)*CHUNK_SIZE+9)//size+1):
                s = landmark(gx, gz, seed, rare)
                from world import villages
                if s and not villages.reserved(s.x, s.z, seed, 12) and abs(s.x-(cx*16+8)) <= 17 and abs(s.z-(cz*16+8)) <= 17:
                    yield s


def sanctum_at(core, seed):
    x, y, z = core
    s = landmark(x//1024, z//1024, seed, True)
    return s if s and s.core == tuple(core) else None


def structure_blocks(s):
    """Coordinates relative to a flat foundation. Zero explicitly clears rooms."""
    sea = s.kind in ('shipwreck', 'ocean_ruins', 'sunken_sanctum')
    fill = B('water') if sea else 0
    stone = B('barnacle_stone') if sea else B('stone_bricks')
    sanctum = s.kind.endswith('sanctum')
    radius = 6 if sanctum else 4
    for dx in range(-radius, radius+1):
        for dz in range(-radius, radius+1):
            yield (s.x+dx, s.y, s.z+dz), stone
            for dy in range(1, 7 if sanctum else 5):
                yield (s.x+dx, s.y+dy, s.z+dz), fill if s.y+dy <= WATER_LEVEL or not sea else 0
    if sanctum:
        # A distinctive obsidian arch and four relic columns mark the altar.
        for dx in (-3, 3):
            for dy in range(1, 7):
                yield (s.x+dx, s.y+dy, s.z+2), B('obsidian')
        for dx in range(-3, 4):
            yield (s.x+dx, s.y+6, s.z+2), B('obsidian')
        for dx in (-5, 5):
            for dz in (-5, 5):
                for dy in range(1, 5):
                    yield (s.x+dx, s.y+dy, s.z+dz), stone
                yield (s.x+dx, s.y+5, s.z+dz), B('ancient_relic')
        yield s.core, B('rift_core')
        yield (s.x-4, s.y+1, s.z), B('treasure_cache')
    elif s.kind == 'shipwreck':
        for dz in range(-4, 5):
            for dx in (-3, 3):
                for dy in range(1, 3+(dz % 3 == 0)):
                    yield (s.x+dx, s.y+dy, s.z+dz), B('oak_planks')
            for dx in range(-3, 4):
                yield (s.x+dx, s.y, s.z+dz), B('oak_planks')
        for dy in range(1, 8):
            yield (s.x, s.y+dy, s.z), B('wood')
        for dx in range(-2, 3):
            yield (s.x+dx, s.y+5, s.z), B('wood')
        yield (s.x+1, s.y+1, s.z-2), B('treasure_cache')
    else:
        cabin = s.kind == 'abandoned_cabin'
        height = 8 if s.kind == 'watchtower' else 4
        material = B('oak_planks') if cabin else stone
        for dx in range(-3, 4):
            for dz in range(-3, 4):
                if abs(dx) != 3 and abs(dz) != 3:
                    continue
                for dy in range(1, height+1):
                    doorway = dz == -3 and dx == 0 and dy <= 2
                    broken = not cabin and (dx+dz+dy) % 7 == 0
                    if not doorway and not broken:
                        yield (s.x+dx, s.y+dy, s.z+dz), material
        if cabin:
            for dx in range(-4, 5):
                for dz in range(-4, 5):
                    yield (s.x+dx, s.y+5, s.z+dz), B('spruce_planks')
            yield (s.x, s.y+1, s.z-3), B('oak_door')
            yield (s.x, s.y+2, s.z-3), B('oak_door_top')
            yield (s.x+1, s.y+1, s.z), TABLE_ID
            yield (s.x+1, s.y+1, s.z-1), CHAIRS_BY_TURN[0]
            yield (s.x+2, s.y+1, s.z), CHAIRS_BY_TURN[3]
        yield (s.x+1, s.y+1, s.z+1), B('treasure_cache')
        yield (s.x-1, s.y+1, s.z+1), B('sea_lantern') if sea else B('lantern')


def decorate_chunk_steps(data, cx, cz, seed):
    x0, z0 = cx*CHUNK_SIZE, cz*CHUNK_SIZE
    for s in landmarks_for_chunk(cx, cz, seed):
        for index, (pos, bid) in enumerate(structure_blocks(s)):
            if x0 <= pos[0] < x0+CHUNK_SIZE and z0 <= pos[2] < z0+CHUNK_SIZE:
                if bid:
                    data[pos] = bid
                else:
                    data.pop(pos, None)
                if pos[1] == s.y:
                    ground = profile(pos[0], pos[2], seed)[1]
                    for y in range(ground+1, s.y):
                        data[pos[0], y, pos[2]] = B('barnacle_stone') if ground < WATER_LEVEL else B('cobblestone')
            if index % 128 == 0:
                yield
