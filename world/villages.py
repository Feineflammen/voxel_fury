"""Seeded settlements, clipped identically at every chunk boundary."""
from dataclasses import dataclass
from functools import lru_cache
from blocks.block_definitions import (B, WATER_LEVEL, CHUNK_SIZE, FLOWER_IDS, CHAIRS_BY_TURN, TABLE_ID,
    DONER_BED_ID, DONER_BED_HEAD_ID, ITEM_BREAD_ID, ITEM_SEEDS_ID, ITEM_FIBER_ID,
    ITEM_COAL_ID, ITEM_IRON_ID, ITEM_COPPER_ID, ITEM_PAPER_ID, ITEM_LEATHER_ID)
from world.terrain import hash2, profile

CELL = 384
RADIUS = 38
HOUSES = ((-11, -11), (11, -11), (-11, 11), (11, 11))
PASTURE = (-27, -17, 3, 15)  # Inclusive bounds, west of the houses.
PASTURE_SHEEP = ((-24, 6), (-20, 9), (-24, 12))


@dataclass(frozen=True)
class Village:
    x: int
    y: int
    z: int
    biome: str
    seed: int = 0

    @property
    def key(self):
        return f'{self.x}:{self.z}'


@lru_cache(maxsize=2048)
def _village(gx, gz, seed):
    import world.world as w
    if hash2(gx, gz, seed+92001) > .65:
        return None
    for attempt in range(8):
        salt = seed+92010+attempt*3
        x = gx*CELL+64+int(hash2(gx, gz, salt)*(CELL-128))
        z = gz*CELL+64+int(hash2(gx, gz, salt+1)*(CELL-128))
        if not w.world_contains(x, z, RADIUS+4):
            continue
        biome, _ = profile(x, z, seed)
        if biome not in ('plains', 'forest', 'desert', 'taiga', 'cherry_grove', 'doner'):
            continue
        heights = [profile(x+dx, z+dz, seed)[1] for dx in (-24, 0, 24) for dz in (-24, 0, 24)]
        if min(heights) <= WATER_LEVEL+2 or max(heights)-min(heights) > 9:
            continue
        return Village(x, max(heights)+1, z, biome, seed)
    return None


def village(gx, gz, seed):
    from world import dimensions
    return _village(gx, gz, seed) if dimensions.active == 'overworld' else None


