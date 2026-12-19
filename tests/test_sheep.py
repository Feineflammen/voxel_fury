"""Exercise sheep movement against voxel terrain without a game window."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ursina import Vec3

from blocks.block_definitions import B, WORLD_HALF
import entities.sheep as sheep
import player.player_controller as pc
import world.world as w


class SheepProbe:
    update_sheep = sheep.Sheep.update_sheep

    def __init__(self, x=0.5, y=1.0, z=0.5, direction=Vec3(1, 0, 0)):
        self.x, self.y, self.z = x, y, z
        self.dir = direction
        self.speed = 1.0
        self.turn_timer = 100.0
        self.walk_phase = 0.0
        self.legs = [SimpleNamespace(rotation_x=0) for _ in range(4)]

    def update_propeller_flight(self, dt):
        return False

    def try_eat_dandelion(self, dt):
        return False

    def choose_new_direction(self):
        pass


class SheepMovementTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        for x in range(-4, 7):
            for z in range(-4, 7):
                w.world[(x, 0, z)] = B('grass')
        w.rebuild_solid_column_tops()
        self.player = SimpleNamespace(x=0.5, y=5, z=0.5, footprint_radius=0.32,
                                      finish_fall=lambda: None)
        self.player_patch = patch.object(pc, 'player', self.player)
        self.player_patch.start()
        self.addCleanup(self.player_patch.stop)
        self.lure_patch = patch.object(sheep, 'player_holding_lure', return_value=False)
        self.lure_patch.start()
        self.addCleanup(self.lure_patch.stop)
        self.riding_patch = patch.object(sheep, 'player_standing_on_sheep', return_value=False)
        self.riding_patch.start()
        self.addCleanup(self.riding_patch.stop)

    def tearDown(self):
        w.clear_world_data()

    def raise_platform(self, axis, side, height=1):
        for x in range(-4, 7):
            for z in range(-4, 7):
                coord = x if axis == 'x' else z
                if side * coord >= 1:
                    for y in range(1, height + 1):
                        w.world[(x, y, z)] = B('stone')
        w.rebuild_solid_column_tops()

    def walk(self, animal, frames=25):
        for _ in range(frames):
            animal.update_sheep(0.05)

    def test_climbs_one_block_in_all_four_directions(self):
        for axis in ('x', 'z'):
            for side in (-1, 1):
                with self.subTest(axis=axis, side=side):
                    self.setUp_terrain()
                    self.raise_platform(axis, side)
                    direction = Vec3(side, 0, 0) if axis == 'x' else Vec3(0, 0, side)
                    animal = SheepProbe(direction=direction)
                    self.walk(animal)
                    self.assertAlmostEqual(getattr(animal, axis), 0.5 + side * 1.25)
                    self.assertEqual(animal.y, 2.0)
                    self.assertTrue(sheep.sheep_can_stand_at(animal.x, animal.y, animal.z))

    def setUp_terrain(self):
        w.world.clear()
        for x in range(-4, 7):
            for z in range(-4, 7):
                w.world[(x, 0, z)] = B('grass')
        w.rebuild_solid_column_tops()

    def test_two_block_wall_stops_sheep(self):
        self.raise_platform('x', 1, height=2)
        animal = SheepProbe()
        self.walk(animal)
        self.assertLess(animal.x, 1)
        self.assertEqual(animal.y, 1)
        self.assertTrue(sheep.sheep_can_stand_at(animal.x, animal.y, animal.z))

    def test_fences_and_closed_gates_stop_sheep_in_all_directions(self):
        for name in ('oak_fence', 'oak_gate'):
            for axis in ('x', 'z'):
                for side in (-1, 1):
                    with self.subTest(block=name, axis=axis, side=side):
                        self.setUp_terrain()
                        for across in range(-4, 7):
                            pos = (side, 1, across) if axis == 'x' else (across, 1, side)
                            w.world[pos] = B(name)
                        w.rebuild_solid_column_tops()
                        direction = Vec3(side, 0, 0) if axis == 'x' else Vec3(0, 0, side)
                        animal = SheepProbe(direction=direction)
                        self.walk(animal, frames=80)
                        self.assertLess(side * (getattr(animal, axis)-.5), .6)
                        self.assertEqual(animal.y, 1)

    def test_open_gate_allows_sheep_to_leave(self):
        w.world[1, 1, 0] = B('oak_gate_open')
        w.rebuild_solid_column_tops()
        animal = SheepProbe()
        self.walk(animal)
        self.assertAlmostEqual(animal.x, 1.75)
        self.assertEqual(animal.y, 1)

    def test_walks_up_multiple_one_block_stairs(self):
        for x in range(1, 7):
            for z in range(-4, 7):
                for y in range(1, min(x, 3) + 1):
                    w.world[(x, y, z)] = B('stone')
        w.rebuild_solid_column_tops()
        animal = SheepProbe()
        self.walk(animal, frames=65)
        self.assertAlmostEqual(animal.x, 3.75)
        self.assertEqual(animal.y, 4)

    def test_can_step_back_down_without_intersecting_edge(self):
        self.raise_platform('x', 1)
        animal = SheepProbe(x=1.5, y=2, direction=Vec3(-1, 0, 0))
        for _ in range(25):
            animal.update_sheep(0.05)
            self.assertTrue(sheep.sheep_can_stand_at(animal.x, animal.y, animal.z))
        self.assertAlmostEqual(animal.x, 0.25)
        self.assertEqual(animal.y, 1)

    def test_border_still_stops_sheep(self):
        animal = SheepProbe(x=WORLD_HALF - 1, y=0)
        self.walk(animal)
        self.assertTrue(w.world_contains(animal.x, animal.z, 0.55))

    def test_rider_moves_up_with_sheep(self):
        self.raise_platform('x', 1)
        animal = SheepProbe()
        self.player.y = animal.y + sheep.SHEEP_TOP_OFFSET
        with patch.object(sheep, 'player_standing_on_sheep', return_value=True):
            self.walk(animal)
        self.assertEqual(animal.y, 2)
        self.assertAlmostEqual(self.player.x, animal.x)
        self.assertAlmostEqual(self.player.y, animal.y + sheep.SHEEP_TOP_OFFSET)


if __name__ == '__main__':
    unittest.main()
