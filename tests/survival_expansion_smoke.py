"""Real models, goat targeting/loot, natural herds, damage overlay and flight kit."""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, mouse, camera, scene, Vec3, DirectionalLight, AmbientLight, Sky, held_keys
from panda3d.core import PNMImage, Filename
app = Ursina(window_type='offscreen', development_mode=False, size=(1200, 750))
application.asset_folder = Path(__file__).resolve().parents[1]
camera.ui_lens.set_film_size(32, 20)
patch.object(type(mouse), 'locked', property(lambda s: False, lambda s, v: None)).start()
from blocks.block_definitions import *
from systems import gameplay as gp, airgear, day_night, vehicles
from entities import aliens, sheep
from ui import damage_feedback
from world import dimensions, save_load as sl
import world.world as w
import player.player_controller as pc
w.init_engine_objects()
pc.init_player()
w.current_mode, w.current_seed, w.current_world_name = 'game', 42, None
gp.reset(gp.SURVIVAL, {ITEM_PARACHUTE_ID: 1, ITEM_SKYDIVE_SUIT_ID: 1})
pc.player.enabled = False
day_night.init(DirectionalLight(rotation=(45, -45, 0)), AmbientLight(), w.world_root, w.mob_root, w.ground_plane, Sky())
day_night.set_time_of_day(.25)
camera.parent = scene
for x in range(-35, 36):
    for z in range(-35, 36):
        w.world[x, 0, z] = B('grass')
w.rebuild_solid_column_tops()
w.rebuild_chunk_block_index()
for key in tuple(w.chunk_block_data):
    w.rebuild_chunk(*key)


def capture(name):
    day_night.apply()
    for _ in range(3):
        app.graphicsEngine.render_frame()
    picture = PNMImage()
    app.win.get_screenshot(picture)
    path = Path(tempfile.gettempdir())/('memecraft-'+name+'.png')
    picture.write(Filename.from_os_specific(str(path)))
    print(name, path, flush=True)


dimensions.active = 'frost'
g = aliens.GoatAlien(Vec3(.5, 1, .5), 'frost')
g.walking = False
aliens.aliens.append(g)
pc.player.position = Vec3(.5, 5, .5)
pc.player.vertical_velocity, pc.player.fall_peak_y, pc.player.gravity = 0, 5, 1
pc.player.grounded = False
with patch.object(pc.time, 'dt', .02):
    for _ in range(80):
        pc.player.update()
assert aliens.standing_on(g, pc.player), pc.player.position
health = gp.health
with patch.object(aliens, 'spawn'):
    aliens.update(1.)
assert gp.health == health-1
damage_feedback.update(.01)
assert damage_feedback.overlay.enabled and 0 < damage_feedback.overlay.color.a < .5
camera.position = (5, 6, -8)
camera.look_at(g.position+Vec3(0, 1, 0))
capture('frost-goat-damage-flash')
damage_feedback.update(.5)
assert not damage_feedback.overlay.enabled

pc.player.position = Vec3(.5, 1, -2)
camera.position = (.5, 2.1, -2)
camera.look_at(g.position+Vec3(0, .9, 0))
w.selected_block = B('grass')
for _ in range(4):
    aliens._attack_remaining = 0
    pc.try_remove()
assert g not in aliens.aliens and len(sheep.doner_list) == 1
assert sheep.doner_list[0].item_id == ITEM_FROST_DONER_ID
print('PASS: real landing on goat, exact frost damage, fading red overlay and actual left-click loot', flush=True)

gp.health = 20
dimensions.active = 'overworld'
pc.player.enabled = True
pc.player.position = Vec3(0, 30, 0)
pc.player.vertical_velocity, pc.player.fall_peak_y, pc.player.grounded = -40, 30, False
assert airgear.toggle_parachute()
pc.view_rig.avatar.enabled = True
airgear.update_visuals()
camera.position = (8, 34, -10)
camera.look_at(pc.player.position+Vec3(0, 2, 0))
capture('parachute-in-flight')
with patch.object(pc.time, 'dt', .02):
    for _ in range(400):
        pc.player.update()
        if pc.player.grounded:
            break
assert pc.player.grounded and gp.health == 20 and not airgear.deployed
pc.player.position = Vec3(0, 30, 0)
pc.player.grounded, pc.player.vertical_velocity = False, -40
assert airgear.use(ITEM_SKYDIVE_SUIT_ID)
with patch.object(pc.time, 'dt', .02):
    pc.player.update()
assert airgear.gliding and pc.player.z > 0
airgear.update_visuals()
capture('wingsuit-in-flight')

gp.add(ITEM_RUST_DONER_ID)
assert pc.finish_eating(ITEM_RUST_DONER_ID)
with tempfile.TemporaryDirectory() as folder, patch.object(sl, 'WORLDS_DIR', folder):
    sl.save_world_to('flight-kit', pc.player)
    airgear.reset()
    assert sl.load_world_from('flight-kit', pc.player)
    assert airgear.suit and gp.alien_effects['rust'] == 30
print('PASS: parachute safe landing, wingsuit gliding and saved flight kit/effects', flush=True)

dimensions.active = 'overworld'
w.clear_world_data()
pc.player.position = Vec3(0, 1, 0)
for x in range(-35, 36):
    for z in range(-35, 36):
        w.world[x, 0, z] = B('grass')
w.rebuild_solid_column_tops()
w.streaming_active = False
with patch.object(sheep, 'ground_height_at', return_value=1):
    sheep.update_natural_spawning(4.)
assert sheep.sheep_list
print('PASS: real natural sheep spawned without an egg')
