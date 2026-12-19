"""Persistent weather, gradual transitions and roof-aware lightning hazards."""
import math
import random

KINDS = ('clear', 'cloudy', 'rain', 'storm', 'fog')
LIGHTNING_DAMAGE = 8
PROFILES = {
    'clear': (0.0, 0.0, 0.0),
    'cloudy': (.75, 0.0, .0015),
    'rain': (.87, .65, .006),
    'storm': (1.0, 1.0, .012),
    'fog': (.6, 0.0, .04),
}
_rng = random.Random()
kind = 'clear'
remaining = 90.0
fog_target = .04
fog_remaining = 20.0
strike_remaining = 8.0
clock = 0.0
flash = 0.0
cloud_cover = 0.0
rain_amount = 0.0
fog_density = 0.0
_rain = None


def _number(value, fallback, low, high):
    try:
        value = float(value)
        return max(low, min(high, value)) if math.isfinite(value) else fallback
    except (TypeError, ValueError):
        return fallback


def reset(seed=0, data=None):
    global kind, remaining, fog_target, fog_remaining, strike_remaining
    global clock, flash, cloud_cover, rain_amount, fog_density
    _rng.seed(seed + 965791)
    data = data if isinstance(data, dict) else {}
    saved_kind = data.get('kind', 'clear')
    kind = saved_kind if isinstance(saved_kind, str) and saved_kind in KINDS else 'clear'
    remaining = _number(data.get('remaining'), 90, 1, 240)
    fog_target = _number(data.get('fog_target'), .04, .012, .09)
    fog_remaining = _number(data.get('fog_remaining'), 20, 1, 45)
    strike_remaining = _rng.uniform(5, 12)
    clock = _number(data.get('clock'), 0, 0, 1e9)
    flash = 0.0
    cover, rain, fog = PROFILES[kind]
    cloud_cover = _number(data.get('cloud_cover'), cover, 0, 1)
    rain_amount = _number(data.get('rain_amount'), rain, 0, 1)
    fog_density = _number(data.get('fog_density'), fog_target if kind == 'fog' else fog, 0, .09)


def snapshot():
    return {key: globals()[key] for key in ('kind', 'remaining', 'fog_target',
            'fog_remaining', 'clock', 'cloud_cover', 'rain_amount', 'fog_density')}


def set_weather(value, duration=None, instant=False):
    global kind, remaining, fog_target, fog_remaining, strike_remaining
    global cloud_cover, rain_amount, fog_density
    if value not in KINDS:
        raise ValueError(f'Unknown weather: {value}')
    kind = value
    remaining = _rng.uniform(70, 180) if duration is None else _number(duration, 90, 1, 240)
    fog_target = _rng.uniform(.012, .09)
    fog_remaining = _rng.uniform(15, 35)
    strike_remaining = _rng.uniform(5, 12)
    if instant:
        cloud_cover, rain_amount, fog_density = PROFILES[kind]
        if kind == 'fog':
            fog_density = fog_target


def exposed(x, y, z):
    """Solid roofs (including player-built roofs) shelter everything beneath."""
    import world.world as w
    return w.solid_column_tops.get((math.floor(x), math.floor(z)), -64) + 1 <= y + .05


def strike_at(position):
    """Resolve a visible ground strike; nearby exposed players and sheep are hit."""
    global flash
    from ursina import Vec3
    import world.world as w
    import player.player_controller as pc
    import systems.gameplay as gp
    from entities import sheep
    pos = Vec3(*position)
    if not exposed(pos.x, pos.y, pos.z):
        return False
    flash = 1.0
    if pc.player is not None:
        from systems import sounds
        distance = math.dist((pc.player.x, pc.player.y, pc.player.z), tuple(pos))
        sounds.play('ambient/lightning' if distance < 16 else 'ambient/thunder', position=pos, radius=100., external=True)
    if w.mob_root is not None:
        sheep.LightningEffect(pos)
    p = pc.player
    if p is not None:
        head_y = p.y + getattr(p, 'height', 1.8)
        if (math.dist((p.x, p.z), (pos.x, pos.z)) <= 2.0
                and abs(p.y - pos.y) < 3 and exposed(p.x, head_y, p.z)):
            gp.damage(LIGHTNING_DAMAGE, 'lightning')
            gp.message('lightning_hit')
    for animal in tuple(sheep.sheep_list):
        if (animal.enabled and math.dist((animal.x, animal.y, animal.z), tuple(pos)) <= 2
                and exposed(animal.x, animal.y + 1, animal.z)):
            sheep.remove_sheep(animal, drop_doner=True)
    return True


