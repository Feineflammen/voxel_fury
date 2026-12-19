"""Mining progression, individual wear, food batches, night combat and beds."""
import json
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ursina import Vec3
from blocks.block_definitions import *
from systems import gameplay as gp, item_state as items, tools, beds, day_night, crafting
from entities import hostiles
import player.player_controller as pc
import world.world as w
import world.save_load as sl


class SurvivalTests(unittest.TestCase):
    def setUp(self):
        for module, name, value in (
            (gp, 'inventory', {}), (gp, 'game_mode', gp.SURVIVAL),
            (gp, 'health', 20), (gp, 'hunger', 20), (gp, 'notice', None),
            (pc, 'doners_carried', 0), (w, 'current_mode', 'game'), (w, 'world_root', None),
            (w, 'selected_block', B('dirt')), (items, 'food_batches', {}),
            (items, 'tool_uses', {}), (items, 'play_seconds', 0.0),
            (hostiles, 'hostile_list', []), (hostiles, '_attack_remaining', 0),
            (day_night, '_time_of_day', 0.12),
        ):
            mocked = patch.object(module, name, value)
            mocked.start()
            self.addCleanup(mocked.stop)
        for target in ('world.world.rebuild_chunk', 'world.world.rebuild_plant_chunk',
                       'player.player_controller.update_hand_item', 'ui.menu.update_sel_text'):
            mocked = patch(target)
            mocked.start()
            self.addCleanup(mocked.stop)
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        self.player = SimpleNamespace(x=5, y=1, z=5, height=1.8, footprint_radius=0.32,
            collision_skin=0.001, rotation_x=0, rotation_y=0, rotation_z=0,
            collides_at=lambda *args: False, world_position=Vec3(5, 1, 5))
        mocked = patch.object(pc, 'player', self.player)
        mocked.start()
        self.addCleanup(mocked.stop)
        for x in range(-3, 9):
            for z in range(-3, 9):
                w.set_block(x, 0, z, B('dirt'), rebuild=False)

    def equip(self, tool):
        gp.add(tool)
        w.selected_block = tool

    def test_all_tiers_and_native_tiers_obey_the_same_minimum(self):
        self.assertEqual([PICKAXE_TIERS[iid] for iid in PICKAXE_IDS], list(range(1, 8)))
        self.assertEqual([PICKAXE_TIERS[purple_content(iid)] for iid in PICKAXE_IDS], list(range(8, 15)))
        for native in (lambda iid: iid, purple_content):
            for name, required in (('stone', 1), ('coal_ore', 1), ('copper_ore', 2),
                                   ('iron_ore', 3), ('gold_ore', 4), ('diamond_ore', 5), ('emerald_ore', 6)):
                bid = native(B(name))
                threshold = required + (7 if bid in BASE_CONTENT else 0)
                self.assertFalse(tools.can_mine(bid, B('dirt')))
                for iid, tier in PICKAXE_TIERS.items():
                    gp.inventory.clear()
                    self.assertFalse(tools.can_mine(bid, iid))
                    gp.add(iid)
                    self.assertEqual(tools.can_mine(bid, iid), tier >= threshold)

    def test_failed_mining_keeps_block_and_durability_success_uses_one(self):
        self.equip(ITEM_WOOD_PICKAXE_ID)
        w.set_block(0, 1, 0, B('iron_ore'), rebuild=False)
        self.assertFalse(pc.mine_block((0, 1, 0)))
        self.assertEqual(items.remaining_uses(ITEM_WOOD_PICKAXE_ID), TOOL_DURABILITY[ITEM_WOOD_PICKAXE_ID])
        self.assertEqual(w.world[(0, 1, 0)], B('iron_ore'))
        w.set_block(0, 1, 0, B('stone'), rebuild=False)
        self.assertTrue(pc.mine_block((0, 1, 0)))
        self.assertEqual(gp.quantity(B('stone')), 1)
        self.assertEqual(items.remaining_uses(ITEM_WOOD_PICKAXE_ID), TOOL_DURABILITY[ITEM_WOOD_PICKAXE_ID] - 1)

    def test_full_progression_starts_with_bare_hands_in_both_dimensions(self):
        for native in (lambda iid: iid, purple_content):
            gp.inventory.clear()
            items.reset()
            w.selected_block = B('dirt')

            def gather(bid, count):
                for _ in range(count):
                    w.set_block(0, 1, 0, native(bid), rebuild=False)
                    self.assertTrue(pc.mine_block((0, 1, 0)))

            gather(B('wood'), 7)
            for _ in range(4):
                self.assertTrue(crafting.craft(native(ITEM_STICK_ID)))
            self.assertTrue(crafting.craft(native(ITEM_WOOD_PICKAXE_ID)))
            w.selected_block = native(ITEM_WOOD_PICKAXE_ID)
            gather(B('stone'), 3)
            self.assertTrue(crafting.craft(native(ITEM_STONE_PICKAXE_ID)))
            w.selected_block = native(ITEM_STONE_PICKAXE_ID)
            gather(B('coal_ore'), 18)
            for _ in range(18):
                self.assertTrue(crafting.craft(native(ITEM_COAL_ID)))
            for ore, material, pickaxe in (
                ('copper_ore', ITEM_COPPER_ID, ITEM_COPPER_PICKAXE_ID),
                ('iron_ore', ITEM_IRON_ID, ITEM_IRON_PICKAXE_ID),
                ('gold_ore', ITEM_GOLD_ID, ITEM_GOLD_PICKAXE_ID),
                ('diamond_ore', ITEM_DIAMOND_ID, ITEM_PICKAXE_ID),
                ('emerald_ore', ITEM_EMERALD_ID, ITEM_EMERALD_PICKAXE_ID),
            ):
                gather(B(ore), 3)
                for _ in range(3):
                    self.assertTrue(crafting.craft(native(material)))
                self.assertTrue(crafting.craft(native(pickaxe)))
                w.selected_block = native(pickaxe)
            self.assertEqual(gp.quantity(native(ITEM_EMERALD_PICKAXE_ID)), 1)

    def test_breaking_last_pickaxe_cannot_continue_area_mining(self):
        self.equip(ITEM_PICKAXE_ID)
        items.tool_uses[ITEM_PICKAXE_ID] = [1]
        for x in (-1, 0, 1):
            for z in (-1, 0, 1):
                w.set_block(x, 1, z, B('stone'), rebuild=False)
        with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(0, 1, 0), Vec3(0, 2, 0), 2)):
            pc.use_item(ITEM_PICKAXE_ID)
            from systems import actions
            actions.update(10)
        self.assertEqual(gp.quantity(ITEM_PICKAXE_ID), 0)
        self.assertEqual(gp.quantity(B('stone')), 1)
        self.assertEqual(sum(w.world.get((x, 1, z)) == B('stone') for x in (-1, 0, 1) for z in (-1, 0, 1)), 8)

    def test_tools_in_a_stack_have_separate_lifetimes(self):
        gp.add(ITEM_WOOD_PICKAXE_ID, 2)
        maximum = TOOL_DURABILITY[ITEM_WOOD_PICKAXE_ID]
        for _ in range(maximum):
            items.wear(ITEM_WOOD_PICKAXE_ID)
        self.assertEqual(gp.quantity(ITEM_WOOD_PICKAXE_ID), 1)
        self.assertEqual(items.remaining_uses(ITEM_WOOD_PICKAXE_ID), maximum)
        gp.reset(gp.CREATIVE)
        gp.add(ITEM_WOOD_PICKAXE_ID)
        items.wear(ITEM_WOOD_PICKAXE_ID, maximum * 5)
        self.assertEqual(items.remaining_uses(ITEM_WOOD_PICKAXE_ID), maximum)

    def test_buckets_keep_wear_when_filled_emptied_and_broken(self):
        gp.add(ITEM_BUCKET_ID)
        items.tool_uses[ITEM_BUCKET_ID] = [2]
        items.swap_bucket(ITEM_BUCKET_ID, ITEM_WATER_BUCKET_ID)
        self.assertEqual(items.remaining_uses(ITEM_WATER_BUCKET_ID), 1)
        items.swap_bucket(ITEM_WATER_BUCKET_ID, ITEM_BUCKET_ID)
        self.assertEqual((gp.quantity(ITEM_BUCKET_ID), gp.quantity(ITEM_WATER_BUCKET_ID)), (0, 0))

    def test_every_food_spoils_after_exactly_one_hour_of_active_time(self):
        for iid in FOOD_IDS:
            gp.add(iid, 2)
        items.advance(3599)
        self.assertTrue(all(gp.quantity(iid) == 2 for iid in FOOD_IDS))
        items.advance(1)
        self.assertTrue(all(gp.quantity(iid) == 0 for iid in FOOD_IDS))
        for iid in FOOD_IDS:
            self.assertFalse(gp.available(iid))

    def test_new_food_does_not_refresh_older_food_and_oldest_is_eaten_first(self):
        gp.add(ITEM_BREAD_ID, 2)
        items.advance(1800)
        gp.add(ITEM_BREAD_ID)
        gp.consume(ITEM_BREAD_ID)
        items.advance(1800)
        self.assertEqual(gp.quantity(ITEM_BREAD_ID), 1)
        self.assertEqual(items.freshness(ITEM_BREAD_ID), 1800)
        self.assertFalse(crafting.can_craft(ITEM_DONER_ID))

    def test_old_food_pickups_keep_only_their_remaining_freshness(self):
        gp.add(ITEM_DONER_ID, fresh_for=10)
        items.advance(9)
        self.assertEqual(gp.quantity(ITEM_DONER_ID), 1)
        items.advance(1)
        self.assertEqual(gp.quantity(ITEM_DONER_ID), 0)
        self.assertFalse(pc.eat_doner())

    def test_wear_and_freshness_round_trip_in_real_save_files(self):
        self.equip(ITEM_STONE_PICKAXE_ID)
        items.wear(ITEM_STONE_PICKAXE_ID, 12)
        gp.add(ITEM_PURPLE_DONER_ID, 2)
        items.advance(3540)
        with tempfile.TemporaryDirectory() as directory, patch.object(sl, 'WORLDS_DIR', directory), \
                patch.object(sl, '_serialize_sheep', return_value=[]), patch.object(sl, '_restore_sheep'), \
                patch.object(w, 'generate_terrain_data'), patch.object(sl.chunks, 'unload_all_chunks'), \
                patch.object(sl.chunks, 'get_chunks_in_range', return_value=[]), patch.object(sl.chunks, 'update_chunks'):
            sl.save_world_to('lifetimes', self.player)
            gp.reset(gp.CREATIVE)
            self.assertTrue(sl.load_world_from('lifetimes', self.player))
        self.assertEqual(items.freshness(ITEM_PURPLE_DONER_ID), 60)
        self.assertEqual(items.remaining_uses(ITEM_STONE_PICKAXE_ID), TOOL_DURABILITY[ITEM_STONE_PICKAXE_ID] - 12)
        items.advance(60)
        self.assertEqual(gp.quantity(ITEM_PURPLE_DONER_ID), 0)

    def test_legacy_inventory_gets_full_durability_and_an_hour_once(self):
        gp.inventory.update({ITEM_PICKAXE_ID: 1, ITEM_BREAD_ID: 2})
        items.restore()
        self.assertEqual(items.remaining_uses(ITEM_PICKAXE_ID), TOOL_DURABILITY[ITEM_PICKAXE_ID])
        self.assertEqual(items.freshness(ITEM_BREAD_ID), 3600)
        snapshot = json.loads(json.dumps(items.snapshot()))
        items.restore(snapshot)
        items.advance(3600)
        self.assertEqual(gp.quantity(ITEM_BREAD_ID), 0)

    def test_bed_requires_two_cells_and_mines_as_one_item_from_either_half(self):
        for native in (lambda iid: iid, purple_content):
            bed = native(DONER_BED_ID)
            gp.add(bed)
            self.assertTrue(beds.place((0, 1, 0), bed))
            self.assertEqual(w.world[(0, 1, 1)], native(DONER_BED_HEAD_ID))
            self.assertEqual(gp.quantity(bed), 0)
            self.assertTrue(beds.remove((0, 1, 1)))
            self.assertNotIn((0, 1, 0), w.world)
            self.assertNotIn((0, 1, 1), w.world)
            self.assertEqual(gp.quantity(bed), 1)
        w.set_block(0, 1, 1, B('wood'), rebuild=False)
        before = dict(w.world)
        self.assertFalse(beds.place((0, 1, 0), DONER_BED_ID))
        self.assertEqual(w.world, before)

    def test_sleep_skips_night_without_aging_food_or_keeping_monsters(self):
        self.player.x, self.player.z = 2, 1
        gp.add(DONER_BED_ID)
        gp.add(ITEM_BREAD_ID)
        beds.place((0, 1, 0), DONER_BED_ID)
        self.assertFalse(beds.sleep((0, 1, 0)))
        day_night.set_time_of_day(0.8)
        enemy = SimpleNamespace(enabled=True)
        hostiles.hostile_list.append(enemy)
        self.assertTrue(beds.sleep((0, 1, 1)))
        from systems import actions
        self.assertTrue(day_night.is_night())
        actions.update(1.5)
        self.assertTrue(day_night.is_night())
        actions.update(3)
        self.assertFalse(day_night.is_night())
        self.assertEqual(hostiles.hostile_list, [])
        self.assertEqual(items.freshness(ITEM_BREAD_ID), 3600)

    def enemy(self, kind='zombie', x=4, z=5):
        return SimpleNamespace(x=x, y=1, z=z, kind=kind, health=10, fuse=0.0,
            attack_remaining=0, speed=0, body=SimpleNamespace(color=None), walk_phase=0,
            legs=[], enabled=True)

    def test_zombies_hurt_on_cooldown_and_walls_block_their_attacks(self):
        enemy = self.enemy()
        hostiles.HostileSheep.update_hostile(enemy, 0.1)
        self.assertEqual(gp.health, 17)
        hostiles.HostileSheep.update_hostile(enemy, 0.1)
        self.assertEqual(gp.health, 17)
        w.set_block(4, 1, 5, B('stone'), rebuild=False)
        w.set_block(4, 2, 5, B('stone'), rebuild=False)
        enemy.attack_remaining = 0
        hostiles.HostileSheep.update_hostile(enemy, 0.1)
        self.assertEqual(gp.health, 17)

    def test_exploders_stay_grounded_and_deal_damage(self):
        enemy = self.enemy('exploder')
        enemy.fuse = hostiles.FUSE_SECONDS - 0.05
        hostiles.hostile_list.append(enemy)
        with patch.object(hostiles, 'ExplosionEffect'):
            hostiles.HostileSheep.update_hostile(enemy, 0.1)
        self.assertEqual(enemy.y, 1)
        self.assertLess(gp.health, 20)
        self.assertNotIn(enemy, hostiles.hostile_list)

    def test_survival_checks_cave_spawns_by_day_and_night_and_respects_cap(self):
        with patch.object(hostiles, 'spawn') as spawn:
            hostiles.update(20)
            spawn.assert_called_once()
            spawn.reset_mock()
            day_night.set_time_of_day(0.8)
            hostiles.update(20)
            spawn.assert_called_once()
            spawn.reset_mock()
            gp.game_mode = gp.CREATIVE
            hostiles.update(20)
            spawn.assert_not_called()
        hostiles.hostile_list.extend([SimpleNamespace(enabled=True)] * hostiles.MAX_HOSTILES)
        self.assertIsNone(hostiles.spawn())

    def test_daylight_despawns_hostiles_and_day_clock_can_be_paused(self):
        hostiles.hostile_list.append(self.enemy())
        hostiles.update(0)
        self.assertFalse(hostiles.hostile_list)
        time = day_night.get_time_of_day()
        day_night.update(600, active=False)
        self.assertEqual(day_night.get_time_of_day(), time)
        day_night.update(300)
        self.assertTrue(day_night.is_night())


if __name__ == '__main__':
    unittest.main()
