"""Offscreen checks for settings, wardrobe and the paused flight picker."""
import sys
import tempfile
import json
import time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, mouse, Vec3, camera
from panda3d.core import PNMImage, Filename
app = Ursina(window_type='offscreen', development_mode=False, size=(960, 600))
application.asset_folder = Path(__file__).resolve().parents[1]
patch.object(type(mouse), 'locked', property(lambda s: False, lambda s, v: None)).start()
import world.world as w
import player.player_controller as pc
from ui import render_settings as settings, localization as loc, flight_menu
from systems import vehicles, music, lighting, ocean
from world import chunks, planets
w.init_engine_objects()
pc.init_player()
w.current_mode = 'game'
pc.player.enabled = True
loc.current_language = 'de'
# Offscreen windows do not receive the resize event that configures the UI lens.
camera.ui_lens.set_film_size(20*960/600, 20)


def capture(name):
    app.taskMgr.step()
    for _ in range(3):
        app.graphicsEngine.render_frame()
    picture = PNMImage()
    app.win.get_screenshot(picture)
    path = Path(tempfile.gettempdir())/('memecraft-'+name+'-checked.png')
    picture.write(Filename.from_os_specific(str(path)))
    print(name, path, flush=True)


with tempfile.TemporaryDirectory() as directory, patch.object(loc, 'SETTINGS_PATH', str(Path(directory)/'settings.json')):
    original_distance = chunks.render_distance
    settings.open()
    assert not pc.player.enabled
    settings.toggle_music()
    assert not music.enabled
    settings.change(1)
    assert chunks.render_distance == original_distance+1
    data = json.loads(Path(loc.SETTINGS_PATH).read_text(encoding='utf-8'))
    assert data['music_enabled'] is False
    capture('settings')
    settings.change_language('en')
    assert loc.current_language == 'en' and not pc.player.enabled
    assert settings.music_button.text == 'Music: Off'
    assert json.loads(Path(loc.SETTINGS_PATH).read_text(encoding='utf-8'))['language'] == 'en'
    settings.change_language('de')
    settings.open_wardrobe()
    assert settings.wardrobe is not None
    capture('settings-wardrobe')
    settings.close_wardrobe()
    settings.close()
    assert pc.player.enabled
    music.enabled = True
    settings.load()
    assert music.enabled is False
    settings.open()
    assert settings.music_button.text == loc.t('music_off')
    settings.close()

v = vehicles.Vehicle('rocket', Vec3(.5, 10001, .5), ground=1, fuel=500)
vehicles.vehicles.append(v)
vehicles.riding = v
flight_menu.open()
assert flight_menu.overlay is not None and not pc.player.enabled
capture('planet-picker')
with patch.object(planets, 'travel', return_value=False):
    flight_menu.select('luna')
    assert flight_menu.overlay is not None
with patch.object(planets, 'travel', return_value=True):
    flight_menu.select('luna')
    assert flight_menu.overlay is None and pc.player.enabled
v.destination_prompted = True
v.velocity = Vec3(0, 500, 0)
w.streaming_active = True
start = time.perf_counter()
for _ in range(120):
    vehicles.update(1/60)
    camera.world_position = pc.player.position
    ocean.water_volume()
    lighting._update_local_lights()
print('120 high-altitude flight/volume updates:', round(time.perf_counter()-start, 3), 's', flush=True)
print('PASS: persistent music/render distance, in-world wardrobe, flight picker and high-altitude updates')

# Compare live cockpit labels in all supported languages.
v.throttle, v.engine, v.fuel, v.velocity = .75, True, 280, Vec3(0, 80, 0)
for language in loc.SUPPORTED_LANGUAGES:
    loc.current_language = language
    vehicles.update(0)
    assert vehicles._hud.gauges[0].label.text == loc.t('hud_thrust').upper()
    assert abs(vehicles._hud.gauges[0].needle.rotation_z-65) < .01
    capture('pixel-cockpit-'+language)

from ui.vehicle_icons import vehicle_pixels, vehicle_texture
from ursina import Entity, Text
vehicles._hud.enabled = False
assert len({vehicle_pixels(kind).tobytes() for kind in vehicles.SPECS}) == len(vehicles.SPECS)
gallery = Entity(parent=camera.ui, z=-3)
for i, kind in enumerate(vehicles.SPECS):
    x, y = -.64+(i%6)*.255, .15-(i//6)*.3
    from blocks.block_definitions import VEHICLE_ITEM_IDS
    icon = pc.make_item_visual(gallery, VEHICLE_ITEM_IDS[kind], position=(x, y, 0), scale=.45)
    assert icon.children[0].texture is vehicle_texture(kind)
    Text(parent=gallery, text=kind, origin=(0, 0), position=(x, y-.13), scale=.7)
capture('vehicle-inventory-icons')
