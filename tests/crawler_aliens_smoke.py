"""Render the crawler, planetary goat silhouettes and compact cockpit."""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, Entity, Sky, camera, scene, DirectionalLight, AmbientLight, Vec3, mouse, held_keys
from panda3d.core import PNMImage, Filename
app = Ursina(window_type='offscreen', development_mode=False, size=(1200, 750))
application.asset_folder = Path(__file__).resolve().parents[1]
camera.ui_lens.set_film_size(32, 20)
patch.object(type(mouse), 'locked', property(lambda s: False, lambda s, v: None)).start()
import world.world as w
import player.player_controller as pc
from systems import vehicles, day_night
from entities import aliens
from world import dimensions
from blocks.block_definitions import B, VEHICLE_ITEM_IDS
w.init_engine_objects()
pc.init_player()
pc.player.enabled = False
w.current_mode, w.current_seed = 'game', 42
camera.parent = scene
day_night.init(DirectionalLight(rotation=(45, -45, 0)), AmbientLight(), w.world_root, w.mob_root, w.ground_plane, Sky())
day_night.set_time_of_day(.25)


def capture(name):
    day_night.apply()
    for _ in range(3):
        app.graphicsEngine.render_frame()
    image = PNMImage()
    app.win.get_screenshot(image)
    path = Path(tempfile.gettempdir())/('memecraft-'+name+'.png')
    image.write(Filename.from_os_specific(str(path)))
    print(name, path, flush=True)


for x in range(-12, 13):
    for z in range(-12, 30):
        w.world[x, 0, z] = B('stone')
        if z >= 6:
            for y in range(1, 4):
                w.world[x, y, z] = B('stone')
w.rebuild_chunk_block_index()
for key in tuple(w.chunk_block_data):
    w.rebuild_chunk(*key)
v = vehicles.Vehicle('rockcrawler', Vec3(.5, 1, .5), fuel=120, engine=True)
vehicles.build(v)
vehicles.vehicles.append(v)
vehicles.riding = v
held_keys['w'] = 1
tilted = False
for _ in range(240):
    vehicles.update(1/60)
    if abs(v.rotation.x) > 15 and not tilted:
        tilted = True
        camera.position = (9, 7, -6)
        camera.look_at(v.node.position+Vec3(0, 1, 0))
        capture('rockcrawler-climbing')
held_keys['w'] = 0
assert tilted and v.position.y == 4 and v.position.z > 8, v.position
assert len(v.crawler_wheels) == 4
assert vehicles.snapshot()[0]['kind'] == 'rockcrawler'
camera.position = (7, 7, 1)
camera.look_at(v.node.position+Vec3(0, 1, 0))
capture('rockcrawler-compact-cockpit')
vehicles.clear()
w.process_destroy(10000)
for i, body in enumerate(aliens.SPECIES):
    for variant in range(2):
        goat = aliens.GoatAlien(Vec3(-4+i*4, 1, -2+variant*3), body, variant, yaw=150)
        aliens.aliens.append(goat)
camera.position = (10, 8, -15)
camera.look_at(Vec3(0, 1, 0))
capture('planet-goat-species')
for goat in aliens.aliens:
    goat.tick(.1)
assert len({goat.kind for goat in aliens.aliens}) == 3
from world import save_load as sl
snapshot = sl.dimension_snapshot(pc.player)
assert len(snapshot['aliens']) == 6
aliens.clear()
dimensions.active = 'frost'
aliens.restore(snapshot['aliens'])
assert len(aliens.aliens) == 2 and all(g.body_name == 'frost' for g in aliens.aliens)
print('PASS: actual three-block climbing, terrain tilt, four wheels, compact HUD, three goat species and planet-filtered restore')
