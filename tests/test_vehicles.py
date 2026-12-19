"""Physical invariants, power conservation and separate planetary terrain."""
import math
import unittest
from unittest.mock import patch, Mock
from types import SimpleNamespace
from ursina import Vec3
from systems import vehicles, power, gameplay as gp, day_night
from world import planets, dimensions, terrain
from blocks.block_definitions import B, VEHICLE_ITEM_IDS
import world.world as w
import player.player_controller as pc


class PlayerProbe:
    height, footprint_radius, collision_skin = 1.8, .32, .001
    collides_at = pc.MimecraftPlayer.collides_at

    def __init__(self):
        self.position = Vec3(.5, 1.8, .5)
        self.gravity = self.speed = 0.

    @property
    def position(self):
        return Vec3(self.x, self.y, self.z)

    @position.setter
    def position(self, value):
        self.x, self.y, self.z = value


class VehicleTerrainTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        self.player = PlayerProbe()
        for module, name, value in ((pc, 'player', self.player), (pc, 'view_rig', None),
                                    (w, 'world_root', None), (w, 'mob_root', None),
                                    (w, 'streaming_active', False), (vehicles, '_hud', None)):
            p = patch.object(module, name, value)
            p.start()
            self.addCleanup(p.stop)
        controls = patch.dict(vehicles.held_keys, {key: 0 for key in
            ('w', 's', 'a', 'd', 'space', 'left shift', 'right shift', 'left control')})
        controls.start()
        self.addCleanup(controls.stop)
        for x in range(-10, 11):
            for z in range(-10, 81):
                w.world[x, 0, z] = B('stone')

    def vehicle(self, kind='car', yaw=0):
        v = vehicles.Vehicle(kind, Vec3(.5, 1, .5), rotation=Vec3(0, yaw, 0), fuel=60, engine=True)
        vehicles.vehicles.append(v)
        vehicles.riding = v
        return v

    def test_every_ground_vehicle_drives_up_a_full_block(self):
        for x in range(-10, 11):
            for z in range(4, 81):
                w.world[x, 1, z] = B('stone')
        for kind in vehicles.SPECS:
            if kind in vehicles.AIRCRAFT:
                continue
            with self.subTest(kind=kind):
                vehicles.clear()
                v = self.vehicle(kind)
                vehicles.held_keys['w'] = 1
                for _ in range(180):
                    vehicles.update(1/60)
                self.assertGreater(v.position.z, 5)
                self.assertAlmostEqual(v.position.y, 2)
                self.assertTrue(vehicles.clear_at(v, v.position))

    def test_rotated_vehicle_steps_and_full_footprint_detects_front_edge(self):
        v = self.vehicle(yaw=90)
        for z in range(-3, 4):
            w.world[2, 1, z] = B('stone')
        point = vehicles.ground_position(v, Vec3(.6, 1, .5))
        self.assertIsNotNone(point)
        self.assertEqual(point.y, 2)

    def test_rockcrawler_climbs_three_blocks_but_not_four(self):
        v = self.vehicle('rockcrawler')
        for x in range(-5, 6):
            for z in range(3, 20):
                for y in range(1, 4):
                    w.world[x, y, z] = B('stone')
        point = vehicles.ground_position(v, Vec3(.5, 1, 1.3))
        self.assertEqual(point.y, 4)
        car = vehicles.Vehicle('car', Vec3(.5, 1, .5))
        self.assertIsNone(vehicles.ground_position(car, Vec3(.5, 1, 1.6)))
        for x in range(-5, 6):
            for z in range(3, 20):
                w.world[x, 4, z] = B('stone')
        self.assertIsNone(vehicles.ground_position(v, Vec3(.5, 1, 1.3)))

    def test_rockcrawler_pitch_and_roll_follow_independent_wheel_heights(self):
        from systems.rockcrawler import terrain_pose
        v = self.vehicle('rockcrawler')
        for x in range(-5, 6):
            for y in range(1, 4):
                w.world[x, y, 1] = B('stone')
                w.world[x, y, 2] = B('stone')
        v.position.y = 4
        pitch, roll, height = terrain_pose(v)
        self.assertLess(pitch, -40)
        self.assertAlmostEqual(roll, 0)
        self.assertAlmostEqual(height, 2.5)
        v.rotation.y = 90
        pitch, roll, _ = terrain_pose(v)
        self.assertAlmostEqual(pitch, 0)
        self.assertGreater(abs(roll), 40)

    def test_half_blocks_and_step_down_use_actual_collision_heights(self):
        v = self.vehicle()
        for x in range(-2, 3):
            w.world[x, 1, 2] = B('oak_slab')
        point = vehicles.ground_position(v, Vec3(.5, 1, .6))
        self.assertAlmostEqual(point.y, 1.5)
        v.position = Vec3(.5, 2, 6)
        point = vehicles.ground_position(v, Vec3(.5, 2, 6.2))
        self.assertAlmostEqual(point.y, 1)

    def test_two_block_wall_and_low_ceiling_stop_vehicle(self):
        v = self.vehicle()
        for x in range(-2, 3):
            for y in (1, 2):
                w.world[x, y, 2] = B('stone')
        self.assertIsNone(vehicles.ground_position(v, Vec3(.5, 1, .6)))
        for x in range(-2, 3):
            w.world.pop((x, 2, 2))
            w.world[x, 4, 0] = B('stone')
        self.assertIsNone(vehicles.ground_position(v, Vec3(.5, 1, .6)))

    def test_exit_searches_front_when_both_sides_are_blocked(self):
        v = self.vehicle()
        for x in (-2, 2):
            for y in range(1, 5):
                for z in range(-2, 3):
                    w.world[x, y, z] = B('stone')
        self.assertTrue(vehicles.dismount())
        self.assertIsNone(vehicles.riding)
        self.assertLess(self.player.z, -1.5)
        self.assertEqual(self.player.y, 1)
        self.assertGreater(self.player.speed, 0)
        self.assertGreater(self.player.gravity, 0)
        self.assertFalse(self.player.collides_at(*self.player.position))
        self.assertFalse(v.engine)
        self.assertEqual(v.velocity, Vec3(0))

    def test_exit_finds_raised_ground_and_respects_vehicle_yaw(self):
        v = self.vehicle(yaw=90)
        for x in range(-10, 11):
            for z in range(-10, 81):
                w.world[x, 1, z] = B('stone')
        self.assertTrue(vehicles.dismount())
        self.assertEqual(self.player.y, 2)
        self.assertGreater(self.player.z, 1.5)
        self.assertFalse(self.player.collides_at(*self.player.position))

    def test_blocked_exit_keeps_driver_and_reports_reason(self):
        v = self.vehicle()
        for x in range(-6, 7):
            for z in range(-6, 7):
                for y in range(1, 6):
                    w.world[x, y, z] = B('stone')
        with patch.object(gp, 'message') as message:
            self.assertFalse(vehicles.dismount())
            message.assert_called_once_with('vehicle_exit_blocked')
        self.assertIs(vehicles.riding, v)

    def test_shift_exits_every_vehicle_on_either_shift_key(self):
        for kind in vehicles.SPECS:
            for key in ('left shift', 'right shift', 'z'):
                vehicles.clear()
                self.vehicle(kind)
                self.assertTrue(vehicles.input(key))
                self.assertIsNone(vehicles.riding, (kind, key))

    def test_player_controller_does_not_push_driver_into_terrain(self):
        self.vehicle()
        driver = SimpleNamespace(rotation_y=0., mouse_sensitivity=(1, 1),
            camera_pivot=SimpleNamespace(rotation_x=0.), vertical_velocity=10., resolve_penetration=Mock())
        with patch.object(pc, 'mouse', SimpleNamespace(velocity=(0., 0.))):
            pc.MimecraftPlayer.update(driver)
        driver.resolve_penetration.assert_not_called()
        self.assertEqual(driver.vertical_velocity, 0)

    def test_reverse_steering_changes_yaw_opposite_to_forward(self):
        for speed, sign in ((3, 1), (-3, -1)):
            vehicles.clear()
            v = self.vehicle()
            v.velocity = Vec3(0, 0, speed)
            vehicles.held_keys['d'] = 1
            vehicles.update(.1)
            self.assertGreater(v.rotation.y*sign, 0)

    def test_fixed_wing_aircraft_accelerate_on_runway_and_take_off(self):
        # Keep the runway/world long enough to reach takeoff speed.
        for x in range(-6, 7):
            for z in range(81, 450):
                w.world[x, 0, z] = B('stone')
        for kind in vehicles.FIXED_WING:
            with self.subTest(kind=kind):
                vehicles.clear()
                v = self.vehicle(kind)
                v.throttle = 1
                for _ in range(600):
                    vehicles.update(1/60)
                self.assertGreater(v.position.z, 50)
                self.assertGreater(v.position.y, 4)
                self.assertGreater(v.velocity.z, 20)

    def test_every_aircraft_can_exit_on_ground_and_in_motion_in_air(self):
        for kind in vehicles.AIRCRAFT:
            for height in (1, 600):
                with self.subTest(kind=kind, height=height):
                    vehicles.clear()
                    v = self.vehicle(kind)
                    v.position.y = height
                    v.velocity = Vec3(0, 20, 20)
                    self.assertTrue(vehicles.input('z'))
                    self.assertIsNone(vehicles.riding)
                    self.assertFalse(self.player.collides_at(*self.player.position))
                    self.assertGreater(self.player.gravity, 0)
                    if height == 600:
                        self.assertFalse(self.player.grounded)

    def test_control_reduces_rocket_thrust_and_cutoff_stops_fuel_burn(self):
        v = self.vehicle('rocket')
        v.position.y = 500
        v.stage, v.throttle = 1, 1
        vehicles.held_keys['left control'] = 1
        vehicles.update(.25)
        self.assertAlmostEqual(v.throttle, .85)
        vehicles.input('x')
        fuel, speed = v.fuel, v.velocity.y
        vehicles.update(.1)
        self.assertEqual(v.throttle, 0)
        self.assertEqual(v.fuel, fuel)
        self.assertLess(v.velocity.y, speed)

    def test_reducing_throttle_also_reduces_fast_rocket_momentum(self):
        v = self.vehicle('rocket')
        v.position.y = 5000
        v.velocity = Vec3(0, 250, 0)
        v.stage, v.throttle = 1, 1
        vehicles.held_keys['left control'] = 1
        vehicles.update(.25)
        self.assertLess(v.velocity.y, 225)
        vehicles.input('x')
        self.assertEqual(v.velocity.length(), 0)
        vehicles.update(.25)
        self.assertLess(v.velocity.y, 0)

    def test_destination_prompt_opens_once_at_10000_and_can_rearm(self):
        from ui import flight_menu
        v = self.vehicle('rocket')
        v.ground = 1
        with patch.object(flight_menu, 'open') as prompt:
            for height in (9999, 10001, 10002, 9900, 10001):
                v.position = Vec3(.5, height, .5)
                vehicles.update(0)
            self.assertEqual(prompt.call_count, 2)

    def test_high_altitude_uses_streamed_column_bounds_instead_of_hull_sweeps(self):
        v = self.vehicle('rocket')
        v.destination_prompted = True
        v.position.y = 12000
        v.velocity = Vec3(0, 500, 0)
        with patch.object(w, 'streaming_active', True), patch.object(vehicles, 'clear_at') as hull:
            vehicles.update(.1)
            hull.assert_not_called()