def nearby(x, z, seed, radius=96):
    for gx in range(int((x-radius)//CELL), int((x+radius)//CELL)+1):
        for gz in range(int((z-radius)//CELL), int((z+radius)//CELL)+1):
            v = village(gx, gz, seed)
            if v and abs(v.x-x) <= radius+RADIUS and abs(v.z-z) <= radius+RADIUS:
                yield v


def reserved(x, z, seed, margin=0):
    return any(abs(v.x-x) <= RADIUS+margin and abs(v.z-z) <= RADIUS+margin
               for v in nearby(x, z, seed, RADIUS+margin))


def nearest(x, z, seed):
    return min(nearby(x, z, seed, CELL*4), key=lambda v: (v.x-x)**2+(v.z-z)**2, default=None)


def pasture_fence(v):
    """A continuous enclosure with a usable gate facing the village road."""
    x0, x1, z0, z1 = PASTURE
    for dx in range(x0, x1+1):
        for dz in range(z0, z1+1):
            if dx in (x0, x1) or dz in (z0, z1):
                gate = dx == (x0+x1)//2 and dz == z0
                yield (v.x+dx, v.y+1, v.z+dz), B('oak_gate' if gate else 'oak_fence')


def layout(v):
    """Floor, usable doors, roofed homes, shops, well, gardens and pasture."""
    sand = v.biome == 'desert'
    wall = B('sandstone' if sand else 'oak_planks')
    roof = B('red_sand' if sand else 'spruce_planks')
    for dx in range(-7, 8):
        for dz in range(-7, 8):
            yield (v.x+dx, v.y, v.z+dz), B('gravel')
            for dy in (1, 2, 3):
                yield (v.x+dx, v.y+dy, v.z+dz), 0
    # Crossroads and house approaches are wide enough to walk past residents.
    for d in range(-22, 23):
        for width in (-1, 0, 1):
            yield (v.x+d, v.y, v.z+width), B('gravel')
            yield (v.x+width, v.y, v.z+d), B('gravel')
            for dy in (1, 2, 3):
                yield (v.x+d, v.y+dy, v.z+width), 0
                yield (v.x+width, v.y+dy, v.z+d), 0
    # Four stepped entrances connect the level settlement to the natural ground.
    for sign in (-1, 1):
        for along in range(23, 37):
            for width in (-1, 0, 1):
                for dx, dz in ((sign*along, width), (width, sign*along)):
                    ground = profile(v.x+dx, v.z+dz, v.seed)[1]
                    floor = max(ground, v.y-(along-22))
                    yield (v.x+dx, floor, v.z+dz), B('gravel')
                    for dy in (1, 2, 3):
                        yield (v.x+dx, floor+dy, v.z+dz), 0
    for i, (hx, hz) in enumerate(HOUSES):
        for x in range(min(0, hx), max(0, hx)+1):
            for dz in (-1, 0, 1):
                yield (v.x+x, v.y, v.z+hz-5+dz), B('gravel')
                for dy in range(1, 4):
                    yield (v.x+x, v.y+dy, v.z+hz-5+dz), 0
        for dx in range(-3, 4):
            for dz in range(-3, 4):
                yield (v.x+hx+dx, v.y, v.z+hz+dz), B('cobblestone')
                for dy in range(1, 5):
                    edge = abs(dx) == 3 or abs(dz) == 3
                    window = (abs(dx) == 3 and dz == 0 or dz == 3 and dx == 0) and dy in (2, 3)
                    bid = B('glass') if window else wall if edge else 0
                    if dx == 0 and dz == -3 and dy <= 2:
                        bid = B('oak_door_open' if dy == 1 else 'oak_door_open_top')
                    yield (v.x+hx+dx, v.y+dy, v.z+hz+dz), bid
        for level in range(3):
            for dx in range(-4+level, 5-level):
                for dz in range(-4, 5):
                    yield (v.x+hx+dx, v.y+5+level, v.z+hz+dz), roof
        # Keep the door-to-room center aisle clear. Furniture hugs the walls.
        yield (v.x+hx-2, v.y+1, v.z+hz), DONER_BED_ID
        yield (v.x+hx-2, v.y+1, v.z+hz+1), DONER_BED_HEAD_ID
        yield (v.x+hx+2, v.y+1, v.z+hz+1), B('crate')
        yield (v.x+hx-2, v.y+1, v.z+hz+2), B('oak_planks')
        yield (v.x+hx-2, v.y+2, v.z+hz+2), B('lantern')
        yield (v.x+hx-1, v.y+1, v.z+hz+2), B('bookshelf')
        yield (v.x+hx-1, v.y+2, v.z+hz+2), B('bookshelf')
        yield (v.x+hx, v.y+1, v.z+hz+1), TABLE_ID
        yield (v.x+hx-1, v.y+1, v.z+hz+1), CHAIRS_BY_TURN[1]
        yield (v.x+hx+1, v.y+1, v.z+hz+1), CHAIRS_BY_TURN[3]
        yield (v.x+hx+1, v.y+1, v.z+hz+2), B('dirt')
        yield (v.x+hx+1, v.y+2, v.z+hz+2), B('rose')
        for dx in (-1, 0, 1):
            yield (v.x+hx+dx, v.y, v.z+hz), B(('yellow', 'red', 'blue', 'pink_concrete')[i])
        if i == 0:  # A farmhouse pantry and brick baking corner.
            yield (v.x+hx+2, v.y+1, v.z+hz-1), B('bricks')
            yield (v.x+hx+2, v.y+2, v.z+hz-1), B('oak_slab')
            yield (v.x+hx+2, v.y+1, v.z+hz+2), B('crate')
        elif i == 1:  # Smith's furnace, anvil bench and chimney.
            yield (v.x+hx+2, v.y+1, v.z+hz-1), B('coal_generator')
            for dy in (2, 3, 4, 5, 6, 7, 8):
                yield (v.x+hx+2, v.y+dy, v.z+hz-1), B('basalt')
            yield (v.x+hx+2, v.y+1, v.z+hz+2), B('iron_block')
        elif i == 2:
            yield (v.x+hx+2, v.y+1, v.z+hz-1), B('bookshelf')
            yield (v.x+hx+2, v.y+2, v.z+hz-1), B('bookshelf')
        else:  # Guest room with a second sleeping bag.
            yield (v.x+hx+2, v.y+1, v.z+hz-2), DONER_BED_ID
            yield (v.x+hx+2, v.y+1, v.z+hz-1), DONER_BED_HEAD_ID
        # Colored awnings distinguish the smith and market stall.
        if i in (0, 1, 2):
            for dx in range(-2, 3):
                yield (v.x+hx+dx, v.y+3, v.z+hz-4), B('yellow' if i == 0 else 'red' if i == 1 else 'blue')
    # A covered well. Raised rim keeps passers-by out of the water.
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            yield (v.x+dx, v.y, v.z+dz), B('stone_bricks')
            yield (v.x+dx, v.y+1, v.z+dz), B('stone_bricks') if abs(dx) == 2 or abs(dz) == 2 else B('water')
            yield (v.x+dx, v.y+5, v.z+dz), roof
    for dx in (-2, 2):
        for dz in (-2, 2):
            for dy in (2, 3, 4):
                yield (v.x+dx, v.y+dy, v.z+dz), B('wood')
    for dx in (-5, 5):
        for dz in (-5, 5):
            for dy in (1, 2):
                yield (v.x+dx, v.y+dy, v.z+dz), B('oak_fence')
            yield (v.x+dx, v.y+3, v.z+dz), B('lantern')
    # The entire irrigation trough has a solid bottom and four sealed sides.
    # Leave the east-west road free rather than running it through the canal.
    for dx in range(16, 26):
        for dz in range(3, 16):
            yield (v.x+dx, v.y-1, v.z+dz), B('cobblestone')
            edge = dx in (16, 25) or dz in (3, 15)
            yield (v.x+dx, v.y, v.z+dz), B('oak_planks' if edge else 'water' if dx == 20 else 'dirt')
            yield (v.x+dx, v.y+1, v.z+dz), 0
            if not edge and dx != 20 and dz % 2 == 0:
                yield (v.x+dx, v.y+1, v.z+dz), FLOWER_IDS[(dx+dz)%len(FLOWER_IDS)]
    # Level grass and clear headroom keep the whole enclosure usable on slopes.
    x0, x1, z0, z1 = PASTURE
    for dx in range(x0, x1+1):
        for dz in range(z0, z1+1):
            yield (v.x+dx, v.y, v.z+dz), B('grass')
            for dy in (1, 2, 3):
                yield (v.x+dx, v.y+dy, v.z+dz), 0
    yield from pasture_fence(v)
    yield (v.x+(x0+x1)//2, v.y, v.z+z0-1), B('gravel')


def chest_contents(pos, seed):
    """One-time household supplies; player-placed crates start empty."""
    x, y, z = pos
    for v in nearby(x, z, seed, RADIUS):
        for i, (hx, hz) in enumerate(HOUSES):
            if pos in ((v.x+hx+2, v.y+1, v.z+hz+1), (v.x+hx+2, v.y+1, v.z+hz+2)):
                return (((ITEM_BREAD_ID, 4), (ITEM_SEEDS_ID, 12), (ITEM_FIBER_ID, 8)),
                        ((ITEM_COAL_ID, 6), (ITEM_IRON_ID, 3), (ITEM_COPPER_ID, 4)),
                        ((ITEM_PAPER_ID, 6), (ITEM_LEATHER_ID, 3), (ITEM_BREAD_ID, 2)),
                        ((ITEM_BREAD_ID, 3), (ITEM_FIBER_ID, 6)))[i]
    return ()


def decorate_chunk_steps(data, cx, cz, seed):
    x0, z0 = cx*CHUNK_SIZE, cz*CHUNK_SIZE
    for v in nearby(x0+8, z0+8, seed, RADIUS+8):
        if abs(v.x-(x0+8)) > RADIUS+8 or abs(v.z-(z0+8)) > RADIUS+8:
            continue
        supported = set()
        for i, (pos, bid) in enumerate(layout(v)):
            x, y, z = pos
            if x0 <= x < x0+16 and z0 <= z < z0+16:
                if bid:
                    data[pos] = bid
                else:
                    data.pop(pos, None)
                if (y == v.y or bid == B('gravel') and y <= v.y) and (x, z) not in supported:
                    supported.add((x, z))
                    ground = profile(x, z, seed)[1]
                    for by in range(min(ground+1, y), y):
                        data[x, by, z] = B('cobblestone')
                    # Clear uneven natural ground above the settlement's floor.
                    for by in range(y+1, max(ground+1, y+4)):
                        data.pop((x, by, z), None)
            if i % 128 == 0:
                yield
