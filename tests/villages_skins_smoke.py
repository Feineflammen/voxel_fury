"""Real main input, human village residents, trade, pixel painting and saved F5 skin."""
import sys
import runpy
import tempfile
import __main__
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, camera, mouse, Vec3, scene, held_keys, window
from panda3d.core import PNMImage, Filename
real_app = Ursina


def offscreen(**kwargs):
    kwargs.update(window_type='offscreen', size=(1200, 750))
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
    app, pc, w, menu = (game[k] for k in ('app', 'pc', 'w', 'menu'))
    from blocks.block_definitions import *
    from blocks.world_shader import world_shader
    from systems import gameplay as gp, commands, day_night, menu_background
    from entities import villagers, sheep
    from world import villages, terrain, dimensions, save_load as sl
    from ui import trading, render_settings as settings, localization as loc
    from player import appearance, pixel_skin

    def send(key):
        app.input(key, is_raw=True)

    def capture(name):
        day_night.apply()
        w.process_destroy(100000)
        for _ in range(4):
            app.graphicsEngine.render_frame()
        assert not world_shader._shader.get_error_flag()
        image = PNMImage()
        app.win.get_screenshot(image)
        path = Path(tempfile.gettempdir())/('memecraft-'+name+'.png')
        image.write(Filename.from_os_specific(str(path)))
        print(name, path, flush=True)

    menu.on_new_world()
    capture('three-game-modes')
    assert any(getattr(e, 'text', '') == loc.t('mode.free_survival') for e in menu.mode_overlay.children)
    menu.destroy_menu_ui()
    menu_background.hide()
    w.clear_world_data()
    w.current_mode, w.current_seed, w.current_world_name = 'game', 42, None
    dimensions.active = 'overworld'
    gp.reset(gp.SURVIVAL)
    v = villages.nearest(0, 0, 42)
    # The actual village decorator over surface terrain; no user saves touched.
    data = {}
    for x in range(v.x-38, v.x+39):
        for z in range(v.z-38, v.z+39):
            biome, h = terrain.profile(x, z, 42)
            for y in range(h-4, h+1):
                data[x, y, z] = terrain.surface_block(biome, h) if y == h else B('stone')
    keys = {(x//16, z//16) for x, y, z in data}
    for key in keys:
        local = {p: bid for p, bid in data.items() if (p[0]//16, p[2]//16) == key}
        for _ in villages.decorate_chunk_steps(local, *key, 42):
            pass
        w.world.update(local)
    w.rebuild_chunk_block_index()
    w.rebuild_solid_column_tops()
    from systems import water
    water.initialize_sources(pos for pos, bid in w.world.items() if bid == WATER_ID)
    for key in tuple(w.chunk_block_data):
        w.rebuild_chunk(*key)
    pc.player.position = Vec3(v.x, v.y+1, v.z-6)
    villagers.update(0)
    assert len(villagers.residents) == 5
    assert not sheep.sheep_list
    sheep.update_natural_spawning(4.)
    assert len(sheep.sheep_list) == 3
    assert all(s.natural and not s.has_propeller for s in sheep.sheep_list)
    camera.parent = scene
    camera.rotation = (0, 0, 0)
    camera.position = (v.x+36, v.y+29, v.z-39)
    camera.look_at(Vec3(v.x, v.y+2, v.z))
    camera.rotation_z = 0
    capture('village-houses-human-residents')
    camera.position = (v.x-35, v.y+18, v.z-8)
    camera.look_at(Vec3(v.x-22, v.y+1, v.z+9))
    camera.rotation_z = 0
    capture('village-fenced-sheep-pasture')
    for _ in range(80):
        villagers.update(.05)
    assert len(villagers.residents) == 5
    farmer = next(p for p in villagers.residents if p.role == 'farmer')
    pc.player.position = farmer.position+Vec3(0, 0, -3)
    pc.player.enabled = True
    camera.parent = scene
    camera.position = pc.player.position+Vec3(0, 1.5, 0)
    camera.rotation = (0, 0, 0)
    camera.look_at(farmer.position+Vec3(0, 1, 0))
    gp.add(ITEM_FIBER_ID, 12)
    send('right mouse down')
    send('right mouse up')
    assert trading.overlay is not None and not pc.player.enabled
    trading._rows[1].on_click()
    assert gp.quantity(ITEM_IRON_ID) == 1 and gp.quantity(ITEM_FIBER_ID) == 6
    capture('village-sell-buy-barter')
    trading._rows[0].on_click()
    assert gp.quantity(ITEM_IRON_ID) == 0 and gp.quantity(ITEM_BREAD_ID) == 4
    send('escape')
    assert trading.overlay is None and pc.player.enabled
    saved_residents = villagers.snapshot()
    villagers.restore(saved_residents)
    villagers.update(0)
    assert len(villagers.residents) == 5
    print('PASS: human residents walk, actual right click opens trade, sales earn iron, purchases cost iron, residents restore', flush=True)

    commands.execute('/gamemode free_survival')
    game['inv'].inventory_ui.refresh_page()
    assert gp.survival() and gp.infinite_resources()
    assert all(button.block_id in ITEM_DEFS or button.block_id in BLOCK_DEFS
               for button in game['inv'].inventory_ui.slots if button.enabled)
    assert any(button.enabled and gp.quantity(button.block_id) == 0 for button in game['inv'].inventory_ui.slots)
    gp.damage(3, 'fall')
    assert gp.health == 17
    print('PASS: Free Survival keeps damage and exposes unlimited items in the real inventory', flush=True)

    with tempfile.TemporaryDirectory() as folder, patch.object(appearance, 'SETTINGS_PATH', Path(folder)/'settings.json'), \
            patch.object(loc, 'SETTINGS_PATH', str(Path(folder)/'settings.json')), \
            patch.object(appearance, 'current_appearance', dict(appearance.DEFAULT_APPEARANCE)):
        send('f8')
        settings.open_wardrobe()
        room = settings.wardrobe
        room.open_pixel_editor()
        editor = room.pixel_editor
        assert editor is not None
        editor.set_color((19, 205, 140))
        original = editor.doc.data

        def pick_pixel(x, y):
            _, _, width, height = pixel_skin.rectangle(editor.part, editor.face)
            point = camera.ui.get_relative_point(editor.canvas, Vec3((x+.5)/width-.5, .5-(y+.5)/height, 0))
            mouse._pickerNP.reparent_to(camera.ui_camera)
            mouse._pickerRay.set_from_lens(camera._ui_lens_node, point.x*2/window.aspect_ratio, point.y*2)
            mouse._picker.traverse(camera.ui)
            mouse.find_collision()
            assert mouse.hovered_entity is editor.canvas, [(type(h.entity).__name__, h.entity.position) for h in mouse.collisions]

        pick_pixel(1, 1)
        send('left mouse down')
        pick_pixel(6, 5)
        editor.canvas.update()
        send('left mouse up')
        assert pixel_skin.read_pixel(editor.doc.data, 'head', 'front', 1, 1) == (19, 205, 140)
        assert pixel_skin.read_pixel(editor.doc.data, 'head', 'front', 6, 5) == (19, 205, 140)
        painted = editor.doc.data
        editor.undo_button.on_click()
        assert editor.doc.data == original
        editor.redo_button.on_click()
        assert editor.doc.data == painted
        editor.select('body', 'front')
        editor.fill()
        capture('pixel-skin-editor-real-paint')
        expected = editor.doc.data
        editor.apply()
        assert room.pixel_editor is None and room.draft['pixel_skin'] == expected
        room.save_button.on_click()
        assert settings.wardrobe is None
        assert appearance.load_appearance()['pixel_skin'] == expected
        assert pc.view_rig.avatar.appearance['pixel_skin'] == expected
        settings.close()
        pc.view_rig.mode = 2
        pc.player.position = Vec3(v.x, v.y+12, v.z-8)
        pc.player.camera_pivot.rotation_x = 0
        pc.view_rig.update()
        assert len(pc.view_rig.avatar._pixel_parts) == 6
        assert all(not p.enabled for p in pc.view_rig.avatar._base_parts)
        capture('custom-pixel-skin-f5')
    with tempfile.TemporaryDirectory() as folder, patch.object(sl, 'WORLDS_DIR', folder):
        sl.save_world_to('free-village', pc.player)
        data = sl._read_world_file('free-village')
        assert data['game_mode'] == gp.FREE_SURVIVAL and len(data['villagers']) == 5
        assert len(data['dimensions']['overworld']['villagers']) == 5
        assert sl.load_world_from('free-village', pc.player)
        assert gp.game_mode == gp.FREE_SURVIVAL and len(villagers.records) == 5
    print('PASS: actual world save/load preserves Free Survival and resident records per dimension', flush=True)
    print('PASS: real pixel picking, drag stroke, undo/redo, live preview, saved skin and actual F5 mesh', flush=True)
