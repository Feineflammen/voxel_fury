"""Real renderer checks for survival tools, nighttime sheep and sleeping bags."""
from unittest.mock import patch
from ursina import Vec3, camera, scene, raycast, DirectionalLight, AmbientLight, Sky
from blocks.block_definitions import *
from systems import gameplay as gp, item_state, crafting, beds, day_night, actions
from entities import hostiles
import world.world as w
import world.chunks as chunks
import world.dimensions as dimensions
import player.player_controller as pc
import ui.inventory as inv
import ui.menu as menu
import ui.localization as loc


def check_survival(app, capture, choose_recipe):
    chunks.unload_all_chunks()
    w.clear_world_data()
    dimensions.reset()
    gp.reset(gp.SURVIVAL)
    if day_night._sky is None:
        day_night.init(DirectionalLight(), AmbientLight(), w.world_root, w.mob_root, w.ground_plane, Sky())
    pc.doners_carried = 0
    w.current_mode = 'game'
    pc.player.position = Vec3(5, 1, 5)
    pc.player.enabled = False
    pc.view_rig.avatar.enabled = False
    camera.parent = scene
    camera.rotation = (0, 0, 0)
    camera.position = Vec3(8, 5, -4)
    camera.look_at(Vec3(2, 1, 3))
    for x in range(-24, 25):
        for z in range(-24, 25):
            w.set_block(x, 0, z, B('grass'), rebuild=False)
    for ck in tuple(w.chunk_block_data):
        w.rebuild_chunk(*ck)
    gp.add(B('wood'), 4)
    assert crafting.craft(ITEM_STICK_ID)
    assert crafting.craft(ITEM_WOOD_PICKAXE_ID)
    w.set_block(0, 1, 0, B('stone'))
    pc.select_item(B('dirt'))
    with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(0, 1, 0), Vec3(0, 2, 0), 2)), \
            patch.object(pc, 'find_water_along_ray', return_value=None):
        pc.try_remove()
        actions.update(10)
        assert w.world[(0, 1, 0)] == B('stone')
        pc.select_item(ITEM_WOOD_PICKAXE_ID)
        pc.try_remove()
        actions.update(10)
    assert gp.quantity(B('stone')) == 1
    assert item_state.remaining_uses(ITEM_WOOD_PICKAXE_ID) == TOOL_DURABILITY[ITEM_WOOD_PICKAXE_ID] - 1
    menu.update_status()
    assert loc.t('tool_durability', remaining=47, maximum=48) in menu.status_text.text
    for iid, count in crafting.RECIPES[DONER_BED_ID].ingredients:
        gp.add(iid, count)
    ui = inv.inventory_ui
    ui.set_tab('recipes')
    ui.set_category('blocks')
    inv.toggle_inventory()
    choose_recipe(DONER_BED_ID)
    ui.craft_button.on_click()
    assert gp.quantity(DONER_BED_ID) == 1
    capture('sleeping-bag-recipe')
    inv.toggle_inventory()
    pc.player.enabled = False
    camera.parent = scene
    camera.rotation = (0, 0, 0)
    camera.position = Vec3(8, 5, -4)
    camera.look_at(Vec3(2, 1, 3))
    pc.update_hand_item()
    with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(2, 0, 2), Vec3(2, 1, 2), 3)):
        pc.try_place()
    assert len(beds.entities) == 1
    assert w.world[(2, 1, 3)] == DONER_BED_HEAD_ID
    w.process_destroy(10000)
    day_night.set_time_of_day(0.75)
    assert day_night._sky.color.b < 0.2
    zombie = hostiles.HostileSheep(Vec3(0.5, 1, 4.5), 'zombie')
    exploder = hostiles.HostileSheep(Vec3(4.5, 1, 4.5), 'exploder')
    hostiles.hostile_list.extend((zombie, exploder))
    assert not zombie.has_propeller and not exploder.has_propeller
    spawned = hostiles.spawn()
    assert spawned is not None
    assert len(hostiles.hostile_list) == 3
    menu.update_status()
    menu.update_coordinates()
    capture('night-sheep-and-sleeping-bag')
    # Use real ray picking to sleep by clicking the pillow in the head cell.
    pc.player.position = Vec3(4, 1, 3)
    camera.position = Vec3(2.5, 3, 3.65)
    camera.rotation = (0, 0, 0)
    camera.look_at(Vec3(2.5, 1.25, 3.65))
    hit = raycast(camera.world_position, camera.forward, distance=5,
                  ignore=(pc.player, w.ground_plane, pc.highlight, w.mob_root))
    assert hit.hit
    target, _, _ = pc.get_targeted_voxel()
    assert target is not None and w.world[tuple(map(int, target))] in BED_IDS, (target, hit.world_point, hit.entity)
    pc.try_place()
    assert day_night.is_night()
    actions.update(1)
    assert actions.sleeping()
    capture('sleep-lying-down')
    actions.update(1)
    capture('sleep-blackout')
    actions.update(2.5)
    assert not day_night.is_night()
    assert not hostiles.hostile_list
    camera.position = Vec3(6, 4, 0)
    camera.rotation = (0, 0, 0)
    camera.look_at(Vec3(2.5, 1.3, 3))
    w.process_destroy(10000)
    menu.update_status()
    capture('doner-sleeping-bag-morning')
    # Real zombie/exploder damage and real tool combat through collider picking.
    pc.player.position = Vec3(5, 1, 5)
    zombie = hostiles.HostileSheep(Vec3(5, 1, 4), 'zombie')
    hostiles.hostile_list.append(zombie)
    gp.health = 20
    zombie.update_hostile(0.1)
    assert gp.health == 17
    pc.select_item(purple_content(ITEM_EMERALD_PICKAXE_ID))
    gp.add(w.selected_block)
    camera.position = Vec3(5, 2.2, 5)
    camera.look_at(Vec3(5, 1.7, 4))
    pc.try_remove()
    assert zombie not in hostiles.hostile_list
    exploder = hostiles.HostileSheep(Vec3(5, 1, 6), 'exploder')
    hostiles.hostile_list.append(exploder)
    for _ in range(20):
        if exploder.enabled:
            exploder.update_hostile(0.1)
    assert exploder not in hostiles.hostile_list
    assert gp.health < 17 and exploder.y == 1
    for iid in FOOD_IDS:
        gp.add(iid)
    item_state.advance(3600)
    assert all(gp.quantity(iid) == 0 for iid in FOOD_IDS)
    print('PASS: tiered mining, tool HUD, bed recipe/model/collider, night spawning, right-click sleep, zombie damage, melee, ground explosion, food expiry')
