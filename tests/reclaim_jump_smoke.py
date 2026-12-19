"""Real mouse/keyboard input for vehicle recovery and jumping during streaming."""
import sys
import runpy
import __main__
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, mouse, Vec3

real_app = Ursina


def offscreen(**kwargs):
    kwargs.update(window_type='offscreen', size=(960, 600))
    app = real_app(**kwargs)
    application.asset_folder = Path(__file__).resolve().parents[1]
    app.run = lambda: None
    return app


with patch('ursina.Ursina', side_effect=offscreen), patch.object(type(mouse), 'locked',
        property(lambda s: False, lambda s, v: None)), patch.object(mouse, 'update'), \
        patch.object(type(mouse), 'x', property(lambda s: 0)), \
        patch.object(type(mouse), 'y', property(lambda s: 0)):
    game = runpy.run_path(str(Path(__file__).resolve().parents[1]/'main.py'), run_name='__main__')
    __main__.input = game['input']
    app, pc, w, menu = (game[k] for k in ('app', 'pc', 'w', 'menu'))
    from blocks.block_definitions import B, VEHICLE_ITEM_IDS, SNOW_LAYER_IDS
    from systems import vehicles, gameplay as gp, menu_background
    from world import chunks

    def send(key):
        app.input(key, is_raw=True)

    menu.destroy_menu_ui()
    menu_background.hide()
    w.clear_world_data()
    w.current_mode, w.current_world_name = 'game', None
    gp.reset(gp.SURVIVAL)
    for x in range(-5, 6):
        for z in range(-5, 9):
            w.world[x, 0, z] = B('stone')
    pc.player.enabled = True
    mouse.velocity = (0, 0)
    pc.player.position = Vec3(.5, 1, .5)
    pc.player.rotation = Vec3(0)
    pc.player.camera_pivot.rotation = Vec3(0)
    pc.view_rig.mode = 0
    pc.view_rig.update()

    for kind in vehicles.SPECS:
        v = vehicles.Vehicle(kind, Vec3(.5, 1, 5))
        vehicles.build(v)
        vehicles.vehicles.append(v)
        assert vehicles.looked_at() is v, kind
        send('left mouse down')
        send('left mouse up')
        assert not vehicles.vehicles and not v.node.enabled, kind
        assert gp.quantity(VEHICLE_ITEM_IDS[kind]) == 1, kind
        assert vehicles.snapshot() == []
        w.process_destroy(10000)
    print('PASS: actual left clicks recover every vehicle once into Survival inventory', flush=True)

    for x in range(-5, 6):
        for z in range(1, 9):
            w.world[x, 1, z] = B('stone')
            w.world[x, 2, z] = SNOW_LAYER_IDS[0]
    w.rebuild_chunk_block_index()
    w.rebuild_solid_column_tops()
    w.streaming_active = True
    chunks.build_chunk(3, 3)
    pc.player.grounded, pc.player.gravity, pc.player.speed = True, 1., 5.
    with patch.object(pc, 'time', SimpleNamespace(dt=.2)):
        send('w')
        send('space')
        assert pc.player.vertical_velocity > 0
        for _ in range(15):
            chunks.process_block_build()
            pc.player.update()
            if pc.player.grounded:
                break
        send('w up')
        send('space up')
    assert pc.player.z > 1.32, pc.player.position
    assert abs(pc.player.y-2.125) < .01, pc.player.position
    assert not pc.player.collides_at(*pc.player.position)
    print('PASS: actual space/W clears a snow-covered block during terrain generation at slow frame times', flush=True)
    chunks.unload_all_chunks()
