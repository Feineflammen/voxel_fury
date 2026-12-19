"""Regressions for unsupported trees, connected cable geometry and soundtrack."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from blocks.block_definitions import B, block_boxes
from world import terrain, underground, structures
from systems import music


class GenerationTests(unittest.TestCase):
    def test_cave_mouth_prevents_the_entire_tree_including_cross_chunk_crown(self):
        with patch.object(terrain, 'profile', return_value=('forest', 90)), \
             patch.object(terrain, 'hash2', return_value=0.), \
             patch.object(underground, '_tunnel', return_value=((15.5, 90., .5, 3., True),)), \
             patch.object(structures, 'landmarks_for_chunk', return_value=()):
            self.assertIsNone(terrain.tree_kind(15, 0, 42))
            self.assertEqual(list(terrain.tree_blocks(15, 0, 42)), [])

    def test_landmark_reserves_whole_tree_without_cutting_off_a_trunk(self):
        with patch.object(terrain, 'profile', return_value=('forest', 90)), \
             patch.object(terrain, 'hash2', return_value=0.), \
             patch.object(underground, '_tunnel', return_value=()), \
             patch.object(structures, 'landmarks_for_chunk', return_value=(structures.Structure('watchtower', 0, 91, 0),)):
            self.assertEqual(list(terrain.tree_blocks(0, 0, 42)), [])

    def test_wide_tree_reaches_each_support_on_sloping_ground(self):
        def profile(x, z, seed):
            return 'marsh', 90+x
        with patch.object(terrain, 'profile', side_effect=profile), \
             patch.object(terrain, 'hash2', return_value=0.), \
             patch.object(underground, '_tunnel', return_value=()), \
             patch.object(structures, 'landmarks_for_chunk', return_value=()):
            blocks = dict(terrain.tree_blocks(0, 0, 42))
            for x in range(2):
                for z in range(2):
                    ys = [y for (bx, y, bz), bid in blocks.items() if (bx, bz) == (x, z) and bid == B('dark_log')]
                    self.assertEqual(min(ys), 91+x)

    def test_cable_has_only_connected_arms_and_matching_pick_bounds(self):
        cells = {(1, 0, 0): B('battery'), (0, -1, 0): B('cable'), (0, 0, 1): B('stone')}
        boxes = block_boxes(B('cable'), (0, 0, 0), cells.get)
        self.assertEqual(len(boxes), 3)
        self.assertTrue(any(box[3] == 1 for box in boxes))
        self.assertFalse(any(box[5] == 1 for box in boxes))
        self.assertEqual(len(block_boxes(B('cable'))), 1)


class MusicTests(unittest.TestCase):
    def test_priority_flight_speed_shadow_volcano_cave_ocean_night(self):
        import player.player_controller as pc
        import world.world as w
        from world import dimensions
        from systems import day_night
        with patch.object(w, 'current_mode', 'game'), patch.object(pc, 'player', SimpleNamespace(x=0, y=91, z=0)), \
             patch.object(pc, 'doner_flight_remaining', 0), patch.object(pc, 'doner_boost_remaining', 0), \
             patch.object(pc, 'player_in_water', return_value=False), patch.object(dimensions, 'active', dimensions.OVERWORLD), \
             patch.object(day_night, 'is_night', return_value=False), patch.object(terrain, 'profile', return_value=('forest', 90)) as profile:
            self.assertEqual(music.context(), 'overworld')
            pc.player.y = 70
            self.assertEqual(music.context(), 'night')
            pc.player.y = 91
            profile.return_value = ('deep_ocean', 2)
            self.assertEqual(music.context(), 'ocean')
            profile.return_value = ('volcanic_peaks', 90)
            self.assertEqual(music.context(), 'volcano')
            dimensions.active = dimensions.SHADOW
            self.assertEqual(music.context(), 'shadow')
            pc.doner_boost_remaining = 4
            self.assertEqual(music.context(), 'speed')
            pc.doner_flight_remaining = 9
            self.assertEqual(music.context(), 'flight')

    def test_all_selected_tracks_exist(self):
        for name in music.TRACKS.values():
            self.assertTrue((music.FOLDER / name).is_file(), name)


if __name__ == '__main__':
    unittest.main()