class FlightTests(unittest.TestCase):
    def test_circular_orbit_remains_stable_without_fuel(self):
        radius, gravity = 6000., 9.81
        r = radius+500
        v = vehicles.Vehicle('rocket', Vec3(0, 500, 0), velocity=Vec3(math.sqrt(gravity*radius*radius/r), 0, 0))
        # Disable drag by testing on the large-radius orbit above atmosphere.
        r = radius+15000
        v.position = Vec3(0, 15000, 0)
        v.velocity = Vec3(math.sqrt(gravity*radius*radius/r), 0, 0)
        for _ in range(6000):
            vehicles.rocket_step(v, .01, gravity, radius)
        altitude, peri, apo = vehicles.orbit(v, gravity, radius)
        self.assertAlmostEqual(altitude, 15000, delta=2)
        self.assertAlmostEqual(peri, 15000, delta=5)
        self.assertAlmostEqual(apo, 15000, delta=5)
        self.assertEqual(v.fuel, 0)

    def test_staged_rocket_ascends_and_fuel_is_conserved(self):
        v = vehicles.Vehicle('rocket', Vec3(0), fuel=1000, throttle=1, engine=True, stage=1)
        for _ in range(1000):
            vehicles.rocket_step(v, .01)
        self.assertGreater(v.position.y, 900)
        self.assertAlmostEqual(v.fuel, 1000-100000/(260*9.81)*10, delta=.1)
        v.stage = 2
        previous = v.fuel
        vehicles.rocket_step(v, 1)
        self.assertAlmostEqual(v.fuel, previous-65000/(260*9.81), delta=.01)
        v.fuel = .01
        vehicles.rocket_step(v, 1)
        self.assertEqual(v.fuel, 0)

    def test_steering_and_no_engine_produce_different_trajectories(self):
        upright = vehicles.Vehicle('rocket', Vec3(0, 10, 0), fuel=1000, throttle=1, engine=True, stage=1)
        tilted = vehicles.Vehicle('rocket', Vec3(0, 10, 0), rotation=Vec3(45, 0, 0), fuel=1000, throttle=1, engine=True, stage=1)
        for _ in range(100):
            vehicles.rocket_step(upright, .01)
            vehicles.rocket_step(tilted, .01)
        self.assertAlmostEqual(upright.position.z, 0)
        self.assertGreater(tilted.position.z, 5)
        tilted.engine = False
        fuel = tilted.fuel
        vehicles.rocket_step(tilted, .1)
        self.assertEqual(tilted.fuel, fuel)

    def test_planet_profiles_do_not_leak_through_terrain_cache(self):
        with patch.object(dimensions, 'active', dimensions.OVERWORLD):
            original = terrain.profile(0, 0, 42)
            dimensions.active = 'luna'
            moon = terrain.profile(0, 0, 42)
            self.assertEqual(moon[0], 'luna')
            self.assertEqual(planets.physics(), (1.62, 1800.))
            dimensions.active = 'ares'
            self.assertEqual(terrain.profile(0, 0, 42)[0], 'ares')
            dimensions.active = dimensions.OVERWORLD
            self.assertEqual(terrain.profile(0, 0, 42), original)


class VehiclePowerTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        for module, name, value in ((w, 'world_root', None), (w, 'mob_root', None),
                                    (gp, 'game_mode', gp.SURVIVAL), (gp, 'inventory', {}),
                                    (dimensions, 'active', dimensions.OVERWORLD)):
            p = patch.object(module, name, value)
            p.start()
            self.addCleanup(p.stop)

    def test_rover_charge_is_taken_from_battery_and_bounded_by_capacity(self):
        battery, charger = (0, 2, 0), (1, 2, 0)
        w.set_block(*battery, B('battery'), rebuild=False)
        w.set_block(*charger, B('charging_station'), rebuild=False)
        power.states[battery]['energy'] = 100
        v = vehicles.Vehicle('rover', Vec3(2, 2, 0), fuel=299)
        vehicles.vehicles.append(v)
        with patch.object(power, '_near_player', return_value=False):
            power.update(1)
        self.assertEqual(power.vehicle_charge[id(v)], 1)
        self.assertEqual(power.states[battery]['energy'], 99)

    def test_all_vehicles_and_devices_are_craftable(self):
        from systems.crafting import get_recipe
        for iid in VEHICLE_ITEM_IDS.values():
            self.assertIsNotNone(get_recipe(iid))
        for name in ('electric_motor', 'fuel_refinery', 'fuel_pump', 'oxygen_generator'):
            self.assertIsNotNone(get_recipe(B(name)))

    def test_electric_motor_transfers_only_supplied_energy_to_rover(self):
        battery, motor = (0, 2, 0), (1, 2, 0)
        w.set_block(*battery, B('battery'), rebuild=False)
        w.set_block(*motor, B('electric_motor'), rebuild=False)
        power.states[battery]['energy'] = 100
        v = vehicles.Vehicle('rover', Vec3(2, 2, 0), fuel=0)
        vehicles.vehicles.append(v)
        power.update(1)
        self.assertAlmostEqual(power.states[battery]['energy'], 94)
        self.assertAlmostEqual(power.vehicle_charge[id(v)], 4.8)

    def test_roundtrip_preserves_mass_fuel_stage_and_velocity(self):
        v = vehicles.Vehicle('rocket', Vec3(20, 400, 20), fuel=321, velocity=Vec3(3, 8, 2), stage=2, engine=True)
        vehicles.vehicles.append(v)
        data = vehicles.snapshot()
        with patch.object(vehicles, 'build'):
            vehicles.restore(data)
        restored = vehicles.vehicles[0]
        self.assertEqual(restored.fuel, 321)
        self.assertEqual(restored.stage, 2)
        self.assertEqual(restored.velocity, Vec3(3, 8, 2))
        self.assertTrue(restored.engine)


if __name__ == '__main__':
    unittest.main()
