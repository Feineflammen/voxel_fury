"""Shared shader inputs; roof data changes only when solid columns change."""
from ursina import camera
import math
from collections import OrderedDict
from time import perf_counter
from panda3d.core import PNMImage, Texture, PTA_LVecBase4f
from blocks.block_definitions import B, BLOCK_DEFS, CHUNK_SIZE, DIRS, base_content, block_occludes_sky
from systems import performance_debug

flashlight_on = False
_image = None
_texture = None
_dirty = True
ROOF_SIZE = 512
_origin = None
_roof_dirty_chunks = set()
emitters = {}
LIGHT_SIZE = 64
LIGHT_WORK_SECONDS = .004
MAX_CACHED_LIGHTS = 192
MAX_CACHED_VIEWS = 6
_light_texture = None
_light_origin = None
_light_dirty = True
_uploaded_sources = ()
_light_paths = OrderedDict()
_light_views = OrderedDict()
_opaque_blocks = frozenset(bid for bid in BLOCK_DEFS if block_occludes_sky(bid))
_lamp_id = B('electric_lamp')
_light_styles = {
    B('sea_lantern'): ((.42, .94, 1.), 12),
    B('lantern'): ((1., .67, .29), 10),
    _lamp_id: ((.93, 1., .70), 10),
}
MAX_VEHICLE_LAMPS = 8


def vehicle_light_sources():
    import world.world as w
    from systems import vehicles
    if w.current_mode != 'game':
        return []
    nearby = sorted((v for v in vehicles.vehicles if v.lights_on and v.node is not None),
                    key=lambda v: (v.position-camera.world_position).length_squared())
    sources = []
    for v in nearby:
        # Headlamps belong to the vehicle, independently of camera direction.
        direction = (v.node.forward-v.node.up*.055).normalized()
        for lamp in v.lamps:
            sources.append((lamp.world_position+direction*.05, direction))
            if len(sources) == MAX_VEHICLE_LAMPS:
                return sources
    return sources


def invalidate():
    """Full invalidation for resets or a wholesale replacement of terrain."""
    global _dirty, _light_dirty
    _light_paths.clear()
    _light_views.clear()
    _roof_dirty_chunks.clear()
    _dirty = True
    _light_dirty = True


def roof_changed(cx, cz):
    _roof_dirty_chunks.add((cx, cz))


def _intersects(pos, radius, origin, size):
    return all(low-radius < axis < low+size+radius-1 for axis, low in zip(pos, origin))


def _discard_paths(affected):
    global _light_dirty
    if not _light_dirty and any(affected(pos, radius) for pos, radius, _, _ in _uploaded_sources):
        _light_dirty = True
    for pos, (radius, _) in tuple(_light_paths.items()):
        if affected(pos, radius):
            del _light_paths[pos]
    for key in tuple(_light_views):
        _, sources = key
        if any(affected(pos, radius) for pos, radius, _, _ in sources):
            del _light_views[key]


def block_changed(pos, old_bid, new_bid):
    if (old_bid in _opaque_blocks) != (new_bid in _opaque_blocks):
        x, y, z = pos
        _discard_paths(lambda p, radius: abs(p[0]-x)+abs(p[1]-y)+abs(p[2]-z) < radius)


def chunk_changed(cx, cz):
    roof_changed(cx, cz)
    if not (_light_paths or _light_views):
        return
    x, z = cx*CHUNK_SIZE, cz*CHUNK_SIZE
    _discard_paths(lambda p, radius: x-radius < p[0] < x+CHUNK_SIZE+radius-1
                   and z-radius < p[2] < z+CHUNK_SIZE+radius-1)


def sync(pos, bid, unload=False):
    global _light_dirty
    old = emitters.get(pos)
    base = base_content(bid)
    if not unload and base in _light_styles:
        emitters[pos] = base
    else:
        emitters.pop(pos, None)
    if old != emitters.get(pos):
        _discard_paths(lambda source, _: source == pos)
        if _light_origin is not None and _intersects(pos, 12, _light_origin, LIGHT_SIZE):
            _light_dirty = True


def clear():
    global _light_origin, _uploaded_sources
    emitters.clear()
    _light_origin = None
    _uploaded_sources = ()
    invalidate()


