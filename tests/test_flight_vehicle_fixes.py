"""Momentum, airborne abandonment, tank impacts and equipped life support."""
import unittest
from collections import defaultdict
from types import SimpleNamespace
from unittest.mock import patch
from ursina import Vec3
from blocks.block_definitions import *
from systems import airgear, vehicles, gameplay as gp, crafting
from world import dimensions
from entities import aliens, sheep
import world.world as w
import player.player_controller as pc
from test_survival_additions import MovingPlayer


class FlightVehicleFixes(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        self.player = MovingPlayer(1000)
        for module, key, value in ((pc, 'player', self.player), (pc, 'view_rig', None),
            (pc, 'mouse', SimpleNamespace(velocity=(0, 0))), (pc, 'time', SimpleNamespace(dt=.02)),
            (pc, 'held_keys', defaultdict(int)), (vehicles, 'held_keys', defaultdict(int)),
            (w, 'world_root', None), (w, 'mob_root', None), (w, 'current_mode', 'game'),
            (gp, 'game_mode', gp.SURVIVAL), (gp, 'inventory', {}), (gp, 'health', 20.),
            (gp, 'purple_doner_remaining', 0.), (dimensions, 'active', 'overworld'),
            (vehicles, '_hud', None)):
            p = patch.object(module, key, value)
            p.start()
            self.addCleanup(p.stop)
        airgear.reset()
        self.addCleanup(airgear.reset)

    def test_aerodynamic_steering_cannot_add_kinetic_energy(self):
        for velocity in (Vec3(0, -50, 0), Vec3(0, 0, 40), Vec3(10, 5, 10)):
            for pitch in (-90, -45, 0, 80):
                for yaw in (0, 90, 180):
                    result = airgear.steer_velocity(velocity, pitch, yaw, .02)
                    self.assertLessEqual(result.length_squared(), velocity.length_squared()+.001)

    def test_pull_up_climbs_briefly_spends_speed_and_stalls(self):
        gp.add(ITEM_SKYDIVE_SUIT_ID)
        airgear.use(ITEM_SKYDIVE_SUIT_ID)
        self.player.vertical_velocity = -35
        self.player.camera_pivot.rotation_x = 35
        for _ in range(200):
            self.player.update()
        bottom, speed = self.player.y, airgear._velocity.length()
        self.player.camera_pivot.rotation_x = -55
        highest, upward, stalled, descending = bottom, False, False, False
        energy = airgear._velocity.length_squared()/2+28*self.player.y
        for _ in range(250):
            self.player.update()
            highest = max(highest, self.player.y)
            upward |= self.player.vertical_velocity > 2
            stalled |= upward and airgear._velocity.length() < 12
            descending |= upward and self.player.vertical_velocity < -2
            self.assertLessEqual(airgear._velocity.length_squared()/2+28*self.player.y, energy+.1)
        self.assertTrue(upward and stalled and descending)
        self.assertGreater(highest, bottom+20)
        self.assertLess(highest, bottom+speed*speed/(2*28))
        self.assertLess(self.player.y, highest)

    def test_repeated_normal_jumps_do_not_deploy_or_create_forward_speed(self):
        gp.add(ITEM_SKYDIVE_SUIT_ID)
        airgear.use(ITEM_SKYDIVE_SUIT_ID)
        self.player.y = self.player.fall_peak_y = 1
        for x in range(-2, 3):
            for z in range(-2, 3):
                w.world[x, 0, z] = B('stone')
        self.player.grounded = True
        for _ in range(6):
            self.player.jump()
            for _ in range(60):
                self.player.update()
                self.assertFalse(airgear.gliding)
            self.assertTrue(self.player.grounded)
        self.assertAlmostEqual(self.player.z, .5)

    def test_side_turn_has_inertia_and_camera_bank_then_landing_clears_it(self):
        gp.add(ITEM_SKYDIVE_SUIT_ID)
        airgear.suit, airgear.gliding = True, True
        airgear._velocity = Vec3(0, -8, 40)
        self.player.vertical_velocity = -8
        self.player.rotation_y = 90
        self.player.update()
        self.assertGreater(airgear._velocity.x, 0)
        self.assertGreater(airgear._velocity.z, airgear._velocity.x)
        self.assertLess(airgear.bank, 0)
        airgear.stop_gliding()
        self.assertEqual(airgear.bank, 0)

    def test_unoccupied_stationary_helicopter_falls_and_lands(self):
        v = vehicles.Vehicle('helicopter', Vec3(.5, 15, .5))
        vehicles.vehicles.append(v)
        for x in range(-4, 5):
            for z in range(-4, 5):
                w.world[x, 0, z] = B('stone')
        vehicles.update(.1)
        self.assertLess(v.position.y, 15)
        self.assertLess(v.velocity.y, 0)
        for _ in range(150):
            vehicles.update(.05)
        self.assertAlmostEqual(v.position.y, 1, places=3)
        self.assertAlmostEqual(v.velocity.y, 0)

    def test_dismount_preserves_aircraft_momentum(self):
        v = vehicles.Vehicle('helicopter', Vec3(.5, 500, .5), velocity=Vec3(4, -7, 2), engine=True)
        vehicles.vehicles.append(v)
        vehicles.riding = v
        self.assertTrue(vehicles.dismount())
        self.assertEqual(v.velocity, Vec3(4, -7, 2))
        self.assertFalse(v.engine)
        vehicles.update(.1)
        self.assertLess(v.position.y, 500)

    def goat(self, z=12):
        goat = SimpleNamespace(position=Vec3(.5, 1, z), x=.5, y=1, z=z,
                               rotation_y=0, health=8., body_name='luna', enabled=True)
        aliens.aliens.append(goat)
        return goat

    def tank(self):
        gp.add(ITEM_SULFUR_ID, 3)
        v = vehicles.Vehicle('tank', Vec3(.5, 1, .5), fuel=50)
        vehicles.vehicles.append(v)
        return v

    def test_tank_hits_a_distant_creature_and_spends_ammo_once_with_cooldown(self):
        goat, v = self.goat(), self.tank()
        with patch.object(sheep, 'spawn_doner') as drop:
            vehicles.use_tool(v)
            self.assertNotIn(goat, aliens.aliens)
            drop.assert_called_once()
        self.assertEqual(gp.quantity(ITEM_SULFUR_ID), 2)
        self.assertEqual(v.fuel, 49)
        vehicles.use_tool(v)
        self.assertEqual(gp.quantity(ITEM_SULFUR_ID), 2)

    def test_tank_wall_shields_creature_but_is_destroyed(self):
        goat, v = self.goat(13), self.tank()
        for x in range(-2, 3):
            for y in range(1, 5):
                w.world[x, y, 11] = B('stone')
        with patch.object(w, 'rebuild_chunk'):
            vehicles.use_tool(v)
        self.assertEqual(goat.health, 8)
        self.assertEqual(w.world.get((0, 2, 11), 0), 0)

    def test_tank_cannot_fire_without_ammunition(self):
        goat, v = self.goat(), self.tank()
        gp.inventory.clear()
        vehicles.use_tool(v)
        self.assertEqual(goat.health, 8)
        self.assertEqual(v.fuel, 50)

    def test_lights_toggle_is_saved(self):
        v = vehicles.Vehicle('car', Vec3(.5, 1, .5))
        vehicles.vehicles.append(v)
        vehicles.riding = v
        vehicles.input('v')
        self.assertTrue(v.lights_on)
        data = vehicles.snapshot()
        with patch.object(vehicles, 'build'):
            vehicles.restore(data)
        self.assertTrue(vehicles.vehicles[0].lights_on)

    def test_space_suit_must_be_equipped_and_owned_and_roundtrips(self):
        self.assertIsNotNone(crafting.get_recipe(ITEM_SPACE_SUIT_ID))
        gp.add(ITEM_SPACE_SUIT_ID)
        self.assertFalse(airgear.space_protected())
        airgear.use(ITEM_SPACE_SUIT_ID)
        self.assertTrue(airgear.space_protected())
        data = airgear.snapshot()
        airgear.reset()
        airgear.restore(data)
        self.assertTrue(airgear.space_protected())
        gp.inventory.clear()
        self.assertFalse(airgear.space_protected())


if __name__ == '__main__':
    unittest.main()
