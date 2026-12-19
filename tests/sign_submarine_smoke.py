"""Engine smoke test for sign editing, submarine controls and the spawn switch."""
from pathlib import Path
import sys
from unittest.mock import patch
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, mouse, Vec3

app = Ursina(window_type='offscreen', development_mode=False, size=(640, 480), editor_ui_enabled=False)
application.asset_folder = Path(__file__).resolve().parents[1]
patch.object(type(mouse), 'locked', property(lambda s: False, lambda s, v: None)).start()

from blocks.block_definitions import B, SIGN_ID, ITEM_SUBMARINE_ID, WATER_ID
from systems import boats, signs, gameplay as gp, commands, ocean
from ui import sign_editor, render_settings
import world.world as w
import player.player_controller as pc

w.init_engine_objects()
pc.init_player()
w.current_mode = 'game'
pc.player.enabled = True
pc.player.position = Vec3(.5, 100, -2.5)
gp.reset(gp.SURVIVAL)
gp.add(SIGN_ID)
sign_pos = (0, 100, 0)
w.set_block(0, 99, 0, B('stone'), rebuild=False)
w.selected_block = SIGN_ID
pc.place_selected_block(sign_pos)
assert sign_editor.overlay is not None and not pc.player.enabled
sign_editor.fields[0].text = 'Willkommen'
sign_editor.fields[2].text = 'U-Boot Hafen'
sign_editor.save()
assert sign_editor.overlay is None and pc.player.enabled
assert signs.lines_at(sign_pos) == ('Willkommen', '', 'U-Boot Hafen', '')
assert sign_pos in signs.visuals
assert len(signs.visuals[sign_pos].children) == 2
assert signs.visuals[sign_pos].children[0].texture._cached_image.getpixel((0, 0)) == (38, 25, 16, 255)
assert (255, 251, 228, 255) in signs.visuals[sign_pos].children[0].texture._cached_image.getdata()
with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(*sign_pos), None, 2)):
    pc.try_place()
assert sign_editor.fields[0].text == 'Willkommen'
sign_editor.close()

for x in range(-8, 9):
    for z in range(-8, 9):
        for y in range(90, 99):
            w.world[x, y, z] = WATER_ID
gp.add(ITEM_SUBMARINE_ID)
pc.player.position = Vec3(3.5, 99, -2.5)
with patch.object(pc, 'get_targeted_voxel', return_value=(None, None, None)), \
        patch.object(pc, 'find_water_along_ray', return_value=(3, 98, 0)):
    pc.use_item(ITEM_SUBMARINE_ID)
assert gp.quantity(ITEM_SUBMARINE_ID) == 0
sub = boats.boats[0]
assert boats.is_submarine(sub)
with patch.object(boats, 'looked_at', return_value=sub):
    assert boats.interact()
assert boats.riding is sub
keys = defaultdict(int, {'left shift': 1})
with patch.object(boats, 'held_keys', keys):
    for _ in range(20):
        boats.update(.05)
    assert sub.y < 96
    y = sub.y
    keys['left shift'] = 0
    keys['w'] = keys['space'] = 1
    for _ in range(12):
        boats.update(.05)
    assert sub.y > y and sub.z > .5
    keys.clear()
pc.view_rig.update()
ocean.update(10)
assert ocean.air == ocean.AIR_SECONDS
saved = boats.snapshot()
boats.restore(saved, restore_rider=True)
assert boats.is_submarine(boats.riding)
# Put a low ceiling over the exit. The old elevated dismount would
# collide, while the swimming-height exit fits beside the hull.
sub = boats.riding
import math
for x in range(math.floor(sub.x)-3, math.floor(sub.x)+4):
    for z in range(math.floor(sub.z)-3, math.floor(sub.z)+4):
        w.world[x, math.floor(sub.y+2), z] = B('stone')
assert boats.input('y')
assert boats.riding is None
with patch.object(boats, 'looked_at', return_value=sub):
    assert boats.interact()
assert boats.input('right mouse down')
assert boats.riding is None
with patch.object(boats, 'looked_at', return_value=boats.boats[0]):
    assert boats.reclaim()
assert gp.quantity(ITEM_SUBMARINE_ID) == 1

render_settings.open()
render_settings.toggle_monsters()
assert commands.rules['domobspawning'] is False
assert render_settings.monster_button.text
render_settings.toggle_monsters()
assert commands.rules['domobspawning'] is True
render_settings.close()
print('PASS: sign editor and world text, submarine launch, dive, drive, ascend, oxygen, save and reclaim, monster switch')
app.destroy()
