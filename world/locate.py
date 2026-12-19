"""Bounded seed lookups without loading chunks or changing the world."""
import math

from world import terrain, villages, structures, planets, cities, dragstrips

SEARCH_RADIUS = 2048
BIOME_STEP = 32
STRUCTURES = ('village', 'shipwreck', 'ocean_ruins', 'desert_shrine',
              'watchtower', 'abandoned_cabin', 'rift_sanctum', 'sunken_sanctum', 'city', 'dragstrip')
BIOMES = terrain.BIOMES + ('luna', 'ares', 'frost')


def _cells(x, z, size):
    for gx in range(math.floor((x-SEARCH_RADIUS)/size), math.floor((x+SEARCH_RADIUS)/size)+1):
        for gz in range(math.floor((z-SEARCH_RADIUS)/size), math.floor((z+SEARCH_RADIUS)/size)+1):
            yield gx, gz


def _arrival(target, kind):
    if kind == 'village':
        return target.x, target.y+1, target.z-6
    # Clear interior beside the mast/altar, also inside the smallest ruin.
    return target.x+.5, target.y+1, target.z-1.5


def find_structure(kind, x, z, seed):
    import world.world as w
    from world import dimensions
    if kind not in STRUCTURES:
        raise ValueError(kind)
    if kind == 'city':
        matches = (city for city in cities.nearby(x, z, seed, SEARCH_RADIUS)
                   if math.hypot(city.x-x, city.z-z) <= SEARCH_RADIUS)
        city = min(matches, key=lambda city: (city.x-x)**2+(city.z-z)**2, default=None)
        return city.arrival if city else None
    if kind == 'dragstrip':
        strips = dragstrips.in_box(math.floor(x-SEARCH_RADIUS), math.floor(z-SEARCH_RADIUS),
                                  math.floor(x+SEARCH_RADIUS), math.floor(z+SEARCH_RADIUS), seed)
        nearest = min((strip for strip in strips if math.hypot(strip.x-x, strip.z-z) <= SEARCH_RADIUS),
                      key=lambda strip: (strip.x-x)**2+(strip.z-z)**2, default=None)
        return nearest.arrival if nearest else None
    if kind == 'village':
        if dimensions.active != dimensions.OVERWORLD:
            return None
        candidates = (villages.village(gx, gz, seed) for gx, gz in _cells(x, z, villages.CELL))
    else:
        if planets.active() != 'overworld':
            return None
        rare = kind.endswith('sanctum')
        candidates = (structures.landmark(gx, gz, seed, rare)
                      for gx, gz in _cells(x, z, structures.LANDMARK_CELLS[rare][1]))
    matches = []
    for candidate in candidates:
        if candidate is None or getattr(candidate, 'kind', 'village') != kind:
            continue
        distance = math.hypot(candidate.x-x, candidate.z-z)
        if distance > SEARCH_RADIUS or not w.world_contains(candidate.x, candidate.z, 1):
            continue
        arrival = _arrival(candidate, kind)
        if not w.world_contains(arrival[0], arrival[2], 1):
            continue
        # Decoration suppresses landmarks that overlap a settlement.
        if kind != 'village' and villages.reserved(candidate.x, candidate.z, seed, 12):
            continue
        matches.append((distance, candidate))
    if not matches:
        return None
    target = min(matches, key=lambda match: match[0])[1]
    return _arrival(target, kind)


def find_biome(kind, x, z, seed):
    import world.world as w
    from blocks.block_definitions import WATER_LEVEL
    if kind not in BIOMES:
        raise ValueError(kind)
    body = planets.active()
    if ((body != 'overworld' and kind != body)
            or (body == 'overworld' and kind not in terrain.BIOMES)):
        return None
    origin = (math.floor(x), math.floor(z))
    # Check the player's column first, then nearest samples on a fixed grid.
    points = [(gx*BIOME_STEP, gz*BIOME_STEP) for gx, gz in _cells(x, z, BIOME_STEP)
              if (gx*BIOME_STEP-x)**2+(gz*BIOME_STEP-z)**2 <= SEARCH_RADIUS**2]
    points.sort(key=lambda point: (point[0]-x)**2+(point[1]-z)**2)
    for px, pz in [origin] + points:
        if not w.world_contains(px+.5, pz+.5, 1):
            continue
        biome, height = terrain.profile(px, pz, seed)
        if biome == kind:
            y = max(height+1, WATER_LEVEL+1) if body == 'overworld' else height+1
            return px+.5, y, pz+.5
    return None
