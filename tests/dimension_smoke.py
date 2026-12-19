"""Real renderer coverage, invoked by smoke_content.py --dimensions."""
from unittest.mock import patch
from ursina import Vec3, DirectionalLight, AmbientLight, Sky, camera, scene, color
from blocks.block_definitions import *
import world.world as w
import world.chunks as chunks
import world.dimensions as dim
import systems.day_night as day_night
import systems.gameplay as gp
import systems.water as water
import ui.inventory as inv
import player.player_controller as pc
import ui.menu as menu
import systems.crafting as crafting
import entities.sheep as sheep
import math


def check_dimensions(app, capture, choose_recipe):
    with patch.object(w, 'WORLD_HALF', 32), patch.object(chunks, 'WORLD_HALF', 32), \
            patch.object(w, 'current_world_name', None):
        chunks.unload_all_chunks()
        w.clear_world_data()
        dim.reset()
        w.current_seed = 1
        w.current_mode = 'game'
        w.world_border.enabled = True
        w.generate_terrain_data(w.current_seed)
        dim.build_portals()
        sky = Sky()
        day_night.init(DirectionalLight(), AmbientLight(), w.world_root,
                       w.mob_root, w.ground_plane, sky)
        for original, variant in PURPLE_BLOCKS.items():
            assert w.get_block_texture(variant) is not None
            assert w.get_block_texture(variant).size == w.get_block_texture(original).size
        assert len(dim._portal_entities) == 1
        for portal, entity in zip(dim.portals, dim._portal_entities):
            assert entity.scale_y == 3
            assert (entity.scale_z if portal.axis == 'x' else entity.scale_x) == 1
            assert entity.color == color.black
        marker = (1, 65, 1)
        w.set_block(*marker, B('wood'), rebuild=False)
        pc.player.position = Vec3(0, 70, 0)
        dim.update(2, pc.player)
        portal = dim.portals[0]
        pc.player.position = Vec3(*portal.position(w.WORLD_HALF, pc.player.footprint_radius + 0.001))
        assert dim.update(0.1, pc.player)
        assert dim.active == dim.SHADOW
        assert not pc.player.collides_at(*pc.player.position)
        assert day_night._dimension_filter.enabled
        assert sky.color.b > sky.color.g
        assert not dim.update(2, pc.player), 'Arrival must not immediately send the player back'
        while chunks._chunk_build_queue:
            chunks.process_block_build()
        assert CONDENSATE_ID in set(w.world.values())
        assert WATER_ID not in set(w.world.values())
        assert all(water.liquid_at(pos) == CONDENSATE_ID for pos in water.water_sources)
        # Force the fluid-only renderer as well as the full chunk renderer.
        fluid_pos = next(iter(water.water_sources))
        fluid_chunk = chunks.pos_to_chunk(fluid_pos[0], fluid_pos[2])
        w.rebuild_water_chunk(*fluid_chunk)
        fluid_entities = [entity for entity in w.chunk_entities[fluid_chunk]
                          if getattr(entity, '_mimecraft_water_layer', False)]
        assert fluid_entities
        assert all(entity.texture is w.get_block_texture(CONDENSATE_ID) for entity in fluid_entities)
        from blocks.condensate_shader import condensate_shader
        assert all(entity.shader is condensate_shader for entity in fluid_entities)
        water.update(0.1)
        pc.player.enabled = False
        pc.highlight.visible = False
        camera.parent = scene
        camera.rotation = (0, 0, 0)
        camera.position = Vec3(0, 62, -24)
        camera.look_at(Vec3(0, 42, 4))
        day_night.apply()
        menu.update_coordinates()
        menu.update_sel_text()
        w.process_destroy(10000)
        capture('shadow-world')
        assert not condensate_shader._shader.get_error_flag()
        x, y, z = portal.position(w.WORLD_HALF, inset=7)
        camera.position = Vec3(x, y + 2, z)
        px, py, pz = portal.position(w.WORLD_HALF)
        camera.look_at(Vec3(px, py + 1.5, pz))
        capture('shadow-portal')
        pc.player.enabled = True
        pc.view_rig.update()
        ui = inv.inventory_ui
        gp.reset(gp.SURVIVAL)
        gp.add(purple_content(B('wood')), 2)
        ui.set_category('shadow')
        ui.set_tab('recipes')
        inv.toggle_inventory()
        choose_recipe(purple_content(B('oak_planks')))
        assert not ui.craft_button.disabled
        ui.craft_button.on_click()
        assert gp.quantity(purple_content(B('wood'))) == 1
        assert gp.quantity(purple_content(B('oak_planks'))) == 4
        capture('shadow-crafting')
        ui.set_tab('stock')
        assert {button.block_id for button in ui.slots if button.enabled} == {
            purple_content(B('wood')), purple_content(B('oak_planks'))}
        inv.toggle_inventory()
        # Craft and harvest real purple food, including an exhausted spit.
        for iid, count in crafting.RECIPES[ITEM_PURPLE_DONER_ID].ingredients:
            gp.add(iid, count)
        ui.set_tab('recipes')
        inv.toggle_inventory()
        choose_recipe(ITEM_PURPLE_DONER_ID)
        ui.craft_button.on_click()
        assert gp.quantity(ITEM_PURPLE_DONER_ID) == 1
        capture('purple-doner-crafting')
        inv.toggle_inventory()
        pc.update_hand_item()
        assert any(child.texture is w.PURPLE_DONER_TEX for child in pc.hand_lure.children)
        bx, bz = math.floor(pc.player.x), math.floor(pc.player.z)
        by = int(w.solid_ground_y(bx, bz))
        spit_pos = (bx, by, bz)
        pc.player.position = Vec3(bx + 0.5, by, bz + 0.5)
        w.set_block(*spit_pos, purple_content(DONER_SPIT_ID))
        with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(*spit_pos), None, 2)):
            for _ in range(DONER_SPIT_CAPACITY):
                pc.try_place()
                pickup = sheep.doner_list[-1]
                assert pickup.item_id == ITEM_PURPLE_DONER_ID
                assert pickup.texture is w.PURPLE_DONER_TEX
                pickup.update()
        assert gp.quantity(ITEM_PURPLE_DONER_ID) == 11
        assert spit_pos not in w.world
        assert pc.eat_doner(ITEM_PURPLE_DONER_ID)
        assert gp.quantity(ITEM_PURPLE_DONER_ID) == 10
        assert gp.purple_doner_remaining == gp.PURPLE_DONER_DURATION
        menu.update_status()
        from ui import localization as loc
        assert loc.t('purple_doner_protection', seconds=30) in menu.status_text.text
        assert set(crafting.RECIPES).isdisjoint(NATURAL_BLOCK_IDS)
        capture('purple-doner-protection')
        gp.update(10, True)
        assert gp.health == 20 and gp.cold_exposure == 0
        pc.player.position = Vec3(*portal.position(w.WORLD_HALF, pc.player.footprint_radius + 0.001))
        assert dim.update(2, pc.player)
        assert dim.active == dim.OVERWORLD
        assert not day_night._dimension_filter.enabled
        assert sky.color == color.white
        assert w.world[marker] == B('wood')
        assert gp.quantity(purple_content(B('oak_planks'))) == 4
        assert gp.quantity(ITEM_PURPLE_DONER_ID) == 10
        print('PASS: one portal, round trip, condensate shader, native crafting, purple doner texture, ten purple servings and eating')