def light_sources(origin, size):
    from systems import power
    for pos, base in emitters.items():
        rgb, radius = _light_styles[base]
        if not _intersects(pos, radius, origin, size):
            continue
        factor = round(power.powered.get(pos, 0.), 2) if base == _lamp_id else 1.
        if factor > 0.:
            yield pos, radius, rgb, factor


@performance_debug.stage('Local light propagation')
def _propagate(source, radius):
    """Find the shortest open path from one emitter to each reachable voxel."""
    import world.world as w
    seen = {source}
    frontier = [source]
    layers = []
    get_block = w.world.get
    for distance in range(radius):
        layers.append(frontier)
        if not frontier or distance == radius-1:
            break
        neighbours = []
        for x, y, z in frontier:
            for dx, dy, dz in DIRS:
                pos = (x+dx, y+dy, z+dz)
                if pos in seen:
                    continue
                seen.add(pos)
                if get_block(pos, 0) not in _opaque_blocks:
                    neighbours.append(pos)
        frontier = neighbours
    return layers


def _light_cells(sources, origin, size, spread):
    x0, y0, z0 = origin
    x1, y1, z1 = x0+size, y0+size, z0+size
    for pos, radius, rgb, factor in sources:
        for distance, layer in enumerate(spread(pos, radius)):
            brightness = factor*255*((radius-distance)/radius)**2
            red, green, blue = (round(channel*brightness) for channel in rgb)
            if not (red or green or blue):
                break
            for x, y, z in layer:
                if x0 <= x < x1 and y0 <= y < y1 and z0 <= z < z1:
                    yield x, y, z, red, green, blue


def build_light_field(origin, size=LIGHT_SIZE):
    """Synchronous reference for callers working on a small light field."""
    field = {}
    for x, y, z, red, green, blue in _light_cells(light_sources(origin, size), origin, size, _propagate):
        pos = x, y, z
        r, g, b = field.get(pos, (0, 0, 0))
        field[pos] = max(r, red), max(g, green), max(b, blue)
    return field


@performance_debug.stage('Local light texture composition')
def _compose_lights(sources, origin):
    pixels = bytearray(LIGHT_SIZE**3*3)
    x0, y0, z0 = origin
    cells = _light_cells(sources, origin, LIGHT_SIZE, lambda pos, _: _light_paths[pos][1])
    for x, y, z, red, green, blue in cells:
        index = (((z-z0)*LIGHT_SIZE+(y-y0))*LIGHT_SIZE+x-x0)*3
        if red > pixels[index]:
            pixels[index] = red
        if green > pixels[index+1]:
            pixels[index+1] = green
        if blue > pixels[index+2]:
            pixels[index+2] = blue
    return bytes(pixels)


