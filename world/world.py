import math
from collections import deque
from ursina import *
from ursina.shaders import unlit_shader
from blocks.world_shader import world_shader
from blocks.block_definitions import *
import systems.water as water
import world.chunks as chunks

current_mode = "menu"
current_world_name = None
current_seed = 0
player_changes = {}
selected_block = 1

world = {}
blocks = {}
chunk_entities = {}
chunk_block_data = {}
chunk_surface_blocks = {}
solid_column_tops = {}
opaque_column_tops = {}
doner_spit_remaining = {}
_destroy_queue = deque()

BLOCK_TEX = {}
BLOCK_ATLAS_TEX = None
BLOCK_ATLAS_RECTS = {}
GRASS_ATLAS_TEX = None
GROUND_TEX = None
GLASS_TEX = None
WATER_TEX = None
LEAVES_TEX = None
SHEEP_BODY_TEX = None
SHEEP_FACE_TEX = None
SHEEP_HEAD_TEX = None
SHEEP_LEG_TEX = None
EXPLOSION_TEX = None
DONER_TEX = None
PURPLE_DONER_TEX = None
FLOWER_ATLAS_TEX = None
DONER_SPIT_TEX = None

world_root = None
mob_root = None
ground_plane = None
world_border = None
GROUND_PLATFORM_SIZE = WORLD_HALF * 2


def world_contains(x, z, margin=0.0):
    """Voxel edges and the border share the same [-WORLD_HALF, WORLD_HALF] bounds."""
    return (-WORLD_HALF + margin <= x < WORLD_HALF - margin
            and -WORLD_HALF + margin <= z < WORLD_HALF - margin)


def clamp_to_world(x, z, margin=0.0):
    low = -WORLD_HALF + margin
    high = WORLD_HALF - max(margin, 0.001)
    return max(low, min(high, x)), max(low, min(high, z))


def init_world_border():
    global world_border
    world_border = Entity(enabled=False)
    bottom, top = -32, 256
    height = top - bottom
    size = WORLD_HALF * 2
    for axis in ('x', 'z'):
        for side in (-WORLD_HALF, WORLD_HALF):
            position = (side, (bottom + top) / 2, 0) if axis == 'x' else (0, (bottom + top) / 2, side)
            Entity(parent=world_border, model='quad', position=position,
                   rotation_y=90 if axis == 'x' else 0, scale=(size, height),
                   color=color.rgba(45/255, 175/255, 1, 18/255), shader=unlit_shader,
                   double_sided=True)
            vertices = []
            for offset in range(-WORLD_HALF, WORLD_HALF + 1, 128):
                if axis == 'x':
                    vertices.extend((Vec3(side, bottom, offset), Vec3(side, top, offset)))
                else:
                    vertices.extend((Vec3(offset, bottom, side), Vec3(offset, top, side)))
            for y in range(bottom, top + 1, 8):
                if axis == 'x':
                    vertices.extend((Vec3(side, y, -WORLD_HALF), Vec3(side, y, WORLD_HALF)))
                else:
                    vertices.extend((Vec3(-WORLD_HALF, y, side), Vec3(WORLD_HALF, y, side)))
            Entity(parent=world_border, model=Mesh(vertices=vertices, mode='line', thickness=2),
                   color=color.rgba(60/255, 190/255, 1, 100/255), shader=unlit_shader)

def terrain_height(x, z, seed):
    from world.terrain import profile
    return profile(int(x), int(z), seed)[1]


# Only nearby voxel data is resident; player_changes is the persistent journal.
generated_chunks = set()
retiring_chunks = {}
chunk_revisions = {}
streaming_active = False
terrain_generation = 2

# Immutable block traits are shared by every generated chunk. Resolve variants
# once, rather than doing millions of base-content lookups during integration.
_STREAM_TRAITS = {
    bid: (bid in LIQUID_IDS or base_content(bid) in WATERLOGGED_BLOCK_IDS,
          bid in LIQUID_IDS, bid in BED_IDS,
          base_content(bid) in ELECTRIC_BLOCK_IDS or base_content(bid) in (610, 621, RACE_LIGHT_ID),
          block_is_solid(bid), block_occludes_sky(bid), block_height(bid)-1)
    for bid in BLOCK_DEFS
}


def ensure_chunk_data(cx, cz):
    for _ in ensure_chunk_data_steps(cx, cz):
        pass


