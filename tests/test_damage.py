"""Survival damage, temporary protection and real player landing movement."""
from collections import defaultdict
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ursina import Vec3
from blocks.block_definitions import B, WATER_ID, ITEM_DONER_ID, ITEM_PURPLE_DONER_ID
import systems.gameplay as gp
import player.player_controller as pc
import world.world as w
import entities.sheep as sheep


class FallingPlayer:
    footprint_radius = pc.MimecraftPlayer.footprint_radius
    collision_skin = pc.MimecraftPlayer.collision_skin
    max_collision_step = pc.MimecraftPlayer.max_collision_step
    gravity_acceleration = pc.MimecraftPlayer.gravity_acceleration
    void_bounce_heights = ()
    height = 1.8
    collides_at = pc.MimecraftPlayer.collides_at
    _move_axis = pc.MimecraftPlayer._move_axis
    finish_fall = pc.MimecraftPlayer.finish_fall
    try_void_bounce = pc.MimecraftPlayer.try_void_bounce
    update = pc.MimecraftPlayer.update
    jump = pc.MimecraftPlayer.jump

    def __init__(self, y):
        self.x, self.y, self.z = 0.5, y, 0.5
        self.fall_peak_y = y
        self.vertical_velocity = self.air_time = 0.0
        self.grounded = False
        self.gravity = 1
        self.speed = 5
        self.jump_height = pc.DEFAULT_JUMP_HEIGHT
        self.rotation_y = 0
        self.mouse_sensitivity = (40, 40)
        self.camera_pivot = SimpleNamespace(rotation_x=0)
        self.forward, self.right = Vec3(0, 0, 1), Vec3(1, 0, 0)
        self.void_bounce_index = 0

    def resolve_penetration(self):
        pass

    def land(self):
        pass


