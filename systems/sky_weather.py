"""Five suns, forty-two moons, stars and clouds responding to weather."""
import math
import random
from ursina import Entity, Mesh, Vec3, camera, color
from ursina.shaders import unlit_shader
from blocks.sky_shader import moon_shader

SUN_COUNT, MOON_COUNT = 5, 42
_root = None
suns, moons, clouds = [], [], []
_stars = None
_clock = 0.0
_eclipse_disk = None
_corona = None


def direction(azimuth, elevation, radius=300):
    a, e = math.radians(azimuth), math.radians(elevation)
    return Vec3(math.cos(a) * math.cos(e), math.sin(e), math.sin(a) * math.cos(e)) * radius


def init():
    global _root, _stars, _eclipse_disk, _corona
    if _root is not None:
        return
    _root = Entity(name='celestial_sky')
    rng = random.Random(42)
    for i in range(SUN_COUNT):
        sun = Entity(parent=_root, model='circle', shader=unlit_shader,
                     position=direction(i * 72 + 15, 24 + (i % 3) * 19),
                     scale=14 + i % 2 * 3, color=color.rgb32(255, 225 + i * 4, 145 + i * 14),
                     billboard=True, double_sided=True, collider=None)
        suns.append(sun)
    _corona = Entity(parent=_root, model='circle', shader=unlit_shader,
                     scale=17, color=color.rgb32(255, 196, 96), billboard=True,
                     double_sided=True, collider=None, enabled=False)
    _eclipse_disk = Entity(parent=_root, model='circle', shader=unlit_shader,
                           scale=14.4, color=color.rgb32(3, 4, 9), billboard=True,
                           double_sided=True, collider=None, enabled=False)
    for i in range(MOON_COUNT):
        moon = Entity(parent=_root, model='circle', shader=moon_shader,
                      position=direction((i * 137.508) % 360, 12 + (i * 19 % 66)),
                      scale=11 if i == 0 else rng.uniform(2.5, 6.2),
                      billboard=True, double_sided=True, collider=None)
        moons.append(moon)
    vertices, triangles = [], []
    for _ in range(360):
        p = direction(rng.uniform(0, 360), rng.uniform(5, 88), 320)
        right = p.cross(Vec3(0, 1, 0)).normalized() * rng.uniform(.14, .45)
        up = right.normalized().cross(p.normalized()) * right.length()
        i = len(vertices)
        vertices.extend((p-right-up, p+right-up, p+right+up, p-right+up))
        triangles.extend(((i, i+1, i+2), (i, i+2, i+3)))
    _stars = Entity(parent=_root, model=Mesh(vertices=vertices, triangles=triangles),
                    shader=unlit_shader, double_sided=True, collider=None)
    for i in range(18):
        cloud = Entity(parent=_root, position=direction(i * 137.5, 20 + i % 4 * 10, 220))
        for j in range(3):
            Entity(parent=cloud, model='cube', scale=(18 + j * 5, 3 + j % 2 * 2, 11),
                   position=(j * 11, j % 2 * 2, 0), shader=unlit_shader, collider=None)
        clouds.append(cloud)


def update(dt, daylight, shadow=False):
    global _clock
    if _root is None:
        return
    _clock += max(0, dt)
    _root.position = camera.world_position
    from systems import ocean
    _root.enabled = not shadow and ocean.immersion < .1
    from systems import weather
    from world import planets
    airless = not planets.BODIES[planets.active()][4]
    for cloud in clouds:
        cloud.enabled = not airless
    haze = (1 - weather.cloud_cover * .94) * math.exp(-weather.fog_density * 90)
    from systems import day_night
    eclipse = day_night.eclipse_strength()
    for index, sun in enumerate(suns):
        sun.enabled = daylight > 0.08 or (index == 0 and eclipse > 0)
        sun.alpha = (day_night.daylight_at(day_night.get_time_of_day()) if index == 0 else daylight) * haze
    _eclipse_disk.enabled = _corona.enabled = eclipse > 0
    if eclipse > 0:
        progress = (day_night.get_time_of_day() - .20) / .10
        _eclipse_disk.position = suns[0].position * .98 + camera.right * ((progress-.5)*42)
        _eclipse_disk.alpha = haze
        _corona.position = suns[0].position * .99
        _corona.alpha = eclipse**12 * haze
    for i, moon in enumerate(moons):
        moon.enabled = i == 0 or daylight < .95
        moon.color = color.rgba32(211, 222, 249, int((255 * (1 - daylight) + (24 if i == 0 else 0) * daylight) * haze))
    _stars.enabled = airless or daylight < .95
    _stars.color = color.rgba32(220, 232, 255, int(255 * (1 if airless else 1 - daylight) * haze))
    for i, cloud in enumerate(clouds):
        cloud.rotation_y = _clock * .15
        cloud.x += math.sin(_clock * .03 + i) * dt * .4
        cloud.scale = (1 + weather.cloud_cover * 1.4, 1 + weather.cloud_cover * .5, 1 + weather.cloud_cover * 1.4)
        value = int((48 + daylight * 194) * (1 - weather.cloud_cover * .63) + weather.flash * 90)
        for part in cloud.children:
            part.color = color.rgb32(value, value, min(255, value + 12))