def ensure_chunk_data_steps(cx, cz):
    key = (cx, cz)
    # A sudden return or teleport must never publish new data while an older
    # retirement can still delete it. Drain that one chunk before regenerating.
    retiring = retiring_chunks.get(key)
    if retiring is not None:
        # Do not delegate close() to shared retirement work: cancelling this
        # build must leave the unload scheduler able to finish the deletion.
        while True:
            try:
                next(retiring)
            except StopIteration:
                break
            yield
    if key in generated_chunks or not chunks.chunk_in_world(cx, cz):
        return
    from world.terrain import generate_chunk_steps
    from world import dimensions
    from systems import lighting, beds, power, drag_race
    data = yield from generate_chunk_steps(cx, cz, current_seed)
    if dimensions.is_shadow():
        data = {pos: purple_content(bid) for pos, bid in data.items()}
    if (cx*CHUNK_SIZE < -WORLD_HALF or (cx+1)*CHUNK_SIZE > WORLD_HALF
            or cz*CHUNK_SIZE < -WORLD_HALF or (cz+1)*CHUNK_SIZE > WORLD_HALF):
        data = {pos: bid for pos, bid in data.items() if world_contains(pos[0], pos[2])}
    # Build indexes privately in short slices. Publishing them together keeps
    # collision queries from seeing a half-filled chunk.
    while True:
        revision = chunk_revisions.get(key, 0)
        for pos, bid in player_changes.items():
            if chunks.pos_to_chunk(pos[0], pos[2]) == key and world_contains(pos[0], pos[2]):
                if bid:
                    data[pos] = bid
                else:
                    data.pop(pos, None)
        index, tops, opaque_tops, sources, bed_positions, devices = {}, {}, {}, set(), [], []
        flow_candidates = set()
        last_x = last_z = None
        covered_y = -65
        for counter, (pos, bid) in enumerate(reversed(data.items())):
            if counter % 256 == 0:
                yield
            source, liquid, bed, device, solid, opaque, height_offset = _STREAM_TRAITS[bid]
            if source:
                sources.add(pos)
                # Interior source cells cannot accept flow from each other.
                # Reject them privately in the sliced indexing stage, instead
                # of running the generic propagation test for an entire ocean
                # column during the atomic publication step. Chunk boundaries
                # and waterlogged shapes retain the full simulation check.
                x, y, z = pos
                enclosed = liquid and (data.get((x, y-1, z)) == bid
                    and data.get((x-1, y, z)) == bid and data.get((x+1, y, z)) == bid
                    and data.get((x, y, z-1)) == bid and data.get((x, y, z+1)) == bid
                    and (bid == WATER_ID or data.get((x, y+1, z)) == bid))
                if not enclosed:
                    flow_candidates.add(pos)
            if liquid:
                continue
            index[pos] = bid
            if bed:
                bed_positions.append((pos, bid))
            if device:
                devices.append((pos, bid))
            x, y, z = pos
            if x == last_x and z == last_z and y <= covered_y:
                continue
            column = (x, z)
            if x != last_x or z != last_z:
                last_x, last_z = x, z
                covered_y = min(tops.get(column, -65), opaque_tops.get(column, -65))
            if y <= tops.get(column, -65) and y <= opaque_tops.get(column, -65):
                continue
            if solid:
                top = y + height_offset
                tops[column] = max(tops.get(column, -65), top)
                if opaque:
                    opaque_tops[column] = max(opaque_tops.get(column, -65), top)
                covered_y = min(tops.get(column, -65), opaque_tops.get(column, -65))
        if revision == chunk_revisions.get(key, 0):
            break
    if key in generated_chunks:
        return
    world.update(data)
    chunk_block_data[key] = index
    solid_column_tops.update(tops)
    opaque_column_tops.update(opaque_tops)
    generated_chunks.add(key)
    water.chunk_ready(cx, cz)
    chunk_revisions[key] = revision+1
    for dx, dz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
        chunk_surface_blocks.pop((cx+dx, cz+dz), None)
    if sources:
        water.water_sources.update(sources)
        water._water_cells_by_chunk.setdefault(key, set()).update(sources)
        for pos in sources:
            if pos in flow_candidates and water._can_propagate(pos, 0):
                water._schedule_flow(pos, 0)
    lighting.chunk_changed(cx, cz)
    for pos, bid in devices:
        if base_content(bid) == RACE_LIGHT_ID:
            drag_race.sync(pos, bid)
        else:
            power.sync(pos, bid)
            lighting.sync(pos, bid)
    for pos, bid in bed_positions:
        beds.sync(pos, new_bid=bid)


def forget_chunk_data(cx, cz):
    work = retire_chunk_data(cx, cz)
    if work is not None:
        for _ in work:
            pass


def retire_chunk_data(cx, cz):
    key = (cx, cz)
    if key in retiring_chunks:
        return retiring_chunks[key]
    if key not in generated_chunks:
        return None
    work = _forget_chunk_data_steps(cx, cz)
    retiring_chunks[key] = work
    return work


