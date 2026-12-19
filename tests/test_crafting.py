"""Resource conservation, reachable recipes, survival actions and saved modes."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ursina import Vec3
from blocks.block_definitions import *
import systems.gameplay as gp
import systems.crafting as crafting
import player.player_controller as pc
import world.world as w
import world.save_load as sl


class CraftingTests(unittest.TestCase):
    def setUp(self):
        for module, name, value in (
            (gp, 'game_mode', gp.SURVIVAL), (gp, 'inventory', {}),
            (gp, 'health', 20.0), (gp, 'hunger', 20.0),
            (gp, 'cold_exposure', 0.0), (gp, 'purple_doner_remaining', 0.0),
            (pc, 'doners_carried', 0), (pc, 'doner_meal_ages', []),
            (pc, 'doners_eaten', 0), (pc, 'doner_boost_remaining', 0),
            (pc, 'doner_flight_remaining', 0), (w, 'current_mode', 'game'),
            (w, 'selected_block', B('dirt')),
        ):
            state = patch.object(module, name, value)
            state.start()
            self.addCleanup(state.stop)
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        for target in ('world.world.rebuild_chunk', 'world.world.rebuild_plant_chunk',
                       'player.player_controller.update_hand_item', 'ui.menu.update_sel_text'):
            mocked = patch(target)
            mocked.start()
            self.addCleanup(mocked.stop)
        player = SimpleNamespace(x=30, y=30, z=30, height=1.8, footprint_radius=0.32,
                                 collision_skin=0.001, rotation_x=0, rotation_y=0, rotation_z=0,
                                 collides_at=lambda *args: False)
        state = patch.object(pc, 'player', player)
        state.start()
        self.addCleanup(state.stop)

    def test_every_selectable_item_is_gathered_or_has_a_reachable_recipe(self):
        creative_only = {ITEM_SHEEP_EGG_ID}
        self.assertNotIn(ITEM_SHEEP_EGG_ID, crafting.RECIPES)
        self.assertEqual(set(crafting.RECIPES), set(SELECTABLE_IDS) - NATURAL_BLOCK_IDS - set(SPECIAL_DONER_IDS) - GATHERED_ITEM_IDS - creative_only)
        reachable = (set(NATURAL_BLOCK_IDS) | set(SPECIAL_DONER_IDS) | set(GATHERED_ITEM_IDS) | creative_only) & set(SELECTABLE_IDS)
        for _ in crafting.RECIPES:
            before = len(reachable)
            for output, entry in crafting.RECIPES.items():
                self.assertGreater(entry.count, 0)
                self.assertNotIn(output, dict(entry.ingredients))
                for iid, count in entry.ingredients:
                    self.assertIn(iid, SELECTABLE_IDS)
                    self.assertGreater(count, 0)
                if all(iid in reachable for iid, count in entry.ingredients):
                    reachable.add(output)
            if len(reachable) == before:
                break
        self.assertEqual(set(SELECTABLE_IDS) - reachable, set())

    def test_crafting_consumes_exact_amounts_and_rejects_partial_payment(self):
        gp.add(B('wood'), 1)
        self.assertTrue(crafting.craft(ITEM_STICK_ID))
        self.assertEqual(gp.quantity(B('wood')), 0)
        self.assertEqual(gp.quantity(ITEM_STICK_ID), 4)
        self.assertFalse(crafting.craft(ITEM_STICK_ID))
        before = dict(gp.inventory)
        self.assertFalse(crafting.craft(ITEM_GRASS_ROD_ID))
        self.assertEqual(gp.inventory, before)
        gp.add(ITEM_FIBER_ID, 2)
        self.assertTrue(crafting.craft(ITEM_GRASS_ROD_ID))
        self.assertEqual(gp.quantity(ITEM_STICK_ID), 1)
        self.assertEqual(gp.quantity(ITEM_FIBER_ID), 0)
        self.assertEqual(gp.quantity(ITEM_GRASS_ROD_ID), 1)

    def test_creative_building_and_doners_are_unlimited(self):
        gp.reset(gp.CREATIVE)
        self.assertTrue(gp.consume(B('stone'), 999))
        self.assertTrue(gp.consume(ITEM_DONER_ID))
        self.assertTrue(crafting.craft(ITEM_DONER_ID))
        self.assertEqual(pc.doners_carried, 1)
        self.assertTrue(pc.eat_doner())
        self.assertTrue(pc.eat_doner())
        self.assertEqual(pc.doners_carried, 1)

    def test_creative_can_eat_three_doners_from_empty_stock_and_fly(self):
        gp.reset(gp.CREATIVE)
        self.assertEqual(pc.doners_carried, 0)
        for _ in range(3):
            pc.use_item(ITEM_DONER_ID)
        self.assertEqual(pc.doners_carried, 0)
        self.assertTrue(pc.doner_flight_active())

    def test_mined_coal_ore_becomes_coal_and_wood_recipe_remains_available(self):
        for native in (lambda iid: iid, purple_content):
            with self.subTest(coal=native(ITEM_COAL_ID)):
                gp.inventory.clear()
                ore, coal = native(B('coal_ore')), native(ITEM_COAL_ID)
                wood, stone = native(B('wood')), native(B('stone'))
                gp.add(native(ITEM_WOOD_PICKAXE_ID))
                w.selected_block = native(ITEM_WOOD_PICKAXE_ID)
                w.set_block(0, 0, 0, ore, rebuild=False)
                pc.mine_block((0, 0, 0))
                gp.add(wood, 2)
                gp.add(stone, 1)
                self.assertTrue(crafting.craft(coal))
                self.assertEqual(gp.quantity(ore), 0)
                self.assertEqual(gp.quantity(coal), 1)
                self.assertEqual((gp.quantity(wood), gp.quantity(stone)), (2, 1))
                self.assertTrue(crafting.craft(coal))
                self.assertEqual(gp.quantity(coal), 3)
                self.assertEqual((gp.quantity(wood), gp.quantity(stone)), (0, 0))
                self.assertFalse(crafting.craft(coal))
                self.assertFalse(crafting.craft(ore))

    def test_mining_collects_and_placing_spends_one_real_block(self):
        w.set_block(0, 0, 0, B('wood'), rebuild=False)
        with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(0, 0, 0), Vec3(0, 1, 0), 2)), \
                patch.object(pc, 'find_water_along_ray', return_value=None):
            pc.try_remove()
            from systems import actions
            self.assertEqual(gp.quantity(B('wood')), 0)
            actions.update(10)
        self.assertEqual(gp.quantity(B('wood')), 1)
        w.selected_block = B('wood')
        pc.place_selected_block((1, 0, 0))
        self.assertEqual(w.world[(1, 0, 0)], B('wood'))
        self.assertEqual(gp.quantity(B('wood')), 0)
        pc.place_selected_block((2, 0, 0))
        self.assertNotIn((2, 0, 0), w.world)

    def test_failed_placement_keeps_inventory(self):
        gp.add(B('wood'))
        w.selected_block = B('wood')
        w.set_block(0, 0, 0, B('stone'), rebuild=False)
        pc.place_selected_block((0, 0, 0))
        pc.place_selected_block((WORLD_HALF, 0, 0))
        self.assertEqual(gp.quantity(B('wood')), 1)

    def test_mining_a_partial_spit_does_not_refill_its_portions(self):
        pos = (0, 1, 0)
        w.set_block(*pos, DONER_SPIT_ID, rebuild=False)
        w.take_doner_from_spit(pos)
        pc.mine_block(pos)
        self.assertEqual(gp.quantity(DONER_SPIT_ID), 0)
        self.assertEqual(gp.quantity(ITEM_MEAT_ID), 9)
        self.assertNotIn(pos, w.doner_spit_remaining)
        self.assertFalse(crafting.can_craft(DONER_SPIT_ID))

    def test_natural_blocks_cannot_be_crafted_in_either_mode(self):
        for mode in (gp.SURVIVAL, gp.CREATIVE):
            gp.reset(mode, {str(iid): 100 for iid in SELECTABLE_IDS})
            for bid in NATURAL_BLOCK_IDS:
                with self.subTest(mode=mode, block=bid):
                    before = dict(gp.inventory)
                    self.assertFalse(crafting.can_craft(bid))
                    self.assertFalse(crafting.craft(bid))
                    self.assertEqual(gp.inventory, before)

    def test_fiber_processing_cannot_recreate_natural_leaves(self):
        gp.add(B('leaves'))
        self.assertTrue(crafting.craft(ITEM_FIBER_ID))
        self.assertEqual(gp.quantity(ITEM_FIBER_ID), 3)
        self.assertFalse(crafting.craft(B('leaves')))
        self.assertEqual(gp.quantity(ITEM_FIBER_ID), 3)
        self.assertEqual(gp.quantity(B('leaves')), 0)

    def test_bucket_swaps_only_one_of_multiple_buckets(self):
        gp.add(ITEM_WATER_BUCKET_ID, 2)
        with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(0, 0, 0), Vec3(0, 1, 0), 2)):
            pc.use_item(ITEM_WATER_BUCKET_ID)
        self.assertEqual(gp.quantity(ITEM_WATER_BUCKET_ID), 1)
        self.assertEqual(gp.quantity(ITEM_BUCKET_ID), 1)
        with patch.object(pc, 'get_targeted_voxel', return_value=(None, None, None)), \
                patch.object(pc, 'find_water_along_ray', return_value=(0, 1, 0)), \
                patch.object(pc, 'camera', SimpleNamespace(world_position=Vec3(0, 1, 0))):
            pc.use_item(ITEM_BUCKET_ID)
        self.assertEqual(gp.quantity(ITEM_WATER_BUCKET_ID), 2)
        self.assertEqual(gp.quantity(ITEM_BUCKET_ID), 0)

    def test_crafted_food_spends_ingredients_and_cannot_be_eaten_twice(self):
        gp.add(ITEM_BREAD_ID)
        gp.add(ITEM_MEAT_ID)
        gp.add(B('leaves'))
        self.assertTrue(crafting.craft(ITEM_DONER_ID))
        self.assertEqual(pc.doners_carried, 1)
        self.assertEqual(gp.quantity(ITEM_MEAT_ID), 0)
        gp.hunger = 5
        pc.use_item(ITEM_DONER_ID)
        self.assertEqual(gp.hunger, 13)
        pc.use_item(ITEM_DONER_ID)
        self.assertEqual(gp.hunger, 13)
        self.assertEqual(pc.doners_eaten, 1)

    def test_unowned_tools_cannot_change_world(self):
        w.set_block(0, 0, 0, B('stone'), rebuild=False)
        with patch.object(pc, 'get_targeted_voxel') as target:
            pc.use_item(ITEM_PICKAXE_ID)
            pc.use_item(ITEM_SHEEP_EGG_ID)
            pc.use_item(ITEM_TREE_WAND_ID)
            target.assert_not_called()
        self.assertEqual(w.world[(0, 0, 0)], B('stone'))

    def test_hunger_only_advances_in_survival_and_food_restores_it(self):
        gp.update(30)
        self.assertEqual(gp.hunger, 19)
        gp.hunger = 0
        self.assertFalse(gp.update(5))
        self.assertEqual(gp.health, 19)
        gp.eat(8)
        self.assertEqual((gp.hunger, gp.health), (8, 20))
        gp.health = 1
        gp.hunger = 0
        self.assertTrue(gp.update(5))
        gp.reset(gp.CREATIVE)
        gp.update(600)
        self.assertEqual((gp.hunger, gp.health), (20, 20))

    def test_new_world_modes_and_survival_inventory_round_trip(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(sl, 'WORLDS_DIR', directory), \
                patch.object(sl, '_serialize_sheep', return_value=[]), patch.object(sl, '_restore_sheep'), \
                patch.object(w, 'generate_terrain_data'), patch.object(sl.chunks, 'unload_all_chunks'), \
                patch.object(sl.chunks, 'get_chunks_in_range', return_value=[]), \
                patch.object(sl.chunks, 'update_chunks'):
            self.assertTrue(sl.create_world('adventure', gp.SURVIVAL))
            self.assertEqual(sl._read_world_file('adventure')['game_mode'], gp.SURVIVAL)
            self.assertTrue(sl.create_world('sandbox'))
            self.assertEqual(sl._read_world_file('sandbox')['game_mode'], gp.CREATIVE)
            gp.add(ITEM_IRON_ID, 7)
            gp.add(ITEM_DONER_ID, 2)
            gp.hunger, gp.health = 9, 16
            sl.save_world_to('adventure', pc.player)
            gp.reset(gp.CREATIVE)
            pc.doners_carried = 0
            self.assertTrue(sl.load_world_from('adventure', pc.player))
            self.assertTrue(gp.survival())
            self.assertEqual(gp.quantity(ITEM_IRON_ID), 7)
            self.assertEqual(pc.doners_carried, 2)
            self.assertEqual((gp.hunger, gp.health), (9, 16))
            data = sl._read_world_file('adventure')
            del data['game_mode']
            del data['inventory']
            Path(sl.world_path('adventure')).write_text(json.dumps(data), encoding='utf-8')
            self.assertTrue(sl.load_world_from('adventure', pc.player))
            self.assertFalse(gp.survival())
            self.assertEqual(gp.inventory, {})


if __name__ == '__main__':
    unittest.main()
