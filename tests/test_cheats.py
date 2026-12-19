"""Per-world cheat defaults, command gating and persistence."""
import tempfile
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

from systems import commands, gameplay as gp, weather, day_night
from world import save_load as sl, dimensions
from ui import localization as loc
import player.player_controller as pc
import world.world as w


class CheatsTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.player = SimpleNamespace(x=0, y=100, z=0, position=(0, 100, 0),
                                      rotation_x=0, rotation_y=0, rotation_z=0,
                                      footprint_radius=.32, collision_skin=.001,
                                      collides_at=lambda *args: False)
        for module, name, value in ((commands, 'cheats_enabled', True),
                                    (gp, 'game_mode', gp.SURVIVAL), (gp, 'inventory', {}),
                                    (pc, 'player', self.player), (w, 'current_world_name', None),
                                    (loc, 'current_language', 'en')):
            self.stack.enter_context(patch.object(module, name, value))
        directory = self.stack.enter_context(tempfile.TemporaryDirectory())
        self.stack.enter_context(patch.object(sl, 'WORLDS_DIR', directory))

    @patch.object(sl, 'MAX_WORLDS', 12)
    def test_creation_defaults_for_each_mode_and_explicit_overrides(self):
        for mode, expected in ((gp.SURVIVAL, False), (gp.CREATIVE, True), (gp.FREE_SURVIVAL, True)):
            with self.subTest(mode=mode):
                self.assertTrue(sl.create_world(mode, mode))
                self.assertIs(sl._read_world_file(mode)['cheats_enabled'], expected)
                for enabled in (False, True):
                    name = f'{mode}-{enabled}'
                    self.assertTrue(sl.create_world(name, mode, cheats_enabled=enabled))
                    self.assertIs(sl._read_world_file(name)['cheats_enabled'], enabled)

    def test_disabled_commands_and_aliases_do_not_change_state(self):
        commands.cheats_enabled = False
        before = (gp.game_mode, dict(gp.inventory), self.player.position, gp.health,
                  gp.hunger, weather.kind, day_night.get_time_of_day(), dict(commands.rules))
        for line in ('/give stone 10', '/gamemode creative', '/spielmodus kreativ',
                     '/tp 10 100 10', '/teleport 10 100 10', '/heal', '/spawn',
                     '/weather rain', '/wetter storm', '/time set night', '/zeit set noon',
                     '/gamerule daylightcycle false', '/locate village', '/seed', '/power'):
            with self.subTest(line=line):
                self.assertEqual(commands.execute(line), loc.t('command_cheats_disabled'))
                self.assertEqual(before, (gp.game_mode, gp.inventory, self.player.position, gp.health,
                                         gp.hunger, weather.kind, day_night.get_time_of_day(), commands.rules))

    def test_chat_help_and_saving_work_without_cheats(self):
        commands.cheats_enabled = False
        self.assertIn('You: hello', commands.execute('hello'))
        self.assertIn('/locate', commands.execute('/help'))
        self.assertEqual(commands.execute('/hilfe'), commands.execute('/help'))
        with patch.object(w, 'current_world_name', 'test'), patch.object(sl, 'save_world') as save:
            self.assertEqual(commands.execute('/save'), loc.t('command_saved'))
            save.assert_called_once_with(self.player)

    def test_enabled_commands_work_and_mode_changes_keep_world_permission(self):
        with patch.object(gp, 'add') as add:
            commands.execute('/give stone 3')
            add.assert_called_once()
        commands.execute('/gamemode survival')
        self.assertTrue(commands.cheats_enabled)
        commands.cheats_enabled = False
        gp.game_mode = gp.CREATIVE
        self.assertEqual(commands.execute('/give stone'), loc.t('command_cheats_disabled'))

    def test_save_and_load_keep_each_world_setting_and_old_worlds_keep_commands(self):
        # Exercise the actual save/load path while skipping terrain and rendering.
        with ExitStack() as stack:
            for name in ('_restore_sheep', 'restore_dimension_terrain'):
                stack.enter_context(patch.object(sl, name))
            stack.enter_context(patch.object(sl, '_serialize_sheep', return_value=[]))
            stack.enter_context(patch.object(w, 'find_safe_spawn', return_value=(0, 100, 0)))
            for name in ('unload_all_chunks', 'update_chunks'):
                stack.enter_context(patch.object(sl.chunks, name))
            stack.enter_context(patch.object(sl.chunks, 'get_chunks_in_range', return_value=[]))
            stack.enter_context(patch.object(dimensions, 'build_portals'))
            for name, enabled in (('disabled', False), ('enabled', True)):
                commands.cheats_enabled = enabled
                sl.save_world_to(name, self.player)
                self.assertIs(sl._read_world_file(name)['cheats_enabled'], enabled)
            for name, expected in (('disabled', False), ('enabled', True), ('disabled', False)):
                self.assertTrue(sl.load_world_from(name, self.player))
                self.assertIs(commands.cheats_enabled, expected)
            legacy = sl._read_world_file('enabled')
            del legacy['cheats_enabled']
            legacy['game_mode'] = gp.SURVIVAL
            with patch.object(sl, '_read_world_file', return_value=legacy):
                self.assertTrue(sl.load_world_from('old', self.player))
            self.assertTrue(commands.cheats_enabled)


if __name__ == '__main__':
    unittest.main()