def _forget_chunk_data_steps(cx, cz):
    key = (cx, cz)
    from systems import beds, lighting, power, drag_race
    generated_chunks.discard(key)
    cells = chunk_block_data.pop(key, {})
    liquids = tuple(water.water_positions_in_chunk(cx, cz))
    chunk_surface_blocks.pop(key, None)
    for counter, (pos, bid) in enumerate(cells.items()):
        if counter % 128 == 0:
            yield
        world.pop(pos, None)
        traits = _STREAM_TRAITS[bid]
        if traits[3]:
            if base_content(bid) == RACE_LIGHT_ID:
                drag_race.sync(pos, 0)
            else:
                power.sync(pos, bid, unload=True)
                lighting.sync(pos, bid, unload=True)
        if traits[2]:
            beds.sync(pos, old_bid=bid)
    for counter, pos in enumerate(liquids):
        if counter % 128 == 0:
            yield
        world.pop(pos, None)
        water.forget_water_at(pos)
    for x in range(cx * CHUNK_SIZE, (cx+1) * CHUNK_SIZE):
        for z in range(cz * CHUNK_SIZE, (cz+1) * CHUNK_SIZE):
            solid_column_tops.pop((x, z), None)
            opaque_column_tops.pop((x, z), None)
    generated_chunks.discard(key)
    chunk_revisions.pop(key, None)
    lighting.chunk_changed(cx, cz)
    retiring_chunks.pop(key, None)


def generate_terrain_data(seed, center=(0, 0), *, block_facings=None):
    global current_seed, streaming_active
    from world import far_terrain
    far_terrain.reset()
    current_seed = seed
    chunks._cancel_build()
    for work in tuple(retiring_chunks.values()):
        work.close()
    retiring_chunks.clear()
    from systems import facing
    facing.restore(block_facings)
    world.clear()
    chunk_block_data.clear()
    chunk_surface_blocks.clear()
    solid_column_tops.clear()
    opaque_column_tops.clear()
    generated_chunks.clear()
    chunk_revisions.clear()
    water.reset()
    from systems import power, lighting, drag_race
    power.clear_world()
    lighting.clear()
    drag_race.clear()
    streaming_active = True
    from world import terrain
    from world.underground import _tunnel
    terrain.legacy_center = terrain_generation < 2
    terrain._land_profile.cache_clear()
    terrain.ocean_profile.cache_clear()
    terrain.volcano.cache_clear()
    terrain.profile.cache_clear()
    from world.structures import landmark
    landmark.cache_clear()
    from world.cities import city_in_cell
    city_in_cell.cache_clear()
    from world.dragstrips import strip_in_cell
    strip_in_cell.cache_clear()
    _tunnel.cache_clear()
    # Generate collision data before returning control to the player.
    cx, cz = chunks.pos_to_chunk(*center)
    for ck in chunks.get_chunks_in_range(cx, cz, 1):
        ensure_chunk_data(*ck)


def clear_world_data():
    from systems import sounds
    sounds.reset()
    from systems import signs
    signs.clear()
    chunks._cancel_build()
    for work in tuple(retiring_chunks.values()):
        work.close()
    retiring_chunks.clear()
    from systems import facing
    facing.turns.clear()
    from world import far_terrain
    far_terrain.reset()
    from systems import storage
    storage.reset()
    from systems import actions, chairs, lighting
    actions.cancel()
    chairs.clear()
    lighting.invalidate()
    from systems import power
    power.clear_world()
    lighting.clear()
    from systems import beds
    from entities import hostiles
    beds.clear()
    hostiles.clear()
    from systems import ocean, boats, volcanoes, vehicles, city_traffic, drag_race
    from entities import aquatic
    ocean.reset()
    boats.clear()
    vehicles.clear()
    city_traffic.clear()
    drag_race.clear()
    volcanoes.reset()
    aquatic.clear()
    from entities import aliens
    aliens.clear()
    from entities import villagers
    villagers.clear()
    global streaming_active
    streaming_active = False
    generated_chunks.clear()
    chunk_revisions.clear()
    world.clear()
    player_changes.clear()
    chunk_block_data.clear()
    chunk_surface_blocks.clear()
    solid_column_tops.clear()
    opaque_column_tops.clear()
    doner_spit_remaining.clear()
    water.reset()
    for ents in list(chunk_entities.values()):
        for e in ents: enqueue_destroy(e)
    chunk_entities.clear()

def rebuild_solid_column_tops():
    from systems import lighting
    lighting.invalidate()
    solid_column_tops.clear()
    opaque_column_tops.clear()
    for (x, y, z), bid in world.items():
        if not block_is_solid(bid):
            continue
        key = (x, z)
        if key not in solid_column_tops or y + block_height(bid) - 1 > solid_column_tops[key]:
            solid_column_tops[key] = y + block_height(bid) - 1
        if block_occludes_sky(bid):
            opaque_column_tops[key] = max(opaque_column_tops.get(key, -64), y + block_height(bid) - 1)

