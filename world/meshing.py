"""Time-sliced voxel geometry with shared material batches and packed buffers."""
from array import array
from blocks.block_definitions import *
from world import native_chunks

HEIGHTS = {bid: block_height(bid) for bid in BLOCK_DEFS}
OPAQUE_IDS = frozenset(bid for bid, bd in BLOCK_DEFS.items()
                       if not bd.transparent and HEIGHTS[bid] == 1
                       and base_content(bid) not in SHAPED_BLOCK_IDS)
_OPAQUE_IDS = tuple(OPAQUE_IDS)
_MATERIAL_COUNT = max(OPAQUE_IDS)+1
_ATLAS_CUBE_IDS = frozenset(
    bid for bid in OPAQUE_IDS.difference(PLANT_IDS, LIQUID_IDS, BED_IDS)
    if base_content(bid) not in (603, 610, 613, 621, B('glass'), B('ice')))
# Cover generated elevations with bounded masks. Blocks outside this range
# still run through the regular face checks.
_COLUMN_BITS = {y: 1 << y for y in range(512)}
FACES = (
    ((1, 0, 1), (1, 0, 0), (1, 1, 0), (1, 1, 1)),
    ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)),
    ((0, 1, 1), (1, 1, 1), (1, 1, 0), (0, 1, 0)),
    ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)),
    ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)),
    ((1, 0, 0), (0, 0, 0), (0, 1, 0), (1, 1, 0)),
)


def _exposed(position, bid, lookup):
    if bid in PLANT_IDS or base_content(bid) in SHAPED_BLOCK_IDS or HEIGHTS.get(bid, 1) < 1:
        return True
    if not bid or bid in LIQUID_IDS or bid in BED_IDS:
        return False
    x, y, z = position
    for dx, dy, dz in DIRS:
        neighbour = lookup((x+dx, y+dy, z+dz), 0)
        if not neighbour or neighbour not in OPAQUE_IDS and neighbour != bid or HEIGHTS.get(neighbour, 1) < 1:
            return True
    return False


