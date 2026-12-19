"""Build against real electrical shapes without consuming the click as status."""
import unittest
from collections import defaultdict
from types import SimpleNamespace
from unittest.mock import patch

from ursina import Vec3
from blocks.block_definitions import (B, ELECTRIC_BLOCK_IDS, DIRS, block_boxes,
                                     purple_content, ITEM_COAL_ID, ITEM_IRON_PICKAXE_ID)
from systems import power, gameplay as gp
from world import dimensions
import world.world as w
import player.player_controller as pc


class ElectricPlacementTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        self.device = (0, 4, 0)
        self.camera = SimpleNamespace(world_position=Vec3(0), forward=Vec3(0, 0, 1))
        for module, key, value in ((pc, 'camera', self.camera),
                (pc, 'held_keys', defaultdict(int)), (pc, 'player', SimpleNamespace(
                    x=10, y=1, z=10, height=1.8, footprint_radius=.32, collision_skin=.001)),
                (w, 'current_mode', 'game'), (w, 'world_root', None),
                (dimensions, 'active', 'overworld')):
            p = patch.object(module, key, value)
            p.start()
            self.addCleanup(p.stop)
        for target in ('world.world.rebuild_chunk', 'ui.menu.update_sel_text'):
            p = patch(target)
            p.start()
            self.addCleanup(p.stop)

    def aim(self, bid, face=(1, 0, 0)):
        w.clear_world_data()
        gp.reset(gp.SURVIVAL)
        w.set_block(*self.device, bid, rebuild=False)
        box = block_boxes(bid, self.device, w.world.get)[0]
        center = Vec3(*self.device)+Vec3(*((box[i]+box[i+3])/2 for i in range(3)))
        self.camera.world_position = center+Vec3(*face)*3
        self.camera.forward = -Vec3(*face)
        return tuple(self.device[i]+face[i] for i in range(3))

    def test_real_raycast_finds_neighbour_for_every_electrical_shape_and_face(self):
        for base in ELECTRIC_BLOCK_IDS:
            for bid in (base, purple_content(base)):
                for face in DIRS:
                    with self.subTest(block=bid, face=face):
                        expected = self.aim(bid, face)
                        target, place, _ = pc.get_targeted_voxel()
                        self.assertEqual(tuple(target), self.device)
                        self.assertEqual(tuple(place), expected)

    def test_blocks_and_cables_place_against_passive_devices_without_sneaking(self):
        for base in ELECTRIC_BLOCK_IDS:
            if base in (653, 654, 660, 661):
                continue
            for bid in (base, purple_content(base)):
                for selected in (B('stone'), B('cable')):
                    for face in DIRS:
                        with self.subTest(block=bid, selected=selected, face=face):
                            expected = self.aim(bid, face)
                            w.selected_block = selected
                            gp.add(selected, 2)
                            pc.try_place()
                            self.assertEqual(w.world.get(expected), selected)
                            self.assertEqual(gp.quantity(selected), 1)
                            self.assertEqual(w.world[self.device], bid)

    def test_either_shift_key_builds_against_controls_without_changing_state_or_fuel(self):
        for base in (653, 654, 660, 661):
            for bid in (base, purple_content(base)):
                for shift in ('left shift', 'right shift'):
                    for face in DIRS:
                        with self.subTest(block=bid, shift=shift, face=face):
                            expected = self.aim(bid, face)
                            w.selected_block = B('cable')
                            gp.add(B('cable'), 2)
                            gp.add(ITEM_COAL_ID, 2)
                            before = {pos: dict(state) for pos, state in power.states.items()}
                            with patch.dict(pc.held_keys, {shift: 1}):
                                pc.try_place()
                            self.assertEqual(w.world.get(expected), B('cable'))
                            self.assertEqual(power.states, before)
                            self.assertEqual(gp.quantity(ITEM_COAL_ID), 2)

    def test_regular_click_still_toggles_switch_and_fuels_generator(self):
        expected = self.aim(B('power_switch'))
        w.selected_block = B('stone')
        gp.add(B('stone'))
        pc.try_place()
        self.assertFalse(power.states[self.device]['enabled'])
        self.assertNotIn(expected, w.world)
        self.assertEqual(gp.quantity(B('stone')), 1)
        self.aim(B('coal_generator'))
        w.selected_block = ITEM_COAL_ID
        gp.add(ITEM_COAL_ID)
        pc.try_place()
        self.assertEqual(power.states[self.device]['fuel'], power.COAL_SECONDS)
        self.assertEqual(gp.quantity(ITEM_COAL_ID), 0)

    def test_tool_click_keeps_network_status_available(self):
        self.aim(B('battery'))
        w.selected_block = ITEM_IRON_PICKAXE_ID
        gp.add(ITEM_IRON_PICKAXE_ID)
        pc.try_place()
        self.assertEqual(gp.notice[0], 'power_status')


if __name__ == '__main__':
    unittest.main()
