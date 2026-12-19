"""Contact damage, data-based picking, cached geometry and bounded streaming."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from ursina import Vec3
from blocks.block_definitions import *
from blocks import textures
from world import chunks
from world.meshing import chunk_geometry
from world.voxel_raycast import raycast_blocks
from systems import gameplay as gp
import world.world as w
import player.player_controller as pc


def finish(work):
    while True:
        try:
            next(work)
        except StopIteration as result:
            return result.value


class PerformanceAndHazardTests(unittest.TestCase):
    def setUp(self):
        chunks.unload_all_chunks()
        w.clear_world_data()
        for module, key, value in (
            (w, 'current_mode', 'game'), (w, 'world_root', None),
            (gp, 'health', 20), (gp, 'hunger', 20), (gp, 'game_mode', gp.SURVIVAL),
            (gp, 'purple_doner_remaining', 0), (gp, 'cold_exposure', 0),
            (pc, 'player', SimpleNamespace(x=-.32, y=1, z=.5, height=1.8,
                footprint_radius=.32, collision_skin=.001)),
        ):
            mocked = patch.object(module, key, value)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.addCleanup(w.clear_world_data)
        self.addCleanup(chunks.unload_all_chunks)

    def test_cactus_side_and_top_contact_but_not_air_gap(self):
        w.set_block(0, 1, 0, B('cactus'), rebuild=False)
        self.assertTrue(pc.player_touching_cactus())
        pc.player.x = -.38
        self.assertFalse(pc.player_touching_cactus())
        pc.player.x, pc.player.y = .5, 2
        self.assertTrue(pc.player_touching_cactus())
        pc.player.y = 2.1
        self.assertFalse(pc.player_touching_cactus())

    def test_cacti_deal_one_heart_per_second_independent_of_frame_rate_and_count(self):
        for dt in (.01, .1, .25, 1):
            gp.health = 20
            w.world[0, 1, 0] = B('cactus')
            w.world[0, 2, 0] = purple_content(B('cactus'))
            for _ in range(round(1/dt)):
                gp.update(dt, touching_cactus=pc.player_touching_cactus())
            self.assertAlmostEqual(gp.health, 18)
        gp.update(1, touching_cactus=False)
        self.assertEqual(gp.health, 18)

    def test_creative_is_immune_and_purple_food_halves_cactus_damage(self):
        gp.game_mode = gp.CREATIVE
        gp.update(2, touching_cactus=True)
        self.assertEqual(gp.health, 20)
        gp.game_mode = gp.SURVIVAL
        gp.grant_purple_doner()
        gp.update(1, touching_cactus=True)
        self.assertEqual(gp.health, 19)

    def test_block_raycast_hits_negative_coordinates_and_obeys_range(self):
        w.world[-2, 1, 0] = B('stone')
        hit = raycast_blocks(Vec3(.5, 1.5, .5), Vec3(-1, 0, 0), 4)
        self.assertTrue(hit.hit)
        self.assertEqual(hit.voxel, (-2, 1, 0))
        self.assertAlmostEqual(hit.distance, 1.5)
        self.assertEqual(hit.world_normal, Vec3(1, 0, 0))
        self.assertFalse(raycast_blocks(Vec3(.5, 1.5, .5), Vec3(-1, 0, 0), 1).hit)

    def test_block_raycast_sees_partial_snow_and_glass_without_physics_meshes(self):
        w.world[0, 1, 0] = SNOW_LAYER_IDS[0]
        w.world[0, 1, 2] = B('glass')
        high = raycast_blocks(Vec3(.5, 1.5, -2), Vec3(0, 0, 1), 6)
        self.assertEqual(high.voxel, (0, 1, 2))
        low = raycast_blocks(Vec3(.5, 1.05, -2), Vec3(0, 0, 1), 6)
        self.assertEqual(low.voxel, (0, 1, 0))
        top = raycast_blocks(Vec3(.5, 4, .5), Vec3(0, -1, 0), 6)
        self.assertAlmostEqual(top.world_point.y, 1.125)
        self.assertEqual(top.world_normal, Vec3(0, 1, 0))

    def test_shrinking_spit_keeps_exact_pickable_height(self):
        w.world[0, 1, 0] = DONER_SPIT_ID
        w.doner_spit_remaining[0, 1, 0] = 1
        self.assertTrue(raycast_blocks(Vec3(.5, 1.1, -2), Vec3(0, 0, 1), 5).hit)
        self.assertFalse(raycast_blocks(Vec3(.5, 1.8, -2), Vec3(0, 0, 1), 5).hit)

    def test_surface_cache_reveals_previously_buried_blocks_after_mining(self):
        for x in range(5):
            for y in range(5):
                for z in range(5):
                    w.world[x, y, z] = B('stone')
        w.rebuild_chunk_block_index()
        _, surface = finish(chunk_geometry(0, 0))
        self.assertEqual(len(surface), 125-27)
        w.chunk_surface_blocks[0, 0] = surface
        w.set_block(2, 2, 2, 0, rebuild=False)
        cached = w.chunk_surface_blocks[0, 0]
        self.assertNotIn((2, 2, 2), cached)
        for dx, dy, dz in DIRS:
            self.assertIn((2+dx, 2+dy, 2+dz), cached)
        _, rebuilt = finish(chunk_geometry(0, 0))
        w.chunk_surface_blocks.clear()
        _, uncached = finish(chunk_geometry(0, 0))
        self.assertEqual(rebuilt, uncached)

    def test_edit_during_pending_build_discards_stale_geometry(self):
        w.set_block(0, 0, 0, B('stone'), rebuild=False)
        work = w.rebuild_chunk_steps(0, 0)
        next(work)
        w.set_block(0, 0, 0, B('sand'), rebuild=False)
        self.assertIs(finish(work), False)
        self.assertNotIn((0, 0), w.chunk_entities)

    def test_streaming_yields_inside_a_chunk_and_can_be_cancelled(self):
        visited = []
        def job(*key):
            for index in range(100):
                visited.append(index)
                yield
        ticks = iter(index*.001 for index in range(1000))
        chunks.build_chunk(0, 0)
        with patch.object(chunks, '_build_steps', side_effect=job), patch.object(chunks, 'perf_counter', side_effect=lambda: next(ticks)):
            chunks.process_block_build()
            self.assertTrue(0 < len(visited) < 100)
            self.assertIsNotNone(chunks._active_build)
            chunks.unload_chunk(0, 0)
            self.assertIsNone(chunks._active_build)

    def test_material_atlas_has_faces_for_both_dimensions_and_distinct_tree_caps(self):
        atlas, rectangles = textures.make_world_atlas()
        self.assertEqual(tuple(atlas.size), (512, 512))
        for name in ('grass', 'wood', 'cactus', 'snow', 'diamond_ore'):
            for bid in (B(name), purple_content(B(name))):
                self.assertEqual(len(rectangles[bid]), 3)
                self.assertTrue(all(0 <= c <= 1 for rect in rectangles[bid] for c in rect))
        self.assertNotEqual(rectangles[B('wood')][0], rectangles[B('wood')][2])
        self.assertNotEqual(rectangles[B('cactus')][0], rectangles[B('cactus')][2])


if __name__ == '__main__':
    unittest.main()
