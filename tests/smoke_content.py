"""Offscreen integration check; no saved worlds are opened or changed."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import Mock, patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ursina import Ursina, Vec3, application, camera, mouse


def drag_color_slider(app, slider, value, start_on_track=False, cancel=None):
    """Use real UI collision picking and input events, never assign slider.value."""
    from ursina import window

    def pick(point):
        mouse._pickerNP.reparent_to(camera.ui_camera)
        mouse._pickerRay.set_from_lens(camera._ui_lens_node,
                                      point.x * 2 / window.aspect_ratio, point.y * 2)
        mouse._picker.traverse(camera.ui)
        mouse.find_collision()

    cursor = slider.knob.get_position(camera.ui)
    if start_on_track:
        track_x = 0.1 if abs(slider.knob.x - 0.25) < 0.05 else 0.25
        cursor = Vec3(camera.ui.get_relative_point(slider, Vec3(track_x, 0, 0)))
    with patch.object(type(mouse), 'x', property(lambda self: cursor.x)), \
            patch.object(type(mouse), 'y', property(lambda self: cursor.y)):
        pick(cursor)
        expected_target = slider.bg if start_on_track else slider.knob
        assert mouse.hovered_entity is expected_target, (
            f'Knob at {cursor} blocked; hits: '
            f'{[(type(hit.entity).__name__, hit.entity.get_position(camera.ui), hit.entity is slider.bg) for hit in mouse.collisions]}')
        app.input('left mouse down')
        assert slider.knob.dragging
        cursor = Vec3(camera.ui.get_relative_point(slider, Vec3(value / 255 * 0.5, 0, 0)))
        pick(cursor)
        app.taskMgr.step()
        expected = max(0, min(255, value))
        assert abs(slider.value - expected) <= 1, f'Drag expected {expected}, got {slider.value}'
        if cancel is not None:
            from ursina.prefabs.draggable import Draggable
            from ursina import scene
            cancel()
            assert not Draggable._z_plane.enabled
            assert mouse.traverse_target is scene
            app.input('left mouse up')
            app.taskMgr.step()
            return
        app.input('left mouse up')
        assert not slider.knob.dragging


def check_wardrobe(app, menu, pc):
    from player import appearance
    import ui.localization as loc
    from panda3d.core import Filename

    def screenshot(name):
        app.taskMgr.step()
        app.graphicsEngine.render_frame()
        path = Path(tempfile.gettempdir()) / f'memecraft-{name}-preview.png'
        app.win.save_screenshot(Filename.from_os_specific(str(path)))
        print(f'Preview: {path}')

    with tempfile.TemporaryDirectory() as directory, \
            patch.object(appearance, 'SETTINGS_PATH', Path(directory) / 'settings.json'), \
            patch.object(appearance, 'current_appearance', dict(appearance.current_appearance)):
        appearance.SETTINGS_PATH.write_text('{"language": "de"}', encoding='utf-8')
        initial = dict(appearance.current_appearance)
        wardrobe_button = next(e for e in menu.menu_ui_elements if getattr(e, 'text', '') == loc.t('wardrobe'))
        wardrobe_button.on_click()
        room = menu.wardrobe_overlay
        assert room is not None
        for shape in appearance.EYE_SHAPES:
            room.option_buttons[('eye_shape', shape)].on_click()
            app.taskMgr.step()
            assert room.preview.appearance['eye_shape'] == shape
        for style in appearance.HAIR_STYLES:
            room.option_buttons[('hair_style', style)].on_click()
            app.taskMgr.step()
            assert bool(room.preview.color_parts['hair']) == (style != 'bald')
        room.reset()
        room.swatches[('shirt', (64, 119, 198))].on_click()
        assert room.preview.appearance['shirt'] == (64, 119, 198)
        assert pc.view_rig.avatar.appearance == initial
        room.reset()
        screenshot('wardrobe')
        room.custom_buttons['shirt'].on_click()
        app.taskMgr.step()
        for slider, value in zip(room.channel_sliders, (19, 205, 140)):
            drag_color_slider(app, slider, -40)
            drag_color_slider(app, slider, 295, start_on_track=True)
            drag_color_slider(app, slider, value)
        assert room.draft['shirt'] == (19, 205, 140)
        screenshot('wardrobe-color')
        drag_color_slider(app, room.channel_sliders[0], 91, cancel=lambda: app.input('escape'))
        assert room.color_editor is None and menu.wardrobe_overlay is room
        app.input('escape')
        assert menu.wardrobe_overlay is None
        assert appearance.current_appearance == initial
        assert 'appearance' not in appearance.read_settings()

        menu.open_wardrobe()
        room = menu.wardrobe_overlay
        room.choose('eye_shape', 'angry')
        room.choose('hair_style', 'short')
        room.choose('shirt', (19, 205, 140))
        with patch.object(appearance.os, 'replace', side_effect=PermissionError):
            room.save_button.on_click()
        assert menu.wardrobe_overlay is room and room.status.text
        assert pc.view_rig.avatar.appearance == initial
        expected = dict(room.draft)
        room.save_button.on_click()
        app.taskMgr.step()
        assert menu.wardrobe_overlay is None
        assert appearance.load_appearance() == expected
        assert appearance.read_settings()['language'] == 'de'
        assert pc.view_rig.avatar.appearance == expected
        menu.open_wardrobe()
        assert menu.wardrobe_overlay.draft == expected
        menu.open_language_overlay()
        assert menu.wardrobe_overlay is None
        menu.close_language_overlay()
        for _ in range(3):
            menu.open_wardrobe()
            room = menu.wardrobe_overlay
            room.open_color_editor('shoes')
            app.taskMgr.step()
            drag_color_slider(app, room.channel_sliders[2], 128, cancel=menu.close_wardrobe)
            menu.close_wardrobe()
            app.taskMgr.step()
    pc.view_rig.avatar.apply_appearance(appearance.current_appearance)
    print('PASS: dressing room, all eye/hair styles, RGB, cancel, save failure, persistence and menu cleanup')


def check_startup_hotkeys():
    """Run the real entry point and dispatch keys through Ursina's event handler."""
    import runpy
    import __main__

    original_ursina = Ursina

    def offscreen_app(**kwargs):
        kwargs.update(window_type='offscreen', size=(960, 600))
        game_app = original_ursina(**kwargs)
        application.asset_folder = Path(__file__).resolve().parents[1]
        camera.ui_lens.set_film_size(32, 20)
        # Drive individual frames below instead of entering an endless game loop.
        game_app.run = lambda: None
        return game_app

    with patch('ursina.Ursina', side_effect=offscreen_app), \
            patch.object(type(mouse), 'locked', property(
                lambda self: getattr(self, '_locked', False),
                lambda self, value: setattr(self, '_locked', value))), \
            patch.object(mouse, 'update'):
        game = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'main.py'), run_name='__main__')
        app = game['app']
        assert not application.hot_reloader.enabled, 'Engine hot-reload must be disabled at startup'
        assert not application.development_mode
        reload_actions = [Mock(side_effect=AssertionError('Game key invoked engine reload')) for _ in range(3)]
        for key, action in zip(('f5', 'f6', 'f7'), reload_actions):
            application.hot_reloader.hotkeys[key] = action

        # Ursina resolves these callbacks on __main__ for each frame/key event.
        __main__.update, __main__.input = game['update'], game['input']
        menu, w, pc, inv = game['menu'], game['w'], game['pc'], game['inv']
        check_wardrobe(app, menu, pc)
        menu.destroy_menu_ui()
        w.current_mode = 'game'
        pc.player.enabled = True
        menu.create_game_ui()
        coordinate_text = menu.coordinate_text
        with patch.object(game['chunks'], 'update_chunks'):
            app.input('f8')
            assert game['render_settings'].overlay is not None and not pc.player.enabled
            phase = game['day_night'].get_time_of_day()
            with patch.object(game['time'], 'dt', 120):
                game['update']()
            assert game['day_night'].get_time_of_day() == phase
            app.input('escape')
            assert game['render_settings'].overlay is None and pc.player.enabled
            assert w.current_mode == 'game'
            for expected_mode in (1, 2, 0) * 5:
                app.input('f5')
                assert pc.view_rig.mode == expected_mode
                pc.player.x += 0.1
                app.taskMgr.step()
                assert menu.coordinate_text is coordinate_text
                assert not coordinate_text.is_empty()
                assert coordinate_text.text.startswith('X: ')
            app.input('e', is_raw=True)
            assert inv.inventory_ui.enabled
            mode = pc.view_rig.mode
            app.input('f5')
            assert pc.view_rig.mode == mode
            app.taskMgr.step()
            app.input('e', is_raw=True)
            app.taskMgr.step()
            assert not coordinate_text.is_empty()
            with patch.object(game['sl'], 'save_world') as save, \
                    patch.object(game['sl'], 'load_world', return_value=True) as load:
                app.input('f6')
                app.input('f7')
                save.assert_called_once_with(pc.player)
                load.assert_called_once_with(pc.player)
            for action in reload_actions:
                action.assert_not_called()
            gp = game['gp']
            app.input('f', is_raw=True)
            app.taskMgr.step()
            assert gp.creative_flight and pc.player.gravity == 0, (
                f'flight={gp.creative_flight}, gravity={pc.player.gravity}, inventory={inv.inventory_ui.enabled}, mode={w.current_mode}')
            app.input('f', is_raw=True)
            app.taskMgr.step()
            assert not gp.creative_flight and pc.player.gravity == 1
            gp.reset(gp.SURVIVAL)
            with patch.object(game['sheep'], 'spawn_sheep_near_player') as spawn, \
                    patch.object(w, 'generate_terrain_data') as generate:
                app.input('l', is_raw=True)
                app.input('r', is_raw=True)
                app.input('f', is_raw=True)
                assert not gp.creative_flight
                spawn.assert_not_called()
                generate.assert_not_called()
            # Both food age and the day clock pause in the inventory and menu.
            from systems import item_state
            from blocks.block_definitions import ITEM_BREAD_ID
            gp.add(ITEM_BREAD_ID)
            played = item_state.play_seconds
            phase = game['day_night'].get_time_of_day()
            app.input('e', is_raw=True)
            assert inv.inventory_ui.enabled
            with patch.object(game['time'], 'dt', 120):
                game['update']()
            assert item_state.play_seconds == played
            assert game['day_night'].get_time_of_day() == phase
            app.input('e', is_raw=True)
            assert not inv.inventory_ui.enabled
            with patch.object(game['time'], 'dt', 1):
                game['update']()
            assert item_state.play_seconds == played + 1
            assert item_state.freshness(ITEM_BREAD_ID) == 3599
            played = item_state.play_seconds
            with patch.object(w, 'current_mode', 'menu'), patch.object(game['time'], 'dt', 120):
                game['update']()
            assert item_state.play_seconds == played
            print('PASS: real gameplay advances food time; inventory and menu pause freshness and day/night')
            gp.reset(gp.CREATIVE)
            for _ in range(3):
                menu.create_game_ui()
                app.taskMgr.step()
                assert not menu.coordinate_text.is_empty()
        print('PASS: real main.py startup, 15 F5 presses, live HUD updates, inventory, F6/F7 without engine reload')
        app.destroy()