def update_solid_column_top(x, z):
    from systems import lighting
    key = (x, z)
    top = None
    opaque_top = None
    chunk_key = chunks.pos_to_chunk(x, z)
    for (bx, by, bz), bid in chunk_block_data.get(chunk_key, {}).items():
        if bx == x and bz == z and block_is_solid(bid):
            if top is None or by + block_height(bid) - 1 > top:
                top = by + block_height(bid) - 1
            if block_occludes_sky(bid):
                opaque_top = max(opaque_top if opaque_top is not None else -64, by + block_height(bid) - 1)
    if top is None:
        solid_column_tops.pop(key, None)
    else:
        solid_column_tops[key] = top
    if opaque_top is None:
        opaque_column_tops.pop(key, None)
    else:
        opaque_column_tops[key] = opaque_top
    lighting.roof_changed(*chunk_key)

def update_chunk_block_index(pos, bid, old_bid=None):
    """Keep non-water block lookup local to its chunk for fast mesh rebuilds."""
    pos = tuple(map(int, pos))
    from systems import power, lighting
    power.sync(pos, bid)
    lighting.sync(pos, bid)
    chunk_key = chunks.pos_to_chunk(pos[0], pos[2])
    bucket = chunk_block_data.get(chunk_key)
    if old_bid is None:
        old_bid = bucket.get(pos, 0) if bucket is not None else 0
    if base_content(old_bid) == RACE_LIGHT_ID or base_content(bid) == RACE_LIGHT_ID:
        from systems import drag_race
        drag_race.sync(pos, bid)
    lighting.block_changed(pos, old_bid, bid)
    chunk_revisions[chunk_key] = chunk_revisions.get(chunk_key, 0)+1
    if chunk_surface_blocks:
        from world.meshing import refresh_surface_positions
        refresh_surface_positions(pos)
    if bid == 0 or bid in LIQUID_IDS:
        if bucket is not None:
            bucket.pop(pos, None)
            if not bucket:
                chunk_block_data.pop(chunk_key, None)
        return

    if bucket is None:
        bucket = {}
        chunk_block_data[chunk_key] = bucket
    bucket[pos] = bid

def rebuild_chunk_block_index():
    chunk_block_data.clear()
    chunk_surface_blocks.clear()
    for pos, bid in world.items():
        if bid not in LIQUID_IDS:
            update_chunk_block_index(pos, bid)

def solid_ground_y(x, z):
    top = solid_column_tops.get((int(math.floor(x)), int(math.floor(z))))
    return top + 1.0 if top is not None else 0.0

def ground_platform_contains(x, z):
    return world_contains(x, z)

def find_safe_spawn(seed):
    for radius in range(min(WORLD_HALF, 256)):
        ring = [(0, 0)] if radius == 0 else (
            [(x, side*radius) for x in range(-radius, radius+1) for side in (-1, 1)]
            + [(side*radius, z) for z in range(-radius+1, radius) for side in (-1, 1)])
        for x, z in ring:
            h = terrain_height(x, z, seed)
            if h <= WATER_LEVEL:
                continue
            if streaming_active:
                ensure_chunk_data(*chunks.pos_to_chunk(x, z))
            if not block_is_solid(world.get((x, h, z), 0)):
                continue
            floor_y = h + 1.0
            snow = world.get((x, h+1, z), 0)
            if base_content(snow) in SNOW_LAYER_IDS:
                floor_y += block_height(snow)
            clear = True
            for y in range(math.floor(floor_y), math.ceil(floor_y+2)):
                bid = world.get((x, y, z), 0)
                if block_is_solid(bid) and y + block_height(bid) > floor_y+.001:
                    clear = False
                    break
            if clear:
                return x+.5, floor_y+.01, z+.5
    return .5, terrain_height(0, 0, seed) + 24, .5

