"""Budgeted terrain surfaces with 8-block cells near the player and coarse cells farther out."""
import math
from collections import deque
from time import perf_counter
from functools import lru_cache
from itertools import groupby
from ursina import Entity, Mesh, Shader
from panda3d.core import Texture
from blocks.block_definitions import BLOCK_RGB, CHUNK_SIZE, WATER_LEVEL, purple_rgb
from world import dragstrips

TILE_SIZE = 256
MEDIUM_TILE_SIZE = 64
MEDIUM_STEP = 8
MEDIUM_LOOKAHEAD = 256.
MASK_SIZE = 256
BUILD_BUDGET = .002
MEDIUM_BUDGET = .0012
radius = 512.
_context = None
_mask = None
_mask_signature = None
_road = _road_entity = None

shader = Shader(language=Shader.GLSL, vertex='''
#version 140
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelMatrix;
in vec4 p3d_Vertex;
in vec4 p3d_Color;
out vec3 world_position;
out vec4 tint;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    world_position = (p3d_ModelMatrix * p3d_Vertex).xyz;
    tint = p3d_Color;
}
''', fragment='''
#version 140
uniform sampler2D detail_mask;
uniform vec2 detail_origin;
uniform float terrain_layer;
uniform vec3 daylight_color;
uniform vec3 horizon_color;
uniform vec3 lamp_position;
uniform float far_radius;
uniform vec4 road_bounds;
uniform float road_height;
in vec3 world_position;
in vec4 tint;
out vec4 fragColor;
void main() {
    vec2 uv = (world_position.xz/16.0-detail_origin)/256.0;
    if (min(uv.x, uv.y)>=0.0 && max(uv.x, uv.y)<1.0 &&
        texture(detail_mask, uv).r > (terrain_layer > .5 ? .75 : .25))
        discard;
    if (terrain_layer < 1.5 && world_position.y >= road_height-.01 &&
        all(greaterThanEqual(world_position.xz, road_bounds.xy)) &&
        all(lessThan(world_position.xz, road_bounds.zw)))
        discard;
    float distance = length(world_position.xz-lamp_position.xz);
    if (distance > far_radius) discard;
    float haze = smoothstep(far_radius*.4, far_radius, distance);
    vec3 lit = tint.rgb * (vec3(.07, .08, .12)+daylight_color*.93);
    fragColor = vec4(mix(lit, horizon_color, haze), 1.0);
}
''')


class TerrainTiles:
    def __init__(self, tile_size, layer):
        self.tile_size = tile_size
        self.layer = layer
        self.tiles = {}
        self.steps = {}
        self.queue = deque()
        self.active = None
        self.view = None

    def select(self, needed, step, px, pz):
        import world.world as w
        for key in self.tiles.keys() - needed:
            w.enqueue_destroy(self.tiles.pop(key))
            self.steps.pop(key, None)
        if self.active is not None and (self.active[0] not in needed or self.active[1] != step):
            self.active[2].close()
            self.active = None
        self.queue.clear()
        offset = self.tile_size/2
        for key in sorted(needed, key=lambda k: ((k[0]*self.tile_size+offset-px)**2
                                                  +(k[1]*self.tile_size+offset-pz)**2, k)):
            if self.steps.get(key) != step and (self.active is None or self.active[0] != key):
                self.queue.append((key, step))

    def advance(self, deadline, seed, body):
        import world.world as w
        while perf_counter() < deadline:
            if self.active is None:
                if not self.queue:
                    return
                key, step = self.queue.popleft()
                self.active = key, step, geometry(*key, step, seed, body, tile_size=self.tile_size)
            key, step, work = self.active
            try:
                next(work)
            except StopIteration as result:
                vertices, colors, triangles = result.value
                tile = Entity(parent=w.world_root, model=Mesh(vertices=vertices, colors=colors,
                              triangles=triangles, static=True), shader=shader, collider=None)
                tile.set_shader_input('terrain_layer', self.layer)
                if key in self.tiles:
                    w.enqueue_destroy(self.tiles[key])
                self.tiles[key], self.steps[key], self.active = tile, step, None


