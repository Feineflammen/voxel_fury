"""Render real blocks and verify darkness, flashlight, sky counts and fades."""
from pathlib import Path
import sys
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ursina import Ursina, application, camera, scene, DirectionalLight, AmbientLight, Sky, Vec3
from panda3d.core import PNMImage, Filename
from blocks.block_definitions import B

app = Ursina(window_type='offscreen', development_mode=False, size=(960, 600))
application.asset_folder = Path(__file__).resolve().parents[1]
import world.world as w
from systems import day_night, lighting, sky_weather
from blocks.world_shader import world_shader

w.init_engine_objects()
w.current_mode = 'game'
sky = Sky()
day_night.init(DirectionalLight(), AmbientLight(), w.world_root, w.mob_root, w.ground_plane, sky)
camera.parent = scene
camera.position = Vec3(.5, 2.5, -3)
camera.rotation = (0, 0, 0)
for x in range(-6, 7):
    for y in range(1, 6):
        w.set_block(x, y, 5, B('stone'), rebuild=False)
for ck in tuple(w.chunk_block_data):
    w.rebuild_chunk(*ck)


def capture(name, rain_enabled=None):
    day_night.apply()
    if rain_enabled is not None:
        from systems import weather
        weather._rain.enabled = rain_enabled
    for _ in range(4):
        app.graphicsEngine.render_frame()
    picture = PNMImage()
    app.win.get_screenshot(picture)
    target = Path(tempfile.gettempdir()) / f'memecraft-{name}.png'
    picture.write(Filename.from_os_specific(str(target)))
    brightness = sum(sum(picture.get_xel(x, y)) / 3
                     for x in range(450, 510) for y in range(270, 330)) / 3600
    print(f'{name}: brightness={brightness:.4f}, preview={target}')
    assert not world_shader._shader.get_error_flag()
    return brightness


day_night.set_time_of_day(.25)
day = capture('day-blocks')
day_night.set_time_of_day(.75)
night = capture('night-blocks')
assert night < day * .25, (day, night)
lighting.toggle()
lit_night = capture('night-flashlight')
assert lit_night > night * 3, (night, lit_night)
lighting.toggle()
day_night.set_time_of_day(.25)
for x in range(-6, 7):
    for z in range(-5, 7):
        w.set_block(x, 7, z, B('stone'), rebuild=False)
for ck in tuple(w.chunk_block_data):
    w.rebuild_chunk(*ck)
cave = capture('day-cave')
assert day * .2 < cave < day * .5, (day, cave)
lighting.toggle()
lit_cave = capture('cave-flashlight')
assert lit_cave > cave * 1.8, (cave, lit_cave)
lighting.toggle()

for x in range(-6, 7):
    for z in range(-5, 7):
        w.set_block(x, 7, z, B('leaves'), rebuild=False)
for ck in tuple(w.chunk_block_data):
    w.rebuild_chunk(*ck)
canopy = capture('day-leaf-canopy')
assert canopy > cave * 1.25, (canopy, cave)

assert len(sky_weather.suns) == 5 and len(sky_weather.moons) == 42
camera.position = (0, 25, 0)
camera.look_at(camera.world_position + sky_weather.direction(15, 24))
for phase, name in ((.25, 'five-suns'), (.48, 'sunset'), (.75, 'moons-stars-clouds'), (.98, 'sunrise')):
    day_night.set_time_of_day(phase)
    day_night.update(0, active=False)
    capture(name)
    if phase == .25:
        assert all(s.enabled for s in sky_weather.suns)
        assert sum(bool(m.enabled) for m in sky_weather.moons) == 1
        assert sky_weather.moons[0].alpha < .15
    if phase == .75:
        assert all(m.enabled for m in sky_weather.moons)
        assert sky_weather._stars.enabled and all(c.enabled for c in sky_weather.clouds)
print('PASS: rendered day/night/cave darkness, real flashlight lighting, 5 suns, 42 moons, faint daytime moon, stars, clouds and twilight')
if '--weather' in sys.argv:
    from unittest.mock import patch
    from types import SimpleNamespace
    from systems import weather, gameplay as gp
    from world import dimensions
    from blocks.rain_shader import rain_shader
    w.clear_world_data()
    dimensions.reset()
    weather.reset(42)
    day_night.set_time_of_day(.25)
    camera.position = (.5, 3, -5)
    camera.rotation = (0, 0, 0)
    for x in range(-25, 26):
        for z in range(-25, 36):
            w.set_block(x, 0, z, B('grass'), rebuild=False)
    for x in range(-15, 16):
        for y in range(1, 9):
            w.set_block(x, y, 24, B('black_concrete'), rebuild=False)
    for ck in tuple(w.chunk_block_data):
        w.rebuild_chunk(*ck)
    w.process_destroy(10000)
    day_night.update(0, active=False)
    clear = capture('weather-clear')
    weather.set_weather('rain', instant=True)
    day_night.update(0, active=False)
    capture('weather-rain')
    assert weather._rain.enabled
    assert not rain_shader._shader.get_error_flag()
    weather.clock += .1
    capture('weather-rain-moving')
    first, second = PNMImage(), PNMImage()
    first.read(Filename.from_os_specific(str(Path(tempfile.gettempdir()) / 'memecraft-weather-rain.png')))
    second.read(Filename.from_os_specific(str(Path(tempfile.gettempdir()) / 'memecraft-weather-rain-moving.png')))
    changed = sum((first.get_xel(x, y) - second.get_xel(x, y)).length() > .01
                  for x in range(150, 810, 2) for y in range(50, 550, 2))
    assert changed > 25, changed
    weather.set_weather('fog', instant=True)
    weather.fog_density = .012
    day_night.update(0, active=False)
    light_fog = capture('weather-light-fog')
    weather.fog_density = .09
    day_night.update(0, active=False)
    dense_fog = capture('weather-dense-fog')
    assert dense_fog > light_fog + .08, (light_fog, dense_fog)
    weather.set_weather('storm', instant=True)
    day_night.update(0, active=False)
    storm = capture('weather-storm')
    dummy = SimpleNamespace(x=.5, y=1, z=-5, height=1.8)
    import player.player_controller as pc
    with patch.object(pc, 'player', dummy), patch.object(gp, 'game_mode', gp.SURVIVAL), patch.object(gp, 'health', 20):
        assert weather.strike_at((.5, 1, -5))
        assert gp.health == 12
        flash = capture('weather-lightning')
        assert flash > storm + .03, (storm, flash)
        for x in range(-25, 26):
            for z in range(-25, 36):
                w.set_block(x, 8, z, B('stone'), rebuild=False)
        weather.flash = 0
        for ck in tuple(w.chunk_block_data):
            w.rebuild_chunk(*ck)
        w.process_destroy(10000)
        gp.health = 20
        assert weather.strike_at((.5, 9, -5))
        assert gp.health == 20
        weather.flash = 0
        day_night.update(0, active=False)
        capture('weather-shelter')
        dry = capture('weather-shelter-dry', rain_enabled=False)
        # Every rain segment lies below this roof: shader discards all of them.
        wet = capture('weather-shelter-rain', rain_enabled=True)
        assert abs(wet-dry) < .001, (dry, wet)
    print('PASS: visible moving rain, variable rendered fog, storm flash, player damage and protection beneath roofs')
app.destroy()
