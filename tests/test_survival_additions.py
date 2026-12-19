"""Natural sheep, swept goat collision, alien loot/effects and safe parachuting."""
import unittest
from collections import defaultdict
from types import SimpleNamespace
from unittest.mock import patch
from ursina import Vec3
from blocks.block_definitions import *
from systems import gameplay as gp, airgear, vehicles, boats, crafting
from entities import aliens, sheep
import player.player_controller as pc
import world.world as w
from world import dimensions
from test_damage import FallingPlayer


class MovingPlayer(FallingPlayer):
    @property
    def position(self):
        return Vec3(self.x, self.y, self.z)
    @position.setter
    def position(self, value):
        self.x, self.y, self.z = value


class GoatProbe:
    def __init__(self, body='frost'):
        self.position = Vec3(.5, 1, .5)
        self.body_name, self.health, self.rotation_y, self.enabled = body, 8., 0., True
        self.x, self.y, self.z = self.position
    def tick(self, dt):
        pass


class SurvivalAdditionsTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        self.player = MovingPlayer(30)
        for module, name, value in ((pc, 'player', self.player), (pc, 'mouse', SimpleNamespace(velocity=(0, 0))),
                (pc, 'time', SimpleNamespace(dt=.02)), (pc, 'held_keys', defaultdict(int)),
                (gp, 'game_mode', gp.SURVIVAL), (gp, 'inventory', {}), (gp, 'health', 20.),
                (gp, 'hunger', 20.), (gp, 'purple_doner_remaining', 0.),
                (gp, 'alien_effects', dict(rust=0., frost=0., crystal=0.)), (gp, 'damage_flash', 0.),
                (vehicles, 'riding', None), (boats, 'riding', None), (dimensions, 'active', 'frost'),
                (w, 'streaming_active', False), (w, 'selected_block', B('grass'))):
            p = patch.object(module, name, value)
            p.start()
            self.addCleanup(p.stop)
        airgear.reset()
        self.addCleanup(airgear.reset)
        for x in range(-35, 36):
            for z in range(-35, 36):
                w.world[x, 0, z] = B('grass')
        w.rebuild_solid_column_tops()

    def test_sheep_spawn_naturally_on_loaded_grass_without_egg_recipe(self):
        self.assertIsNone(crafting.get_recipe(ITEM_SHEEP_EGG_ID))
        self.assertIsNotNone(crafting.get_recipe(ITEM_PARACHUTE_ID))
        self.assertIsNotNone(crafting.get_recipe(ITEM_SKYDIVE_SUIT_ID))
        self.player.y = 1
        dimensions.active = 'overworld'
        with patch.object(sheep, 'Sheep', side_effect=lambda p: SimpleNamespace(position=p, enabled=True)):
            sheep.update_natural_spawning(4.)
            self.assertGreater(len(sheep.sheep_list), 0)
            self.assertLessEqual(len(sheep.sheep_list), 3)
            self.assertTrue(all(s.natural for s in sheep.sheep_list))
            sheep.sheep_list.clear()
        dimensions.active = 'frost'
        with patch.object(sheep, 'Sheep') as create:
            sheep.update_natural_spawning(5.)
            create.assert_not_called()

    def test_player_lands_on_goat_and_cannot_walk_through_it(self):
        goat = GoatProbe()
        aliens.aliens.append(goat)
        self.player.y = self.player.fall_peak_y = 4
        for _ in range(120):
            self.player.update()
            if self.player.grounded:
                break
        self.assertAlmostEqual(self.player.y, 2.32, places=2)
        self.assertTrue(aliens.standing_on(goat, self.player))
        self.assertTrue(self.player.collides_at(.5, 1, .5))
        self.assertFalse(self.player.collides_at(.5, 2.32, .5))

    def test_natural_sheep_do_not_spawn_underwater(self):
        dimensions.active = 'overworld'
        self.player.y = 1
        for x in range(-35, 36):
            for z in range(-35, 36):
                w.world[x, 1, z] = WATER_ID
        with patch.object(sheep, 'Sheep') as create:
            sheep.update_natural_spawning(5.)
            create.assert_not_called()

    def test_frost_goat_deals_one_health_per_second_and_stops_after_dismount(self):
        goat = GoatProbe()
        aliens.aliens.append(goat)
        self.player.y = 2.32
        with patch.object(aliens, 'spawn'):
            for _ in range(30):
                aliens.update(.1)
            self.assertAlmostEqual(gp.health, 17.)
            self.assertGreater(gp.damage_flash, 0)
            self.player.x = 6
            aliens.update(1.)
            self.assertAlmostEqual(gp.health, 17.)

    def test_each_goat_drops_one_native_doner_when_killed(self):
        self.player.y = 1
        for body, iid in zip(('ares', 'frost', 'luna'), ALIEN_DONER_IDS):
            goat = GoatProbe(body)
            aliens.aliens.append(goat)
            with patch.object(sheep, 'spawn_doner') as drop:
                for _ in range(4):
                    aliens._attack_remaining = 0
                    self.assertTrue(aliens.attack(goat))
                drop.assert_called_once_with(goat.position, iid)
                self.assertNotIn(goat, aliens.aliens)

    def test_alien_food_effects_are_distinct_and_only_real_damage_flashes(self):
        for iid in ALIEN_DONER_IDS:
            gp.add(iid)
            self.assertTrue(pc.eat_doner(iid))
        self.assertEqual(gp.alien_effects, dict(rust=30., frost=45., crystal=30.))
        gp.damage(1, 'frost_goat')
        self.assertEqual(gp.health, 20)
        self.assertEqual(gp.damage_flash, 0)
        gp.damage(8, 'attack')
        self.assertEqual(gp.health, 16)
        self.assertGreater(gp.damage_flash, 0)
        gp.fall_damage(11)
        self.assertEqual(gp.health, 15)
        pc.update_doner_effects(0)
        self.assertEqual(self.player.jump_height, 3.2)

    def test_deployed_parachute_limits_real_fall_and_lands_without_damage(self):
        dimensions.active = 'overworld'
        gp.add(ITEM_PARACHUTE_ID)
        self.player.vertical_velocity = -40
        self.assertTrue(airgear.toggle_parachute())
        for _ in range(400):
            self.player.update()
            self.assertGreaterEqual(self.player.vertical_velocity, -5.)
            if self.player.grounded:
                break
        self.assertTrue(self.player.grounded)
        self.assertEqual(gp.health, 20)
        self.assertFalse(airgear.deployed)
        self.assertEqual(gp.quantity(ITEM_PARACHUTE_ID), 1)

    def test_wingsuit_glides_and_parachute_can_take_over(self):
        dimensions.active = 'overworld'
        gp.add(ITEM_SKYDIVE_SUIT_ID)
        gp.add(ITEM_PARACHUTE_ID)
        self.assertTrue(airgear.use(ITEM_SKYDIVE_SUIT_ID))
        self.player.vertical_velocity = -50
        self.player.update()
        self.assertTrue(airgear.gliding)
        self.assertLess(self.player.vertical_velocity, -15)  # opening preserves the dive's momentum
        self.assertGreater(self.player.z, .5)
        self.assertTrue(airgear.toggle_parachute())
        self.player.update()
        self.assertEqual(self.player.vertical_velocity, -5)


if __name__ == '__main__':
    unittest.main()