def refresh_surface_positions(position):
    import world.world as w
    if not w.chunk_surface_blocks:
        return
    x, y, z = position
    for dx, dy, dz in ((0, 0, 0), *DIRS):
        pos = (x+dx, y+dy, z+dz)
        key = ((x+dx)//CHUNK_SIZE, (z+dz)//CHUNK_SIZE)
        cache = w.chunk_surface_blocks.get(key)
        if cache is None:
            continue
        bid = w.world.get(pos, 0)
        if _exposed(pos, bid, w.world.get):
            cache[pos] = bid
        else:
            cache.pop(pos, None)


def _surface_candidates(cx, cz, index, lookup):
    """Find opaque voxels with at least one open face using column bit masks."""
    x0, z0 = cx*CHUNK_SIZE, cz*CHUNK_SIZE
    columns = {}
    candidates = []
    # Snapshot before yielding. The caller checks chunk revisions before
    # publishing geometry, and edits may resize the index between steps.
    for counter, pos in enumerate(list(index)):
        if counter % 512 == 0:
            yield
        bid = index.get(pos, 0)
        x, y, z = pos
        bit = _COLUMN_BITS.get(y)
        if bid in OPAQUE_IDS and bit:
            column = x, z
            columns[column] = columns.get(column, 0) | bit
        else:
            candidates.append((pos, bid))

    for (x, z), mask in columns.items():
        # Compare all heights in parallel. At a chunk edge, test the actual
        # neighbour in the world only for voxels that could still be buried.
        buried = mask & (mask << 1) & (mask >> 1)
        edge = []
        for nx, nz in ((x-1, z), (x+1, z), (x, z-1), (x, z+1)):
            if x0 <= nx < x0+CHUNK_SIZE and z0 <= nz < z0+CHUNK_SIZE:
                buried &= columns.get((nx, nz), 0)
            else:
                edge.append((nx, nz))
        if edge:
            remaining = buried
            while remaining:
                bit = remaining & -remaining
                remaining ^= bit
                y = bit.bit_length()-1
                for nx, nz in edge:
                    if lookup((nx, y, nz)) not in OPAQUE_IDS:
                        buried ^= bit
                        break
        visible = mask ^ buried
        while visible:
            bit = visible & -visible
            visible ^= bit
            pos = x, bit.bit_length()-1, z
            candidates.append((pos, index.get(pos, 0)))
        yield
    return candidates


def chunk_geometry(cx, cz):
    import world.world as w
    from systems import water
    cached = w.chunk_surface_blocks.get((cx, cz))
    lookup = w.world.get
    index = w.chunk_block_data.get((cx, cz), {})
    groups, bindings, surfaces = {}, {}, {}
    if cached is not None:
        cells = list(cached.items())
    elif native_chunks.backend is not None and w.BLOCK_ATLAS_TEX is not None and index:
        yield
        atlas = {bid: rects for bid, rects in w.BLOCK_ATLAS_RECTS.items() if bid in _ATLAS_CUBE_IDS}
        vertices, triangles, uv, surfaces, cells = native_chunks.backend.mesh_cubes(
            cx*CHUNK_SIZE, cz*CHUNK_SIZE, CHUNK_SIZE, _MATERIAL_COUNT, index, w.world, _OPAQUE_IDS, atlas)
        if triangles:
            data = {'v': array('f'), 't': array('I'), 'u': array('f')}
            data['v'].frombytes(vertices)
            data['t'].frombytes(triangles)
            data['u'].frombytes(uv)
            groups[w.BLOCK_ATLAS_TEX, False, False, False, False] = data
    else:
        cells = yield from _surface_candidates(cx, cz, index, lookup)
    cells.extend((pos, water.liquid_at(pos)) for pos in water.water_positions_in_chunk(cx, cz))
    for counter, ((x, y, z), bid) in enumerate(cells):
        if counter % 128 == 0:
            yield
        if bid in BED_IDS or not bid:
            continue
        if bid not in bindings:
            bd = BLOCK_DEFS[bid]
            plant, liquid = bid in PLANT_IDS, bid in LIQUID_IDS
            rectangles = w.BLOCK_ATLAS_RECTS.get(bid)
            if base_content(bid) in (603, 610, 613, 621):
                rectangles = None
            texture = w.BLOCK_ATLAS_TEX if rectangles else w.get_block_texture(bid)
            translucent = liquid or plant or base_content(bid) in (B('glass'), B('ice'))
            key = (texture, translucent, plant, liquid, plant)
            bindings[bid] = (key, rectangles, bd.transparent, HEIGHTS[bid])
        key, rectangles, transparent, height = bindings[bid]
        if key not in groups:
            # Crossed plants retain a small triangle collider for interaction.
            groups[key] = {'v': [] if key[4] else array('f'), 't': [] if key[4] else array('I'),
                           'u': [] if key[4] else array('f')}
        data = groups[key]
        before = len(data['v'])
        if bid in PLANT_IDS:
            surfaces[x, y, z] = bid
            (u0, v0, u1, v1), low, high = w.plant_render_data(bid, y)
            for face in w.plant_cross_faces(x, z, low, high, bid):
                i = len(data['v'])
                data['v'].extend(face)
                data['t'].extend(((i, i+2, i+1), (i, i+3, i+2), (i, i+1, i+2), (i, i+2, i+3)))
                data['u'].extend(((u0, v0), (u1, v0), (u1, v1), (u0, v1)))
            continue
        if base_content(bid) in SHAPED_BLOCK_IDS:
            for low_x, low_y, low_z, high_x, high_y, high_z in block_boxes(bid, (x, y, z), lookup):
                for direction, face in enumerate(FACES):
                    i = len(data['v'])//3
                    for vx, vy, vz in face:
                        data['v'].extend((x+low_x+vx*(high_x-low_x), y+low_y+vy*(high_y-low_y),
                                          z+low_z+vz*(high_z-low_z)))
                    data['t'].extend((i, i+2, i+1, i, i+3, i+2))
                    texture_face = 0 if direction == 2 else 1 if direction == 3 else 2
                    if base_content(bid) in DOOR_IDS:
                        side = (base_content(bid)-630) % 4 in (1, 2)
                        broad = direction in ((0, 1) if side else (4, 5))
                        texture_face = 2 if broad else 0
                    u0, v0, u1, v1 = rectangles[texture_face] if rectangles else (0, 0, 1, 1)
                    data['u'].extend((u0, v0, u1, v0, u1, v1, u0, v1))
            surfaces[x, y, z] = bid
            continue
        for direction, (dx, dy, dz) in enumerate(DIRS):
            neighbour = lookup((x+dx, y+dy, z+dz), 0)
            if height == 1 and neighbour in OPAQUE_IDS:
                continue
            if bid in LIQUID_IDS and water.liquid_at((x+dx, y+dy, z+dz)) == bid:
                continue
            show = not neighbour or (neighbour != bid if transparent else neighbour not in OPAQUE_IDS)
            if height < 1 and dy == 1 or HEIGHTS.get(neighbour, 1) < 1 and dy != -1:
                show = True
            if not show:
                continue
            i = len(data['v'])//3
            for vx, vy, vz in FACES[direction]:
                data['v'].extend((x+vx, y+vy*height, z+vz))
            data['t'].extend((i, i+2, i+1, i, i+3, i+2))
            if rectangles:
                u0, v0, u1, v1 = rectangles[0 if dy == 1 else 1 if dy == -1 else 2]
            elif base_content(bid) == B('grass'):
                u0, u1 = (0, 1/3) if dy == 1 else (2/3, 1) if dy == -1 else (1/3, 2/3)
                v0, v1 = 0, 1
            else:
                u0, v0, u1, v1 = 0, 0, 1, 1
            data['u'].extend((u0, v0, u1, v0, u1, v1, u0, v1))
        if bid not in LIQUID_IDS and len(data['v']) > before:
            surfaces[x, y, z] = bid
    return groups, surfaces
