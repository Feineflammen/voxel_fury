"""Render streamed biomes, real snow geometry, bat wings and the eclipse."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, camera, scene, Vec3, Sky, DirectionalLight, AmbientLight, mouse
from panda3d.core import PNMImage, Filename

app = Ursina(window_type='offscreen', development_mode=False, size=(960, 600))
application.asset_folder = Path(__file__).resolve().parents[1]
camera.ui_lens.set_film_size(20 * 960 / 600, 20)
mouse_lock_patch = patch.object(type(mouse), 'locked', property(
    lambda self: getattr(self, '_locked', False),
    lambda self, value: setattr(self, '_locked', value)))
mouse_lock_patch.start()
from world import terrain, chunks, dimensions
import world.world as w
import player.player_controller as pc
from blocks.block_definitions import *
from blocks.world_shader import world_shader
from systems import day_night, sky_weather, gameplay as gp, weather
from entities import hostiles
from ui import render_settings, localization

w.init_engine_objects()
pc.init_player()
pc.player.enabled = False
w.current_mode = 'game'
w.terrain_generation = 2
dimensions.reset()
day_night.init(DirectionalLight(), AmbientLight(), w.world_root, w.mob_root, w.ground_plane, Sky())
camera.parent = scene


def capture(name):
    day_night.update(0, active=False)
    w.process_destroy(10000)
    for _ in range(4):
        app.graphicsEngine.render_frame()
    picture = PNMImage()
    app.win.get_screenshot(picture)
    path = Path(tempfile.gettempdir()) / ('memecraft-exploration-' + name + '.png')
    picture.write(Filename.from_os_specific(str(path)))
    assert not world_shader._shader.get_error_flag()
    print(name, path)


for biome, seed, center in (('mountains', 3, (0, 0)), ('doner', 42, (0, 0)), ('forest', 7, None)):
    chunks.unload_all_chunks()
    w.clear_world_data()
    if center is None:
        center = next((x, z) for x in range(-1536, 1537, 384) for z in range(-1536, 1537, 384)
                      if terrain.profile(x, z, seed)[0] == biome)
    w.generate_terrain_data(seed, center)
    chunks.set_render_distance(2)
    cx, cz = chunks.pos_to_chunk(*center)
    for key in chunks.get_chunks_in_range(cx, cz, 2):
        chunks.build_chunk_immediate(*key)
    x, z = center
    h = w.terrain_height(x, z, seed)
    camera.position = (x+16, h+15, z-18)
    camera.look_at(Vec3(x+2, h+2, z+2))
    weather.reset(seed)
    day_night.restore_day(next(day for day in range(10) if not day_night.eclipse_day(day, seed)))
    day_night.set_time_of_day(.25)
    capture(biome)
    if biome == 'mountains':
        snow_positions = [pos for pos, bid in w.world.items() if base_content(bid) in SNOW_LAYER_IDS]
        assert snow_positions
        pos = min(snow_positions, key=lambda pos: pos[0]**2+pos[2]**2)
        x, y, z = pos
        camera.position = (x+4, y+2, z-4)
        camera.look_at(Vec3(x+.5, y+.2, z+.5))
        capture('snow-layers')

# A real winged sheep and its collision-respecting flight, without waiting for a random spawn.
chunks.unload_all_chunks()
w.clear_world_data()
for x in range(-6, 7):
    for z in range(-6, 7):
        w.set_block(x, 0, z, B('grass'), rebuild=False)
for key in tuple(w.chunk_block_data):
    w.rebuild_chunk(*key)
bat = hostiles.HostileSheep(Vec3(.5, 2, .5), 'bat')
pc.player.position = Vec3(3, 2, 3)
bat.update_hostile(.1)
assert len(bat.wings) == 2 and any(abs(wing.rotation_z) > 0 for wing in bat.wings)
camera.position = (4, 4, -5)
camera.look_at(bat.position + Vec3(0, .7, 0))
capture('bat-sheep')
w.enqueue_destroy(bat)

day_night.restore_day(next(day for day in range(10000) if day_night.eclipse_day(day)))
day_night.set_time_of_day(.25)
camera.position = (0, 30, 0)
camera.look_at(camera.position + sky_weather.suns[0].position)
capture('solar-eclipse')
assert sky_weather._eclipse_disk.enabled and sky_weather._corona.enabled

with tempfile.TemporaryDirectory() as directory, patch.object(localization, 'SETTINGS_PATH', str(Path(directory)/'settings.json')):
    render_settings.open()
    render_settings.change(1)
    capture('render-settings')
    render_settings.close()

print('PASS: streamed biomes, snow meshes, bat animation, eclipse and settings UI')
app.destroy()
mouse_lock_patch.stop()
