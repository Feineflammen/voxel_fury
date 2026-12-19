"""Vehicle recovery and jump clearance during slow terrain-loading frames."""
import unittest
from collections import defaultdict
from types import SimpleNamespace
from unittest.mock import patch

from ursina import Vec3
from blocks.block_definitions import B, VEHICLE_ITEM_IDS, SNOW_LAYER_IDS
from systems import vehicles, gameplay as gp, airgear
from world import dimensions, chunks
import world.world as w
import player.player_controller as pc
from test_survival_additions import MovingPlayer


class VehicleRecoveryTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        for module, key, value in ((gp, 'game_mode', gp.SURVIVAL), (gp, 'inventory', {}),
                (vehicles, 'camera', SimpleNamespace(world_position=Vec3(0, 2, 0), forward=Vec3(0, 0, 1)))):
            p = patch.object(module, key, value)
            p.start()
            self.addCleanup(p.stop)

    def test_every_vehicle_can_be_recovered_once_and_disappears_from_save(self):
        for kind in vehicles.SPECS:
            with self.subTest(kind=kind):
                node = SimpleNamespace(enabled=True)
                v = vehicles.Vehicle(kind, Vec3(0, 1, 5), node=node)
                vehicles.vehicles.append(v)
                with patch.object(w, 'enqueue_destroy') as destroy:
                    self.assertTrue(vehicles.reclaim())
                    self.assertFalse(vehicles.reclaim())
                    destroy.assert_called_once_with(node)
                self.assertFalse(node.enabled)
                self.assertEqual(gp.quantity(VEHICLE_ITEM_IDS[kind]), 1)
                self.assertEqual(vehicles.snapshot(), [])

    def test_wall_hides_vehicle_and_nearest_vehicle_surface_wins(self):
        car = vehicles.Vehicle('car', Vec3(0, 1, 7))
        bus = vehicles.Vehicle('bus', Vec3(0, 1, 8))
        vehicles.vehicles.extend((car, bus))
        self.assertIs(vehicles.looked_at(), bus)
        w.world[0, 2, 2] = B('stone')
        self.assertIsNone(vehicles.looked_at())
        self.assertFalse(vehicles.reclaim())
        self.assertEqual(gp.inventory, {})

    def test_occupied_vehicle_cannot_be_recovered(self):
        v = vehicles.Vehicle('car', Vec3(0, 1, 4))
        vehicles.vehicles.append(v)
        vehicles.riding = v
        self.assertFalse(vehicles.reclaim())
        self.assertEqual(len(vehicles.vehicles), 1)
        self.assertEqual(gp.inventory, {})

    def test_left_click_recovers_vehicle_before_starting_block_mining(self):
        v = vehicles.Vehicle('car', Vec3(0, 1, 4))
        vehicles.vehicles.append(v)
        with patch.object(pc, 'get_targeted_voxel') as target:
            pc.try_remove()
            target.assert_not_called()
        self.assertEqual(gp.quantity(VEHICLE_ITEM_IDS['car']), 1)


class LoadingJumpTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        self.player = MovingPlayer(1)
        for module, key, value in ((pc, 'player', self.player),
                (pc, 'mouse', SimpleNamespace(velocity=(0, 0))),
                (pc, 'time', SimpleNamespace(dt=.05)), (pc, 'held_keys', defaultdict(int)),
                (dimensions, 'active', 'overworld'), (gp, 'game_mode', gp.SURVIVAL),
                (gp, 'inventory', {}), (gp, 'health', 20.),
                (pc, 'doner_flight_remaining', 0.), (pc, 'doner_boost_remaining', 0.)):
            p = patch.object(module, key, value)
            p.start()
            self.addCleanup(p.stop)
        airgear.reset()
        self.addCleanup(airgear.reset)
        for x in range(-5, 6):
            for z in range(-5, 6):
                w.world[x, 0, z] = B('stone')
        self.player.grounded = True

    def test_slow_loading_frames_preserve_normal_jump_height(self):
        heights = []
        for dt in (1/120, 1/60, .05, .2):
            self.player.position = Vec3(.5, 1, .5)
            self.player.grounded = True
            pc.time.dt = dt
            self.player.jump()
            peak = self.player.y
            for _ in range(150):
                self.player.update()
                peak = max(peak, self.player.y)
                if self.player.grounded:
                    break
            heights.append(peak-1)
        self.assertLess(max(heights)-min(heights), .02, heights)
        self.assertTrue(all(h > pc.DEFAULT_JUMP_HEIGHT-.02 for h in heights), heights)

    def test_jump_climbs_snow_covered_blocks_while_chunk_build_is_pending(self):
        for x in range(-5, 6):
            for z in range(1, 6):
                w.world[x, 1, z] = B('stone')
                w.world[x, 2, z] = SNOW_LAYER_IDS[0]
        pc.time.dt = .2
        pc.held_keys['w'] = 1
        chunks._chunk_build_queue.append((5, 5))
        self.addCleanup(chunks._chunk_build_queue.clear)
        self.player.jump()
        for _ in range(15):
            self.player.update()
            if self.player.grounded:
                break
        self.assertGreater(self.player.z, 1.32)
        self.assertAlmostEqual(self.player.y, 2.125, places=2)
        self.assertFalse(self.player.collides_at(*self.player.position))


if __name__ == '__main__':
    unittest.main()
