"""Storage conservation, contained irrigation and coarse flight streaming."""
import copy
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from ursina import Vec3
from blocks.block_definitions import *
from systems import storage, gameplay as gp, item_state, water
from world import villages, chunks, far_terrain, dimensions, save_load
import player.player_controller as pc
import world.world as w


def finish(work):
    while True:
        try:
            next(work)
        except StopIteration as result:
            return result.value


class StorageTests(unittest.TestCase):
    pos = (0, 1, 0)

    def setUp(self):
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        for module, name, value in (
            (w, 'current_mode', 'game'), (w, 'world_root', None), (w, 'mob_root', None),
            (gp, 'game_mode', gp.SURVIVAL), (gp, 'inventory', {}),
            (pc, 'doners_carried', 0), (pc, 'player', SimpleNamespace(x=1, y=1, z=0)),
            (dimensions, 'active', 'overworld'),
        ):
            mocked = patch.object(module, name, value)
            mocked.start()
            self.addCleanup(mocked.stop)
        item_state.reset()
        w.set_block(*self.pos, B('crate'), rebuild=False)

    def test_open_close_transfer_break_and_roundtrip_conserve_items(self):
        gp.add(ITEM_IRON_ID, 70)
        self.assertTrue(storage.open_chest(self.pos))
        self.assertEqual(base_content(w.world[self.pos]), 663)
        self.assertEqual(storage.deposit(self.pos, ITEM_IRON_ID, 70), 64)
        self.assertEqual(gp.quantity(ITEM_IRON_ID), 6)
        saved = copy.deepcopy(storage.snapshot())
        storage.restore(saved)
        self.assertEqual(w.world[self.pos], B('crate'))
        self.assertEqual(storage.withdraw(self.pos, 0, 3), 3)
        self.assertEqual(gp.quantity(ITEM_IRON_ID), 9)
        w.set_block(*self.pos, 0, rebuild=False)
        self.assertEqual(gp.quantity(ITEM_IRON_ID), 70)
        self.assertNotIn(self.pos, storage.states)
        w.set_block(*self.pos, 0, rebuild=False)
        self.assertEqual(gp.quantity(ITEM_IRON_ID), 70)

    def test_capacity_and_distance_cannot_destroy_backpack_items(self):
        gp.add(ITEM_IRON_ID, 80)
        storage.states[self.pos] = [dict(iid=ITEM_COAL_ID, count=64) for _ in range(storage.CAPACITY)]
        self.assertEqual(storage.deposit(self.pos, ITEM_IRON_ID, 64), 0)
        self.assertEqual(gp.quantity(ITEM_IRON_ID), 80)
        pc.player.x = 100
        self.assertEqual(storage.withdraw(self.pos, 0), 0)
        self.assertFalse(storage.open_chest(self.pos))

    def test_block_above_prevents_opening_the_lid(self):
        w.world[0, 2, 0] = B('stone')
        self.assertFalse(storage.open_chest(self.pos))
        self.assertEqual(w.world[self.pos], B('crate'))

    def test_food_expiry_and_worn_tools_survive_both_transfers_and_saving(self):
        gp.add(ITEM_BREAD_ID, 3, fresh_for=90)
        gp.add(ITEM_IRON_PICKAXE_ID)
        item_state.wear(ITEM_IRON_PICKAXE_ID, 37)
        uses = item_state.remaining_uses(ITEM_IRON_PICKAXE_ID)
        storage.deposit(self.pos, ITEM_BREAD_ID, 3)
        storage.deposit(self.pos, ITEM_IRON_PICKAXE_ID)
        item_state.advance(30)
        storage.restore(copy.deepcopy(storage.snapshot()))
        storage.withdraw(self.pos, 0, 3)
        storage.withdraw(self.pos, 0)
        self.assertEqual(item_state.freshness(ITEM_BREAD_ID), 60)
        self.assertEqual(item_state.remaining_uses(ITEM_IRON_PICKAXE_ID), uses)
        self.assertEqual(gp.quantity(ITEM_BREAD_ID), 3)

    def test_expired_food_is_not_refreshed_and_empty_chests_stay_empty(self):
        gp.add(ITEM_BREAD_ID, fresh_for=2)
        storage.deposit(self.pos, ITEM_BREAD_ID)
        item_state.advance(3)
        self.assertEqual(storage.contents(self.pos), [])
        storage.restore(storage.snapshot())
        self.assertEqual(storage.contents(self.pos), [])
        self.assertEqual(gp.quantity(ITEM_BREAD_ID), 0)

    def test_natural_household_supplies_initialize_once_and_dimensions_are_isolated(self):
        v = villages.nearest(0, 0, 42)
        hx, hz = villages.HOUSES[0]
        pos = (v.x+hx+2, v.y+1, v.z+hz+1)
        w.current_seed = 42
        w.world[pos] = B('crate')
        pc.player.x, pc.player.y, pc.player.z = pos
        supplies = storage.contents(pos)
        self.assertGreater(len(supplies), 1)
        while storage.contents(pos):
            storage.withdraw(pos, 0, 64)
        saved = storage.snapshot()
        storage.reset()
        dimensions.active = 'luna'
        self.assertEqual(storage.contents(pos), [])
        dimensions.active = 'overworld'
        storage.restore(saved)
        self.assertEqual(storage.contents(pos), [])
        probe = SimpleNamespace(x=0, y=1, z=0, rotation_x=0, rotation_y=0, rotation_z=0)
        self.assertIn('chests', save_load.dimension_snapshot(probe))


class VillageAndDistanceTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        chunks.unload_all_chunks()
        self.addCleanup(w.clear_world_data)
        self.addCleanup(chunks.unload_all_chunks)
        for module, name, value in ((dimensions, 'active', 'overworld'), (w, 'world_root', None),
                                    (w, 'current_mode', 'game'), (w, 'current_seed', 42)):
            mocked = patch.object(module, name, value)
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_every_house_is_furnished_and_irrigation_does_not_escape(self):
        v = villages.nearest(0, 0, 42)
        data = {pos: bid for pos, bid in villages.layout(v) if bid}
        for hx, hz in villages.HOUSES:
            self.assertEqual(data[v.x+hx-2, v.y+1, v.z+hz], DONER_BED_ID)
            self.assertEqual(data[v.x+hx-2, v.y+1, v.z+hz+1], DONER_BED_HEAD_ID)
            self.assertEqual(data[v.x+hx+2, v.y+1, v.z+hz+1], B('crate'))
            self.assertEqual(data[v.x+hx, v.y+1, v.z+hz+1], TABLE_ID)
        w.world.update(data)
        initial = {pos for pos, bid in data.items() if bid == WATER_ID}
        water.initialize_sources(initial)
        with patch.object(w, 'rebuild_water_chunk'), patch.object(w, 'rebuild_plant_chunk'):
            for _ in range(40):
                water.update(.25)
        self.assertEqual(set(water.water_positions_in_chunk(*chunks.pos_to_chunk(v.x+20, v.z+8))) & set(data),
                         {p for p in initial if chunks.pos_to_chunk(p[0], p[2]) == chunks.pos_to_chunk(v.x+20, v.z+8)})
        self.assertEqual({p for p, bid in w.world.items() if bid == WATER_ID}, initial)

    def test_water_waits_for_unknown_chunk_instead_of_leaking_through_unloaded_rim(self):
        w.streaming_active = True
        w.generated_chunks.add((0, 0))
        source = (15, 2, 8)
        for x in range(14, 16):
            for z in range(7, 10):
                w.world[x, 1, z] = B('stone')
                if x == 14 or z in (7, 9):
                    w.world[x, 2, z] = B('stone')
        water.add_water_source(*source)
        for _ in range(4):
            water.update(.25)
        self.assertNotIn((16, 2, 8), w.world)
        for z in range(7, 10):
            w.world[16, 1, z] = w.world[16, 2, z] = B('stone')
        w.generated_chunks.add((1, 0))
        water.chunk_ready(1, 0)
        for _ in range(4):
            water.update(.25)
        self.assertEqual(w.world[16, 2, 8], B('stone'))
        self.assertEqual({p for p, bid in w.world.items() if bid == WATER_ID}, {source})

    def test_high_flight_queues_detail_without_synchronous_generation_and_landing_restores_it(self):
        w.streaming_active = True
        chunks._last_player_chunk = None
        with patch('world.terrain.profile', return_value=('plains', 80)), patch.object(w, 'ensure_chunk_data') as generate:
            for x in (0, 16, 32, 48):
                chunks.update_chunks(x, 0, py=1000, velocity=Vec3(300, 0, 0))
            generate.assert_not_called()
            self.assertTrue(chunks._airborne_streaming)
            self.assertGreater(len(chunks._chunk_build_queue), 0)
            chunks.update_chunks(48, 0, py=90, velocity=Vec3(0))
            self.assertEqual(generate.call_count, 9)
            self.assertFalse(chunks._airborne_streaming)

    def test_coarse_geometry_never_generates_voxels_or_collision_and_matches_surface_height(self):
        with patch('world.terrain.generate_chunk') as generate, patch.object(w, 'ensure_chunk_data') as ensure:
            vertices, colors, triangles = finish(far_terrain.geometry(0, 0, 64, 42, 'overworld'))
            generate.assert_not_called()
            ensure.assert_not_called()
        self.assertGreater(len(triangles), 0)
        self.assertEqual(len(vertices), len(colors))
        self.assertLess(len(vertices), 16*6*4)
        self.assertEqual(vertices[0][1], far_terrain.sample(0, 0, 42, 'overworld')[0])
        self.assertEqual(w.world, {})

    def test_medium_terrain_extends_in_flight_direction_and_respects_the_world_border(self):
        far_terrain.reset()
        self.addCleanup(far_terrain.reset)
        edge = w.WORLD_HALF-5
        far_terrain._update_medium(edge, 0, Vec3(0, 0, 300), True)
        keys = [key for key, step in far_terrain._medium.queue if step == 8]
        self.assertIn((edge//64, 3), keys)
        self.assertNotIn((edge//64, -3), keys)
        self.assertTrue(all(w.world_contains(x*64, z*64) for x, z in keys))

    def test_surface_mask_gives_detail_precedence_over_the_medium_layer(self):
        far_terrain.reset()
        self.addCleanup(far_terrain.reset)
        with patch.dict(far_terrain.medium_tiles, {(0, 0): object()}), patch.dict(w.chunk_entities, {(0, 0): []}):
            x0, z0 = far_terrain._detail_mask(0, 0)
            pixels = bytes(far_terrain._mask.get_ram_image())
            at = lambda x, z: pixels[(z-z0)*far_terrain.MASK_SIZE + x-x0]
            self.assertEqual(at(0, 0), 255)
            self.assertEqual(at(3, 3), 128)
            self.assertEqual(at(4, 3), 0)


if __name__ == '__main__':
    unittest.main()
