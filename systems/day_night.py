"""Persistent day/night lighting and the shadow dimension's violet atmosphere."""
import math

from ursina import color


DAY_LENGTH_SECONDS = 600.0
DEFAULT_TIME_OF_DAY = 0.12

_time_of_day = DEFAULT_TIME_OF_DAY
day_index = 0
ECLIPSE_CHANCE_DAYS = 240
_sunlight = None
_ambient_light = None
_world_root = None
_mob_root = None
_ground_plane = None
_sky = None
_dimension_filter = None
_cold_filter = None


def _clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def _smoothstep(low, high, value):
    value = _clamp((value - low) / (high - low))
    return value * value * (3.0 - 2.0 * value)


def _lerp(start, end, amount):
    return tuple(int(start[i] + (end[i] - start[i]) * amount) for i in range(3))


def _rgb(values):
    return color.rgb32(*values)


def daylight_at(phase):
    # About one minute of continuous dawn/dusk in a ten-minute cycle.
    return _smoothstep(-0.32, 0.32, math.sin(math.tau * phase))


def init(sunlight, ambient_light, world_root, mob_root, ground_plane, sky=None):
    global _sunlight, _ambient_light, _world_root, _mob_root, _ground_plane
    global _sky, _dimension_filter, _cold_filter
    _sunlight = sunlight
    _ambient_light = ambient_light
    _world_root = world_root
    _mob_root = mob_root
    _ground_plane = ground_plane
    _sky = sky
    if _sky is not None:
        from blocks.sky_shader import sky_shader
        _sky.shader = sky_shader
        _sky.texture = None
    from ursina import Entity, camera
    from ursina.shaders import unlit_shader
    _dimension_filter = Entity(parent=camera.ui, model='quad', scale=(20, 20), z=5,
                               color=color.rgba32(20, 0, 40, 85), shader=unlit_shader,
                               enabled=False, collider=None)
    _cold_filter = Entity(parent=camera.ui, model='quad', scale=(20, 20), z=4,
                          color=color.rgba32(145, 190, 255, 0), shader=unlit_shader,
                          enabled=False, collider=None)
    from systems import sky_weather, weather
    sky_weather.init()
    weather.init()
    apply()


def get_time_of_day():
    return _time_of_day


def is_night():
    return 0.5 <= _time_of_day < 1.0


def eclipse_day(day=None, seed=None):
    import world.world as w
    from world.terrain import hash2
    return hash2(day_index if day is None else day, 0,
                 (w.current_seed if seed is None else seed) + 680231) < 1 / ECLIPSE_CHANCE_DAYS


def eclipse_strength():
    from world import dimensions
    if dimensions.is_shadow() or not eclipse_day():
        return 0.0
    # A minute from first contact to last contact, with a short totality.
    return 1 - _smoothstep(.004, .05, abs(_time_of_day - .25))


def restore_day(value=0):
    global day_index
    try:
        day_index = max(0, int(value))
    except (TypeError, ValueError, OverflowError):
        day_index = 0


def skip_night():
    global day_index
    if not is_night():
        return False
    day_index += 1
    set_time_of_day(DEFAULT_TIME_OF_DAY)
    return True


def set_time_of_day(value):
    global _time_of_day
    try:
        _time_of_day = float(value) % 1.0
    except (TypeError, ValueError):
        _time_of_day = DEFAULT_TIME_OF_DAY
    apply()


def update(dt, active=True):
    global _time_of_day, day_index
    from systems import weather
    from world import dimensions
    from world import planets
    import world.world as w
    weather.update(dt, active=active and w.current_mode == 'game' and planets.BODIES[planets.active()][4], shadow=dimensions.is_shadow())
    from systems import commands
    if active and commands.rules['daylightcycle']:
        elapsed = _time_of_day + max(0.0, dt) / DAY_LENGTH_SECONDS
        day_index += math.floor(elapsed)
        _time_of_day = elapsed % 1.0
    apply()
    from systems import sky_weather
    from world import dimensions
    daylight = daylight_at(_time_of_day) * (1 - eclipse_strength() * .94)
    sky_weather.update(dt if active else 0, daylight, dimensions.is_shadow())


