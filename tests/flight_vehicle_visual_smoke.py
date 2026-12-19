"""Render panoramas, connected models, headlight cones and actual F5 equipment."""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, camera, scene, Vec3, mouse, DirectionalLight, AmbientLight, Sky
from panda3d.core import PNMImage, Filename
app = Ursina(window_type='offscreen', development_mode=False, size=(1200, 750))
camera.ui_lens.set_film_size(32, 20)
application.asset_folder = Path(__file__).resolve().parents[1]
patch.object(type(mouse), 'locked', property(lambda s: False, lambda s, v: None)).start()
from blocks.block_definitions import *
from blocks.world_shader import world_shader
from systems import vehicles, airgear, day_night, lighting, menu_background, gameplay as gp, ocean
from world import dimensions
import world.world as w
import player.player_controller as pc
w.init_engine_objects()
pc.init_player()
pc.player.enabled = False
day_night.init(DirectionalLight(), AmbientLight(), w.world_root, w.mob_root, w.ground_plane, Sky())


def capture(name):
    day_night.apply()
    w.process_destroy(100000)
    for _ in range(4):
        app.graphicsEngine.render_frame()
    assert not world_shader._shader.get_error_flag()
    picture = PNMImage()
    app.win.get_screenshot(picture)
    path = Path(tempfile.gettempdir())/('memecraft-'+name+'.png')
    picture.write(Filename.from_os_specific(str(path)))
    print(name, path, flush=True)
    return picture


w.current_mode = 'menu'
menu_background._rng.seed(42)
for body in ('overworld', 'luna', 'ares', 'frost'):
    menu_background.show(body, refresh=True)
    assert dimensions.active == body
    assert len(w.chunk_entities) >= 36 and len(w.world) > 45000
    assert not w.ground_plane.enabled
    capture('panorama-'+body)
menu_background.hide()
w.clear_world_data()
dimensions.active = 'overworld'
w.current_mode = 'game'
gp.reset(gp.CREATIVE)
for x in range(-20, 21):
    for z in range(-20, 31):
        w.world[x, 0, z] = B('stone')
for x in range(-12, 13):
    for y in range(1, 7):
        w.world[x, y, 13] = B('stone')
w.rebuild_solid_column_tops()
w.rebuild_chunk_block_index()
for key in tuple(w.chunk_block_data):
    w.rebuild_chunk(*key)
car = vehicles.Vehicle('car', Vec3(0, 1, 0))
vehicles.build(car)
vehicles.vehicles.append(car)
camera.parent = scene
camera.rotation = (0, 0, 0)
camera.position = (8, 7, -8)
camera.look_at(Vec3(0, 1, 9))
day_night.set_time_of_day(.78)
off = capture('headlights-off')
vehicles.riding = car
assert vehicles.input('v') and car.lights_on
vehicles.riding = None
assert len(lighting.vehicle_light_sources()) == 2
on = capture('headlights-cones')
delta = sum(on.get_xel(x, y).length()-off.get_xel(x, y).length()
            for x in range(0, 1200, 4) for y in range(0, 750, 4))
assert delta > 100, delta
car.node.rotation_y = 90
assert all(direction.x > .99 for _, direction in lighting.vehicle_light_sources())
print('PASS: lamps toggle, brighten forward terrain, and follow vehicle yaw', flush=True)
vehicles.clear()
day_night.set_time_of_day(.25)
for kind, x in (('tank', -3), ('rocket', 3)):
    v = vehicles.Vehicle(kind, Vec3(x, 1, 0))
    vehicles.build(v)
    vehicles.vehicles.append(v)
# Building another rocket must not steal any cached geometry from the first.
first_rocket = vehicles.vehicles[-1]
before = sum(child.model is not None and not child.model.is_empty() and child.model.get_parent() == child
             for child in first_rocket.node.children)
duplicate = vehicles.Vehicle('rocket', Vec3(7, 1, 0))
vehicles.build(duplicate)
vehicles.vehicles.append(duplicate)
assert before == sum(child.model is not None and not child.model.is_empty() and child.model.get_parent() == child
                     for child in first_rocket.node.children)
low, high = first_rocket.node.get_tight_bounds(first_rocket.node)
assert low.x < -1.2 and high.x > 1.2 and low.z < -1.2 and high.z > 1.2
camera.position = (10, 8, -13)
camera.rotation = (0, 0, 0)
camera.look_at(Vec3(0, 3, 0))
capture('tank-rocket-closed-models')
vehicles.clear()
pc.player.enabled = True
pc.player.position = Vec3(0, 8, 0)
pc.player.rotation_y = 35
pc.player.camera_pivot.rotation_x = 15
pc.player.grounded = False
airgear.suit = airgear.gliding = True
airgear.bank = 25
pc.view_rig.mode = 1
pc.view_rig.update()
assert pc.view_rig.avatar._equipment == 'wingsuit'
assert pc.view_rig.pose.rotation_x > 80 and camera.rotation_z == 25
capture('wingsuit-f5-bank')
pc.view_rig.mode = 2
pc.view_rig.update()
capture('wingsuit-f5-front')
airgear.use(ITEM_SPACE_SUIT_ID)
pc.player.position = Vec3(0, 1, 0)
pc.player.camera_pivot.rotation_x = 0
pc.view_rig.update()
assert pc.view_rig.avatar._equipment == 'space'
assert pc.view_rig.pose.rotation_x == 0 and camera.rotation_z == 0
capture('space-suit-f5')
pc.player.enabled = False
gp.game_mode, gp.health = gp.SURVIVAL, 20.
gp.inventory[ITEM_SPACE_SUIT_ID] = 1
dimensions.active = 'luna'
ocean.air = 0
ocean.update(2)
assert gp.health == 20 and ocean.air == ocean.AIR_SECONDS
airgear.use(ITEM_SPACE_SUIT_ID)
ocean.air = 0
ocean.update(2)
assert gp.health == 16
print('PASS: F5 suit geometry, prone pose, camera bank and equipped vacuum life support', flush=True)