# =============================================================================
# Textures
# =============================================================================
def init_engine_objects():
    global BLOCK_TEX, GRASS_ATLAS_TEX, GROUND_TEX, GLASS_TEX, WATER_TEX, LEAVES_TEX
    global SHEEP_BODY_TEX, SHEEP_FACE_TEX, SHEEP_HEAD_TEX, SHEEP_LEG_TEX, EXPLOSION_TEX, DONER_TEX
    global FLOWER_ATLAS_TEX, DONER_SPIT_TEX
    global PURPLE_DONER_TEX
    global BLOCK_ATLAS_TEX, BLOCK_ATLAS_RECTS
    global world_root, mob_root, ground_plane

    from blocks.pixel_art import make_flower_atlas, sprite_texture
    from blocks.textures import make_block_texture, make_grass_atlas, make_purple_texture, make_world_atlas

    sprites = (*FLOWER_IDS, SUNFLOWER_STEM_ID, SUNFLOWER_TOP_ID, DONER_SPIT_ID, *BED_IDS)
    BLOCK_TEX = {bid: make_block_texture(bid) for bid in BLOCK_DEFS
                 if bid not in BASE_CONTENT and bid not in sprites}
    SHEEP_BODY_TEX = sprite_texture('sheep_body')
    SHEEP_FACE_TEX = sprite_texture('sheep_face')
    SHEEP_HEAD_TEX = sprite_texture('sheep_head')
    SHEEP_LEG_TEX = sprite_texture('sheep_leg')
    EXPLOSION_TEX = sprite_texture('explosion')
    DONER_TEX = sprite_texture('doner')
    FLOWER_ATLAS_TEX = make_flower_atlas()
    DONER_SPIT_TEX = sprite_texture('doner_spit')
    bed_icon = sprite_texture('doner_bed_icon')
    BLOCK_TEX[DONER_BED_ID] = BLOCK_TEX[DONER_BED_HEAD_ID] = bed_icon

    GRASS_ATLAS_TEX = make_grass_atlas()
    GLASS_TEX, WATER_TEX, LEAVES_TEX = (BLOCK_TEX[bid] for bid in (10, 11, 12))
    GROUND_TEX = BLOCK_TEX[B('stone')]
    BLOCK_ATLAS_TEX, BLOCK_ATLAS_RECTS = make_world_atlas()

    PURPLE_DONER_TEX = make_purple_texture(DONER_TEX)
    tinted = {}
    for original, variant in PURPLE_BLOCKS.items():
        texture = get_block_texture(original)
        if texture is not None:
            if texture not in tinted:
                tinted[texture] = make_purple_texture(texture)
            BLOCK_TEX[variant] = tinted[texture]

    ground_plane = Entity(model='plane', scale=GROUND_PLATFORM_SIZE, position=(0, -0.5, 0), collider='box', shader=world_shader, texture=GROUND_TEX, color=color.white)
    init_world_border()
    world_root = Entity(name="world_root")
    mob_root = Entity(name="mob_root")
    from systems import lighting
    lighting.update((1, 1, 1))

def get_block_texture(bid):
    if bid in BASE_CONTENT:
        return BLOCK_TEX.get(bid)
    if bid in FLOWER_IDS or bid in (SUNFLOWER_STEM_ID, SUNFLOWER_TOP_ID): return FLOWER_ATLAS_TEX
    if bid == DONER_SPIT_ID: return DONER_SPIT_TEX
    if bid == B('grass'): return GRASS_ATLAS_TEX
    if bid == B('glass'): return GLASS_TEX
    if bid == WATER_ID: return WATER_TEX
    if bid == B('leaves'): return LEAVES_TEX
    return BLOCK_TEX.get(bid)

def plant_uv_rect(bid, inventory=False):
    from blocks.pixel_art import flower_uv
    return flower_uv(bid, inventory)

def plant_render_data(bid, y):
    """Keep the new full-height sprite tiles at the established plant heights."""
    bid = base_content(bid)
    low, high = _PLANT_BOUNDS.get(bid, (0., 1.))
    return plant_uv_rect(bid), y+low, y+high


_PLANT_BOUNDS = {
    BID_DANDELION: (0., 1-72/512), BID_ROSE: (0., 1-57/512),
    BID_LAVENDER: (-1/32, 1.75), BID_SUNFLOWER: (0., 173/256),
    SUNFLOWER_STEM_ID: (-83/256, 1-83/256), SUNFLOWER_TOP_ID: (-83/256, 1-103/256),
}


def plant_cross_faces(x, z, y0, y1, bid):
    low, high = 0.0, 1.0
    if base_content(bid) == DONER_SPIT_ID:
        remaining = doner_spit_remaining.get((int(x), int(y0), int(z)), DONER_SPIT_CAPACITY)
        scale = math.sqrt(remaining / DONER_SPIT_CAPACITY)
        low, high = (1 - scale) / 2, (1 + scale) / 2
        y1 = y0 + (y1 - y0) * scale
    return (
        [Vec3(x+low,y0,z+low), Vec3(x+high,y0,z+high), Vec3(x+high,y1,z+high), Vec3(x+low,y1,z+low)],
        [Vec3(x+high,y0,z+low), Vec3(x+low,y0,z+high), Vec3(x+low,y1,z+high), Vec3(x+high,y1,z+low)],
    )

# =============================================================================
# Optimized Meshing
# =============================================================================
def rebuild_chunk(cx, cz):
    for _ in rebuild_chunk_steps(cx, cz):
        pass


