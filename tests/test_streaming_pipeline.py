"""Streaming lifecycle races and deterministic terrain compatibility."""
import hashlib
import unittest
from unittest.mock import patch
from ursina import Vec3
from world import chunks, dragstrips, native_chunks, terrain
from world.meshing import _exposed, chunk_geometry
from systems import water
from blocks.block_definitions import B, WATER_ID, CONDENSATE_ID, LAVA_ID
import world.world as w


class StreamingPipelineTests(unittest.TestCase):
    def setUp(self):
        chunks.unload_all_chunks()
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        self.addCleanup(chunks.unload_all_chunks)

    def test_seeded_generation_matches_pre_optimization_fingerprints(self):
        expected = {
            (0, 0, 3): '34c1afbca112cb309af7696bb2cc5d1935ceab150a7e0bd9edd9d610d910b602',
            (4, -2, 7): '09eb9b9dc7b7ac2a7d260099bb2947fd0a80cc48855bd98c7a265a6e17d21ec0',
            (-8, 9, 42): '397e4ce280ef18db7f400a6263461830770cca3a3a74307110c9d1b225d26f0e',
        }
        for key, digest in expected.items():
            with self.subTest(key=key):
                data = terrain.generate_chunk(*key)
                self.assertEqual(hashlib.sha256(repr(sorted(data.items())).encode()).hexdigest(), digest)

    def test_return_to_partially_retired_chunk_finishes_before_regeneration(self):
        w.current_seed = 3
        w.ensure_chunk_data(0, 0)
        expected = dict(w.chunk_block_data[0, 0])
        work = w.retire_chunk_data(0, 0)
        for _ in range(3):
            next(work)
        self.assertNotIn((0, 0), w.generated_chunks)
        self.assertIn((0, 0), w.retiring_chunks)
        w.ensure_chunk_data(0, 0)
        self.assertNotIn((0, 0), w.retiring_chunks)
        self.assertEqual(w.chunk_block_data[0, 0], expected)
        self.assertTrue(all(w.world[p] == bid for p, bid in expected.items()))
        self.assertEqual(list(work), [])

    def test_reset_discards_retirement_before_a_new_world_is_published(self):
        w.ensure_chunk_data(0, 0)
        work = w.retire_chunk_data(0, 0)
        next(work)
        w.clear_world_data()
        w.world[0, 0, 0] = 1
        self.assertEqual(list(work), [])
        self.assertEqual(w.world, {(0, 0, 0): 1})
        self.assertFalse(w.retiring_chunks)

    def test_cancelling_a_returning_build_does_not_cancel_shared_retirement(self):
        w.ensure_chunk_data(0, 0)
        expected = dict(w.chunk_block_data[0, 0])
        retiring = w.retire_chunk_data(0, 0)
        next(retiring)
        returning = w.ensure_chunk_data_steps(0, 0)
        next(returning)
        returning.close()
        self.assertIsNotNone(retiring.gi_frame)
        w.ensure_chunk_data(0, 0)
        self.assertEqual(w.chunk_block_data[0, 0], expected)
        self.assertEqual({p: bid for p, bid in w.world.items() if p[0]//16 == p[2]//16 == 0}, expected)

    def test_direction_reversal_reorders_pending_work_inside_same_chunk(self):
        with patch.object(w, 'streaming_active', False):
            chunks.update_chunks(0, 0, velocity=Vec3(300, 0, 0))
            forward = list(chunks._chunk_build_queue)
            chunks.update_chunks(0, 0, velocity=Vec3(-300, 0, 0))
            backward = list(chunks._chunk_build_queue)
        self.assertEqual(set(forward), set(backward))
        self.assertNotEqual(forward, backward)
        self.assertEqual(len(backward), len(set(backward)))

    def test_fast_flight_starts_building_at_the_leading_edge(self):
        with patch.object(w, 'streaming_active', True), patch.object(terrain, 'profile', return_value=('plains', 0)):
            previous_distance = chunks.render_distance
            self.addCleanup(chunks.set_render_distance, previous_distance)
            chunks.set_render_distance(2)
            chunks.update_chunks(0, 0, py=100, velocity=Vec3(300, 0, 0))
            self.assertEqual(chunks._chunk_build_queue[0], (4, 0))
            self.assertNotIn((4, 1), chunks.loaded_chunks)
            chunks.update_chunks(0, 0, py=100, velocity=Vec3(-300, 0, 0))
            self.assertEqual(chunks._chunk_build_queue[0], (-4, 0))
            self.assertNotIn((4, 0), chunks.loaded_chunks)

    def test_fast_ground_travel_loads_contact_area_synchronously_and_queues_ahead(self):
        previous_distance = chunks.render_distance
        self.addCleanup(chunks.set_render_distance, previous_distance)
        chunks.set_render_distance(2)
        with patch.object(w, 'streaming_active', True), patch.object(terrain, 'profile', return_value=('plains', 80)), \
                patch.object(w, 'ensure_chunk_data', side_effect=lambda *key: w.generated_chunks.add(key)) as prepare:
            chunks.update_chunks(8, 8, py=82)
            prepare.reset_mock()
            chunks.update_chunks(8, 23, py=82, velocity=Vec3(0, 0, 115))
            prepare.assert_not_called()
            self.assertEqual(chunks._chunk_build_queue[0], (0, 4))
            chunks.update_chunks(8, 27, py=82, velocity=Vec3(0, 0, 115))
            prepare.assert_called_once_with(0, 2)

    def test_dragstrip_preloads_both_lanes_before_the_car_moves(self):
        previous_distance = chunks.render_distance
        self.addCleanup(chunks.set_render_distance, previous_distance)
        chunks.set_render_distance(2)
        strip = dragstrips.Strip(16, 80, 320, 42)
        with patch.object(w, 'streaming_active', True), \
                patch.object(dragstrips, 'in_player_cell', return_value=strip), \
                patch.object(w, 'ensure_chunk_data', side_effect=lambda *key: w.generated_chunks.add(key)) as prepare:
            chunks.update_chunks(19, 328, py=81)
            self.assertEqual(list(chunks._chunk_build_queue)[:4], [(1, 20), (0, 20), (1, 21), (0, 21)])
            self.assertIn((0, 25), chunks.loaded_chunks)
            w.generated_chunks.add((0, 25))
            prepare.reset_mock()
            chunks.update_chunks(19, 328, py=81, velocity=Vec3(0, 0, 119))
            prepare.assert_not_called()
            self.assertNotIn((0, 25), chunks._pending_data_unloads)
            chunks.update_chunks(19, 341, py=81, velocity=Vec3(0, 0, -119))
            self.assertIn((0, 19), chunks._strip_mesh_keys)
            self.assertNotIn((0, 25), chunks._strip_mesh_keys)

    def test_dragstrip_contact_resumes_chunk_data_and_leaves_mesh_budgeted(self):
        key = (0, 20)
        meshes = []

        def build():
            yield
            w.generated_chunks.add(key)
            yield
            meshes.append(key)

        work = build()
        next(work)
        chunks._strip_mesh_keys.add(key)
        with patch.object(chunks, '_active_build', (key, work)), patch.object(w, 'ensure_chunk_data') as ensure:
            chunks._ensure_contact_data(key)
            ensure.assert_not_called()
            self.assertIn(key, w.generated_chunks)
            self.assertEqual(meshes, [])
            chunks.process_block_build()
            self.assertEqual(meshes, [key])

    @unittest.skipUnless(native_chunks.backend is not None, 'chunk extension is unavailable')
    def test_native_terrain_matches_python_for_legacy_and_current_worlds(self):
        positions = [(x, z) for x in range(-173, 174, 19) for z in range(-193, 194, 23)]
        positions.extend((x, z) for x in range(-16000, 16001, 1937) for z in range(-16000, 16001, 2081))
        sample = terrain.ocean_profile.__wrapped__
        for legacy, seed in ((False, 42), (True, -7), (False, 2**65+71)):
            terrain._land_profile.cache_clear()
            with patch.object(terrain, 'legacy_center', legacy):
                native = [sample(x, z, seed) for x, z in positions]
                with patch.object(native_chunks, 'backend', None):
                    fallback = [sample(x, z, seed) for x, z in positions]
            self.assertEqual(native, fallback)
        terrain._land_profile.cache_clear()

    @unittest.skipUnless(native_chunks.backend is not None, 'chunk extension is unavailable')
    def test_native_cube_faces_match_python_at_chunk_borders_and_edited_heights(self):
        stone, grass, slab = B('stone'), B('grass'), B('oak_slab')
        w.world.update({(x, y, z): stone if y < 3 else grass
                        for x in range(-1, 4) for z in range(-1, 4) for y in range(-1, 4)})
        w.world.update({(0, 2, 1): slab, (1, 530, 1): stone})
        w.world.pop((1, 1, 1))
        w.rebuild_chunk_block_index()
        atlas = {stone: ((0, 0, .25, .25),)*3, grass: ((.25, 0, .5, .25), (.5, 0, .75, .25),
                 (.75, 0, 1, .25)), slab: ((.25, .25, .5, .5),)*3}

        def capture():
            work = chunk_geometry(0, 0)
            with self.assertRaises(StopIteration) as finished:
                while True:
                    next(work)
            groups, surfaces = finished.exception.value
            faces = {}
            for key, data in groups.items():
                quads = len(data['v'])//12
                self.assertEqual(len(data['t']), quads*6)
                self.assertEqual(len(data['u']), quads*8)
                faces[key] = sorted((tuple(data['v'][i*12:(i+1)*12]), tuple(data['u'][i*8:(i+1)*8]))
                                    for i in range(quads))
                for i in range(quads):
                    base = i*4
                    self.assertEqual(tuple(data['t'][i*6:(i+1)*6]),
                                     (base, base+2, base+1, base, base+3, base+2))
            return faces, surfaces

        with patch.object(w, 'BLOCK_ATLAS_TEX', object()), patch.object(w, 'BLOCK_ATLAS_RECTS', atlas):
            native = capture()
            with patch.object(native_chunks, 'backend', None):
                fallback = capture()
        self.assertEqual(native, fallback)

    def test_first_mesh_culls_stone_at_chunk_edges_and_keeps_cave_faces(self):
        stone = B('stone')
        w.world.update({(x, y, z): stone for x in range(-2, 3) for z in range(-2, 3)
                        for y in (*range(-2, 5), *range(519, 522))})
        w.world.pop((0, 2, 1))
        w.world[-1, 1, 0] = B('glass')
        w.rebuild_chunk_block_index()
        work = chunk_geometry(0, 0)
        with self.assertRaises(StopIteration) as finished:
            while True:
                next(work)
        _, surface = finished.exception.value
        expected = {pos: bid for pos, bid in w.chunk_block_data[0, 0].items()
                    if _exposed(pos, bid, w.world.get)}
        self.assertEqual(surface, expected)

    def test_interior_source_rejection_preserves_exact_fluid_frontier(self):
        for liquid in (WATER_ID, CONDENSATE_ID, LAVA_ID):
            with self.subTest(liquid=liquid):
                w.clear_world_data()
                w.streaming_active = True
                data = {(x, y, z): liquid if y else B('stone')
                        for x in range(16) for z in range(16) for y in range(4)}
                data.pop((8, 1, 8))
                def generated(*args):
                    yield
                    return data
                with patch.object(terrain, 'generate_chunk_steps', side_effect=generated):
                    w.ensure_chunk_data(0, 0)
                expected = {p for p in water.water_sources if water._can_propagate(p, 0)}
                self.assertEqual(set(water._scheduled_flow), expected)


if __name__ == '__main__':
    unittest.main()