def _strike_near_player():
    import world.world as w
    import player.player_controller as pc
    from entities import sheep
    p = pc.player
    if p is None or w.world_root is None:
        return
    roll = _rng.random()
    if roll < .2 and exposed(p.x, p.y + getattr(p, 'height', 1.8), p.z):
        strike_at((p.x, p.y, p.z))
        return
    candidates = [s for s in sheep.sheep_list if s.enabled
                  and math.dist((s.x, s.z), (p.x, p.z)) < 36
                  and exposed(s.x, s.y + 1, s.z)]
    if roll < .45 and candidates:
        s = _rng.choice(candidates)
        strike_at((s.x, s.y, s.z))
        return
    x, z = w.clamp_to_world(p.x + _rng.uniform(-28, 28), p.z + _rng.uniform(-28, 28))
    strike_at((x, w.solid_ground_y(x, z), z))


def update(dt, active=True, shadow=False):
    global remaining, fog_target, fog_remaining, strike_remaining, clock, flash
    global cloud_cover, rain_amount, fog_density
    if not active or shadow:
        return
    dt = max(0.0, dt)
    clock += dt
    flash = max(0., flash - dt * 3.5)
    from systems import commands
    if commands.rules['weathercycle']:
        remaining -= dt
    if remaining <= 0 and commands.rules['weathercycle']:
        choices = [value for value in KINDS if value != kind]
        weights = [dict(clear=4, cloudy=3, rain=3, storm=2, fog=2)[value] for value in choices]
        set_weather(_rng.choices(choices, weights=weights)[0])
    cover, rain, fog = PROFILES[kind]
    if kind == 'fog':
        fog_remaining -= dt
        if fog_remaining <= 0:
            fog_target = _rng.uniform(.012, .09)
            fog_remaining = _rng.uniform(15, 35)
        fog = fog_target
    blend = 1.0 - math.exp(-dt / 8.0)
    cloud_cover += (cover - cloud_cover) * blend
    rain_amount += (rain - rain_amount) * blend
    fog_density += (fog - fog_density) * blend
    if kind == 'storm' and rain_amount > .35:
        strike_remaining -= dt
        if strike_remaining <= 0:
            strike_remaining = _rng.uniform(5, 12)
            _strike_near_player()


def init():
    global _rain
    if _rain is not None:
        return
    from ursina import Entity, Mesh, Vec3, Vec4
    from panda3d.core import OmniBoundingVolume
    from blocks.rain_shader import rain_shader
    import world.world as w
    rng = random.Random(5234)
    vertices, uvs, colors, triangles = [], [], [], []
    for _ in range(650):
        x, y, z = rng.uniform(-22, 22), rng.uniform(0, 24), rng.uniform(-22, 22)
        seed = rng.random()
        i = len(vertices)
        vertices.extend((Vec3(x, y, z), Vec3(x, y, z),
                         Vec3(x, y - .55, z), Vec3(x, y - .55, z)))
        uvs.extend(((-.012, 0), (.012, 0), (.012, .55), (-.012, .55)))
        colors.extend([Vec4(seed, 1, 1, 1)] * 4)
        triangles.extend(((i, i+1, i+2), (i, i+2, i+3)))
    _rain = Entity(parent=w.world_root, name='rain', model=Mesh(vertices=vertices, uvs=uvs,
                   colors=colors, triangles=triangles, static=True), shader=rain_shader,
                   collider=None, double_sided=True, enabled=False)
    _rain.set_transparency(True)
    _rain.set_depth_write(False)
    _rain.node().set_bounds(OmniBoundingVolume())
    _rain.node().set_final(True)


def render(daylight, shadow=False):
    if _rain is None:
        return
    from ursina import camera
    import world.world as w
    from world import planets
    visible = not shadow and w.current_mode == 'game' and planets.BODIES[planets.active()][4]
    _rain.enabled = visible and rain_amount > .01
    _rain.set_shader_input('rain_clock', clock)
    _rain.set_shader_input('rain_origin', camera.world_position)
    _rain.set_shader_input('rain_right', camera.right)
    _rain.set_shader_input('rain_amount', rain_amount if visible else 0.)
    _rain.set_shader_input('rain_light', .18 + .6 * daylight + flash * .2)


def atmosphere(daylight, shadow=False):
    """Use one fog color for terrain and sky; enclosed caves stay dark."""
    from world import planets
    if shadow or not planets.BODIES[planets.active()][4]:
        return (0., (0., 0., 0.), 0., 0.)
    # A roof above the observer does not remove fog from the landscape.
    # Enclosed spaces stay dark through the surface's own skylight below.
    fog = fog_density
    rgb = tuple(n + (d-n) * daylight for n, d in zip((.035, .045, .07), (.49, .56, .63)))
    return (fog, rgb, cloud_cover, flash)
