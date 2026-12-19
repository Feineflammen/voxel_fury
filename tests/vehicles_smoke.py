"""Render models, decoded soundtrack, above-water fog and planetary round trips."""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, Entity, Sky, camera, scene, DirectionalLight, AmbientLight, Vec3, mouse, held_keys
from panda3d.core import PNMImage, Filename
app = Ursina(window_type='offscreen', development_mode=False, size=(960, 600))
application.asset_folder = Path(__file__).resolve().parents[1]
patch.object(type(mouse), 'locked', property(lambda s: False, lambda s, v: None)).start()
from blocks.block_definitions import B, VEHICLE_ITEM_IDS
from blocks.world_shader import world_shader
from systems import vehicles, music, power, day_night, gameplay as gp, water, ocean
from systems.vehicle_textures import hull_texture, vehicle_material
from world import planets, dimensions, chunks
import world.world as w
import player.player_controller as pc
w.init_engine_objects()
pc.init_player()
pc.player.enabled = False
w.current_mode = 'game'
w.current_seed = 42
w.current_world_name = None
dimensions.reset()
day_night.init(DirectionalLight(), AmbientLight(), w.world_root, w.mob_root, w.ground_plane, Sky())
day_night.set_time_of_day(.25)
camera.parent = scene


def capture(name):
    day_night.apply()
    w.process_destroy(10000)
    for _ in range(4):
        app.graphicsEngine.render_frame()
    assert not world_shader._shader.get_error_flag()
    picture = PNMImage()
    app.win.get_screenshot(picture)
    path = Path(tempfile.gettempdir())/('memecraft-'+name+'.png')
    picture.write(Filename.from_os_specific(str(path)))
    print(name, path, flush=True)
    return picture


for i, kind in enumerate(vehicles.SPECS):
    v = vehicles.Vehicle(kind, Vec3((i%4)*11, 1, (i//4)*10), fuel=vehicles.SPECS[kind][3])
    vehicles.build(v)
    vehicles.vehicles.append(v)
    textures = [part.texture for part in v.node.children if part.model is not None]
    assert hull_texture(kind) in textures, kind
    assert all(tuple(texture.size) == (16, 16) and not texture.filtering for texture in textures), kind
    if kind in ('airplane', 'jet', 'rocket'):
        assert vehicle_material('wing') in textures, kind
camera.position = (46, 35, -39)
camera.look_at(Vec3(17, 1, 10))
capture('vehicle-fleet')

# Exercise the actual driving and flight integration, not just the models.
for x in range(-6, 7):
    for z in range(-6, 45):
        w.world[x, 0, z] = B('stone')
        if z >= 4:
            w.world[x, 1, z] = B('stone')
car = vehicles.vehicles[0]
vehicles.riding = car
car.engine = True
held_keys['w'] = 1
for _ in range(120):
    vehicles.update(1/60)
held_keys['w'] = 0
assert car.position.z > 8, car.position
assert car.position.y == 2, car.position
assert car.fuel < car.capacity
pc.player.enabled = True
pc.view_rig.update()
assert camera.position.z <= -9
assert vehicles.input('z')
assert vehicles.riding is None
assert not pc.player.collides_at(*pc.player.position)
assert pc.player.gravity > 0 and pc.player.speed > 0
assert camera.position == Vec3(0)
pc.player.enabled = False
camera.parent = scene
print('full-block step and actual Z exit restore walking and camera', flush=True)
rocket = vehicles.vehicles[7]
rocket.position = Vec3(.5, 1, .5)
rocket.node.position = rocket.position
rocket.ground = 1
vehicles.riding = rocket
vehicles.input('space')
held_keys['left alt'] = 1
for _ in range(600):
    vehicles.update(1/60)
held_keys['left alt'] = 0
assert rocket.position.y > 500, rocket.position
assert rocket.fuel < 1000
pc.player.enabled = True
pc.view_rig.update()
assert camera.position.z <= -9
pc.player.enabled = False
vehicles.riding = None
camera.parent = scene
print('actual car driving and staged rocket ascent passed', flush=True)

# Exercise real audio decoding with Unicode file names, at zero volume.
with patch.object(music, 'context', return_value='flight'):
    music.update(.01)
    assert music._audio is not None and music._audio.clip is not None
    print('flight music decoded', music._audio.length, flush=True)
music.stop()

# A staged rocket travels to a separately generated moon and returns with edits.
rocket = vehicles.vehicles[7]
assert rocket.kind == 'rocket'
rocket.position = Vec3(.5, 401, .5)
rocket.ground = 1
rocket.fuel = 800
vehicles.riding = rocket
w.player_changes[(30, 100, 30)] = B('gold_block')
assert planets.travel(rocket, 'luna')
assert dimensions.active == 'luna'
assert vehicles.riding.kind == 'rocket'
assert vehicles.riding.fuel == 700
assert planets.active() == 'luna'
assert (30, 100, 30) not in w.player_changes
w.set_block(3, 100, 3, B('iron_block'), rebuild=False)
from world import save_load as sl
with tempfile.TemporaryDirectory() as directory, patch.object(sl, 'WORLDS_DIR', directory):
    sl.save_world_to('moontrip', pc.player)
    vehicles.riding.fuel = 1
    assert sl.load_world_from('moontrip', pc.player)
    assert dimensions.active == 'luna'
    assert vehicles.riding is not None and vehicles.riding.fuel == 700
    assert w.player_changes[(3, 100, 3)] == B('iron_block')
camera.position = (20, 105, -20)
camera.look_at(Vec3(0, 80, 0))
capture('moon-terrain')
assert planets.travel(vehicles.riding, 'overworld')
assert vehicles.riding.fuel == 600
assert w.player_changes[(30, 100, 30)] == B('gold_block')
assert dimensions.states['luna']['changes']

w.clear_world_data()
chunks.unload_all_chunks()
dimensions.reset()
# Both images use the same dry observer looking through a real pool.
for x in range(-8, 9):
    for z in range(-8, 9):
        w.world[x, 0, z] = B('sand')
        for y in range(1, 8):
            w.world[x, y, z] = B('water')
            water._track_water_cell((x, y, z))
w.rebuild_chunk_block_index()
for cx in (-1, 0):
    for cz in (-1, 0):
        w.rebuild_chunk(cx, cz)
camera.position = (0, 17, -17)
camera.look_at(Vec3(0, 0, 0))
ocean.immersion = 0
fog = capture('pool-fog-from-above')
# Keep the exact geometry; remove only the water occupancy texture.
texture, origin = ocean.water_volume()
texture.set_ram_image(bytes(ocean.VOLUME_SIZE**3))
plain = capture('pool-without-volume-fog')
difference = sum(abs(fog.get_xel(x, y)[c]-plain.get_xel(x, y)[c])
                 for x in range(300, 660, 4) for y in range(200, 500, 4) for c in range(3))
assert difference > 5, difference
print('PASS: twelve vehicles, real driving/ascent, decoded kebab music, moon save/reload and return, water fog from a dry camera', difference)