def rebuild_chunk_steps(cx, cz):
    from world.meshing import chunk_geometry
    neighbours = ((cx, cz), (cx+1, cz), (cx-1, cz), (cx, cz+1), (cx, cz-1))
    revision = tuple(chunk_revisions.get(key, 0) for key in neighbours)
    groups, surfaces = yield from chunk_geometry(cx, cz)
    if revision != tuple(chunk_revisions.get(key, 0) for key in neighbours):
        return False
    chunk_surface_blocks[cx, cz] = surfaces
    new_entities = []
    try:
        for (texture, translucent, has_collider, liquid, plant), data in groups.items():
            if not data['v']:
                continue
            mesh = Mesh(vertices=data['v'], triangles=data['t'], uvs=data['u'], static=True)
            entity = Entity(parent=world_root, model=mesh, texture=texture, shader=world_shader,
                            collider='mesh' if has_collider else None, enabled=False)
            if translucent:
                entity.transparent = True
                entity.double_sided = True
            entity._mimecraft_water_layer = liquid
            entity._mimecraft_plant_layer = plant
            entity._mimecraft_triangle_count = len(data['t']) if plant else len(data['t'])//3
            _apply_condensate_shader(entity, liquid and texture is get_block_texture(CONDENSATE_ID))
            _apply_glow(entity, texture)
            new_entities.append(entity)
        for old in chunk_entities.get((cx, cz), ()):
            enqueue_destroy(old)
        chunk_entities[cx, cz] = new_entities
        for entity in new_entities:
            entity.enabled = True
    except Exception:
        for entity in new_entities:
            enqueue_destroy(entity)
        raise
    return True


def _apply_condensate_shader(entity, active):
    entity._mimecraft_condensate_layer = active
    if active:
        from blocks.condensate_shader import condensate_shader
        entity.shader = condensate_shader
        entity.set_shader_input('phase', water._flow_clock)


def _apply_glow(entity, texture):
    lava = texture is not None and texture is get_block_texture(LAVA_ID)
    glow = lava or any(texture is not None and texture is get_block_texture(bid)
                       for bid in (603, 610, 613, 621, 1610, 1613, 1621))
    entity._mimecraft_glowing = glow
    entity.set_shader_input('material_glow', float(glow))
    entity.set_shader_input('lava_material', float(lava))


def rebuild_water_chunk(cx, cz):
    """Replace only a chunk's lightweight water mesh, preserving all colliders."""
    chunk_key = (int(cx), int(cz))
    if chunk_key not in chunk_entities and chunk_key not in chunks.loaded_chunks:
        return

    kept_entities = []
    for entity in chunk_entities.get(chunk_key, []):
        if getattr(entity, '_mimecraft_water_layer', False):
            enqueue_destroy(entity)
        else:
            kept_entities.append(entity)

    liquid_groups = {}
    for x, y, z in water.water_positions_in_chunk(*chunk_key):
        if not water.is_water_at((x, y, z)):
            continue
        liquid = water.liquid_at((x, y, z))
        vertices, triangles, uvs = liquid_groups.setdefault(liquid, ([], [], []))
        for dx, dy, dz in DIRS:
            if water.liquid_at((x + dx, y + dy, z + dz)) == liquid:
                continue
            neighbour = world.get((x+dx, y+dy, z+dz), 0)
            if block_is_solid(neighbour) and not block_is_transparent(neighbour) and block_height(neighbour) >= 1:
                continue

            index = len(vertices)
            if dx == 1:
                face = [Vec3(x+1,y,z+1), Vec3(x+1,y,z), Vec3(x+1,y+1,z), Vec3(x+1,y+1,z+1)]
            elif dx == -1:
                face = [Vec3(x,y,z), Vec3(x,y,z+1), Vec3(x,y+1,z+1), Vec3(x,y+1,z)]
            elif dy == 1:
                face = [Vec3(x,y+1,z+1), Vec3(x+1,y+1,z+1), Vec3(x+1,y+1,z), Vec3(x,y+1,z)]
            elif dy == -1:
                face = [Vec3(x,y,z), Vec3(x+1,y,z), Vec3(x+1,y,z+1), Vec3(x,y,z+1)]
            elif dz == 1:
                face = [Vec3(x,y,z+1), Vec3(x+1,y,z+1), Vec3(x+1,y+1,z+1), Vec3(x,y+1,z+1)]
            else:
                face = [Vec3(x+1,y,z), Vec3(x,y,z), Vec3(x,y+1,z), Vec3(x+1,y+1,z)]

            vertices.extend(face)
            triangles.extend([(index,index+2,index+1), (index,index+3,index+2)])
            uvs.extend([(0,0), (1,0), (1,1), (0,1)])

    for liquid, (vertices, triangles, uvs) in liquid_groups.items():
        if not vertices:
            continue
        mesh = Mesh(vertices=vertices, triangles=triangles, uvs=uvs, static=True)
        water_entity = Entity(
            parent=world_root,
            model=mesh,
            texture=get_block_texture(liquid),
            shader=world_shader,
            collider=None,
        )
        water_entity.transparent = True
        water_entity.double_sided = True
        water_entity._mimecraft_water_layer = True
        water_entity._mimecraft_plant_layer = False
        _apply_condensate_shader(water_entity, liquid == CONDENSATE_ID)
        _apply_glow(water_entity, get_block_texture(liquid))
        kept_entities.append(water_entity)

    chunk_entities[chunk_key] = kept_entities

