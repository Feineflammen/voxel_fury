"""Check natural underground content and migration without a game window."""
import unittest
import math
import copy
from collections import Counter, deque
from unittest.mock import patch

from blocks.block_definitions import (
    B, DIRS, DIRT_DEPTH, TERRAIN_BASE, TERRAIN_HEIGHT_INCREASE, WATER_LEVEL, WORLD_MIN_Y, WORLD_HEIGHT_RAISE,
)
import world.world as w
from world.save_load import _upgrade_terrain_height, SAVE_VERSION


class UndergroundTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        self.half_patch = patch.object(w, 'WORLD_HALF', 24)
        self.half_patch.start()
        self.generation_patch = patch.object(w, 'terrain_generation', 2)
        self.generation_patch.start()

    def tearDown(self):
        w.clear_world_data()
        self.half_patch.stop()
        self.generation_patch.stop()

    def generate(self, seed):
        w.generate_terrain_data(seed)
        for cx in range(-2, 2):
            for cz in range(-2, 2):
                w.ensure_chunk_data(cx, cz)

    def test_deep_world_has_walkable_caves_and_all_ores_inside_rock(self):
        self.generate(12345)
        counts = Counter(w.world.values())
        for name in ('coal_ore', 'iron_ore', 'copper_ore', 'gold_ore', 'diamond_ore', 'emerald_ore'):
            self.assertGreater(counts[B(name)], 0, name)
        self.assertGreaterEqual(TERRAIN_BASE - WORLD_MIN_Y, 40)
        cave_cells = set()
        for x in range(-24, 24):
            for z in range(-24, 24):
                self.assertEqual(w.world[(x, WORLD_MIN_Y, z)], B('stone'))
                surface = w.terrain_height(x, z, 12345)
                for y in range(WORLD_MIN_Y + 3, surface - DIRT_DEPTH - 2):
                    if (x, y, z) not in w.world and (x, y + 1, z) not in w.world:
                        cave_cells.add((x, y, z))
                # Lakes retain their solid floor, with no flooded cave shafts.
                if surface <= WATER_LEVEL:
                    self.assertEqual(w.world[(x, surface, z)], B('sand'))
        self.assertGreater(len(cave_cells), 100)
        largest = 0
        while cave_cells:
            pending = deque([cave_cells.pop()])
            size = 0
            while pending:
                x, y, z = pending.popleft()
                size += 1
                for dx, dy, dz in DIRS:
                    neighbour = (x + dx, y + dy, z + dz)
                    if neighbour in cave_cells:
                        cave_cells.remove(neighbour)
                        pending.append(neighbour)
            largest = max(largest, size)
        self.assertGreater(largest, 100)
        ore_ids = {B(name) for name in ('coal_ore', 'iron_ore', 'copper_ore', 'gold_ore', 'diamond_ore', 'emerald_ore')}
        for (x, y, z), bid in w.world.items():
            if bid in ore_ids:
                self.assertLessEqual(y, w.terrain_height(x, z, 12345) - DIRT_DEPTH)
                self.assertGreaterEqual(y, WORLD_MIN_Y + 3)

    def test_generation_is_repeatable_and_saved_edits_take_precedence(self):
        self.generate(6789)
        original = dict(w.world)
        w.clear_world_data()
        self.generate(6789)
        self.assertEqual(w.world, original)
        ore = next(pos for pos, bid in original.items() if bid == B('iron_ore'))
        placed = (0, 10, 0)
        w.clear_world_data()
        w.player_changes[ore] = 0
        w.player_changes[placed] = B('wood')
        self.generate(6789)
        self.assertNotIn(ore, w.world)
        self.assertEqual(w.world[placed], B('wood'))
        self.assertEqual(w.chunk_block_data[w.chunks.pos_to_chunk(0, 0)][placed], B('wood'))

    def test_cave_entrances_exist_and_spawn_stays_on_solid_land(self):
        self.generate(7)
        entrances = [(x, z) for x in range(-24, 24) for z in range(-24, 24)
                     if w.terrain_height(x, z, 7) > WATER_LEVEL + 1
                     and (x, w.terrain_height(x, z, 7), z) not in w.world]
        self.assertTrue(entrances)
        x, y, z = w.find_safe_spawn(7)
        bx, bz = math.floor(x), math.floor(z)
        surface = w.terrain_height(bx, bz, 7)
        self.assertIn((bx, surface, bz), w.world)
        self.assertGreater(y, WATER_LEVEL)
        self.assertFalse(w.block_is_solid(w.world.get((bx, math.floor(y), bz), 0)))

    def test_old_save_moves_edits_player_sheep_and_spits_without_mutating_input(self):
        old = {'version': 48, 'player': {'pos': [1, 7, 2]},
               'changes': [{'x': 1, 'y': 4, 'z': 2, 'id': 0}],
               'sheep': [{'x': 1, 'y': 8.5, 'z': 2}],
               'doner_spits': [{'x': 1, 'y': 5, 'z': 2, 'remaining': 6}]}
        raised = _upgrade_terrain_height(old)
        self.assertEqual(old['player']['pos'][1], 7)
        self.assertEqual(raised['player']['pos'][1], 7 + TERRAIN_HEIGHT_INCREASE)
        for key in ('changes', 'sheep', 'doner_spits'):
            self.assertEqual(raised[key][0]['y'], old[key][0]['y'] + TERRAIN_HEIGHT_INCREASE)
        self.assertEqual(raised['changes'][0]['id'], 0)
        self.assertEqual(raised['doner_spits'][0]['remaining'], 6)
        raised['version'] = SAVE_VERSION
        self.assertEqual(_upgrade_terrain_height(raised), raised)
        self.assertEqual(_upgrade_terrain_height({'version': 44, 'player': {'pos': None}})['player']['pos'], None)

    def test_recent_save_raises_both_dimensions_boats_and_hostiles_by_thirty(self):
        state = {'player': {'pos': [1, 70, 2]}, 'changes': [{'x': 1, 'y': 63, 'z': 2, 'id': 0}],
                 'boats': [{'pos': [2, 43, 4], 'yaw': 90}], 'hostiles': [{'x': 1, 'y': 70, 'z': 2}]}
        old = {'version': 53, **state, 'dimensions': {'overworld': copy.deepcopy(state), 'shadow': copy.deepcopy(state)}}
        raised = _upgrade_terrain_height(old)
        self.assertEqual(old['player']['pos'][1], 70)
        for target in (raised, *raised['dimensions'].values()):
            self.assertEqual(target['player']['pos'][1], 70+WORLD_HEIGHT_RAISE)
            self.assertEqual(target['changes'][0]['y'], 63+WORLD_HEIGHT_RAISE)
            self.assertEqual(target['boats'][0]['pos'][1], 43+WORLD_HEIGHT_RAISE)
            self.assertEqual(target['hostiles'][0]['y'], 70+WORLD_HEIGHT_RAISE)


if __name__ == '__main__':
    unittest.main()