_far = TerrainTiles(TILE_SIZE, 0.)
_medium = TerrainTiles(MEDIUM_TILE_SIZE, 1.)
tiles = _far.tiles
medium_tiles = _medium.tiles


@lru_cache(maxsize=32768)
def sample(x, z, seed, body):
    from world import terrain
    biome, height = terrain.profile(x, z, seed)
    if body == 'overworld' and height < WATER_LEVEL:
        return WATER_LEVEL+1., (42, 108, 161)
    rgb = BLOCK_RGB[terrain.surface_block(biome, height)]
    if biome in ('forest', 'taiga', 'dark_forest', 'jungle'):
        rgb = tuple(round(c*.77) for c in rgb)
    if body == 'shadow':
        rgb = purple_rgb(rgb)
    return height+1., rgb


def geometry(tx, tz, step, seed, body, *, tile_size=TILE_SIZE):
    """Produce only visible coarse tops and cliff sides, yielding per cell."""
    import world.world as w
    vertices, colors, triangles = [], [], []
    def face(points, rgb, shade=1.):
        index = len(vertices)
        vertices.extend(points)
        colors.extend([tuple(c/255*shade for c in rgb)+(1.,)]*4)
        triangles.extend(((index, index+2, index+1), (index, index+3, index+2)))
    x0, z0 = tx*tile_size, tz*tile_size
    x1, z1 = x0+tile_size, z0+tile_size
    for x in range(x0, x1, step):
        for z in range(z0, z1, step):
            if not w.world_contains(x, z):
                continue
            height, rgb = sample(x, z, seed, body)
            hx, hz = min(x+step, w.WORLD_HALF), min(z+step, w.WORLD_HALF)
            face(((x, height, hz), (hx, height, hz), (hx, height, z), (x, height, z)), rgb)
            for dx, dz, shade in ((-step, 0, .67), (step, 0, .82), (0, -step, .61), (0, step, .75)):
                nx, nz = x+dx, z+dz
                lower = sample(nx, nz, seed, body)[0]
                if tile_size == MEDIUM_TILE_SIZE and not (x0 <= nx < x1 and z0 <= nz < z1):
                    # The next tile may still use either coarse resolution.
                    # Extend the vertical face to meet its lower surface.
                    for coarse in (32, 64):
                        lower = min(lower, sample(nx//coarse*coarse, nz//coarse*coarse, seed, body)[0])
                if lower >= height:
                    continue
                if dx < 0:
                    points = ((x, lower, z), (x, lower, hz), (x, height, hz), (x, height, z))
                elif dx > 0:
                    points = ((hx, lower, hz), (hx, lower, z), (hx, height, z), (hx, height, hz))
                elif dz < 0:
                    points = ((hx, lower, z), (x, lower, z), (x, height, z), (hx, height, z))
                else:
                    points = ((x, lower, hz), (hx, lower, hz), (hx, height, hz), (x, height, hz))
                face(points, rgb, shade)
            yield
    return vertices, colors, triangles


def _road_geometry(strip):
    """The level pavement, including paint, needs no generated voxel chunks."""
    y = strip.y+1
    left, right = -dragstrips.PAVED_HALF_WIDTH, dragstrips.PAVED_HALF_WIDTH+1
    start, end = dragstrips.FLAT_START, dragstrips.FLAT_END+1
    vertices, colors, triangles = [], [], []

    def face(points, block, shade=1.):
        index = len(vertices)
        vertices.extend((strip.x+x, height, strip.z+z) for x, height, z in points)
        colors.extend([tuple(c/255*shade for c in BLOCK_RGB[block])+(1.,)]*4)
        triangles.extend(((index, index+2, index+1), (index, index+3, index+2)))

    for x0, x1, offset in ((left, -5, 6), (-5, 0, 1), (0, 1, 0), (1, 6, 1), (6, right, 6)):
        z0 = start
        for block, rows in groupby(range(start, end), lambda z: dragstrips.pavement_block(offset, z)):
            z1 = z0+sum(1 for _ in rows)
            face(((x0, y, z1), (x1, y, z1), (x1, y, z0), (x0, y, z0)), block)
            z0 = z1

    # Embankment faces meet the surrounding terrain when the raised road is visible from the side.
    bottom = y-20
    shoulder = dragstrips.SHOULDER
    face(((left, bottom, start), (left, bottom, end), (left, y, end), (left, y, start)), shoulder, .67)
    face(((right, bottom, end), (right, bottom, start), (right, y, start), (right, y, end)), shoulder, .82)
    face(((right, bottom, start), (left, bottom, start), (left, y, start), (right, y, start)), shoulder, .61)
    face(((left, bottom, end), (right, bottom, end), (right, y, end), (left, y, end)), shoulder, .75)
    return vertices, colors, triangles


def _update_road(px, pz, seed):
    global _road, _road_entity
    import world.world as w
    strip = dragstrips.in_player_cell(px, pz, seed)
    if strip == _road:
        return
    w.enqueue_destroy(_road_entity)
    _road, _road_entity = strip, None
    if strip is None:
        w.world_root.set_shader_input('road_bounds', (0., 0., 0., 0.))
        return
    vertices, colors, triangles = _road_geometry(strip)
    _road_entity = Entity(parent=w.world_root, model=Mesh(vertices=vertices, colors=colors,
                          triangles=triangles, static=True), shader=shader)
    _road_entity.set_shader_input('terrain_layer', 2.)
    half_width = dragstrips.PAVED_HALF_WIDTH
    w.world_root.set_shader_input('road_bounds', (strip.x-half_width, strip.z+dragstrips.FLAT_START,
                                                  strip.x+half_width+1, strip.z+dragstrips.FLAT_END+1))
    w.world_root.set_shader_input('road_height', float(strip.y+1))


def reset():
    global _context, _mask_signature, _road, _road_entity
    import world.world as w
    for layer in (_far, _medium):
        layer.select(set(), 0, 0, 0)
        layer.view = None
    w.enqueue_destroy(_road_entity)
    _road = _road_entity = None
    if w.world_root is not None:
        w.world_root.set_shader_input('road_bounds', (0., 0., 0., 0.))
        w.world_root.set_shader_input('road_height', 0.)
    sample.cache_clear()
    _context = _mask_signature = None


def _detail_mask(px, pz):
    global _mask, _mask_signature
    import world.world as w
    origin = (math.floor(px/CHUNK_SIZE)-MASK_SIZE//2, math.floor(pz/CHUNK_SIZE)-MASK_SIZE//2)
    signature = origin, tuple(medium_tiles), tuple(w.chunk_entities)
    if _mask is None:
        _mask = Texture('far-terrain-detail-mask')
        _mask.setup_2d_texture(MASK_SIZE, MASK_SIZE, Texture.T_unsigned_byte, Texture.F_luminance)
        _mask.set_minfilter(Texture.FT_nearest)
        _mask.set_magfilter(Texture.FT_nearest)
        _mask.set_wrap_u(Texture.WM_clamp)
        _mask.set_wrap_v(Texture.WM_clamp)
    if signature != _mask_signature:
        pixels = bytearray(MASK_SIZE**2)
        chunks_per_tile = MEDIUM_TILE_SIZE//CHUNK_SIZE
        for tx, tz in medium_tiles:
            x, z = tx*chunks_per_tile-origin[0], tz*chunks_per_tile-origin[1]
            left, right = max(0, x), min(MASK_SIZE, x+chunks_per_tile)
            if left < right:
                row = bytes([128])*(right-left)
                for pz in range(max(0, z), min(MASK_SIZE, z+chunks_per_tile)):
                    start = pz*MASK_SIZE
                    pixels[start+left:start+right] = row
        for cx, cz in w.chunk_entities:
            x, z = cx-origin[0], cz-origin[1]
            if 0 <= x < MASK_SIZE and 0 <= z < MASK_SIZE:
                pixels[z*MASK_SIZE+x] = 255
        _mask.set_ram_image(bytes(pixels))
        _mask_signature = signature
    return origin


def medium_covers(x, z):
    return (math.floor(x/MEDIUM_TILE_SIZE), math.floor(z/MEDIUM_TILE_SIZE)) in medium_tiles


def _update_medium(px, pz, velocity, enabled):
    import world.world as w
    if not enabled:
        if _medium.view is not None:
            _medium.select(set(), 0, px, pz)
            _medium.view = None
        return
    dx, dz = (velocity.x, velocity.z) if velocity is not None else (0., 0.)
    speed = math.hypot(dx, dz)
    lead = min(.85, MEDIUM_LOOKAHEAD/speed) if speed else 0.
    cx, cz = math.floor(px/MEDIUM_TILE_SIZE), math.floor(pz/MEDIUM_TILE_SIZE)
    ax, az = math.floor((px+dx*lead)/MEDIUM_TILE_SIZE), math.floor((pz+dz*lead)/MEDIUM_TILE_SIZE)
    view = cx, cz, ax, az
    if view == _medium.view:
        return
    _medium.view = view
    distance = max(1, abs(ax-cx), abs(az-cz))
    centers = ((round(cx+(ax-cx)*i/distance), round(cz+(az-cz)*i/distance)) for i in range(distance+1))
    needed = {(x+ox, z+oz) for x, z in centers for ox in (-1, 0, 1) for oz in (-1, 0, 1)
              if w.world_contains((x+ox)*MEDIUM_TILE_SIZE, (z+oz)*MEDIUM_TILE_SIZE)}
    _medium.select(needed, MEDIUM_STEP, px+dx*lead*.35, pz+dz*lead*.35)


def update(px, pz, speed=0., *, velocity=None, medium=True):
    global _context, radius
    import world.world as w
    from world import dimensions, chunks
    if w.world_root is None or w.current_mode != 'game' or not w.streaming_active:
        return
    context = w.current_seed, dimensions.active, w.terrain_generation
    if _context != context:
        reset()
        _context = context
    _update_road(px, pz, w.current_seed)
    radius = max(512., min(1536., 512.+speed*3), chunks.render_distance*48.)
    step = 64 if speed > 40 else 32
    cx, cz = math.floor(px/TILE_SIZE), math.floor(pz/TILE_SIZE)
    reach = math.ceil(radius/TILE_SIZE)
    view = (cx, cz, reach, step)
    if view != _far.view:
        _far.view = view
        needed = {(x, z) for x in range(cx-reach, cx+reach+1) for z in range(cz-reach, cz+reach+1)
                  if w.world_contains(x*TILE_SIZE, z*TILE_SIZE)}
        _far.select(needed, step, px, pz)
    _update_medium(px, pz, velocity, medium)
    started = perf_counter()
    _medium.advance(started+MEDIUM_BUDGET, w.current_seed, dimensions.active)
    _far.advance(started+BUILD_BUDGET, w.current_seed, dimensions.active)
    origin = _detail_mask(px, pz)
    # Panda3D inherits shader inputs through the scene graph. The entire far
    # landscape shares these values, so publish them once instead of once per
    # tile and per frame (up to 169 tiles at maximum flight speed).
    w.world_root.set_shader_input('detail_mask', _mask)
    w.world_root.set_shader_input('detail_origin', origin)
    w.world_root.set_shader_input('far_radius', radius)


def enabled():
    import world.world as w
    return w.current_mode == 'game' and w.streaming_active and bool(tiles or medium_tiles)
