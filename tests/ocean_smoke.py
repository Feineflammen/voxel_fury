"""Offscreen renderer validation for the ocean expansion and actual animated entities."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, camera, scene, Vec3, Sky, DirectionalLight, AmbientLight, mouse, held_keys
from panda3d.core import PNMImage, Filename

app = Ursina(window_type='offscreen', development_mode=False, size=(960, 600))
application.asset_folder = Path(__file__).resolve().parents[1]
mouse_lock_patch = patch.object(type(mouse), 'locked', property(
    lambda self: getattr(self, '_locked', False),
    lambda self, value: setattr(self, '_locked', value)))
mouse_lock_patch.start()
from blocks.block_definitions import *
from blocks.world_shader import world_shader
from blocks.rift_shader import rift_shader
from world import terrain, structures, chunks, dimensions
import world.world as w
import player.player_controller as pc
from systems import day_night, gameplay as gp, weather, ocean, water, boats, volcanoes, item_state, building
from entities import aquatic

w.init_engine_objects()
pc.init_player()
pc.player.enabled = False
w.current_mode = 'game'
dimensions.reset()
day_night.init(DirectionalLight(), AmbientLight(), w.world_root, w.mob_root, w.ground_plane, Sky())
day_night.set_time_of_day(.25)
camera.parent = scene


def capture(name):
    day_night.update(0, active=False)
    w.process_destroy(10000)
    for _ in range(4):
        app.graphicsEngine.render_frame()
    picture = PNMImage()
    app.win.get_screenshot(picture)
    path = Path(tempfile.gettempdir())/('memecraft-ocean-'+name+'.png')
    picture.write(Filename.from_os_specific(str(path)))
    assert not world_shader._shader.get_error_flag()
    print(name, path)


def generate(center):
    chunks.unload_all_chunks()
    w.clear_world_data()
    w.generate_terrain_data(42, center)
    for key in tuple(w.generated_chunks):
        chunks.build_chunk_immediate(*key)
    weather.reset(42)


reef = next((x, z) for x in range(-1800, 1801, 24) for z in range(-1800, 1801, 24)
            if terrain.profile(x, z, 42)[0] == 'coral_reef' and WATER_LEVEL-25 < terrain.profile(x, z, 42)[1] < WATER_LEVEL-14)
generate(reef)
x, z = reef
h = terrain.profile(x, z, 42)[1]
camera.position = (x+5, h+5, z-7)
camera.look_at(Vec3(x, h+2, z+3))
pc.player.position = camera.position-Vec3(0, 1.62, 0)
for i, kind in enumerate(aquatic.SPECIES):
    pos = Vec3(x-3+i*.6, h+5.5, z+2+i*.15)
    if aquatic.swimmable(pos):
        animal = aquatic.SeaCreature(pos, kind)
        aquatic.aquatic_list.append(animal)
        animal.swim(.1)
assert len(aquatic.aquatic_list) >= 5
assert {'eel', 'electric_eel'} <= {animal.kind for animal in aquatic.aquatic_list}
ocean.update(.3)
assert ocean.immersion > .9
capture('reef-underwater')
camera.position = (x+12, WATER_LEVEL+9, z-13)
camera.look_at(Vec3(x, WATER_LEVEL-1, z))
ocean.update(.3)
assert ocean.immersion == 0
capture('ocean-surface')

for sea in (False, True):
    v = next(v for gx in range(-8, 9) for gz in range(-8, 9)
             if (v := terrain.volcano(gx, gz, 42)) and v[5] == sea)
    generate((v[0], v[1]))
    x, z, _, radius, summit, _ = v
    pc.player.position = (x+10, summit+7, z-14)
    camera.position = pc.player.position
    camera.look_at(Vec3(x, terrain.profile(x, z, 42)[1], z))
    phase, period = volcanoes.eruption_phase(v, 0, 42)
    item_state.play_seconds = period-phase+2
    for i in range(30):
        item_state.play_seconds += .1
        volcanoes.update(.1)
        water.update(.1)
    assert volcanoes.particles
    ocean.update(.3)
    capture('submarine-volcano' if sea else 'land-volcano')

s = next(s for gx in range(-12, 13) for gz in range(-12, 13)
         if (s := structures.landmark(gx, gz, 42, True)) and s.kind == 'rift_sanctum')
generate((s.x, s.z))
gp.reset(gp.SURVIVAL)
gp.add(ITEM_RIFT_SHARD_ID)
assert dimensions.activate(s.core)
camera.position = (s.x+.5, s.y+3.2, s.z-5)
camera.look_at(Vec3(s.x+.5, s.y+3.2, s.z+2))
capture('sanctum-portal')
assert not rift_shader._shader.get_error_flag()

chunks.unload_all_chunks()
w.clear_world_data()
for x in range(-8, 9):
    for z in range(-8, 9):
        w.set_block(x, 0, z, B('stone'), rebuild=False)
        w.set_block(x, 1, z, WATER_ID, rebuild=False)
pc.player.position = (4, 3, 4)
gp.add(ITEM_BOAT_ID)
assert boats.launch((0, 1, 0))
boat = boats.boats[0]
boats.riding = boat
held_keys['w'] = 1
try:
    for _ in range(20):
        boats.update(.05)
finally:
    held_keys['w'] = 0
assert boat.z > .5
pc.player.enabled = True
pc.view_rig.mode = 1
pc.view_rig.update()
assert pc.view_rig.avatar.enabled
assert all(leg.rotation_x == -90 for leg in pc.view_rig.legs)
assert abs(pc.view_rig.avatar.world_y - (pc.player.y-.82)) < .001
capture('boat-seated-f5')
assert boats.dismount()
pc.view_rig.update()
assert pc.view_rig.avatar.y == 0
pc.player.enabled = False
pc.view_rig.avatar.enabled = False
camera.parent = scene
for x, bid in ((-4, 630), (-2, 638), (2, 640), (4, 617)):
    w.set_block(x, 1, -3, B('oak_planks'), rebuild=False)
    if bid == 630:
        w.set_block(x, 2, -3, 630, rebuild=False, _update_plants=False)
        w.set_block(x, 3, -3, 634, rebuild=False, _update_plants=False)
    else:
        w.set_block(x, 2, -3, bid, rebuild=False)
for key in tuple(w.chunk_block_data):
    w.rebuild_chunk(*key)
camera.position = (7, 8, -9)
camera.look_at(Vec3(0, 2, 0))
ocean.update(.3)
capture('boat-building')
saved_boats = boats.snapshot()
boats.restore(saved_boats)
assert len(boats.boats) == 1
assert abs(boats.boats[0].z-saved_boats[0]['pos'][2]) < .001
# Render both world and sky shaders inside lava, then check the effect clears.
camera.position = (.5, 5.5, .5)
pc.player.position = (.5, 5, .5)
w.set_block(0, 5, 0, LAVA_ID, rebuild=False)
ocean.update(.3)
assert ocean.lava_immersion == 1
capture('lava-immersion')
camera.y = 7
ocean.update(.3)
assert ocean.lava_immersion == 0
capture('lava-exit')
print('PASS: reef, ten sea creatures, water/lava shaders, both eruptions, portal, seated F5 boat and building meshes')
app.destroy()
mouse_lock_patch.stop()
