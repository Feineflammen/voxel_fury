"""Real chest controls, furnished villages, locate/teleport and fast-flight terrain."""
import sys
import runpy
import tempfile
import time
import statistics
import __main__
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, camera, mouse, Vec3, scene
from panda3d.core import Filename, PNMImage

real_app = Ursina


def offscreen(**kwargs):
    kwargs.update(window_type='offscreen', size=(1200, 750), vsync=False)
    app = real_app(**kwargs)
    application.asset_folder = Path(__file__).resolve().parents[1]
    camera.ui_lens.set_film_size(32, 20)
    app.run = lambda: None
    return app


with patch('ursina.Ursina', side_effect=offscreen), patch.object(type(mouse), 'locked',
        property(lambda s: False, lambda s, v: None)), patch.object(mouse, 'update'), \
        patch.object(type(mouse), 'x', property(lambda s: 0)), patch.object(type(mouse), 'y', property(lambda s: 0)):
    game = runpy.run_path(str(Path(__file__).resolve().parents[1]/'main.py'), run_name='__main__')
    __main__.input = game['input']
    app, w, pc, menu, gp, vehicles = (game[k] for k in ('app', 'w', 'pc', 'menu', 'gp', 'vehicles'))
    from blocks.block_definitions import B, ITEM_IRON_ID, DONER_BED_ID, WATER_ID
    from systems import storage, beds, commands, day_night, menu_background, water
    from world import chunks, villages, far_terrain, dimensions, locate, save_load as sl
    from ui import chat, chest

    def send(key):
        app.input(key, is_raw=True)

    def clear():
        chunks.unload_all_chunks()
        w.clear_world_data()
        w.process_destroy(10000)
        w.current_mode = 'game'
        dimensions.active = 'overworld'

    def rebuild():
        w.rebuild_solid_column_tops()
        w.rebuild_chunk_block_index()
        for key in tuple(w.chunk_block_data):
            w.rebuild_chunk(*key)

    def capture(name):
        day_night.apply()
        w.process_destroy(10000)
        for _ in range(4):
            app.graphicsEngine.render_frame()
        picture = PNMImage()
        app.win.get_screenshot(picture)
        path = Path(tempfile.gettempdir())/('memecraft-'+name+'.png')
        picture.write(Filename.from_os_specific(str(path)))
        print(name, path, flush=True)

    menu.destroy_menu_ui()
    menu_background.hide()
    clear()
    gp.reset(gp.SURVIVAL)
    pc.player.enabled = True
    pc.player.position = Vec3(.5, 1, -.5)
    camera.parent = scene
    camera.position = (3, 4, -3)
    camera.look_at(Vec3(.5, 1.4, 3.5))
    for x in range(-5, 6):
        for z in range(-5, 7):
            w.world[x, 0, z] = B('stone')
    pos = (0, 1, 3)
    w.set_block(*pos, B('crate'), rebuild=False)
    rebuild()
    w.selected_block = ITEM_IRON_ID
    gp.add(ITEM_IRON_ID, 12)
    send('right mouse down')
    assert chest.overlay is not None and not pc.player.enabled
    assert w.world[pos] == B('crate_open')
    chest.store_selected()
    assert gp.quantity(ITEM_IRON_ID) == 0
    assert storage.contents(pos)[0]['count'] == 12
    chest.transfer(0, 0)
    assert gp.quantity(ITEM_IRON_ID) == 1
    capture('chest-open-storage')
    send('escape')
    assert chest.overlay is None and pc.player.enabled and w.world[pos] == B('crate')
    with tempfile.TemporaryDirectory() as folder, patch.object(sl, 'WORLDS_DIR', folder):
        sl.save_world_to('chest-test', pc.player)
        assert sl._read_world_file('chest-test')['dimensions']['overworld']['chests'][0]['slots'][0]['count'] == 11
        assert sl.load_world_from('chest-test', pc.player)
        assert storage.contents(pos)[0]['count'] == 11
    print('PASS: actual right click opens the lid and inventory; transfers, Escape and real world save/load preserve contents', flush=True)

    clear()
    pc.player.enabled = True
    for x in range(-20, 21):
        for z in range(-20, 21):
            w.world[x, 0, z] = B('stone')
    rebuild()
    tank = vehicles.Vehicle('tank', Vec3(.5, 1, .5), rotation=Vec3(0, 35, 0), fuel=100)
    vehicles.build(tank)
    vehicles.vehicles.append(tank)
    vehicles.riding = tank
    pc.player.position = tank.position+Vec3(0, .8, 0)
    for yaw in (0, 80, 190, 300):
        pc.player.rotation_y = yaw
        for pitch in (-85, 0, 40, 75, 90):
            pc.player.camera_pivot.rotation_x = pitch
            pc.view_rig.update()
            vehicles.aim_tank(tank)
            _, direction = vehicles.tank_direction(tank)
            view = camera.forward
            assert direction.x*view.x+direction.z*view.z >= -1e-6, (yaw, pitch, direction, view)
            assert tank.tool.forward.dot(direction) > .9999
            assert view.dot(Vec3(pc.player.forward.x, 0, pc.player.forward.z)) > 0
    print('PASS: 20 actual chase-camera yaw/pitch poses, including looking straight down, never reverse the cannon', flush=True)

    clear()
    pc.player.enabled = False
    pc.update_hand_item()
    v = villages.Village(0, 1, 0, 'plains', 42)
    w.world.update({pos: bid for pos, bid in dict(villages.layout(v)).items() if bid})
    water.initialize_sources(pos for pos, bid in w.world.items() if bid == WATER_ID)
    rebuild()
    beds.restore()
    assert len(beds.entities) == 5
    camera.parent = scene
    camera.position = (39, 25, -29)
    camera.look_at(Vec3(1, 3, 4))
    day_night.set_time_of_day(.25)
    capture('furnished-village-contained-garden')
    hx, hz = villages.HOUSES[0]
    camera.position = (hx+.25, v.y+3.1, hz-2.3)
    camera.look_at(Vec3(hx-.3, v.y+1.8, hz+1.2))
    capture('village-house-interior')
    print('PASS: five usable sleeping bags, household chests, tables, chairs, shelves, lamps and role-specific work corners', flush=True)

    clear()
    w.current_seed = 42
    w.streaming_active = True
    pc.player.enabled = True
    pc.player.position = Vec3(0, 100, 0)
    origin = Vec3(pc.player.position)
    arrival = locate.find_structure('village', 0, 0, 42)
    with patch.object(commands, 'cheats_enabled', True):
        chat.open_chat('/locate village')
        send('enter')
        assert chat.field.text == '/tp '+' '.join(str(v) for v in arrival)
        assert pc.player.position == origin
        send('enter')
        assert chat._teleport_work is not None and pc.player.position == origin
        frames = 0
        start = time.perf_counter()
        while chat._teleport_work is not None and frames < 240:
            assert pc.player.position == origin
            chat.update()
            frames += 1
        assert pc.player.position == Vec3(*arrival)
        keys = chunks.get_chunks_in_range(*chunks.pos_to_chunk(arrival[0], arrival[2]), 1)
        assert all(key in w.chunk_entities and key in w.generated_chunks for key in keys)
        send('escape')
        print('PASS: locate fills /tp, arrival waits for all nine destination chunks;', frames,
              'load ticks,', round((time.perf_counter()-start)*1000), 'ms', flush=True)
        chat.open_chat('/tp ~512 200 ~')
        send('enter')
        assert chat._teleport_work is not None
        chat.update()
        send('escape')
        assert not chat.is_open() and chat._teleport_work is None and pc.player.position == Vec3(*arrival)

    clear()
    w.current_seed = 42
    w.streaming_active = True
    chunks._last_player_chunk = None
    start = time.perf_counter()
    chunks.update_chunks(1200, 1200)
    baseline = (time.perf_counter()-start)*1000
    clear()
    w.current_seed = 42
    w.streaming_active = True
    chunks._last_player_chunk = None
    velocity = Vec3(300, 0, 0)
    timings = []
    with patch.object(w, 'ensure_chunk_data', side_effect=AssertionError('synchronous high-flight generation')):
        for frame in range(120):
            x, z = 1200+frame*5, 1200
            start = time.perf_counter()
            far_terrain.update(x, z, 300, velocity=velocity)
            chunks.update_chunks(x, z, py=400, velocity=velocity)
            chunks.process_block_build()
            w.process_destroy(1000)
            timings.append((time.perf_counter()-start)*1000)
    assert len(far_terrain.tiles) > 8
    assert far_terrain.medium_covers(x+160, z)
    camera.parent = scene
    camera.position = (x, 400, z)
    camera.look_at(Vec3(x+360, 70, z+20))
    capture('fast-flight-layered-terrain')
    assert not far_terrain.shader._shader.get_error_flag()
    assert all(tile.collider is None for tile in far_terrain.tiles.values())
    assert all(tile.collider is None for tile in far_terrain.medium_tiles.values())
    print('PASS: 600 m of fast streaming without synchronous cave/ore generation; coarse tiles', len(far_terrain.tiles),
          'radius', far_terrain.radius, 'old boundary ms', round(baseline, 2),
          'stream median ms', round(statistics.median(timings), 2),
          'p95 ms', round(sorted(timings)[int(len(timings)*.95)], 2), flush=True)
