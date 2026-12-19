"""Exercise the actual timed simulation without starting an Ursina window."""
import unittest

import world.world as w
import systems.water as water
from blocks.block_definitions import B, BID_DANDELION, WATER_MAX_SPREAD


class WaterRoutingTests(unittest.TestCase):
    source = (0, 2, 0)

    def setUp(self):
        w.world.clear()
        w.player_changes.clear()
        w.chunk_block_data.clear()
        w.solid_column_tops.clear()
        water.reset()
        # A large floor keeps its outer edge outside the source's flow range.
        for x in range(-10, 11):
            for z in range(-10, 11):
                w.world[(x, 1, z)] = B('stone')

    def start(self):
        water.add_water_source(*self.source)

    def advance(self, ticks=80):
        for _ in range(ticks):
            water.update(water.FLOW_STEP_SECONDS + 0.001)

    def hole(self, x, z):
        w.world.pop((x, 1, z), None)

    def surface_water(self):
        return {pos for pos in w.world if pos[1] == 2 and water.is_water_at(pos)}

    def test_nearest_drop_wins_and_flow_falls(self):
        self.hole(2, 0)
        self.hole(-4, 0)
        self.start()
        self.advance()
        self.assertEqual(self.surface_water(), {self.source, (1, 2, 0), (2, 2, 0)})
        self.assertTrue(water.is_water_at((2, 1, 0)))

    def test_all_four_equally_near_drops_receive_water(self):
        for x, z in ((2, 0), (-2, 0), (0, 2), (0, -2)):
            self.hole(x, z)
        self.start()
        self.advance()
        expected = {self.source}
        for dx, dz in water.HORIZONTAL_DIRS:
            expected.update({(dx, 2, dz), (2 * dx, 2, 2 * dz)})
        self.assertEqual(self.surface_water(), expected)

    def test_lower_pool_also_counts_as_a_drop(self):
        self.hole(2, 0)
        self.hole(-4, 0)
        water.add_water_source(2, 1, 0)
        self.start()
        self.advance()
        self.assertEqual(self.surface_water(), {self.source, (1, 2, 0), (2, 2, 0)})

    def test_large_sea_wakes_up_when_an_outlet_opens(self):
        for x in range(-16, 17):
            for z in range(-16, 17):
                w.world[(x, 1, z)] = B('stone')
                w.world[(x, 2, z)] = water.WATER_ID
        water.initialize_sources({pos for pos in w.world if pos[1] == 2})
        self.advance()
        w.set_block(0, 1, 0, 0, rebuild=False)
        self.advance()
        self.assertTrue(water.is_water_at((0, 1, 0)))

    def test_mining_submerged_wall_refills_sideways_without_scanning_the_sea(self):
        # A solid ceiling blocks refill from above; the supplying neighbours
        # float over water, so only underwater pressure can fill this hole.
        for x in range(-16, 17):
            for z in range(-16, 17):
                for y in range(2, 8):
                    w.world[x, y, z] = water.WATER_ID
        w.world[0, 4, 0] = B('stone')
        w.world[0, 5, 0] = B('stone')
        water.initialize_sources({pos for pos, bid in w.world.items() if bid == water.WATER_ID})
        water._flow_queue.clear()
        water._scheduled_flow.clear()
        w.set_block(0, 4, 0, 0, rebuild=False)
        self.assertIsNone(water._pending_reflow)
        self.advance(2)
        self.assertEqual(water.liquid_at((0, 4, 0)), water.WATER_ID)

    def test_waterfall_column_does_not_spread_sideways_in_midair(self):
        w.set_block(0, 10, 0, water.WATER_ID, rebuild=False)
        self.advance(20)
        self.assertFalse(any(x != 0 or z != 0 for x, y, z in w.world
                             if y >= 3 and water.is_water_at((x, y, z))))

    def test_wall_makes_geometrically_close_drop_farther_away(self):
        self.hole(2, 0)
        self.hole(-3, 0)
        w.world[(1, 2, 0)] = B('stone')
        self.start()
        self.advance()
        self.assertEqual(self.surface_water(), {
            self.source, (-1, 2, 0), (-2, 2, 0), (-3, 2, 0),
        })

    def test_flow_can_follow_two_equal_routes_around_a_wall(self):
        self.hole(2, 0)
        self.hole(-5, 0)
        w.world[(1, 2, 0)] = B('stone')
        self.start()
        self.advance(1)
        self.assertEqual(self.surface_water(), {self.source, (0, 2, 1), (0, 2, -1)})
        self.advance()
        self.assertTrue(water.is_water_at((2, 1, 0)))
        self.assertFalse(water.is_water_at((-1, 2, 0)))

    def test_enclosed_water_cannot_reach_nearby_drop(self):
        self.hole(2, 0)
        for dx, dz in water.HORIZONTAL_DIRS:
            w.world[(dx, 2, dz)] = B('stone')
        self.start()
        self.advance()
        self.assertEqual(self.surface_water(), {self.source})

    def test_gap_cannot_be_crossed_to_reach_a_remote_platform(self):
        for z in range(-10, 11):
            self.hole(2, z)
        self.hole(5, 0)
        self.start()
        self.advance()
        self.assertTrue(water.is_water_at((2, 1, 0)))
        self.assertFalse(any(x >= 3 for x, y, z in self.surface_water()))

    def test_flat_floor_keeps_bounded_spreading(self):
        self.start()
        self.advance()
        self.assertTrue(water.is_water_at((WATER_MAX_SPREAD, 2, 0)))
        self.assertFalse(water.is_water_at((WATER_MAX_SPREAD + 1, 2, 0)))
        self.assertEqual(len(self.surface_water()), 1 + 2 * WATER_MAX_SPREAD * (WATER_MAX_SPREAD + 1))

    def test_falling_source_does_not_spread_in_midair(self):
        self.hole(0, 0)
        self.start()
        self.advance()
        self.assertEqual(self.surface_water(), {self.source})
        self.assertTrue(water.is_water_at((0, 1, 0)))

    def test_flower_does_not_support_horizontal_flow(self):
        w.world[(0, 1, 0)] = BID_DANDELION
        self.start()
        self.advance(1)
        self.assertEqual(self.surface_water(), {self.source})
        self.assertTrue(water.is_water_at((0, 1, 0)))

    def test_opening_remote_drop_redirects_existing_water(self):
        self.hole(3, 0)
        self.start()
        self.advance()
        self.assertTrue(water.is_water_at((1, 2, 0)))
        # This edit does not touch the existing stream directly.
        w.set_block(-2, 1, 0, 0, rebuild=False)
        self.advance()
        self.assertEqual(self.surface_water(), {self.source, (-1, 2, 0), (-2, 2, 0)})

    def test_closing_drop_redirects_water_to_remaining_drop(self):
        self.hole(2, 0)
        self.hole(-3, 0)
        self.start()
        self.advance()
        w.set_block(2, 1, 0, B('stone'), rebuild=False)
        self.advance()
        self.assertEqual(self.surface_water(), {
            self.source, (-1, 2, 0), (-2, 2, 0), (-3, 2, 0),
        })

    def test_removing_source_removes_derived_flow(self):
        self.hole(2, 0)
        self.start()
        self.advance()
        water.remove_water_source(*self.source)
        self.advance()
        self.assertFalse(water.water_sources)
        self.assertFalse(any(water.is_water_at(pos) for pos in w.world))

    def test_destroying_source_removes_a_large_waterfall(self):
        source = (0, 900, 0)
        w.set_block(*source, water.WATER_ID, rebuild=False)
        self.advance(1100)
        self.assertGreater(len(water._flow_distance), water._MAX_LOCAL_REGION)
        w.set_block(*source, 0, rebuild=False)
        self.assertIsNotNone(water._pending_reflow)
        before = sum(water.is_water_at(pos) for pos in w.world)
        self.advance(1)
        after = sum(water.is_water_at(pos) for pos in w.world)
        self.assertLessEqual(before - after, water.MAX_REFLOW_CELLS_PER_FRAME)
        # A 900-block waterfall takes about 900 flow ticks to drain.
        self.assertTrue(water.is_water_at((0, 450, 0)))
        self.advance(1100)
        self.assertFalse(water.water_sources)
        self.assertFalse(any(water.is_water_at(pos) for pos in w.world))
        self.assertIsNone(water._pending_reflow)
        self.assertFalse(water._flow_distance)
        self.assertFalse(water._water_cells_by_chunk)

    def test_large_waterfall_cleanup_preserves_a_second_source(self):
        high_source = (0, 900, 0)
        self.start()
        w.set_block(*high_source, water.WATER_ID, rebuild=False)
        self.advance(1100)
        w.set_block(*high_source, 0, rebuild=False)
        self.advance(1100)
        self.assertEqual(water.water_sources, {self.source})
        self.assertFalse(any(y > 2 and water.is_water_at((x, y, z)) for x, y, z in w.world))
        self.assertTrue(water.is_water_at((WATER_MAX_SPREAD, 2, 0)))

    def test_second_edit_during_cleanup_keeps_both_disconnected_halves(self):
        source = (0, 900, 0)
        w.set_block(*source, water.WATER_ID, rebuild=False)
        self.advance(1100)
        w.set_block(*source, 0, rebuild=False)
        self.assertIsNotNone(water._pending_reflow)
        w.set_block(0, 450, 0, B('stone'), rebuild=False)
        self.advance(1100)
        self.assertEqual(w.world[(0, 450, 0)], B('stone'))
        self.assertFalse(any(water.is_water_at(pos) for pos in w.world))

    def test_source_removal_drains_one_layer_per_flow_tick(self):
        self.start()
        self.advance()
        before = self.surface_water() - {self.source}
        w.set_block(*self.source, 0, rebuild=False)
        self.assertEqual(self.surface_water(), before)
        water.update(water.FLOW_STEP_SECONDS / 2)
        self.assertEqual(self.surface_water(), before)
        water.update(water.FLOW_STEP_SECONDS / 2 + 0.0001)
        self.assertFalse(water.is_water_at((1, 2, 0)))
        self.assertTrue(water.is_water_at((2, 2, 0)))
        self.assertTrue(water.is_water_at((WATER_MAX_SPREAD, 2, 0)))
        self.advance(1)
        self.assertFalse(water.is_water_at((2, 2, 0)))
        self.assertTrue(water.is_water_at((3, 2, 0)))
        self.advance(WATER_MAX_SPREAD)
        self.assertFalse(self.surface_water())
        self.assertFalse(water._scheduled_drain)

    def test_waterfall_drains_from_top_at_flow_speed(self):
        source = (0, 8, 0)
        w.set_block(*source, water.WATER_ID, rebuild=False)
        self.advance()
        w.set_block(*source, 0, rebuild=False)
        self.assertTrue(water.is_water_at((0, 7, 0)))
        self.advance(1)
        self.assertFalse(water.is_water_at((0, 7, 0)))
        self.assertTrue(water.is_water_at((0, 6, 0)))
        self.advance(1)
        self.assertFalse(water.is_water_at((0, 6, 0)))
        self.assertTrue(water.is_water_at((0, 5, 0)))

    def test_second_source_keeps_its_existing_flow_during_drain(self):
        self.start()
        water.add_water_source(2, 2, 0)
        self.advance()
        water.remove_water_source(*self.source)
        for _ in range(12):
            self.assertTrue(water.is_water_at((2, 2, 0)))
            self.assertTrue(water.is_water_at((3, 2, 0)))
            self.assertTrue(water.is_water_at((2, 2, 1)))
            self.advance(1)
        self.assertEqual(water.water_sources, {(2, 2, 0)})

    def test_new_source_can_rescue_a_draining_stream(self):
        self.start()
        self.advance()
        water.remove_water_source(*self.source)
        self.advance(1)
        water.add_water_source(*self.source)
        self.advance(30)
        self.assertTrue(water.is_water_at((WATER_MAX_SPREAD, 2, 0)))
        self.assertFalse(water._scheduled_drain)

    def test_drain_wave_follows_stream_around_a_bend(self):
        path = [(x, 0) for x in range(4)] + [(3, z) for z in range(1, 4)] + [(2, 3)]
        for x in range(-10, 11):
            for z in range(-10, 11):
                if (x, z) not in path:
                    w.world[(x, 2, z)] = B('stone')
        self.start()
        self.advance()
        self.assertTrue(water.is_water_at((2, 2, 3)))
        water.remove_water_source(*self.source)
        self.advance(5)
        self.assertTrue(water.is_water_at((2, 2, 3)))
        self.advance(1)
        self.assertTrue(water.is_water_at((2, 2, 3)))
        self.advance(1)
        self.assertFalse(water.is_water_at((2, 2, 3)))


if __name__ == '__main__':
    unittest.main()
