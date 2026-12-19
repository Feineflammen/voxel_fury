"""Real Creative inventory selection, flashlight input, lighting and mode labels."""
import sys
import runpy
import tempfile
import __main__
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, camera, mouse, Vec3
from panda3d.core import PNMImage, Filename

real_app = Ursina


def offscreen(**kwargs):
    kwargs.update(window_type='offscreen', size=(960, 600))
    app = real_app(**kwargs)
    application.asset_folder = Path(__file__).resolve().parents[1]
    camera.ui_lens.set_film_size(32, 20)
    app.run = lambda: None
    return app


with patch('ursina.Ursina', side_effect=offscreen), patch.object(type(mouse), 'locked',
        property(lambda s: False, lambda s, v: None)), patch.object(mouse, 'update'), \
        patch.object(type(mouse), 'x', property(lambda s: 0)), \
        patch.object(type(mouse), 'y', property(lambda s: 0)):
    game = runpy.run_path(str(Path(__file__).resolve().parents[1]/'main.py'), run_name='__main__')
    __main__.input = game['input']
    app, pc, w, menu, inv = (game[k] for k in ('app', 'pc', 'w', 'menu', 'inv'))
    from blocks.block_definitions import B, ITEM_FLASHLIGHT_ID
    from blocks.world_shader import world_shader
    from systems import lighting, power, gameplay as gp, day_night, menu_background
    from ui import localization as loc

    def send(key):
        app.input(key, is_raw=True)

    loc.current_language = 'de'
    with patch.object(menu.sl, 'list_worlds', return_value=[]):
        menu.on_new_world()
    assert any(getattr(e, 'text', '') == 'Döner Deluxe' for e in menu.mode_overlay.children)
    menu.destroy_menu_ui()
    menu_background.hide()
    w.clear_world_data()
    w.current_mode, w.current_world_name = 'game', None
    gp.reset(gp.CREATIVE)
    power.reset_portable()
    pc.player.enabled = True
    pc.player.position = Vec3(.5, 1, -3)
    pc.player.rotation = Vec3(0)
    pc.player.camera_pivot.rotation = Vec3(0)
    pc.view_rig.mode = 0
    pc.view_rig.update()
    menu.create_game_ui()
    for x in range(-6, 7):
        for y in range(1, 6):
            w.set_block(x, y, 5, B('stone'), rebuild=False)
    for ck in tuple(w.chunk_block_data):
        w.rebuild_chunk(*ck)
    day_night.set_time_of_day(.75)

    def capture(name):
        day_night.apply()
        for _ in range(4):
            app.graphicsEngine.render_frame()
        assert not world_shader._shader.get_error_flag()
        picture = PNMImage()
        app.win.get_screenshot(picture)
        path = Path(tempfile.gettempdir())/('memecraft-'+name+'.png')
        picture.write(Filename.from_os_specific(str(path)))
        brightness = sum(sum(picture.get_xel(x, y))/3 for x in range(450, 510)
                         for y in range(270, 330))/3600
        print(name, round(brightness, 4), path, flush=True)
        return brightness

    dark = capture('creative-flashlight-off')
    send('e')
    slot = next(slot for slot in inv.inventory_ui.slots if slot.block_id == ITEM_FLASHLIGHT_ID)
    slot.on_click()
    assert not inv.inventory_ui.enabled and w.selected_block == ITEM_FLASHLIGHT_ID
    assert gp.inventory == {} and power.cell_charges == []
    send('right mouse down')
    send('right mouse up')
    assert lighting.flashlight_on
    power.update(10000)
    assert lighting.flashlight_on and gp.inventory == {} and power.cell_charges == []
    menu.update_status()
    assert loc.t('flashlight_on') in menu.status_text.text
    lit = capture('creative-flashlight-on')
    assert lit > dark*2, (dark, lit)
    send('v')
    send('v up')
    assert not lighting.flashlight_on
    send('v')
    send('v up')
    assert lighting.flashlight_on
    gp.reset(gp.FREE_SURVIVAL)
    menu.update_status()
    assert 'Döner Deluxe' in menu.status_text.text
    inv.inventory_ui.refresh_page()
    assert inv.inventory_ui.title.text == 'Döner Deluxe'
    print('PASS: Creative inventory selection, right click/V, rendered light without cells, and Döner Deluxe labels', flush=True)
