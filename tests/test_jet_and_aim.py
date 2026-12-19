"""Jet flight, fuel tradeoffs and third-person cannon parallax regressions."""
import unittest
import json
from collections import defaultdict
from types import SimpleNamespace
from unittest.mock import patch

from ursina import Vec3
from blocks.block_definitions import B, ITEM_SULFUR_ID, VEHICLE_ITEM_IDS
from systems import vehicles, gameplay as gp
from entities import sheep, hostiles, aliens, aquatic
from world import dimensions
import world.world as w
import player.player_controller as pc


class JetAndAimTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        for module, name, value in (
            (pc, 'player', SimpleNamespace(position=Vec3(0), y=1000, vertical_velocity=0, fall_peak_y=0)),
            (vehicles, 'held_keys', defaultdict(int)), (vehicles, '_hud', None),
            (w, 'world_root', None), (w, 'mob_root', None), (w, 'streaming_active', True),
            (gp, 'game_mode', gp.SURVIVAL), (gp, 'inventory', {}),
            (dimensions, 'active', 'overworld'), (sheep, 'sheep_list', []),
            (hostiles, 'hostile_list', []), (aliens, 'aliens', []), (aquatic, 'aquatic_list', []),
        ):
            mocked = patch.object(module, name, value)
            mocked.start()
            self.addCleanup(mocked.stop)

    def fly(self, kind, afterburner=False):
        vehicles.clear()
        v = vehicles.Vehicle(kind, Vec3(.5, 1000, .5), engine=True,
                             fuel=vehicles.SPECS[kind][3], throttle=1., afterburner=afterburner)
        vehicles.vehicles.append(v)
        vehicles.riding = v
        for _ in range(200):
            vehicles.update(.1)
        return v

    def test_jet_is_much_faster_than_propeller_and_afterburner_costs_fuel(self):
        plane = self.fly('airplane')
        jet = self.fly('jet')
        boosted = self.fly('jet', afterburner=True)
        self.assertGreater(jet.velocity.z, plane.velocity.z*2.5)
        self.assertAlmostEqual(jet.velocity.z, 180., delta=2.)
        self.assertAlmostEqual(boosted.velocity.z, 300., delta=2.)
        self.assertAlmostEqual(boosted.capacity-boosted.fuel, (jet.capacity-jet.fuel)*3., places=3)

    def test_afterburner_toggles_and_brakes_engine_cut_and_empty_tank_stop_it(self):
        v = self.fly('jet')
        self.assertTrue(vehicles.input('j'))
        self.assertTrue(vehicles.afterburner_active(v))
        vehicles.input('j')
        self.assertFalse(vehicles.afterburner_active(v))
        vehicles.input('j')
        vehicles.input('x')
        self.assertFalse(v.afterburner)
        v.afterburner, v.throttle = True, 1.
        vehicles.input('b')
        self.assertFalse(v.afterburner)
        v.engine, v.afterburner, v.fuel = True, True, .001
        vehicles.update(.1)
        self.assertEqual(v.fuel, 0)
        self.assertFalse(v.afterburner)

    def test_jet_afterburner_state_roundtrips_without_changing_existing_item_ids(self):
        self.fly('jet', afterburner=True)
        data = vehicles.snapshot()
        with patch.object(vehicles, 'build'):
            vehicles.restore(data)
        self.assertTrue(vehicles.afterburner_active(vehicles.vehicles[0]))
        self.assertEqual(VEHICLE_ITEM_IDS['airplane'], 159)
        self.assertEqual(VEHICLE_ITEM_IDS['rockcrawler'], 167)
        self.assertEqual(VEHICLE_ITEM_IDS['jet'], 174)

    def test_fixed_wing_pitch_survives_saving_and_first_piloted_update(self):
        for kind in vehicles.FIXED_WING:
            for pitch in (-45., -18., 0., 18., 45.):
                for wrapped in (False, True):
                    with self.subTest(kind=kind, pitch=pitch, wrapped=wrapped):
                        vehicles.clear()
                        original = vehicles.Vehicle(kind, Vec3(.5, 1000, .5),
                            rotation=Vec3(pitch, 35, 0), velocity=Vec3(0, 0, 55),
                            fuel=80, throttle=.6, engine=True)
                        vehicles.vehicles.append(original)
                        vehicles.riding = original
                        saved = json.loads(json.dumps(vehicles.snapshot()))
                        if wrapped:
                            saved[0]['rotation'][0] %= 360
                        vehicles.update(.02)
                        expected_position, expected_velocity = Vec3(original.position), Vec3(original.velocity)
                        with patch.object(vehicles, 'build'):
                            vehicles.restore(saved)
                        restored = vehicles.vehicles[0]
                        self.assertAlmostEqual(restored.rotation.x, pitch)
                        vehicles.riding = restored
                        vehicles.update(.02)
                        self.assertAlmostEqual(restored.rotation.x, pitch)
                        for actual, expected in zip(restored.position, expected_position):
                            self.assertAlmostEqual(actual, expected, places=5)
                        for actual, expected in zip(restored.velocity, expected_velocity):
                            self.assertAlmostEqual(actual, expected, places=5)

    def test_fast_jet_cannot_tunnel_through_a_wall(self):
        v = vehicles.Vehicle('jet', Vec3(.5, 500, .5), velocity=Vec3(0, 0, 300),
                             fuel=100, engine=True, throttle=1., afterburner=True)
        vehicles.vehicles.append(v)
        vehicles.riding = v
        for x in range(-4, 5):
            for y in range(500, 504):
                w.world[x, y, 10] = B('stone')
        w.rebuild_solid_column_tops()
        with patch.object(gp, 'damage'):
            vehicles.update(.1)
        self.assertLess(v.position.z, 7.)
        self.assertEqual(v.velocity, Vec3(0))

    def test_unloaded_hills_are_not_treated_as_empty_air_during_fast_streaming(self):
        v = vehicles.Vehicle('jet', Vec3(.5, 100, .5))
        with patch('world.terrain.profile', return_value=('mountains', 100)):
            self.assertFalse(vehicles.clear_at(v, v.position))
            self.assertTrue(vehicles.clear_at(v, Vec3(.5, 160, .5)))
        for cx in (-1, 0):
            for cz in (-1, 0):
                w.generated_chunks.add((cx, cz))
        self.assertTrue(vehicles.clear_at(v, v.position))

    def test_crosshair_on_near_creature_corrects_camera_to_barrel_parallax(self):
        v = vehicles.Vehicle('tank', Vec3(.5, 1, .5), rotation=Vec3(0, 35, 0), fuel=50)
        vehicles.vehicles.append(v)
        vehicles.riding = v
        creature = SimpleNamespace(position=Vec3(5, 1, 15))
        sheep.sheep_list.append(creature)
        eye = Vec3(0, 8, -12)
        sight = (creature.position+Vec3(0, .65, 0)-eye).normalized()
        gp.add(ITEM_SULFUR_ID)
        with patch.object(vehicles, 'camera', SimpleNamespace(world_position=eye, forward=sight)):
            origin, direction = vehicles.tank_direction(v)
            distance, hit = vehicles.tank_trace(origin, direction, 80, vehicles.tank_creatures())
            self.assertTrue(hit)
            self.assertLess(distance, 20)
            with patch.object(sheep, 'remove_sheep') as damage:
                self.assertTrue(vehicles.input('left mouse down'))
                damage.assert_called_once_with(creature, drop_doner=True)
        self.assertEqual(gp.quantity(ITEM_SULFUR_ID), 0)
        self.assertEqual(v.fuel, 49)

    def test_ground_between_chase_camera_and_turret_cannot_reverse_the_cannon(self):
        v = vehicles.Vehicle('tank', Vec3(0, 1, 0))
        vehicles.riding = v
        for x in range(-20, 21):
            for z in range(-20, 21):
                w.world[x, 0, z] = B('stone')
        for eye, look in ((Vec3(0, 8, -12), Vec3(0, -1, 1).normalized()),
                          (Vec3(12, 8, 0), Vec3(-1, -1, 0).normalized())):
            with self.subTest(look=look), patch.object(vehicles, 'camera', SimpleNamespace(world_position=eye, forward=look)):
                _, direction = vehicles.tank_direction(v)
                self.assertGreater(direction.x*look.x+direction.z*look.z, 0)
                self.assertLess(direction.y, 0)


if __name__ == '__main__':
    unittest.main()
