"""Seeded cave tunnels and ore veins, generated before saved player edits."""
import math
import random
from functools import lru_cache

from blocks.block_definitions import (
    B, CHUNK_SIZE, DIRT_DEPTH, WATER_LEVEL, WORLD_MIN_Y,
)


def _carve_room(world, heights, center, radius, entrance=False):
    cx, cy, cz = center
    vertical_radius = radius * 0.8
    for x in range(math.floor(cx - radius), math.ceil(cx + radius) + 1):
        for z in range(math.floor(cz - radius), math.ceil(cz + radius) + 1):
            surface = heights.get((x, z))
            if surface is None:
                continue
            horizontal = ((x + 0.5 - cx) ** 2 + (z + 0.5 - cz) ** 2) / radius ** 2
            if horizontal >= 1:
                continue
            # Keep a solid roof beneath lakes and most of the surface. Only
            # entrance tunnels may cut through dry grass and dirt.
            ceiling = surface - DIRT_DEPTH - 2
            if entrance and surface > WATER_LEVEL + 1:
                ceiling = surface
            extent = vertical_radius * math.sqrt(1 - horizontal)
            bottom = max(WORLD_MIN_Y + 3, math.ceil(cy - extent - 0.5))
            top = min(ceiling, math.floor(cy + extent - 0.5))
            for y in range(bottom, top + 1):
                world.pop((x, y, z), None)


@lru_cache(maxsize=2048)
def _tunnel(gx, gz, seed):
    from world.terrain import profile
    rng = random.Random(seed + gx * 734287 + gz * 912931 + 810031)
    x, z = gx * 32 + rng.uniform(6, 26), gz * 32 + rng.uniform(6, 26)
    surface = profile(math.floor(x), math.floor(z), seed)[1]
    entrance = surface > WATER_LEVEL + 1 and rng.random() < .35
    y = surface + 1 if entrance else rng.uniform(8, max(12, surface - 12))
    heading, slope = rng.uniform(0, math.tau), rng.uniform(-.15, .15)
    rooms = []
    for step in range(rng.randint(48, 76)):
        rooms.append((x, y, z, 2.7 + math.sin(step*.19)*.7, entrance))
        heading += rng.uniform(-.22, .22)
        slope = max(-.3, min(.3, slope + rng.uniform(-.07, .07)))
        x, z = x + math.cos(heading)*1.2, z + math.sin(heading)*1.2
        y = max(6, y + (-.65 if entrance and step < 36 else slope))
    return tuple(rooms)


def carve_streamed_caves_steps(world, heights, seed):
    x0, x1 = min(x for x, z in heights), max(x for x, z in heights)
    z0, z1 = min(z for x, z in heights), max(z for x, z in heights)
    for gx in range((x0-96)//32, (x1+96)//32+1):
        for gz in range((z0-96)//32, (z1+96)//32+1):
            for x, y, z, radius, entrance in _tunnel(gx, gz, seed):
                if x+radius < x0 or x-radius > x1+1 or z+radius < z0 or z-radius > z1+1:
                    continue
                _carve_room(world, heights, (x, y, z), radius, entrance)
            yield


ORE_BANDS = (
    ('coal_ore', 6, 4, 180, 8, 16),
    ('iron_ore', 5, 4, 140, 6, 12),
    ('copper_ore', 4, 8, 80, 6, 12),
    ('gold_ore', 2, 4, 24, 4, 8),
    ('diamond_ore', 1, 3, 14, 3, 6),
    ('emerald_ore', 1, 4, 124, 2, 5),
)


def generate_ore_veins(world, heights, seed):
    for _ in generate_ore_veins_steps(world, heights, seed):
        pass


def generate_ore_veins_steps(world, heights, seed):
    stone = B('stone')
    # Halved vein attempts per chunk keep deposits more widely spaced.
    # Height limits and vein sizes are unchanged. Precious ores occur
    # deeper down; coal, iron and copper also occur near the surface.
    own = {(x // CHUNK_SIZE, z // CHUNK_SIZE) for x, z in heights}
    chunk_keys = sorted({(cx+dx, cz+dz) for cx, cz in own for dx in (-1, 0, 1) for dz in (-1, 0, 1)})
    for cx, cz in chunk_keys:
        for pos, ore in _ore_candidates(cx, cz, seed):
            if world.get(pos) == stone:
                world[pos] = ore
        yield


@lru_cache(maxsize=256)
def _ore_candidates(cx, cz, seed):
    """Immutable seeded paths shared by overlapping chunk generation halos."""
    result = []
    rng = random.Random(seed + cx * 734287 + cz * 912931 + 910019)
    for name, attempts, low, high, min_size, max_size in ORE_BANDS:
        ore = B(name)
        for _ in range(attempts):
            x = cx * CHUNK_SIZE + rng.randrange(CHUNK_SIZE)
            z = cz * CHUNK_SIZE + rng.randrange(CHUNK_SIZE)
            # Coal favours upper rock, copper medium elevations, valuables
            # deep rock. Emeralds also appear high inside mountain massifs.
            preferred = {'coal_ore': 55, 'iron_ore': 30, 'copper_ore': 38,
                         'gold_ore': 12, 'diamond_ore': 5, 'emerald_ore': 65}[name]
            y = round(rng.triangular(low, high, preferred))
            for _ in range(rng.randint(min_size, max_size)):
                pos = (x, y, z)
                if low <= y <= high:
                    result.append((pos, ore))
                axis = rng.randrange(3)
                direction = rng.choice((-1, 1))
                if axis == 0:
                    x += direction
                elif axis == 1:
                    y += direction
                else:
                    z += direction
    return tuple(result)
