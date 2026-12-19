"""Check the finite world without opening a game window."""
import unittest
from unittest.mock import patch
from ursina import Vec3

from blocks.block_definitions import B, WORLD_HALF, WORLD_MIN_Y, WATER_ID, TERRAIN_HEIGHT_INCREASE
import world.world as w
import world.chunks as chunks
import systems.water as water
from player.player_controller import MimecraftPlayer
import world.save_load as save_load


class PlayerProbe:
    footprint_radius = MimecraftPlayer.footprint_radius
    collision_skin = MimecraftPlayer.collision_skin
    max_collision_step = MimecraftPlayer.max_collision_step
    height = 2
    collides_at = MimecraftPlayer.collides_at
    _move_axis = MimecraftPlayer._move_axis

    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z

    @property
    def position(self):
        return Vec3(self.x, self.y, self.z)

    @position.setter
    def position(self, value):
        self.x, self.y, self.z = value


class WorldBorderTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        chunks.loaded_chunks.clear()
        chunks._chunk_build_queue.clear()
        chunks._last_player_chunk = None

    def tearDown(self):
        self.setUp()

    def test_terrain_covers_resident_chunks_and_far_border_edits_load(self):
        w.player_changes[(WORLD_HALF, 4, 0)] = B('stone')
        edge = (WORLD_HALF - 1, 220, 0)
        w.player_changes[edge] = B('wood')
        w.generate_terrain_data(12345)
        self.assertEqual(len(w.generated_chunks), 9)
        self.assertEqual(sum(y == WORLD_MIN_Y for x, y, z in w.world), 9 * 16 * 16)
        self.assertLess(len(w.world), 500000)
        w.ensure_chunk_data(*chunks.pos_to_chunk(edge[0], edge[2]))
        self.assertEqual(w.world[edge], B('wood'))
        self.assertEqual(w.GROUND_PLATFORM_SIZE, WORLD_HALF * 2)
        self.assertTrue(all(w.world_contains(x, z) for x, y, z in w.world))

    def test_player_stops_at_each_border_even_high_above_terrain(self):
        for axis in ('x', 'z'):
            for side in (-1, 1):
                with self.subTest(axis=axis, side=side):
                    player = PlayerProbe(0, 400, 0)
                    setattr(player, axis, side * (WORLD_HALF - 1))
                    self.assertFalse(player._move_axis(axis, side * 5))
                    self.assertLessEqual(abs(getattr(player, axis)) + player.footprint_radius, WORLD_HALF)
                    self.assertFalse(player.collides_at(player.x, player.y, player.z))

    def test_player_can_slide_along_border(self):
        player = PlayerProbe(WORLD_HALF - 0.33, 10, 0)
        self.assertFalse(player._move_axis('x', 1))
        self.assertTrue(player._move_axis('z', 1))
        self.assertAlmostEqual(player.z, 1)

    def test_building_cannot_cross_any_border(self):
        for x, z in ((-WORLD_HALF - 1, 0), (WORLD_HALF, 0),
                     (0, -WORLD_HALF - 1), (0, WORLD_HALF)):
            w.set_block(x, 4, z, B('stone'), rebuild=False)
            water.add_water_source(x, 4, z)
        self.assertFalse(w.world)
        self.assertFalse(w.player_changes)
        self.assertFalse(water.water_sources)
        w.set_block(-WORLD_HALF, 4, WORLD_HALF - 1, B('stone'), rebuild=False)
        self.assertEqual(w.world[(-WORLD_HALF, 4, WORLD_HALF - 1)], B('stone'))

    def test_water_at_each_edge_flows_only_inside_world(self):
        for source in ((-WORLD_HALF, 2, 0), (WORLD_HALF - 1, 2, 0),
                       (0, 2, -WORLD_HALF), (0, 2, WORLD_HALF - 1)):
            with self.subTest(source=source):
                w.clear_world_data()
                for x in range(source[0] - 9, source[0] + 10):
                    for z in range(source[2] - 9, source[2] + 10):
                        if w.world_contains(x, z):
                            w.world[(x, 1, z)] = B('stone')
                water.add_water_source(*source)
                for _ in range(40):
                    water.update(water.FLOW_STEP_SECONDS + 0.001)
                self.assertGreater(sum(bid == WATER_ID for bid in w.world.values()), 1)
                self.assertTrue(all(w.world_contains(x, z) for x, y, z in w.world))

    def test_only_chunks_in_render_distance_remain_visible_after_moving(self):
        chunks.update_chunks(0, 0)
        self.assertEqual(chunks.loaded_chunks, set(chunks.get_chunks_in_range(0, 0, chunks.render_distance)))
        self.assertEqual(chunks._chunk_build_queue[0], (0, 0))
        with patch.object(w, 'rebuild_chunk_steps', return_value=iter(())) as rebuild:
            chunks.process_block_build()
            rebuild.assert_called_once_with(0, 0)
        chunks.update_chunks(WORLD_HALF - 1, WORLD_HALF - 1)
        edge = chunks.pos_to_chunk(WORLD_HALF - 1, WORLD_HALF - 1)
        self.assertEqual(chunks.loaded_chunks, set(chunks.get_chunks_in_range(*edge, chunks.render_distance)))
        self.assertEqual(chunks._chunk_build_queue[0], edge)
        self.assertNotIn((0, 0), chunks.loaded_chunks)
        chunks.build_chunk(WORLD_HALF // chunks.CHUNK_SIZE, 0)
        self.assertTrue(all(chunks.chunk_in_world(*ck) for ck in chunks.loaded_chunks))

    def test_old_save_outside_border_recovers_without_losing_edits(self):
        saved = {
            'version': 48, 'seed': 12345,
            'player': {'pos': [500, 0, -500], 'rot': [0, 90, 0]},
            'changes': [{'x': 3, 'y': 30, 'z': 4, 'id': B('wood')}],
        }
        player = PlayerProbe(0, 0, 0)
        with patch.object(save_load, '_read_world_file', return_value=saved), \
                patch.object(save_load, '_restore_sheep'), \
                patch.object(w, 'rebuild_chunk'):
            self.assertTrue(save_load.load_world_from('existing', player))
        self.assertTrue(w.world_contains(player.x, player.z, player.footprint_radius))
        self.assertFalse(player.collides_at(player.x, player.y, player.z))
        raised = (3, 30 + TERRAIN_HEIGHT_INCREASE, 4)
        w.ensure_chunk_data(*chunks.pos_to_chunk(raised[0], raised[2]))
        self.assertEqual(w.world[raised], B('wood'))
        self.assertEqual(w.player_changes[raised], B('wood'))
        self.assertLessEqual(len(chunks.loaded_chunks), (2*chunks.render_distance+1)**2)


if __name__ == '__main__':
    unittest.main()