if '--startup' in sys.argv:
    check_startup_hotkeys()
    raise SystemExit(0)

app = Ursina(window_type='offscreen', development_mode=False, size=(960, 600))
application.asset_folder = Path(__file__).resolve().parents[1]
camera.ui_lens.set_film_size(20 * 960 / 600, 20)
# Offscreen buffers have no OS cursor to lock; keep all camera/game logic real.
mouse_lock_patch = patch.object(type(mouse), 'locked', property(
    lambda self: getattr(self, '_locked', False),
    lambda self, value: setattr(self, '_locked', value)))
mouse_lock_patch.start()

from blocks.block_definitions import (B, ITEM_IDS, ITEM_DONER_ID, DONER_SPIT_ID,
                                      DONER_SPIT_CAPACITY, NEW_BLOCK_STYLES, SELECTABLE_IDS)
import world.world as w
import player.player_controller as pc
import ui.inventory as inv
import ui.localization as loc

w.init_engine_objects()
pc.init_player()
inv.init_inventory()
w.current_mode = 'game'
pc.player.enabled = True
pc.player.gravity = 0
pc.player.position = Vec3(0.5, 1, 0.5)

for bid in NEW_BLOCK_STYLES:
    assert tuple(w.get_block_texture(bid).size) == (16, 16)
    index = bid - 21
    w.set_block(10 + index % 8, 0, 10 + index // 8, bid, rebuild=False)
for chunk in tuple(w.chunk_block_data):
    w.rebuild_chunk(*chunk)
assert w.chunk_entities

for _ in range(2):
    for mode in (1, 2, 0):
        pc.view_rig.cycle()
        assert pc.view_rig.mode == mode
        assert bool(pc.view_rig.avatar.enabled) == bool(mode)
        assert (camera.z < 0) if mode == 1 else ((camera.z > 0) if mode == 2 else camera.z == 0)
        if mode == 2:
            assert (camera.forward + pc.player.camera_pivot.forward).length() < 0.001

ui = inv.inventory_ui
inv.toggle_inventory()
seen = set()
for page in range(ui.page_count):
    ui.change_page(page - ui.page)
    visible = [btn for btn in ui.slots if btn.enabled]
    assert len(visible) <= ui.page_size
    assert all(-0.4 < btn.y + ui.grid_parent.y < 0.23 for btn in visible)
    seen.update(btn.block_id for btn in visible)
assert seen == set(SELECTABLE_IDS)

ui.set_category('items')
seen_items = set()
for page in range(ui.page_count):
    ui.change_page(page - ui.page)
    seen_items.update(btn.block_id for btn in ui.slots if btn.enabled)
assert seen_items == set(ITEM_IDS)
for bid in ITEM_IDS:
    w.selected_block = bid
    pc.update_hand_item()
    assert not pc.hand_lure.enabled
    inv.toggle_inventory()
    pc.view_rig.update()
    import systems.gameplay as gp
    assert bool(pc.hand_lure.enabled) == gp.available(bid)
    pc.view_rig.cycle()
    assert not pc.hand_lure.enabled
    inv.toggle_inventory()
    inv.toggle_inventory()
    pc.view_rig.update()
    assert pc.view_rig.mode == 1 and camera.z < 0
    pc.view_rig.cycle()
    pc.view_rig.cycle()
    inv.toggle_inventory()

inv.toggle_inventory()
pc.collect_doner()
pc.view_rig.update()
assert pc.doners_carried == 1 and pc.hand_lure.enabled
pc.view_rig.cycle()
assert pc.view_rig.held_visual.enabled
pc.use_item(ITEM_DONER_ID)
pc.view_rig.update()
assert pc.doners_carried == 0
assert not pc.hand_lure.enabled and not pc.view_rig.held_visual.enabled
for _ in range(3):
    pc.use_item(ITEM_DONER_ID)
assert pc.doners_eaten == 1 and not pc.doner_flight_active()

import entities.sheep as sheep
from ursina import raycast

spit_pos = (40, 1, 40)
spit_chunk = w.chunks.pos_to_chunk(40, 40)
w.set_block(*spit_pos, DONER_SPIT_ID, rebuild=False)
w.rebuild_chunk(*spit_chunk)
with patch.object(sheep, 'spawn_doner', side_effect=lambda pos: pc.collect_doner()) as spawn:
    for remaining in range(DONER_SPIT_CAPACITY, 0, -1):
        # Rebuilding the whole chunk must preserve a partially used spit's size.
        if remaining == 5:
            w.rebuild_chunk(*spit_chunk)
        plant_meshes = [e for e in w.chunk_entities[spit_chunk] if e._mimecraft_plant_layer]
        assert len(plant_meshes) == 1
        mesh = plant_meshes[0]
        height = max(v[1] for v in mesh.model.vertices) - min(v[1] for v in mesh.model.vertices)
        expected_height = (remaining / DONER_SPIT_CAPACITY) ** 0.5
        assert abs(height - expected_height) < 0.0001
        origin = Vec3(40.5, 1 + height / 2, 38)
        direction = Vec3(0, 0, 1)
        hit = raycast(origin, direction, distance=5)
        assert hit.hit and hit.entity == mesh
        with patch.object(pc, 'camera', SimpleNamespace(world_position=origin, forward=direction)):
            pc.try_place()
        assert not mesh.enabled
    assert spawn.call_count == DONER_SPIT_CAPACITY
assert spit_pos not in w.world
assert pc.doners_carried == DONER_SPIT_CAPACITY
assert not any(e._mimecraft_plant_layer for e in w.chunk_entities[spit_chunk])
print('PASS: ten spit servings, shrinking meshes and colliders, chunk rebuild, harvesting with food in hand')

pc.view_rig.cycle()
pc.view_rig.cycle()
inv.toggle_inventory()

ui.set_category('blocks')
assert all(btn.block_id not in ITEM_IDS for btn in ui.slots if btn.enabled)
loc.current_language = 'de'
ui.refresh_language()
ui.set_category('items')

from panda3d.core import Filename

def capture(name):
    for _ in range(3):
        app.graphicsEngine.render_frame()
    preview = Path(tempfile.gettempdir()) / f'memecraft-{name}-preview.png'
    app.win.save_screenshot(Filename.from_os_specific(str(preview)))
    print(f'Preview: {preview}')

capture('inventory')
ui.set_category('blocks')
ui.change_page(1)
capture('blocks')
inv.toggle_inventory()
pc.view_rig.cycle()
pc.view_rig.cycle()
pc.view_rig.update()
capture('character')
print('PASS: textures, all camera modes, inventory pages/categories, held items and inventory camera restore')

# Exercise the mode dialog and crafting through the actual UI callbacks.
import systems.gameplay as gp
import systems.crafting as crafting
import ui.menu as menu
from blocks.block_definitions import ITEM_STICK_ID, ITEM_FIBER_ID, ITEM_GRASS_ROD_ID, ITEM_BREAD_ID, ITEM_MEAT_ID

w.current_mode = 'menu'
pc.player.enabled = False
with tempfile.TemporaryDirectory() as directory, patch.object(menu.sl, 'WORLDS_DIR', directory):
    menu.create_menu_ui()
    menu.on_new_world()
    assert menu.mode_overlay is not None
    capture('modes')
    mode_button = next(e for e in menu.mode_overlay.children if getattr(e, 'text', '') == loc.t('mode.survival'))
    mode_button.on_click()
    assert menu.mode_overlay is not None
    assert not menu.world_creation_cheats
    create_button = next(e for e in menu.mode_overlay.children if getattr(e, 'text', '') == loc.t('create_world'))
    create_button.on_click()
    assert menu.mode_overlay is None
    assert menu.sl._read_world_file('world1')['game_mode'] == gp.SURVIVAL
    assert menu.sl._read_world_file('world1')['cheats_enabled'] is False
    menu.destroy_menu_ui()

gp.reset(gp.SURVIVAL)
pc.doners_carried = 0
w.current_mode = 'game'
pc.player.enabled = True
menu.create_game_ui()
gp.add(B('wood'), 2)
gp.add(B('leaves'))
ui.set_tab('stock')
ui.set_category('all')
inv.toggle_inventory()
assert {btn.block_id for btn in ui.slots if btn.enabled} == {B('wood'), B('leaves')}
assert next(btn for btn in ui.slots if btn.block_id == B('wood')).quantity_label.text == '2'
ui.recipes_button.on_click()


def choose_recipe(iid):
    outputs = [output for output in crafting.RECIPES if ui.matches_category(output)]
    ui.change_page(outputs.index(iid) // 6 - ui.page)
    row = next(row for row in ui.recipe_rows if row.enabled and row.recipe_id == iid)
    row.on_click()
    assert ui.selected_recipe == iid


choose_recipe(ITEM_STICK_ID)
assert not ui.craft_button.disabled
ui.craft_button.on_click()
assert gp.quantity(B('wood')) == 1 and gp.quantity(ITEM_STICK_ID) == 4
choose_recipe(ITEM_FIBER_ID)
ui.craft_button.on_click()
assert gp.quantity(B('leaves')) == 0 and gp.quantity(ITEM_FIBER_ID) == 3
ui.set_category('items')
choose_recipe(ITEM_GRASS_ROD_ID)
capture('crafting')
ui.craft_button.on_click()
assert gp.quantity(ITEM_GRASS_ROD_ID) == 1 and gp.quantity(ITEM_STICK_ID) == 1
assert gp.quantity(ITEM_FIBER_ID) == 1 and ui.craft_button.disabled
before = dict(gp.inventory)
ui.craft_button.on_click()
assert gp.inventory == before
ui.stock_button.on_click()
capture('survival-stock')
assert 'Döner-Überleben' in menu.status_text.text
assert all(gp.quantity(btn.block_id) > 0 for btn in ui.slots if btn.enabled)
ui.select_block(105)
assert ui.enabled, 'An unowned pickaxe cannot be equipped'
gp.add(ITEM_BREAD_ID)
gp.add(ITEM_MEAT_ID)
gp.add(B('leaves'))
ui.recipes_button.on_click()
choose_recipe(ITEM_DONER_ID)
ui.craft_button.on_click()
assert pc.doners_carried == 1
inv.toggle_inventory()
gp.hunger = 5
with patch.object(pc, 'get_targeted_voxel', return_value=(None, None, None)):
    pc.try_place()
    pc.try_place()
assert pc.doners_carried == 0 and gp.hunger == 13
print('PASS: mode selection, survival stock, real crafting buttons, missing ingredients, crafted food and hunger')

# Coal ore and the existing wood route share one recipe entry in the UI.
from blocks.block_definitions import ITEM_COAL_ID, purple_content
for native in (lambda iid: iid, purple_content):
    gp.inventory.clear()
    ore, coal = native(B('coal_ore')), native(ITEM_COAL_ID)
    wood, stone = native(B('wood')), native(B('stone'))
    gp.add(ore)
    gp.add(wood, 2)
    gp.add(stone)
    ui.set_category('items')
    ui.set_tab('recipes')
    inv.toggle_inventory()
    choose_recipe(coal)
    assert loc.content_name(ore) in ui.recipe_ingredients.text
    assert loc.t('alternative_recipe') in ui.recipe_ingredients.text
    ui.craft_button.on_click()
    assert gp.quantity(coal) == 1 and gp.quantity(ore) == 0
    assert gp.quantity(wood) == 2 and gp.quantity(stone) == 1
    assert ui.craft_status.text == loc.t('crafted', count=1, name=loc.content_name(coal))
    assert ui.recipe_name.text == f'2 x {loc.content_name(coal)}'
    if coal == ITEM_COAL_ID:
        capture('coal-recipes')
    ui.craft_button.on_click()
    assert gp.quantity(coal) == 3 and ui.craft_button.disabled
    assert ui.craft_status.text == loc.t('crafted', count=2, name=loc.content_name(coal))
    inv.toggle_inventory()
print('PASS: ore-to-coal and wood alternatives, native materials, ingredient display and output counts')
if '--dimensions' in sys.argv:
    from dimension_smoke import check_dimensions
    check_dimensions(app, capture, choose_recipe)
if '--survival' in sys.argv:
    from survival_smoke import check_survival
    check_survival(app, capture, choose_recipe)
application.base.destroy()
mouse_lock_patch.stop()
