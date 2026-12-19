"""Render real neighbour lighting, powered devices and the command input UI."""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, camera, scene, Vec3, Sky, DirectionalLight, AmbientLight, mouse
from panda3d.core import PNMImage, Filename

app = Ursina(window_type='offscreen', development_mode=False, size=(960, 600))
application.asset_folder = Path(__file__).resolve().parents[1]
camera.ui_lens.set_film_size(camera._ui_size*.5*960/600, camera._ui_size*.5)
mouse_patch = patch.object(type(mouse), 'locked', property(
    lambda self: getattr(self, '_locked', False), lambda self, v: setattr(self, '_locked', v)))
mouse_patch.start()
from blocks.block_definitions import *
from blocks.world_shader import world_shader
from systems import day_night, gameplay as gp, power, lighting, commands, weather
from world import chunks, dimensions
from ui import chat, localization as loc, menu
import world.world as w
import player.player_controller as pc

w.init_engine_objects()
pc.init_player()
pc.player.enabled = False
w.current_mode = 'game'
dimensions.reset()
gp.reset(gp.SURVIVAL)
loc.current_language = 'de'
day_night.init(DirectionalLight(), AmbientLight(), w.world_root, w.mob_root, w.ground_plane, Sky())
day_night.set_time_of_day(.75)
camera.parent = scene
pc.player.position = (5, 1, -6)

for x in range(-8, 9):
    for z in range(-8, 9):
        w.set_block(x, 0, z, B('stone'), rebuild=False)
        w.set_block(x, 7, z, B('stone'), rebuild=False)
        if x in (-8, 8) or z == 8:
            for y in range(1, 7):
                w.set_block(x, y, z, B('stone'), rebuild=False)


def rebuild():
    for key in tuple(w.chunk_block_data):
        w.rebuild_chunk(*key)


def capture(name):
    day_night.update(0, active=False)
    w.process_destroy(10000)
    for _ in range(4):
        app.graphicsEngine.render_frame()
    assert not world_shader._shader.get_error_flag()
    picture = PNMImage()
    app.win.get_screenshot(picture)
    path = Path(tempfile.gettempdir())/f'memecraft-electric-{name}.png'
    picture.write(Filename.from_os_specific(str(path)))
    print(name, path)
    return picture


def floor_brightness(picture):
    # Excludes the lamp itself: this rectangle only contains nearby floor.
    samples = [sum(picture.get_xel(x, y))/3 for x in range(360, 700, 8)
               for y in range(290, 355, 8)]
    return sum(samples)/len(samples)


camera.position = (6, 4, -7)
camera.look_at(Vec3(0, 1, 1))
rebuild()
dark = capture('dark-room')
w.set_block(0, 2, 2, B('lantern'), rebuild=False)
rebuild()
warm = capture('lantern-room')
print('floor brightness:', floor_brightness(dark), floor_brightness(warm))
assert floor_brightness(warm) > floor_brightness(dark)+.012
w.set_block(0, 2, 2, B('sea_lantern'), rebuild=False)
rebuild()
cool = capture('sea-lantern-room')
assert floor_brightness(cool) > floor_brightness(dark)+.012

w.set_block(0, 2, 2, 0, rebuild=False)
w.set_block(-2, 1, 2, B('battery'), rebuild=False)
w.set_block(-1, 1, 2, B('cable'), rebuild=False)
w.set_block(0, 1, 2, B('power_switch'), rebuild=False)
w.set_block(1, 1, 2, B('electric_lamp'), rebuild=False)
w.set_block(2, 1, 2, B('charging_station'), rebuild=False)
power.states[-2, 1, 2]['energy'] = 1000
gp.add(ITEM_POWER_CELL_ID)
gp.add(ITEM_FLASHLIGHT_ID)
pc.player.position = (2.5, 1, .5)
power.update(5)
assert power.powered[1, 1, 2] == 1
assert power.portable_energy() == 30
rebuild()
capture('powered-circuit')
assert lighting.toggle()
power.update(1)
assert power.portable_energy() == 35.5
power.interact((0, 1, 2))
power.update(1)
assert power.powered[1, 1, 2] == 0
capture('circuit-off')

menu.create_game_ui()
pc.player.enabled = True
pc.player.cursor.enabled = False
chat.open_chat('/')
assert not pc.player.enabled
chat._activate()
chat.field.text = '/weather rain 120'
chat.input('enter')
assert weather.kind == 'rain'
chat.field.text = '/time set noon'
chat.input('enter')
assert day_night.get_time_of_day() == .25
chat.field.text = '/gamemode creative'
chat.input('enter')
assert not gp.survival()
chat.field.text = '/help'
chat.input('enter')
capture('command-chat')
chat.input('up arrow')
assert chat.field.text == '/help'
chat.input('escape')
assert not chat.is_open() and pc.player.enabled
pc.player.enabled = False
from world import save_load as sl
saved_energy = power.states[-2, 1, 2]['energy']
saved_portable = power.portable_energy()
with tempfile.TemporaryDirectory() as directory, patch.object(sl, 'WORLDS_DIR', directory):
    sl.save_world_to('power-roundtrip', pc.player)
    assert sl.load_world_from('power-roundtrip', pc.player)
    assert power.states[-2, 1, 2]['energy'] == saved_energy
    assert power.portable_energy() == saved_portable
    assert (-2, 1, 2) in power.nodes
print('PASS: surrounding blocks lit by lanterns, real electrical circuit, rechargeable flashlight and Enter commands')
app.destroy()
mouse_patch.stop()