def apply():
    """Apply the active world's atmosphere, restoring daylight on return."""
    if _sunlight is None or _ambient_light is None or _world_root is None:
        return

    import world.world as w
    from world import dimensions
    shadow = dimensions.is_shadow() and w.current_mode == 'game'
    eclipse = eclipse_strength() if w.current_mode == 'game' else 0
    effective_daylight = daylight_at(_time_of_day) * (1 - eclipse * .94)
    from systems import lighting
    if _sky is not None:
        from ursina import camera
        _sky.set_shader_input('sky_camera', camera.world_position)
        _sky.set_shader_input('sky_daylight', effective_daylight)
        _sky.set_shader_input('sky_shadow', float(shadow))
        from world import planets
        _sky.set_shader_input('airless', float(not planets.BODIES[planets.active()][4]))
        from systems import weather
        fog, fog_rgb, cover, flash = weather.atmosphere(effective_daylight, shadow)
        _sky.set_shader_input('weather_fog', fog)
        _sky.set_shader_input('weather_fog_color', fog_rgb)
        _sky.set_shader_input('weather_cover', cover)
        _sky.set_shader_input('weather_flash', flash)
        from systems import ocean
        _sky.set_shader_input('underwater_factor', ocean.immersion)
        _sky.set_shader_input('underwater_depth', ocean.depth)
        _sky.set_shader_input('lava_factor', ocean.lava_immersion)
    from systems import weather
    weather.render(effective_daylight, shadow)
    if _cold_filter is not None:
        import systems.gameplay as gp
        _cold_filter.enabled = w.current_mode == 'game' and gp.cold_exposure > 0
        _cold_filter.color = color.rgba32(145, 190, 255, int(65 * gp.cold_exposure))
    if _dimension_filter is not None:
        _dimension_filter.enabled = shadow
    if _sky is not None:
        _sky.color = color.rgb32(38, 8, 66) if shadow else color.white
    if shadow:
        daylight = daylight_at(_time_of_day)
        _sunlight.color = _rgb(_lerp((35, 15, 65), (98, 45, 150), daylight))
        _ambient_light.color = _rgb(_lerp((20, 8, 36), (42, 14, 70), daylight))
        for entity in (_world_root, _mob_root, _ground_plane):
            if entity is not None:
                factor = 0.5 + 0.5 * daylight
                entity.setColorScale(1, 1, 1, 1)
        lighting.update((0.45 * factor, 0.24 * factor, 0.60 * factor))
        return

    sun_angle = math.tau * _time_of_day
    sun_height = math.sin(sun_angle)
    daylight = effective_daylight
    if _sky is not None:
        twilight_glow = 1.0 - abs(daylight * 2 - 1)
        sky_rgb = _lerp((10, 15, 36), (255, 255, 255), daylight)
        _sky.color = _rgb(_lerp(sky_rgb, (235, 124, 95), twilight_glow * .65))
    twilight = (1.0 - abs(daylight * 2 - 1)) * .7

    _sunlight.rotation = (sun_height * 72.0 - 18.0, _time_of_day * 360.0 - 90.0, 0)
    _sunlight.color = _rgb(_lerp((28, 36, 70), (255, 250, 230), daylight))

    # The warmer ambient component keeps sunrise and sunset from looking gray.
    ambient_rgb = _lerp((18, 22, 42), (85, 45, 45), twilight)
    _ambient_light.color = _rgb(_lerp(ambient_rgb, (120, 135, 155), daylight))

    night_tint = (17, 22, 40)
    twilight_tint = (205, 145, 130)
    day_tint = (255, 255, 255)
    tint = _lerp(night_tint, twilight_tint, twilight)
    tint = _lerp(tint, day_tint, daylight)
    tint_scale = tuple(channel / 255.0 for channel in tint)

    for entity in (_world_root, _mob_root, _ground_plane):
        if entity is not None:
            entity.setColorScale(1, 1, 1, 1)
    lighting.update(tint_scale)
