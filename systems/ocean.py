"""Camera immersion, blue depth fog, air supply and contact hazards."""
import math
from blocks.block_definitions import WATER_ID, LAVA_ID, ITEM_DIVING_HELMET_ID, base_content

AIR_SECONDS = 5.
air = AIR_SECONDS
immersion = 0.
lava_immersion = 0.
depth = 0.
_tint = None
_air_text = None
_water_texture = None
_water_origin = None
_water_signature = None
_has_water = False
_water_bounds = {}
VOLUME_SIZE = 64


def water_volume():
    """Actual loaded water voxels for fog along rays from above the surface."""
    global _water_texture, _water_origin, _water_signature, _has_water
    from ursina import camera
    from panda3d.core import Texture
    from systems import water
    import world.world as w
    origin = tuple(math.floor(v/8)*8-VOLUME_SIZE//2 for v in camera.world_position)
    keys = [(cx, cz) for cx in range(origin[0]//16, (origin[0]+VOLUME_SIZE-1)//16+1)
            for cz in range(origin[2]//16, (origin[2]+VOLUME_SIZE-1)//16+1)]
    signature = (origin, tuple((k, w.chunk_revisions.get(k, 0),
                               len(water._water_cells_by_chunk.get(k, ()))) for k in keys))
    if _water_texture is None:
        _water_texture = Texture('water-fog-volume')
        _water_texture.setup_3d_texture(VOLUME_SIZE, VOLUME_SIZE, VOLUME_SIZE,
                                      Texture.T_unsigned_byte, Texture.F_red)
        _water_texture.set_minfilter(Texture.FT_nearest)
        _water_texture.set_magfilter(Texture.FT_nearest)
        for setter in (_water_texture.set_wrap_u, _water_texture.set_wrap_v, _water_texture.set_wrap_w):
            setter(Texture.WM_border_color)
        _water_texture.set_border_color((0, 0, 0, 0))
    if signature != _water_signature:
        pixels = bytearray(VOLUME_SIZE**3)
        ox, oy, oz = origin
        for key in keys:
            cells = water.water_positions_in_chunk(*key)
            revision = (w.chunk_revisions.get(key, 0), len(cells), id(cells))
            cached = _water_bounds.get(key)
            if cached is None or cached[0] != revision:
                cached = (revision, min((p[1] for p in cells), default=0),
                          max((p[1] for p in cells), default=-1))
                _water_bounds[key] = cached
            if cached[2] < oy or cached[1] >= oy+VOLUME_SIZE:
                continue
            for x, y, z in cells:
                if (ox <= x < ox+VOLUME_SIZE and oy <= y < oy+VOLUME_SIZE
                        and oz <= z < oz+VOLUME_SIZE and water.liquid_at((x, y, z)) == WATER_ID):
                    pixels[((z-oz)*VOLUME_SIZE+y-oy)*VOLUME_SIZE+x-ox] = 255
        has_water = any(pixels)
        if _water_signature is None or has_water or _has_water:
            _water_texture.set_ram_image(bytes(pixels))
        _has_water = has_water
        _water_origin, _water_signature = origin, signature
    return _water_texture, _water_origin


def camera_submerged(position):
    from systems.water import liquid_at
    return liquid_at(tuple(math.floor(v) for v in position)) == WATER_ID


def reset():
    global air, immersion, lava_immersion, depth, _water_signature
    _water_signature = None
    _water_bounds.clear()
    air, immersion, lava_immersion, depth = AIR_SECONDS, 0., 0., 0.
    if _tint is not None:
        _tint.enabled = _air_text.enabled = False


def update(dt):
    global air, immersion, lava_immersion, depth, _tint, _air_text
    import world.world as w
    import player.player_controller as pc
    from systems import gameplay as gp, water
    from ursina import camera, Entity, Text, color
    from ursina.shaders import unlit_shader
    if w.current_mode != 'game' or pc.player is None:
        reset()
        return
    dt = max(0., dt)
    wet = camera_submerged(camera.world_position)
    in_lava = water.liquid_at(tuple(math.floor(v) for v in camera.world_position)) == LAVA_ID
    immersion = max(0., min(1., immersion + dt*(5 if wet else -8)))
    lava_immersion = max(0., min(1., lava_immersion + dt*(5 if in_lava else -8)))
    if wet:
        x, y, z = (math.floor(v) for v in camera.world_position)
        # Uses actual liquid columns, including player-made pools and caves.
        surface = y
        while surface < y+64 and water.liquid_at((x, surface+1, z)) == WATER_ID:
            surface += 1
        depth = max(0., surface+1-camera.world_y)
    else:
        depth = 0.
    helmet = gp.quantity(ITEM_DIVING_HELMET_ID) > 0
    from world import planets
    from systems import vehicles, power, airgear, boats
    vacuum = not planets.BODIES[planets.active()][4]
    oxygen = (airgear.space_protected() or vehicles.riding is not None or
              any(base_content(power.nodes.get(pos)) == 662 and factor > .5 and
                  math.dist(pos, tuple(pc.player.position)) < 8 for pos, factor in power.powered.items()))
    needs_air = (wet and not airgear.space_protected() and not boats.is_submarine(boats.riding)) or (vacuum and not oxygen)
    if needs_air and gp.survival():
        # Damage only for the portion of this frame spent without oxygen.
        rate = .45 if helmet else 1.
        depleted = max(0., dt-air/rate)
        air = max(0., air-dt*rate)
        gp.damage(depleted*2., 'drowning')
    else:
        air = AIR_SECONDS
    if pc.player_in_water((LAVA_ID,)):
        gp.damage(dt*10, 'lava')
    feet = (math.floor(pc.player.x), math.floor(pc.player.y-.08), math.floor(pc.player.z))
    if base_content(w.world.get(feet, 0)) == 603:
        gp.damage(dt*3, 'magma')
    # Ladders complement doors, slabs, fences and gates for usable buildings.
    p = pc.player
    if any(base_content(w.world.get((math.floor(p.x), math.floor(p.y)+dy, math.floor(p.z)), 0)) == 617 for dy in (0, 1)):
        from ursina import held_keys
        p.vertical_velocity = 0.
        if held_keys['space'] or held_keys['w']:
            p.move_y_with_collision(3*dt)
    if w.world_root is not None and _tint is None:
        _tint = Entity(parent=camera.ui, model='quad', scale=(20, 20), z=1,
                       color=color.rgba32(5, 77, 145, 0), shader=unlit_shader, enabled=False)
        _air_text = Text(parent=camera.ui, y=.36, origin=(0, 0), scale=.9, enabled=False)
    if _tint is not None:
        _tint.enabled = immersion > 0 or lava_immersion > 0
        _tint.color = (color.rgba32(235, 73, 6, int(155*lava_immersion))
                       if lava_immersion > 0 else color.rgba32(4, 65, 132, int(65*immersion)))
        _air_text.enabled = needs_air and gp.survival()
        if _air_text.enabled:
            from ui.localization import t
            _air_text.text = t('air_supply', seconds=math.ceil(air))
