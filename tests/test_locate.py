"""Locate searches agree with generation without loading or editing chunks."""
import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from blocks.block_definitions import WATER_LEVEL
from systems import commands
from ui import chat, localization as loc, menu
from world import chunks, dimensions, locate, structures, terrain, villages
import player.player_controller as pc
import world.world as w


class LocateTests(unittest.TestCase):
    def setUp(self):
        self.player = SimpleNamespace(x=0., z=0., position=(0., 100., 0.))
        for module, name, value in ((pc, 'player', self.player), (w, 'current_seed', 42),
                                    (dimensions, 'active', 'overworld'),
                                    (loc, 'current_language', 'en')):
            mocked = patch.object(module, name, value)
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_usage_lists_targets_and_rejects_bad_syntax_without_searching(self):
        with patch.object(locate, 'find_structure') as search:
            for line in ('/locate', '/locate help', '/locate unicorn',
                         '/locate structure desert', '/locate biome village',
                         '/locate village extra words'):
                result = commands.execute(line)
                self.assertIn('Structures: village', result)
                self.assertIn('cherry_grove', result)
            search.assert_not_called()
        self.assertIn('/locate', commands.execute('/help'))

    def test_short_explicit_case_and_german_village_forms(self):
        with patch.object(locate, 'find_structure', return_value=(123, 80, -45)) as search:
            for line in ('/locate village', '/locate structure village', '/locate VILLAGE', '/locate dorf'):
                result = commands.execute(line)
                self.assertIn('Village: X 123, Y 80, Z -45', result)
                self.assertIn('/tp 123 80 -45', result)
                self.assertIn('131 blocks away', result)
                search.assert_called_with('village', 0., 0., 42)
        self.assertEqual(self.player.position, (0., 100., 0.))

    def test_missing_result_and_missing_player_are_handled(self):
        with patch.object(locate, 'find_structure', return_value=None):
            result = commands.execute('/locate shipwreck')
            self.assertIn('Shipwreck: Not found', result)
            self.assertIn(str(locate.SEARCH_RADIUS), result)
        with patch.object(pc, 'player', None):
            self.assertEqual(commands.execute('/locate village'), loc.t('command_invalid'))
        with patch.object(self.player, 'x', float('nan')):
            self.assertEqual(commands.execute('/locate village'), loc.t('command_invalid'))

    def test_chat_fills_the_teleport_command_without_moving_the_player(self):
        field = SimpleNamespace(text='/locate village')
        with patch.object(chat, 'field', field), patch.object(chat, 'output', None), \
                patch.object(chat, 'history', []), patch.object(chat, 'messages', []), \
                patch.object(chat, '_history_index', 0), patch.object(chat, '_teleport_work', None), \
                patch.object(menu, 'update_status'), patch.object(locate, 'find_structure', return_value=(123.5, 80, -45)):
            chat.submit()
            self.assertEqual(field.text, '/tp 123.5 80 -45')
            self.assertEqual(chat.history, ['/locate village'])
            self.assertEqual(self.player.position, (0., 100., 0.))

    def test_teleport_waits_for_collision_data_and_meshes_before_moving(self):
        self.player.collides_at = lambda *pos: False
        work = []
        with patch.object(w, 'streaming_active', True), \
                patch.object(chunks, 'prepare_arrival_data', return_value=iter(('data slice',))) as data, \
                patch.object(chunks, 'prepare_arrival_meshes', return_value=iter(('mesh slice',))) as mesh:
            result = commands.execute('/tp 320.5 80 -80.5', start_teleport=work.append)
            self.assertEqual(result, loc.t('command_loading_terrain'))
            self.assertEqual(next(work[0]), 'data slice')
            mesh.assert_not_called()
            self.assertEqual(next(work[0]), 'mesh slice')
            self.assertEqual(self.player.position, (0., 100., 0.))
            with self.assertRaises(StopIteration) as finished:
                next(work[0])
            self.assertIn('Teleported', finished.exception.value)
            data.assert_called_once_with(20, -6)
            mesh.assert_called_once_with(20, -6)
            self.assertEqual(self.player.position, (320.5, 80., -80.5))

    def test_nearest_landmark_excludes_suppressed_outside_radius_and_border(self):
        nearest = structures.Structure('watchtower', -40, 90, -20)
        suppressed = structures.Structure('watchtower', 5, 90, 5)
        far = structures.Structure('watchtower', 200, 90, 100)
        outside = structures.Structure('watchtower', locate.SEARCH_RADIUS+1, 90, 0)
        wrong = structures.Structure('shipwreck', 1, 90, 1)
        candidates = {(0, 0): suppressed, (-1, -1): nearest, (1, 1): far,
                      (2, 0): outside, (0, 1): wrong}
        with patch.object(structures, 'landmark', side_effect=lambda gx, gz, *args: candidates.get((gx, gz))), \
                patch.object(villages, 'reserved', side_effect=lambda x, z, *args: x == 5):
            self.assertEqual(locate.find_structure('watchtower', 0, 0, 42), (-39.5, 91, -21.5))
            with patch.object(w, 'world_contains', return_value=False):
                self.assertIsNone(locate.find_structure('watchtower', 0, 0, 42))

    def test_rare_search_uses_rare_generator_and_negative_cells(self):
        target = structures.Structure('rift_sanctum', -500, 90, -400)
        with patch.object(structures, 'landmark', side_effect=lambda gx, gz, seed, rare:
                          target if (gx, gz, rare) == (-1, -1, True) else None), \
                patch.object(villages, 'reserved', return_value=False):
            self.assertEqual(locate.find_structure('rift_sanctum', -510, -400, 42), (-499.5, 91, -401.5))

    def test_arrival_also_respects_teleport_border_margin(self):
        target = structures.Structure('watchtower', 0, 90, -999)
        with patch.object(w, 'WORLD_HALF', 1000), \
                patch.object(structures, 'landmark', return_value=target), \
                patch.object(villages, 'reserved', return_value=False):
            self.assertIsNone(locate.find_structure('watchtower', 0, -900, 42))

    def test_real_village_and_structure_match_generation_without_chunk_loads(self):
        before = (dict(w.world), dict(w.player_changes), set(w.generated_chunks))
        with patch.object(w, 'ensure_chunk_data', side_effect=AssertionError('loaded chunk')):
            pos = locate.find_structure('village', 0, 0, 42)
            village = villages.nearest(0, 0, 42)
            self.assertIsNotNone(village)
            self.assertEqual(pos, (village.x, village.y+1, village.z-6))
            target = next(s for gx, gz in locate._cells(0, 0, 192)
                          if (s := structures.landmark(gx, gz, 42))
                          and math.hypot(s.x, s.z) < locate.SEARCH_RADIUS
                          and not villages.reserved(s.x, s.z, 42, 12))
            pos = locate.find_structure(target.kind, target.x, target.z, 42)
            self.assertEqual(pos, (target.x+.5, target.y+1, target.z-1.5))
        self.assertEqual(before, (w.world, w.player_changes, w.generated_chunks))

    def test_biome_search_returns_real_matching_column_and_stays_above_water(self):
        pos = locate.find_biome('desert', 0, 0, 42)
        self.assertIsNotNone(pos)
        self.assertEqual(terrain.profile(math.floor(pos[0]), math.floor(pos[2]), 42)[0], 'desert')
        with patch.object(terrain, 'profile', return_value=('deep_ocean', 2)):
            pos = locate.find_biome('deep_ocean', -31.9, 0, 42)
            self.assertEqual(pos, (-31.5, WATER_LEVEL+1, .5))
        with patch.object(locate, 'find_biome', return_value=(32.5, 100, -63.5)) as search:
            self.assertIn('/tp 32.5 100 -63.5', commands.execute('/locate biome desert'))
            self.assertIn('/tp 32.5 100 -63.5', commands.execute('/locate desert'))
            search.assert_called_with('desert', 0., 0., 42)

    def test_biome_missing_and_border_are_bounded(self):
        with patch.object(locate, 'SEARCH_RADIUS', 64), \
                patch.object(terrain, 'profile', return_value=('plains', 100)) as profile:
            self.assertIsNone(locate.find_biome('desert', w.WORLD_HALF-2, 0, 42))
            self.assertTrue(profile.called)
            for call in profile.call_args_list:
                x, z, seed = call.args
                self.assertTrue(w.world_contains(x+.5, z+.5, 1))
                self.assertLessEqual(math.hypot(x-(w.WORLD_HALF-2), z), 64)

    def test_planets_do_not_report_overworld_targets(self):
        with patch.object(dimensions, 'active', 'luna'):
            self.assertIsNone(locate.find_structure('village', 0, 0, 42))
            self.assertIsNone(locate.find_structure('watchtower', 0, 0, 42))
            self.assertIsNone(locate.find_biome('forest', 0, 0, 42))
            pos = locate.find_biome('luna', 0, 0, 42)
            self.assertEqual(terrain.profile(0, 0, 42)[1]+1, pos[1])
        with patch.object(dimensions, 'active', 'shadow'):
            self.assertIsNone(locate.find_structure('village', 0, 0, 42))

    def test_all_languages_format_results(self):
        with patch.object(locate, 'find_structure', return_value=(1, 80, 2)):
            for language in loc.SUPPORTED_LANGUAGES:
                with patch.object(loc, 'current_language', language):
                    result = commands.execute('/locate village')
                    self.assertIn('/tp 1 80 2', result)
                    self.assertNotIn('{', result)


if __name__ == '__main__':
    unittest.main()