def _update_local_lights():
    global _light_texture, _light_origin, _light_dirty, _uploaded_sources
    camera_pos = tuple(camera.world_position)
    origin = tuple(math.floor(v/8)*8-LIGHT_SIZE//2 for v in camera_pos)
    sources = tuple(light_sources(origin, LIGHT_SIZE))
    if _light_texture is None:
        _light_texture = Texture('voxel-lantern-light')
        _light_texture.setup_3d_texture(LIGHT_SIZE, LIGHT_SIZE, LIGHT_SIZE, Texture.T_unsigned_byte, Texture.F_rgb8)
        _light_texture.set_minfilter(Texture.FT_linear)
        _light_texture.set_magfilter(Texture.FT_linear)
        for setter in (_light_texture.set_wrap_u, _light_texture.set_wrap_v, _light_texture.set_wrap_w):
            setter(Texture.WM_border_color)
        _light_texture.set_border_color((0, 0, 0, 0))
    if _light_origin is None:
        _light_texture.set_ram_image_as(bytes(LIGHT_SIZE**3*3), 'RGB')
        _light_origin = origin
    if not _light_dirty and origin == _light_origin and sources == _uploaded_sources:
        return
    view = origin, sources
    if view in _light_views:
        _light_texture.set_ram_image(_light_views[view])
        _light_views.move_to_end(view)
        _light_origin, _uploaded_sources, _light_dirty = origin, sources, False
        return
    missing = []
    for pos, radius, _, _ in sources:
        cached = _light_paths.get(pos)
        if cached is None or cached[0] != radius:
            missing.append((pos, radius))
        else:
            _light_paths.move_to_end(pos)
    missing.sort(key=lambda item: math.dist(item[0], camera_pos))
    deadline = perf_counter()+LIGHT_WORK_SECONDS
    for index, (pos, radius) in enumerate(missing):
        if index and perf_counter() >= deadline:
            # Keep the last complete volume and its matching origin visible.
            return
        _light_paths[pos] = radius, _propagate(pos, radius)
        _light_paths.move_to_end(pos)
    if sources or _uploaded_sources:
        pixels = _compose_lights(sources, origin)
        _light_texture.set_ram_image_as(pixels, 'RGB')
        if sources:
            # Store Panda3D's native channel layout to skip conversion on reuse.
            _light_views[view] = _light_texture.get_ram_image()
            while len(_light_views) > MAX_CACHED_VIEWS:
                _light_views.popitem(last=False)
    _light_origin, _uploaded_sources, _light_dirty = origin, sources, False
    while len(_light_paths) > MAX_CACHED_LIGHTS:
        _light_paths.popitem(last=False)


def _roof_pixel(image, x, z, origin, top, opaque):
    image.set_xel(x-origin[0], ROOF_SIZE-1-(z-origin[1]),
                  min(1., (top+65)/576), min(1., max(0., (opaque+65)/576)), 0.)


@performance_debug.stage('Roof light texture updates')
def _update_roofs(origin):
    global _image, _texture, _origin, _dirty
    import world.world as w
    ox, oz = origin
    if _texture is None:
        _texture = Texture('skylight-roofs')
        _texture.set_minfilter(Texture.FT_nearest)
        _texture.set_magfilter(Texture.FT_nearest)
        _texture.set_wrap_u(Texture.WM_clamp)
        _texture.set_wrap_v(Texture.WM_clamp)

    changed = False
    dirty_chunks = _roof_dirty_chunks
    shift = _origin != origin
    if _dirty or _image is None or (shift and
            (abs(ox-_origin[0]) >= ROOF_SIZE or abs(oz-_origin[1]) >= ROOF_SIZE)):
        _image = PNMImage(ROOF_SIZE, ROOF_SIZE, 3, 65535)
        _image.fill(0)
        for (x, z), top in w.solid_column_tops.items():
            if ox <= x < ox+ROOF_SIZE and oz <= z < oz+ROOF_SIZE:
                _roof_pixel(_image, x, z, origin, top, w.opaque_column_tops.get((x, z), -65))
        changed = True
    else:
        if shift:
            px, pz = _origin
            x0, z0 = max(ox, px), max(oz, pz)
            x1, z1 = min(ox, px)+ROOF_SIZE, min(oz, pz)+ROOF_SIZE
            shifted = PNMImage(ROOF_SIZE, ROOF_SIZE, 3, 65535)
            shifted.fill(0)
            shifted.copy_sub_image(_image, x0-ox, oz+ROOF_SIZE-z1, x0-px, pz+ROOF_SIZE-z1,
                                   x1-x0, z1-z0)
            _image = shifted
            for x in range(ox, ox+ROOF_SIZE, CHUNK_SIZE):
                for z in range(oz, oz+ROOF_SIZE, CHUNK_SIZE):
                    if not (x0 <= x < x1 and z0 <= z < z1):
                        dirty_chunks.add((x//CHUNK_SIZE, z//CHUNK_SIZE))
            changed = True
        for cx, cz in dirty_chunks:
            x0, z0 = cx*CHUNK_SIZE, cz*CHUNK_SIZE
            if not (ox <= x0 < ox+ROOF_SIZE and oz <= z0 < oz+ROOF_SIZE):
                continue
            for x in range(x0, x0+CHUNK_SIZE):
                for z in range(z0, z0+CHUNK_SIZE):
                    pos = x, z
                    _roof_pixel(_image, x, z, origin, w.solid_column_tops.get(pos, -65),
                                w.opaque_column_tops.get(pos, -65))
            changed = True
    if changed:
        _texture.load(_image)
    _origin, _dirty = origin, False
    dirty_chunks.clear()


@performance_debug.stage('Lighting and light volumes')
def update(daylight_color):
    import world.world as w
    if w.world_root is None:
        return
    _update_local_lights()
    from systems import weather, day_night
    from world import dimensions
    effective_daylight = day_night.daylight_at(day_night.get_time_of_day()) * (1 - day_night.eclipse_strength() * .94)
    fog, fog_rgb, cover, flash = weather.atmosphere(effective_daylight, dimensions.is_shadow())
    daylight_color = tuple(channel * (1 - cover * .48) for channel in daylight_color)
    horizon = tuple(n + (d-n)*effective_daylight for n, d in zip((.035, .05, .10), (.69, .82, .94)))
    twilight = 1 - abs(effective_daylight*2-1)
    horizon = tuple(c + (warm-c)*twilight*.85 for c, warm in zip(horizon, (.94, .31, .12)))
    overcast = tuple(n + (d-n)*effective_daylight for n, d in zip((.018, .025, .043), (.28, .33, .39)))
    horizon = tuple(c + (gray-c)*cover*.85 for c, gray in zip(horizon, overcast))
    horizon = tuple(c + (f-c)*min(.97, fog*28) + flash*.75 for c, f in zip(horizon, fog_rgb))
    if dimensions.is_shadow():
        horizon = (.09, .018, .16)
    from world import planets
    if not planets.BODIES[planets.active()][4]:
        horizon = (.001, .002, .006)
    from systems import ocean
    water_texture, water_origin = ocean.water_volume()
    origin = (math.floor(camera.world_x / 16) * 16 - ROOF_SIZE // 2,
              math.floor(camera.world_z / 16) * 16 - ROOF_SIZE // 2)
    _update_roofs(origin)
    sources = vehicle_light_sources()
    lamp_positions = PTA_LVecBase4f.empty_array(MAX_VEHICLE_LAMPS)
    lamp_directions = PTA_LVecBase4f.empty_array(MAX_VEHICLE_LAMPS)
    for i in range(MAX_VEHICLE_LAMPS):
        if i < len(sources):
            position, direction = sources[i]
            lamp_positions[i] = (*position, 32.)
            lamp_directions[i] = (*direction, 1.)
        else:
            lamp_positions[i] = (0, 0, 0, 0)
            lamp_directions[i] = (0, 0, 1, 0)
    for root in (w.world_root, w.mob_root, w.ground_plane):
        if root is None:
            continue
        root.set_shader_input('roof_map', _texture)
        root.set_shader_input('local_light_map', _light_texture)
        root.set_shader_input('local_light_origin', _light_origin)
        root.set_shader_input('local_light_size', float(LIGHT_SIZE))
        root.set_shader_input('roof_origin', origin)
        root.set_shader_input('roof_size', float(ROOF_SIZE))
        root.set_shader_input('daylight_color', daylight_color)
        root.set_shader_input('lamp_position', camera.world_position)
        root.set_shader_input('lamp_direction', camera.forward)
        root.set_shader_input('lamp_enabled', float(flashlight_on and w.current_mode == 'game'))
        root.set_shader_input('vehicle_lamp_positions', lamp_positions)
        root.set_shader_input('vehicle_lamp_directions', lamp_directions)
        root.set_shader_input('weather_fog', fog)
        root.set_shader_input('weather_fog_color', fog_rgb)
        root.set_shader_input('weather_flash', flash)
        from world import far_terrain
        root.set_shader_input('render_radius', 48. if w.current_mode == 'menu' else
                              far_terrain.radius if far_terrain.enabled() else
                              float(w.chunks.render_distance * 16 if w.streaming_active else 0))
        root.set_shader_input('horizon_color', horizon)
        from systems import ocean, water
        root.set_shader_input('underwater_factor', ocean.immersion)
        root.set_shader_input('underwater_depth', ocean.depth)
        root.set_shader_input('lava_factor', ocean.lava_immersion)
        root.set_shader_input('water_volume', water_texture)
        root.set_shader_input('water_volume_origin', water_origin)
        root.set_shader_input('water_volume_active', float(ocean._has_water))
        root.set_shader_input('phase', water._flow_clock)


def toggle():
    global flashlight_on
    from systems import gameplay, power
    from blocks.block_definitions import ITEM_FLASHLIGHT_ID
    if not flashlight_on:
        if not gameplay.available(ITEM_FLASHLIGHT_ID):
            gameplay.message('flashlight_missing')
            return False
        if not power.flashlight_ready():
            gameplay.message('flashlight_empty')
            return False
    flashlight_on = not flashlight_on
    gameplay.message('flashlight_on' if flashlight_on else 'flashlight_off')
    return flashlight_on
