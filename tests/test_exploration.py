"""Streaming, terrain seams, physical snow, hostile stairs and rare eclipses."""
import json
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from ursina import Vec3
from blocks.block_definitions import *
from world import terrain, chunks, dimensions
from systems import day_night, gameplay as gp, weather
from entities import sheep, hostiles
import world.world as w
import player.player_controller as pc


class ExplorationTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        chunks.unload_all_chunks()
        for module, name, value in (
            (w, 'current_mode', 'game'), (w, 'terrain_generation', 2),
            (w, 'world_root', None), (gp, 'game_mode', gp.CREATIVE),
            (dimensions, 'active', dimensions.OVERWORLD),
            (day_night, 'day_index', 0), (day_night, '_time_of_day', .25),
            (gp, 'inventory', {}), (hostiles, 'hostile_list', []),
            (pc, 'player', SimpleNamespace(x=20, y=1, z=.5, height=1.8,
                footprint_radius=.32, collision_skin=.001)),
        ):
            mocked = patch.object(module, name, value)
            mocked.start()
            self.addCleanup(mocked.stop)
        for target in ('world.world.rebuild_chunk', 'world.world.rebuild_plant_chunk', 'ui.menu.update_sel_text'):
            mocked = patch(target)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.addCleanup(w.clear_world_data)
        self.addCleanup(chunks.unload_all_chunks)
        terrain.legacy_center = False
        terrain.profile.cache_clear()

    def test_chunk_eviction_regenerates_identically_and_keeps_placed_and_removed_blocks(self):
        w.generate_terrain_data(7)
        original = dict(w.chunk_block_data[0, 0])
        placed, removed = (1, 220, 1), (2, 10, 2)
        w.set_block(*placed, B('cherry_log'), rebuild=False)
        w.set_block(*removed, 0, rebuild=False)
        w.forget_chunk_data(0, 0)
        self.assertNotIn(placed, w.world)
        self.assertEqual(w.player_changes[placed], B('cherry_log'))
        w.ensure_chunk_data(0, 0)
        expected = {**original, placed: B('cherry_log')}
        expected.pop(removed, None)
        self.assertTrue(w.chunk_block_data[0, 0] == expected)
        # Moving far away releases old terrain, including the column light map.
        chunks.update_chunks(1000, 1000)
        while chunks._data_unload_queue:
            chunks._process_data_unload()
        self.assertNotIn((0, 0), w.generated_chunks)
        self.assertNotIn((1, 1), w.solid_column_tops)
        self.assertLessEqual(len(w.generated_chunks), 9)
        self.assertEqual(w.player_changes[placed], B('cherry_log'))

    def test_biomes_are_broad_and_mountains_have_thin_and_thick_snow(self):
        found, heights, layers = set(), [], set()
        for x in range(-2304, 2305, 96):
            for z in range(-2304, 2305, 96):
                biome, h = terrain.profile(x, z, 42)
                found.add(biome)
                heights.append(h)
                if h >= 98:
                    layers.add(terrain.snow_layers(x, z, 42))
        self.assertEqual(found, set(terrain.BIOMES))
        self.assertGreater(max(heights), 145)
        self.assertGreater(len(layers), 3)
        self.assertGreaterEqual(terrain.BIOME_SIZE, 384)

    def test_tree_crowns_cross_chunk_edges_and_chunks_ignore_visit_order(self):
        seed = 7
        root = next((x, z) for x in range(-150, 151) for z in range(-20, 21)
                    if x % 16 in (0, 15) and terrain.tree_kind(x, z, seed))
        tree = dict(terrain.tree_blocks(*root, seed))
        self.assertGreater(max(y for x, y, z in tree)-terrain.profile(*root, seed)[1], 7)
        keys = {chunks.pos_to_chunk(x, z) for x, y, z in tree}
        self.assertGreater(len(keys), 1)
        forward = {key: terrain.generate_chunk(*key, seed) for key in sorted(keys)}
        backward = {key: terrain.generate_chunk(*key, seed) for key in sorted(keys, reverse=True)}
        self.assertTrue(forward == backward)
        for pos in tree:
            self.assertIn(pos, forward[chunks.pos_to_chunk(pos[0], pos[2])])

    def test_snow_stacks_in_eighths_with_physical_collision_and_support(self):
        w.selected_block = SNOW_LAYER_IDS[0]
        w.set_block(0, 0, 0, B('stone'), rebuild=False)
        for layers in range(1, 9):
            pc.place_selected_block((0, 1, 0))
            self.assertEqual(w.world[0, 1, 0], SNOW_LAYER_IDS[layers-1])
            self.assertAlmostEqual(w.solid_ground_y(.5, .5), 1+layers/8)
            probe = SimpleNamespace(footprint_radius=.32, collision_skin=.001, height=1.8)
            self.assertFalse(pc.MimecraftPlayer.collides_at(probe, .5, 1+layers/8, .5))
            self.assertTrue(pc.MimecraftPlayer.collides_at(probe, .5, 1+layers/8-.02, .5))
        pc.place_selected_block((0, 2, 0))
        self.assertEqual(w.world[0, 2, 0], SNOW_LAYER_IDS[0])
        w.set_block(0, 0, 0, 0, rebuild=False)
        self.assertNotIn((0, 1, 0), w.world)
        self.assertNotIn((0, 2, 0), w.world)

    def test_monsters_walk_up_and_down_stairs_below_a_cave_roof(self):
        for x in range(-3, 9):
            for z in range(-3, 4):
                top = min(max(x, 0), 3)
                for y in range(top+1):
                    w.world[x, y, z] = B('stone')
                w.world[x, 8, z] = B('stone')
        animal = SimpleNamespace(x=.5, y=1, z=.5, attack_remaining=0,
            kind='zombie', speed=1.8, walk_phase=0, rotation_y=0,
            legs=[SimpleNamespace(rotation_x=0) for _ in range(4)])
        pc.player.x, pc.player.y = 6, 4
        for _ in range(60):
            hostiles.HostileSheep.update_hostile(animal, .05)
            self.assertTrue(sheep.sheep_can_stand_at(animal.x, animal.y, animal.z))
        self.assertEqual(animal.y, 4)
        self.assertGreater(animal.x, 3)
        pc.player.x, pc.player.y = -.5, 1
        for _ in range(65):
            hostiles.HostileSheep.update_hostile(animal, .05)
        self.assertEqual(animal.y, 1)
        self.assertLess(animal.x, 1)

    def test_daytime_bats_only_spawn_inside_caves(self):
        gp.game_mode = gp.SURVIVAL
        pc.player.x, pc.player.y, pc.player.z = 0, 5, 0
        day_night.set_time_of_day(.25)
        with patch.object(hostiles, 'HostileSheep', side_effect=lambda pos, kind: SimpleNamespace(kind=kind, y=pos.y)):
            self.assertIsNone(hostiles.spawn())
            for x in range(-30, 31):
                for z in range(-30, 31):
                    w.world[x, 4, z] = B('stone')
                    w.world[x, 10, z] = B('stone')
            w.rebuild_solid_column_tops()
            enemy = hostiles.spawn()
            self.assertIsNotNone(enemy)
            self.assertEqual(enemy.kind, 'bat')
            self.assertEqual(enemy.y, 5)

    def test_fog_is_unchanged_when_observer_steps_under_a_roof(self):
        with patch.object(weather, 'fog_density', .05), patch.object(weather, 'exposed', return_value=True):
            outside = weather.atmosphere(1)
        with patch.object(weather, 'fog_density', .05), patch.object(weather, 'exposed', return_value=False):
            self.assertEqual(weather.atmosphere(1), outside)

    def test_ore_veins_obey_height_bands_even_in_tall_mountains(self):
        from world.underground import ORE_BANDS
        w.generate_terrain_data(3)
        for name, attempts, low, high, minimum, maximum in ORE_BANDS:
            ys = [y for (x, y, z), bid in w.world.items() if bid == B(name)]
            self.assertTrue(ys, name)
            self.assertGreaterEqual(min(ys), low)
            self.assertLessEqual(max(ys), high)
        self.assertTrue(any(y > 80 for (x, y, z), bid in w.world.items() if bid == B('coal_ore')))

    def test_natural_spit_portions_survive_eviction_and_snapshot(self):
        from world import save_load
        w.generate_terrain_data(42)
        pos = next(pos for pos, bid in w.world.items() if bid == DONER_SPIT_ID)
        self.assertNotIn(pos, w.player_changes)
        self.assertTrue(w.take_doner_from_spit(pos))
        self.assertEqual(w.doner_spit_remaining[pos], 9)
        w.forget_chunk_data(*chunks.pos_to_chunk(pos[0], pos[2]))
        player = SimpleNamespace(x=1000, y=80, z=1000, rotation_x=0, rotation_y=0, rotation_z=0)
        saved = save_load.dimension_snapshot(player)
        self.assertIn(dict(x=pos[0], y=pos[1], z=pos[2], remaining=9), saved['doner_spits'])
        w.ensure_chunk_data(*chunks.pos_to_chunk(pos[0], pos[2]))
        self.assertEqual(w.doner_spit_remaining[pos], 9)

    def test_eclipse_is_rare_smooth_and_absent_at_night_or_in_shadow(self):
        days = [day for day in range(24000) if day_night.eclipse_day(day, 42)]
        self.assertTrue(50 < len(days) < 160)
        with patch.object(w, 'current_seed', 42):
            day_night.restore_day(days[0])
            day_night.set_time_of_day(.25)
            self.assertEqual(day_night.eclipse_strength(), 1)
            day_night.set_time_of_day(.21)
            self.assertTrue(0 < day_night.eclipse_strength() < 1)
            day_night.set_time_of_day(.75)
            self.assertEqual(day_night.eclipse_strength(), 0)
            day_night.set_time_of_day(.25)
            dimensions.active = dimensions.SHADOW
            self.assertEqual(day_night.eclipse_strength(), 0)

    def test_render_setting_round_trip_keeps_other_preferences(self):
        from ui import render_settings, localization
        previous = chunks.render_distance
        self.addCleanup(lambda: chunks.set_render_distance(previous))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            path.write_text(json.dumps({'language': 'de', 'appearance': {'hat': 'x'}}))
            with patch.object(localization, 'SETTINGS_PATH', str(path)):
                chunks.set_render_distance(4)
                render_settings.change(2)
                chunks.set_render_distance(2)
                render_settings.load()
                self.assertEqual(chunks.render_distance, 6)
                self.assertEqual(json.loads(path.read_text())['appearance'], {'hat': 'x'})

    def test_every_tree_species_supplies_early_survival_tools(self):
        from systems import crafting
        gp.game_mode = gp.SURVIVAL
        for log in ('wood', 'spruce_log', 'birch_log', 'dark_log', 'cherry_log'):
            gp.inventory.clear()
            gp.add(B(log), 4)
            self.assertTrue(crafting.craft(ITEM_STICK_ID), log)
            self.assertTrue(crafting.craft(ITEM_WOOD_PICKAXE_ID), log)
            self.assertEqual(gp.quantity(ITEM_WOOD_PICKAXE_ID), 1)


if __name__ == '__main__':
    unittest.main()