class DamageTests(unittest.TestCase):
    def setUp(self):
        for module, name, value in (
            (gp, 'game_mode', gp.SURVIVAL), (gp, 'inventory', {}),
            (gp, 'health', 20.0), (gp, 'hunger', 20.0),
            (gp, 'cold_exposure', 0.0), (gp, 'purple_doner_remaining', 0.0),
            (pc, 'doners_carried', 0), (pc, 'doner_meal_ages', []),
            (pc, 'doners_eaten', 0), (pc, 'doner_boost_remaining', 0),
            (pc, 'doner_flight_remaining', 0),
            (pc, 'time', SimpleNamespace(dt=0.02)),
            (pc, 'mouse', SimpleNamespace(velocity=(0, 0))),
            (pc, 'held_keys', defaultdict(int)),
        ):
            mocked = patch.object(module, name, value)
            mocked.start()
            self.addCleanup(mocked.stop)
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        for x in range(-1, 2):
            for z in range(-1, 2):
                w.world[(x, 0, z)] = B('stone')
        self.player = FallingPlayer(10)
        mocked = patch.object(pc, 'player', self.player)
        mocked.start()
        self.addCleanup(mocked.stop)

    def land_player(self):
        for _ in range(300):
            self.player.update()
            if self.player.grounded:
                return
        self.fail('Player never landed')

    def test_high_fall_damages_once_and_standing_does_not_repeat_it(self):
        self.land_player()
        self.assertAlmostEqual(gp.health, 14, places=2)
        health = gp.health
        for _ in range(30):
            self.player.update()
        self.assertEqual(gp.health, health)

    def test_short_falls_and_normal_jumps_are_safe(self):
        self.player.y = self.player.fall_peak_y = 4
        self.land_player()
        self.assertAlmostEqual(gp.health, 20, places=2)
        self.player.jump()
        self.land_player()
        self.assertEqual(gp.health, 20)

    def test_water_and_flight_cancel_the_accumulated_fall(self):
        self.player.y = 2
        w.world[(0, 2, 0)] = WATER_ID
        self.player.update()
        w.world.pop((0, 2, 0))
        self.land_player()
        self.assertEqual(gp.health, 20)
        self.player.y, self.player.fall_peak_y = 10, 100
        self.player.gravity = 0
        self.player.update()
        self.assertEqual(self.player.fall_peak_y, 10)
        self.player.y = 2
        self.player.update()
        self.player.gravity = 1
        self.land_player()
        self.assertEqual(gp.health, 20)

    def test_sneaking_and_sheep_landings_also_apply_fall_damage(self):
        self.player.y = 1
        pc.SneakChecker.keep_player_on_sneak_support(None, 0)
        self.assertAlmostEqual(gp.health, 14, places=2)
        health = gp.health
        pc.SneakChecker.keep_player_on_sneak_support(None, 0)
        self.assertEqual(gp.health, health)
        self.player.fall_peak_y = 10
        sheep.support_player_on_sheep(SimpleNamespace(y=1))
        self.assertAlmostEqual(gp.health, health - (10 - 1 - sheep.SHEEP_TOP_OFFSET - 3), places=2)
        health = gp.health
        sheep.support_player_on_sheep(SimpleNamespace(y=1))
        self.assertEqual(gp.health, health)

    def test_purple_doner_protects_real_landing_then_expires(self):
        gp.add(ITEM_PURPLE_DONER_ID, 1)
        self.assertTrue(pc.eat_doner(ITEM_PURPLE_DONER_ID))
        self.land_player()
        self.assertEqual(gp.health, 20)
        self.assertEqual(gp.quantity(ITEM_PURPLE_DONER_ID), 0)
        gp.update(gp.PURPLE_DONER_DURATION)
        self.player.y = 10
        self.player.grounded = False
        self.land_player()
        self.assertAlmostEqual(gp.health, 14, places=2)

    def test_frost_starts_at_full_exposure_and_stops_outside_condensate(self):
        gp.update(3, True)
        self.assertAlmostEqual(gp.cold_exposure, 0.9)
        self.assertEqual(gp.health, 20)
        gp.update(1, True)
        self.assertAlmostEqual(gp.health, 20 - 2 * (4 - 1 / 0.3))
        health = gp.health
        gp.update(2, False)
        self.assertEqual(gp.cold_exposure, 0)
        self.assertEqual(gp.health, health)

    def test_purple_doner_warms_protects_and_refreshes_without_stacking(self):
        gp.cold_exposure = 1
        gp.add(ITEM_PURPLE_DONER_ID, 2)
        pc.eat_doner(ITEM_PURPLE_DONER_ID)
        self.assertEqual(gp.cold_exposure, 0)
        gp.update(20, True)
        self.assertEqual(gp.health, 20)
        self.assertEqual(gp.cold_exposure, 0)
        self.assertEqual(gp.purple_doner_remaining, 10)
        pc.eat_doner(ITEM_PURPLE_DONER_ID)
        self.assertEqual(gp.purple_doner_remaining, 30)
        self.assertFalse(pc.eat_doner(ITEM_PURPLE_DONER_ID))
        gp.update(34, True)
        self.assertAlmostEqual(gp.health, 20 - 2 * (4 - 1 / 0.3))

    def test_regular_doner_and_purple_protection_do_not_prevent_starvation(self):
        pc.doners_carried = 1
        pc.eat_doner(ITEM_DONER_ID)
        self.assertEqual(gp.purple_doner_remaining, 0)
        gp.grant_purple_doner()
        gp.hunger = 0
        gp.update(5, True)
        self.assertEqual(gp.health, 19.5)

    def test_purple_doner_halves_every_other_damage_source_then_expires(self):
        sources = ('lava', 'magma', 'drowning', 'volcanic_bomb', 'lightning', 'explosion',
                   'cactus', 'jellyfish', 'eel', 'electric_eel', 'rotten_doner', 'starvation')
        gp.grant_purple_doner()
        for source in sources:
            gp.health = 20
            gp.damage(4, source)
            self.assertEqual(gp.health, 18, source)
        gp.update(gp.PURPLE_DONER_DURATION)
        gp.health = 20
        gp.damage(4, 'lava')
        self.assertEqual(gp.health, 16)

    def test_creative_has_no_fall_or_frost_damage(self):
        gp.reset(gp.CREATIVE)
        self.land_player()
        gp.update(60, True)
        self.assertEqual(gp.health, 20)

    def test_death_and_world_reset_clear_cold_and_protection(self):
        gp.health = 1
        gp.cold_exposure = 1
        self.assertTrue(gp.update(1, True))
        self.assertEqual((gp.health, gp.hunger, gp.cold_exposure), (20, 20, 0))
        gp.grant_purple_doner()
        gp.reset(gp.SURVIVAL)
        self.assertEqual((gp.cold_exposure, gp.purple_doner_remaining), (0, 0))
        gp.fall_damage(30)
        self.assertTrue(gp.update(0))


if __name__ == '__main__':
    unittest.main()