def rebuild_plant_chunk(cx, cz):
    """Replace only crossed-quad plant meshes and their lightweight collider."""
    chunk_key = (int(cx), int(cz))
    if chunk_key not in chunk_entities and chunk_key not in chunks.loaded_chunks:
        return

    kept_entities = []
    for entity in chunk_entities.get(chunk_key, []):
        if getattr(entity, '_mimecraft_plant_layer', False):
            enqueue_destroy(entity)
        else:
            kept_entities.append(entity)

    groups = {}
    for (x, y, z), bid in chunk_block_data.get(chunk_key, {}).items():
        if bid not in PLANT_IDS:
            continue
        texture = get_block_texture(bid)
        group = groups.setdefault(texture, {'v': [], 't': [], 'u': []})
        (u0, v0, u1, v1), plant_y0, plant_y1 = plant_render_data(bid, y)
        for face in plant_cross_faces(x, z, plant_y0, plant_y1, bid):
            index = len(group['v'])
            group['v'].extend(face)
            group['t'].extend([
                (index,index+2,index+1), (index,index+3,index+2),
                (index,index+1,index+2), (index,index+2,index+3),
            ])
            group['u'].extend([(u0,v0), (u1,v0), (u1,v1), (u0,v1)])

    for texture, data in groups.items():
        if not data['v']:
            continue
        mesh = Mesh(vertices=data['v'], triangles=data['t'], uvs=data['u'], static=True)
        plant_entity = Entity(
            parent=world_root,
            model=mesh,
            texture=texture,
            shader=world_shader,
            collider='mesh',
        )
        plant_entity.transparent = True
        plant_entity.double_sided = True
        plant_entity._mimecraft_water_layer = False
        plant_entity._mimecraft_plant_layer = True
        kept_entities.append(plant_entity)

    chunk_entities[chunk_key] = kept_entities

def take_doner_from_spit(pos):
    pos = tuple(map(int, pos))
    if base_content(world.get(pos)) != DONER_SPIT_ID:
        return False
    remaining = doner_spit_remaining.get(pos, DONER_SPIT_CAPACITY) - 1
    if remaining <= 0:
        set_block(*pos, 0)
    else:
        doner_spit_remaining[pos] = remaining
        if current_mode == 'game':
            player_changes[pos] = world[pos]
        rebuild_plant_chunk(*chunks.pos_to_chunk(pos[0], pos[2]))
    return True


