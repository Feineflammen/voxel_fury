"""Elapsed actions, interruptions, hostile loot, harmful food and twilight."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from ursina import Vec3
from blocks.block_definitions import *
from systems import actions, gameplay as gp, tools, day_night
from entities import sheep, hostiles
import player.player_controller as pc
import world.world as w


class ActionTests(unittest.TestCase):
    def setUp(self):
        for module, name, value in (
            (w, 'world_root', None), (w, 'current_mode', 'game'), (w, 'world', {}),
            (w, 'selected_block', B('dirt')), (gp, 'game_mode', gp.SURVIVAL),
            (gp, 'inventory', {}), (gp, 'health', 20), (gp, 'hunger', 4),
            (gp, 'purple_doner_remaining', 0.),
            (pc, 'doners_carried', 0), (pc, 'hand_lure', None),
            (pc, 'player', SimpleNamespace(x=0, y=1, z=0, world_position=Vec3(0, 1, 0))),
            (hostiles, 'hostile_list', []), (hostiles, '_attack_remaining', 0),
            (sheep, 'sheep_list', []),
        ):
            mocked = patch.object(module, name, value)
            mocked.start()
            self.addCleanup(mocked.stop)
        actions.cancel()
        self.addCleanup(actions.cancel)
        for target in ('player.player_controller.update_hand_item', 'ui.menu.update_sel_text'):
            mocked = patch(target)
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_tool_upgrades_strictly_reduce_time(self):
        for iid in PICKAXE_TIERS:
            gp.add(iid)
        durations = [tools.mining_seconds(B('stone'), iid) for iid in PICKAXE_TIERS]
        self.assertTrue(all(a > b for a, b in zip(durations, durations[1:])), durations)

    def test_mining_only_completes_after_duration_and_release_cancels(self):
        pos = (0, 1, 3)
        w.world[pos] = B('dirt')
        with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(*pos), None, 3)), \
                patch.object(pc, 'mine_block') as mine:
            actions.start_mining(pos)
            actions.update(.2)
            mine.assert_not_called()
            actions.release('left mouse')
            actions.update(10)
            mine.assert_not_called()
            actions.start_mining(pos)
            actions.update(1)
            mine.assert_called_once_with(pos)

    def test_looking_away_or_changing_tool_cancels_mining(self):
        pos = (0, 1, 3)
        w.world[pos] = B('dirt')
        with patch.object(pc, 'mine_block') as mine:
            actions.start_mining(pos)
            with patch.object(pc, 'get_targeted_voxel', return_value=(None, None, None)):
                actions.update(10)
            self.assertFalse(actions.busy())
            mine.assert_not_called()
            actions.start_mining(pos)
            w.selected_block = B('wood')
            actions.update(10)
            self.assertFalse(actions.busy())
            mine.assert_not_called()

    def test_bread_takes_time_and_eats_exactly_one(self):
        gp.add(ITEM_BREAD_ID, 2)
        w.selected_block = ITEM_BREAD_ID
        pc.use_item(ITEM_BREAD_ID)
        actions.update(actions.EAT_SECONDS - .1)
        self.assertEqual(gp.quantity(ITEM_BREAD_ID), 2)
        self.assertEqual(gp.hunger, 4)
        actions.update(.11)
        self.assertEqual(gp.quantity(ITEM_BREAD_ID), 1)
        self.assertEqual(gp.hunger, 9)

    def test_cancel_eating_keeps_food_and_hunger(self):
        gp.add(ITEM_MEAT_ID)
        w.selected_block = ITEM_MEAT_ID
        pc.use_item(ITEM_MEAT_ID)
        actions.update(.5)
        actions.release('right mouse')
        actions.update(5)
        self.assertEqual(gp.quantity(ITEM_MEAT_ID), 1)
        self.assertEqual(gp.hunger, 4)

    def test_regular_and_purple_doner_are_instant(self):
        for iid in (ITEM_DONER_ID, ITEM_PURPLE_DONER_ID):
            gp.add(iid)
            w.selected_block = iid
            pc.use_item(iid)
            self.assertEqual(gp.quantity(iid), 0)
            self.assertFalse(actions.busy())

    def test_rotten_doner_deals_exactly_one_damage_without_healing(self):
        gp.add(ITEM_ROTTEN_DONER_ID)
        w.selected_block = ITEM_ROTTEN_DONER_ID
        pc.use_item(ITEM_ROTTEN_DONER_ID)
        self.assertEqual(gp.health, 20)
        actions.update(actions.EAT_SECONDS)
        self.assertEqual(gp.health, 19)
        self.assertEqual(gp.hunger, 4)
        self.assertEqual(gp.quantity(ITEM_ROTTEN_DONER_ID), 0)

    def test_explosive_doner_is_fatal(self):
        gp.add(ITEM_EXPLOSIVE_DONER_ID)
        w.selected_block = ITEM_EXPLOSIVE_DONER_ID
        pc.use_item(ITEM_EXPLOSIVE_DONER_ID)
        with patch.object(sheep, 'ExplosionEffect') as explosion:
            actions.update(actions.EAT_SECONDS)
        explosion.assert_called_once()
        self.assertEqual(gp.health, 0)
        self.assertEqual(gp.quantity(ITEM_EXPLOSIVE_DONER_ID), 0)

    def test_killed_hostiles_drop_their_specific_doner(self):
        for kind, iid in (('zombie', ITEM_ROTTEN_DONER_ID), ('exploder', ITEM_EXPLOSIVE_DONER_ID)):
            hostiles._attack_remaining = 0
            enemy = SimpleNamespace(x=0, y=1, z=2, health=1, kind=kind, enabled=True)
            hostiles.hostile_list.append(enemy)
            with patch.object(sheep, 'spawn_doner') as drop, patch.object(w, 'enqueue_destroy'):
                self.assertTrue(hostiles.attack(enemy))
                drop.assert_called_once_with(Vec3(0, 1, 2), iid)
                hostiles.attack(enemy)
                self.assertEqual(drop.call_count, 1)
            self.assertFalse(enemy.enabled)

    def test_lightning_kills_and_drops_once(self):
        animal = SimpleNamespace(enabled=True, world_position=Vec3(0, 1, 2))
        sheep.sheep_list.append(animal)
        with patch.object(sheep, 'LightningEffect'), patch.object(sheep, 'spawn_doner') as drop, \
                patch.object(w, 'enqueue_destroy'):
            self.assertTrue(sheep.strike_by_lightning(animal))
            self.assertFalse(sheep.strike_by_lightning(animal))
            drop.assert_called_once()
        self.assertFalse(animal.enabled)

    def test_both_twilight_boundaries_are_continuous(self):
        for phase in (0, .5, 1):
            self.assertAlmostEqual(day_night.daylight_at(phase), .5)
            before = day_night.daylight_at(phase - .0001)
            after = day_night.daylight_at(phase + .0001)
            self.assertLess(abs(before - after), .01)
        self.assertEqual(day_night.daylight_at(.25), 1)
        self.assertEqual(day_night.daylight_at(.75), 0)


if __name__ == '__main__':
    unittest.main()
