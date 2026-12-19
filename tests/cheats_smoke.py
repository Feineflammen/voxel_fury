"""Exercise the real world-creation buttons and their saved cheat settings."""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, camera
from panda3d.core import PNMImage, Filename

app = Ursina(window_type='offscreen', development_mode=False, size=(1000, 700))
application.asset_folder = Path(__file__).resolve().parents[1]
camera.ui_lens.set_film_size(20*1000/700, 20)
from ui import menu, localization as loc
from systems import gameplay as gp

loc.current_language = 'de'


def click(label):
    next(e for e in menu.mode_overlay.children if getattr(e, 'text', '') == loc.t(label)).on_click()


with tempfile.TemporaryDirectory() as directory, patch.object(menu.sl, 'WORLDS_DIR', directory), \
        patch.object(menu, 'create_menu_ui', side_effect=menu.close_mode_overlay):
    menu.on_new_world()
    assert menu.world_creation_mode == gp.CREATIVE and menu.world_creation_cheats
    click('mode.survival')
    assert menu.mode_overlay is not None and not menu.world_creation_cheats
    assert menu.sl.list_worlds() == []
    click('cheats_off')
    assert menu.world_creation_cheats
    click('mode.free_survival')
    assert menu.world_creation_cheats
    click('cheats_on')
    assert not menu.world_creation_cheats
    click('mode.creative')
    assert menu.world_creation_cheats
    for _ in range(3):
        app.taskMgr.step()
        app.graphicsEngine.render_frame()
    picture = PNMImage()
    app.win.get_screenshot(picture)
    path = Path(tempfile.gettempdir())/'memecraft-world-cheats-checked.png'
    picture.write(Filename.from_os_specific(str(path)))
    print('Preview:', path, flush=True)
    click('cheats_on')
    click('create_world')
    assert menu.mode_overlay is None
    saved = menu.sl._read_world_file('world1')
    assert saved['game_mode'] == gp.CREATIVE and saved['cheats_enabled'] is False
    menu.on_new_world()
    click('mode.free_survival')
    click('create_world')
    saved = menu.sl._read_world_file('world2')
    assert saved['game_mode'] == gp.FREE_SURVIVAL and saved['cheats_enabled'] is True
    menu.on_new_world()
    click('mode.survival')
    click('create_world')
    saved = menu.sl._read_world_file('world3')
    assert saved['game_mode'] == gp.SURVIVAL and saved['cheats_enabled'] is False
    menu.on_new_world()
    click('cheats_on')
    click('cancel')
    assert menu.sl.list_worlds() == ['world1', 'world2', 'world3']
    menu.on_new_world()
    assert menu.world_creation_mode == gp.CREATIVE and menu.world_creation_cheats
    menu.close_mode_overlay()

print('PASS: mode defaults, manual overrides, explicit create/cancel, saved per-world settings', flush=True)