def set_block(x, y, z, bid, rebuild=True, _update_plants=True):
    x, y, z = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
    if not world_contains(x, z):
        return
    key = chunks.pos_to_chunk(x, z)
    if key in retiring_chunks:
        # An edit is persistent even when it targets a retiring distant chunk.
        # Finish retirement before touching any of its indexes.
        forget_chunk_data(*key)
    k = (x, y, z)

    flower_support_ids = (B('grass'), B('dirt'))
    if bid in FLOWER_IDS and base_content(world.get((x, y - 1, z), 0)) not in flower_support_ids:
        return

    old_bid = world.get(k, 0)
    if bid == 0 and base_content(old_bid) in WATERLOGGED_BLOCK_IDS:
        # Mining a waterlogged shape leaves its native source in the voxel.
        bid = related_content(old_bid, WATER_ID)
    if old_bid == bid: return
    if base_content(old_bid) == SIGN_ID:
        from systems import signs
        signs.block_changed(k, old_bid, bid)
    from systems import storage
    if storage.is_chest(old_bid) or k in storage.states:
        storage.block_changed(k, old_bid, bid)
    doner_spit_remaining.pop(k, None)

    if _update_plants:
        plants_to_remove = set()

        # Replacing any part of a sunflower removes the complete plant.
        if base_content(old_bid) in SUNFLOWER_IDS:
            plants_to_remove.update(water._sunflower_pair(k, old_bid))
            plants_to_remove.discard(k)
        if old_bid in BED_IDS:
            from systems import beds
            plants_to_remove.update(beds.cells(k, old_bid))
            plants_to_remove.discard(k)
        if base_content(old_bid) in DOOR_IDS:
            from systems import building
            plants_to_remove.update(building.door_cells(k, old_bid))
            plants_to_remove.discard(k)
        above = (x, y + 1, z)
        if not block_is_solid(bid) and base_content(world.get(above, 0)) in DOOR_IDS:
            from systems import building
            plants_to_remove.update(building.door_cells(above, world[above]))
        if (base_content(world.get(above, 0)) in SNOW_LAYER_IDS
                and (not block_is_solid(bid) or block_height(bid) < 1)):
            plants_to_remove.add(above)
        if not block_is_solid(bid) and world.get(above) in BED_IDS:
            from systems import beds
            plants_to_remove.update(beds.cells(above, world[above]))

        # A flower cannot remain when its supporting grass/dirt block is gone.
        flower_pos = (x, y + 1, z)
        flower_bid = world.get(flower_pos, 0)
        if (base_content(flower_bid) in AQUATIC_PLANT_IDS
                and not block_is_solid(bid) and base_content(bid) not in AQUATIC_PLANT_IDS):
            plants_to_remove.add(flower_pos)
        if base_content(bid) not in flower_support_ids and flower_bid in FLOWER_IDS:
            plants_to_remove.update(water._sunflower_pair(flower_pos, flower_bid))

        for plant_pos in plants_to_remove:
            snow = base_content(world.get(plant_pos, 0)) in SNOW_LAYER_IDS
            aquatic_plant = base_content(world.get(plant_pos, 0)) in AQUATIC_PLANT_IDS
            set_block(*plant_pos, 0, rebuild=False, _update_plants=snow or aquatic_plant)

    if current_mode == "game": player_changes[k] = bid
    old_solid = block_is_solid(old_bid)
    old_had_water = water.is_water_at(k)
    old_was_water_source = k in water.water_sources
    if old_had_water and bid != old_bid:
        water.forget_water_at(k)

    water_dirty = False
    refill_removed_flow = False
    if bid == 0:
        world.pop(k, None)
        if old_bid in LIQUID_IDS:
            if old_was_water_source:
                # Source removal can invalidate the whole connected flow.
                water_dirty = True
            else:
                # A broken spread cell is only a local hole. Re-queue its
                # neighbours instead of deleting and rebuilding the full flow.
                refill_removed_flow = True
        elif old_had_water:
            water_dirty = True
        else:
            # A removed solid only opens one new cell. Wake its direct water
            # neighbours instead of resetting their entire connected region.
            for dx, dy, dz in DIRS:
                if water.is_water_at((x+dx, y+dy, z+dz)):
                    refill_removed_flow = True
                    break
    else:
        # Blocking derived water is a local edit. Only removing an actual
        # source can invalidate and require rebuilding the connected flow.
        if old_had_water:
            water_dirty = old_was_water_source
        world[k] = bid
        if bid in LIQUID_IDS:
            # Placing a source only queues its first flow step. It no longer
            # performs an immediate breadth-first fill and chunk rebuild storm.
            water.add_water_source(x, y, z, bid)
            water_dirty = False
        elif base_content(bid) in WATERLOGGED_BLOCK_IDS:
            water.water_sources.add(k)
            water._flow_distance[k] = 0
            water._track_water_cell(k)
            water._schedule_flow(k, 0)
            water_dirty = False

    update_chunk_block_index(k, bid, old_bid)
    if old_bid in BED_IDS or bid in BED_IDS:
        from systems import beds
        beds.sync(k, old_bid, bid)
    from systems import facing
    if old_bid and (not facing.family(bid) or facing.family(old_bid) != facing.family(bid)):
        facing.turns.pop(k, None)

    if old_solid or block_is_solid(bid):
        update_solid_column_top(x, z)

    if old_solid != block_is_solid(bid):
        water_dirty = True

    if water_dirty:
        water.update_water_around(x, y, z)
    elif refill_removed_flow:
        water.refill_removed_flow(k)

    selective_ids = (0,) + LIQUID_IDS + PLANT_IDS
    selective_change = old_bid in selective_ids and bid in selective_ids
    if rebuild and selective_change:
        cx, cz = chunks.pos_to_chunk(x, z)
        if old_bid in PLANT_IDS or bid in PLANT_IDS:
            rebuild_plant_chunk(cx, cz)
        if old_had_water or old_bid in LIQUID_IDS or bid in LIQUID_IDS:
            water.request_visual_update({k})
        return

    if rebuild:
        cx, cz = chunks.pos_to_chunk(x, z)
        rebuild_chunk(cx, cz)
        if x % CHUNK_SIZE == 0: rebuild_chunk(cx-1, cz)
        if x % CHUNK_SIZE == CHUNK_SIZE-1: rebuild_chunk(cx+1, cz)
        if z % CHUNK_SIZE == 0: rebuild_chunk(cx, cz-1)
        if z % CHUNK_SIZE == CHUNK_SIZE-1: rebuild_chunk(cx, cz+1)

def enqueue_destroy(e):
    if e:
        try: e.disable()
        except: pass
        _destroy_queue.append(e)

def process_destroy(limit=100):
    for _ in range(min(limit, len(_destroy_queue))):
        e = _destroy_queue.popleft()
        try: destroy(e)
        except: pass
