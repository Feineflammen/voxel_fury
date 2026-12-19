"""Visible neighboring faces and persistent, player-facing furniture."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from blocks.block_definitions import (B, CHAIR_ID, CHAIRS_BY_TURN, DIRS, DONER_BED_HEAD_ID, DONER_BED_ID,
                                      ITEM_STICK_ID, TABLE_ID, SIGN_ID, block_boxes, purple_content)
from systems import beds, crafting, facing, storage, signs, gameplay as gp
from world import chunks, dimensions, save_load, structures
from world.meshing import chunk_geometry
from world.voxel_raycast import raycast_blocks
import world.world as w
import player.player_controller as pc


def finish(work):
    while True:
        try:
            next(work)
        except StopIteration as result:
            return result.value


class FurnitureFacingTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        chunks.unload_all_chunks()
        self.addCleanup(w.clear_world_data)
        self.addCleanup(chunks.unload_all_chunks)
        self.player = SimpleNamespace(x=5, y=1, z=5, rotation_x=0, rotation_y=0, rotation_z=0,
                                      height=1.8, footprint_radius=.32, collision_skin=.001)
        for module, name, value in ((w, 'world_root', None), (w, 'mob_root', None),
            (w, 'current_mode', 'game'), (pc, 'player', self.player), (gp, 'game_mode', gp.SURVIVAL),
            (gp, 'inventory', {}), (dimensions, 'active', 'overworld'), (dimensions, 'states', {})):
            mocked = patch.object(module, name, value)
            mocked.start()
            self.addCleanup(mocked.stop)
        for target in ('world.world.rebuild_chunk', 'world.world.rebuild_plant_chunk', 'ui.menu.update_sel_text'):
            mocked = patch(target)
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_partial_chests_preserve_all_six_textured_faces_of_neighboring_stone(self):
        atlas = object()
        rect = (.1, .2, .3, .4)
        with patch.object(w, 'BLOCK_ATLAS_TEX', atlas), patch.object(w, 'BLOCK_ATLAS_RECTS',
                {bid: (rect,)*3 for bid in (B('stone'), B('crate'), 663)}):
            for dx, dy, dz in DIRS:
                for chest in (B('crate'), 663):
                    with self.subTest(direction=(dx, dy, dz), chest=chest):
                        w.clear_world_data()
                        stone = (5, 5, 5)
                        w.set_block(*stone, B('stone'), rebuild=False)
                        w.set_block(5+dx, 5+dy, 5+dz, chest, rebuild=False)
                        for cached in (False, True):
                            groups, surfaces = finish(chunk_geometry(0, 0))
                            mesh = next(iter(groups.values()))
                            faces = 0
                            for offset in range(0, len(mesh['v']), 12):
                                vertices = mesh['v'][offset:offset+12]
                                if all(value == int(value) for value in vertices):
                                    faces += 1
                                    uv = mesh['u'][offset//12*8:offset//12*8+8]
                                    for actual, expected in zip(uv, (.1, .2, .3, .2, .3, .4, .1, .4)):
                                        self.assertAlmostEqual(actual, expected)
                            self.assertEqual(faces, 6)
                            w.chunk_surface_blocks[0, 0] = surfaces

    def test_chests_face_player_and_keep_orientation_when_opened_and_closed(self):
        self.player.x, self.player.z = 2, 0
        for yaw, turn in ((0, 0), (90, 1), (180, 2), (270, 3)):
            with self.subTest(yaw=yaw):
                w.clear_world_data()
                gp.add(B('crate'))
                self.player.rotation_y = yaw
                w.selected_block = B('crate')
                pc.place_selected_block((0, 1, 0))
                self.assertEqual(facing.get((0, 1, 0)), turn)
                latch = block_boxes(B('crate'), (0, 1, 0))[-1]
                expected = ((.42, .48, 0, .58, .70, .08),
                            (0, .48, .42, .08, .70, .58),
                            (.42, .48, .92, .58, .70, 1),
                            (.92, .48, .42, 1, .70, .58))[turn]
                for actual, value in zip(latch, expected):
                    self.assertAlmostEqual(actual, value)
                self.assertTrue(storage.open_chest((0, 1, 0)))
                self.assertEqual(facing.get((0, 1, 0)), turn)
                storage.close_chest((0, 1, 0))
                self.assertEqual(facing.get((0, 1, 0)), turn)
                w.set_block(0, 1, 0, 0, rebuild=False)
                self.assertNotIn((0, 1, 0), facing.turns)

    def test_crafted_table_has_a_pickable_top_and_open_space_between_the_legs(self):
        gp.add(B('oak_planks'), 4)
        gp.add(ITEM_STICK_ID, 4)
        self.assertTrue(crafting.craft(TABLE_ID))
        w.selected_block = TABLE_ID
        pc.place_selected_block((0, 1, 0))
        self.assertEqual(w.world[0, 1, 0], TABLE_ID)
        self.assertEqual(gp.quantity(TABLE_ID), 0)
        self.assertFalse(raycast_blocks((.5, 1.4, -1), (0, 0, 1), 3).hit)
        hit = raycast_blocks((.5, 3, .5), (0, -1, 0), 3)
        self.assertEqual(hit.voxel, (0, 1, 0))
        self.assertAlmostEqual(hit.world_point.y, 2.)
        self.assertTrue(pc.mine_block((0, 1, 0)))
        self.assertEqual(gp.quantity(TABLE_ID), 1)

    def test_cabin_dining_set_leaves_the_entrance_clear(self):
        data = dict(structures.structure_blocks(structures.Structure('abandoned_cabin', 16, 80, 16)))
        self.assertEqual(data[17, 81, 16], TABLE_ID)
        self.assertEqual(data[17, 81, 15], CHAIRS_BY_TURN[0])
        self.assertEqual(data[18, 81, 16], CHAIRS_BY_TURN[3])
        for z in range(14, 19):
            self.assertEqual(data[16, 81, z], 0)

    def test_player_places_sleeping_bag_head_towards_player_in_every_direction(self):
        for native in (lambda bid: bid, purple_content):
            for yaw in (0, 90, 180, 270):
                for remove_head in (False, True):
                    with self.subTest(yaw=yaw, purple=native(DONER_BED_ID), head=remove_head):
                        w.clear_world_data()
                        for x in range(-2, 3):
                            for z in range(-2, 3):
                                w.set_block(x, 0, z, B('stone'), rebuild=False)
                        bid = native(DONER_BED_ID)
                        gp.inventory.clear()
                        gp.add(bid)
                        self.player.rotation_y = yaw
                        w.selected_block = bid
                        pc.place_selected_block((0, 1, 0))
                        turn = facing.placement(yaw, reverse=True)
                        dx, dz = facing.DIRECTIONS[turn]
                        head = (dx, 1, dz)
                        self.assertEqual(w.world[head], native(DONER_BED_HEAD_ID))
                        self.assertEqual(beds.origin(head, w.world[head]), (0, 1, 0))
                        self.assertTrue(beds.remove(head if remove_head else (0, 1, 0)))
                        self.assertNotIn(head, w.world)
                        self.assertNotIn((0, 1, 0), w.world)
                        self.assertFalse(facing.turns)
                        self.assertEqual(gp.quantity(bid), 1)

    def test_failed_rotated_bed_placement_does_not_consume_or_leave_metadata(self):
        gp.add(DONER_BED_ID)
        w.set_block(0, 0, 0, B('stone'), rebuild=False)
        self.assertFalse(beds.place((0, 1, 0), DONER_BED_ID, turns=1))
        self.assertEqual(gp.quantity(DONER_BED_ID), 1)
        self.assertFalse(facing.turns)

    def test_save_dimension_roundtrip_and_chunk_reload_preserve_furniture(self):
        base = (15, 300, 0)
        for x in (15, 16):
            w.set_block(x, 299, 0, B('stone'), rebuild=False)
        gp.add(DONER_BED_ID)
        self.assertTrue(beds.place(base, DONER_BED_ID, turns=1))
        w.set_block(14, 300, 0, B('crate'), rebuild=False)
        facing.turns[14, 300, 0] = 3
        chair, chair_id = (13, 300, 0), purple_content(CHAIR_ID)
        gp.add(chair_id)
        self.player.y = 300
        self.player.rotation_y = 0
        w.selected_block = chair_id
        pc.place_selected_block(chair)
        self.assertEqual(gp.quantity(chair_id), 0)
        with tempfile.TemporaryDirectory() as folder, patch.object(save_load, 'WORLDS_DIR', folder):
            save_load.save_world_to('furniture', self.player)
            data = json.loads((Path(folder)/'furniture.json').read_text(encoding='utf-8'))
        self.assertEqual(data['block_facings'], data['dimensions']['overworld']['block_facings'])
        w.clear_world_data()
        save_load.restore_dimension_terrain(data['dimensions']['overworld'])
        self.assertEqual(beds.cells(base, DONER_BED_ID), (base, (16, 300, 0)))
        self.assertEqual(facing.get((14, 300, 0)), 3)
        self.assertEqual(facing.get(chair), 2)
        w.forget_chunk_data(0, 0)
        w.ensure_chunk_data(0, 0)
        self.assertEqual(facing.get(base), 1)
        self.assertEqual(w.world[chair], chair_id)
        self.assertEqual(facing.get(chair), 2)
        self.assertEqual(beds.origin((16, 300, 0), DONER_BED_HEAD_ID), base)
        legacy = dict(data, block_facings=[])
        save_load.restore_dimension_terrain(legacy)
        self.assertFalse(facing.turns)

    def test_rotated_chest_latch_cannot_be_placed_inside_player(self):
        gp.add(B('crate'))
        self.player.x, self.player.z, self.player.rotation_y = 1.29, .5, 270
        w.selected_block = B('crate')
        pc.place_selected_block((0, 1, 0))
        self.assertNotIn((0, 1, 0), w.world)
        self.assertNotIn((0, 1, 0), facing.turns)
        self.assertEqual(gp.quantity(B('crate')), 1)

    def test_sign_text_and_orientation_survive_save_and_chunk_reload(self):
        pos = (0, 300, 0)
        w.set_block(0, 299, 0, B('stone'), rebuild=False)
        gp.add(SIGN_ID)
        self.player.rotation_y = 90
        w.selected_block = SIGN_ID
        with patch('ui.sign_editor.open') as editor:
            pc.place_selected_block(pos)
            editor.assert_called_once_with(pos)
        self.assertEqual(w.world[pos], SIGN_ID)
        self.assertEqual(facing.get(pos), 1)
        self.assertTrue(signs.set_lines(pos, ['Willkommen', 'Hier wohne ich', '', 'A'*30]))
        self.assertEqual(signs.lines_at(pos)[3], 'A'*signs.LINE_LENGTH)
        with tempfile.TemporaryDirectory() as folder, patch.object(save_load, 'WORLDS_DIR', folder):
            save_load.save_world_to('sign', self.player)
            data = json.loads((Path(folder)/'sign.json').read_text(encoding='utf-8'))
        self.assertEqual(data['signs'], data['dimensions']['overworld']['signs'])
        w.clear_world_data()
        save_load.restore_dimension_terrain(data)
        self.assertEqual(signs.lines_at(pos)[:2], ('Willkommen', 'Hier wohne ich'))
        self.assertEqual(facing.get(pos), 1)
        w.forget_chunk_data(0, 0)
        w.ensure_chunk_data(0, 0)
        self.assertEqual(signs.lines_at(pos)[0], 'Willkommen')
        w.set_block(*pos, 0, rebuild=False)
        self.assertFalse(signs.snapshot())

    def test_sleep_checks_rotated_head_clearance_and_uses_same_origin(self):
        from systems import actions, day_night
        self.player.x, self.player.z = 2, 2
        for turn in range(4):
            with self.subTest(turn=turn):
                w.clear_world_data()
                for x in range(-2, 3):
                    for z in range(-2, 3):
                        w.set_block(x, 0, z, B('stone'), rebuild=False)
                gp.add(DONER_BED_ID)
                self.assertTrue(beds.place((0, 1, 0), DONER_BED_ID, turns=turn))
                _, head = beds.cells((0, 1, 0), DONER_BED_ID)
                ceiling = (head[0], head[1]+1, head[2])
                with patch.object(day_night, 'is_night', return_value=True), patch.object(actions, 'start_sleep', return_value=True) as sleep:
                    w.set_block(*ceiling, B('stone'), rebuild=False)
                    self.assertFalse(beds.sleep(head))
                    sleep.assert_not_called()
                    w.set_block(*ceiling, 0, rebuild=False)
                    self.assertTrue(beds.sleep(head))
                    sleep.assert_called_once_with((0, 1, 0))


if __name__ == '__main__':
    unittest.main()
