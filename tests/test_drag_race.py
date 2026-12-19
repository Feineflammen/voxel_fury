"""Drive the real ground-vehicle physics through a timed resident race."""
import math
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from ursina import Vec3

from blocks.block_definitions import B, BLOCK_RGB, RACE_LIGHT_ID, VEHICLE_ITEM_IDS
from systems import crafting, drag_race, gameplay, vehicles
from ui import localization as loc
from world import chunks, dimensions, dragstrips, far_terrain, locate, terrain
import player.player_controller as pc
import world.world as w


class Player:
    position = Vec3()

    @property
    def y(self):
        return self.position.y


class DragRaceTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.light = (6, 2, 0)
        self.car = vehicles.Vehicle('dragster', Vec3(-2, 1, -4), fuel=72, engine=True)
        self.driver = drag_race.Driver('resident:1', 'Mara', {})
        self.held = dict.fromkeys(('w', 's', 'a', 'd', 'x', 'space'), 0)
        for module, name, value in ((w, 'world', {}), (w, 'streaming_active', False),
                                    (w, 'mob_root', None), (pc, 'player', Player()),
                                    (drag_race, 'lights', {self.light: dragstrips.Strip(0, 0, 0, 42)}),
                                    (drag_race, 'race', None), (drag_race, 'invited', None),
                                    (vehicles, 'vehicles', [self.car]), (vehicles, 'riding', self.car),
                                    (vehicles, '_hud', None), (vehicles, 'held_keys', self.held),
                                    (loc, 'current_language', 'en')):
            stack.enter_context(patch.object(module, name, value))
        stack.enter_context(patch.object(gameplay, 'message'))

    def test_invites_split_at_half_and_acceptance_is_reserved(self):
        with patch.object(drag_race.random, 'random', side_effect=(.5, .4999)) as roll:
            self.assertTrue(drag_race.invite(self.driver))
            self.assertIsNone(drag_race.invited)
            gameplay.message.assert_called_with('race_invite_no', name='Mara')
            self.assertTrue(drag_race.invite(self.driver))
            self.assertEqual(drag_race.invited, self.driver)
            gameplay.message.assert_called_with('race_invite_yes', name='Mara')
            self.assertTrue(drag_race.invite(self.driver))
            self.assertEqual(roll.call_count, 2)

    def test_crossing_before_green_is_a_false_start(self):
        self.assertTrue(drag_race.arm(self.car))
        self.car.position.z = 1.
        drag_race.tick(.1, self.car)
        gameplay.message.assert_called_with('race_false_start')
        self.assertIsNone(drag_race.race.elapsed)

    def test_finish_uses_fractional_distance_and_interpolates(self):
        self.assertTrue(drag_race.arm(self.car))
        run = drag_race.race
        run.clock = 8.
        run.started = 2.30
        run.previous = 399.
        self.car.position.z = run.origin.z+406-vehicles.footprint(self.car)[1]
        self.car.velocity.z = 92.
        drag_race.tick(.1, self.car)
        expected = 8.+.1*(dragstrips.QUARTER_MILE-399)/7-2.30
        self.assertAlmostEqual(run.elapsed, expected, places=5)

    def test_resident_completes_the_other_lane_and_can_beat_the_player(self):
        w.world.update({(x, 0, z): B('black_concrete')
                        for x in range(-6, 8) for z in range(-20, 461)})
        drag_race.invited = self.driver
        with patch.object(drag_race.random, 'uniform', side_effect=(.34, .94)):
            self.assertTrue(drag_race.arm(self.car))
        run = drag_race.race
        self.assertIsNone(drag_race.invited)
        self.assertEqual(run.driver, self.driver)
        self.assertGreater(run.opponent.position.x, 0)
        for _ in range(65):
            vehicles.update(.05)
            drag_race.tick(.05, self.car)
        self.held['w'] = 1
        for _ in range(480):
            vehicles.update(.025)
            drag_race.tick(.025, self.car)
            if run.result is not None:
                break
        self.assertGreater(run.opponent_finish, drag_race.GREEN)
        self.assertGreater(run.elapsed, 0)
        self.assertLess(run.elapsed, 10)
        self.assertIn('Mara wins', run.result)
        self.assertGreater(self.car.velocity.length(), 50)

    def test_real_strip_chunks_contain_starter_finish_and_runoff(self):
        with patch.object(w, 'terrain_generation', 3), patch.object(dimensions, 'active', 'overworld'):
            arrival = locate.find_structure('dragstrip', 0, 0, 42)
            self.assertIsNotNone(arrival)
            x, _, z = (math.floor(v) for v in arrival)
            strip = next(s for s in dragstrips.in_box(x, z, x, z, 42) if s.arrival == arrival)
            for position, block in ((strip.light, RACE_LIGHT_ID),
                                    ((strip.x+2, strip.y, strip.z+dragstrips.FINISH), B('white_concrete')),
                                    ((strip.x+2, strip.y, strip.z+dragstrips.FINISH+20), B('black_concrete'))):
                px, _, pz = position
                data = terrain.generate_chunk(*chunks.pos_to_chunk(px, pz), 42)
                self.assertEqual(data[position], block)
        for item in (RACE_LIGHT_ID, VEHICLE_ITEM_IDS['supercar'], VEHICLE_ITEM_IDS['dragster']):
            self.assertIn(item, crafting.RECIPES)

    def test_distant_pavement_matches_block_heights_and_markings(self):
        strip = dragstrips.Strip(-162, 94, 217, 42)
        vertices, colors, _ = far_terrain._road_geometry(strip)
        tops = {}
        for i in range(0, len(vertices), 4):
            quad = vertices[i:i+4]
            if any(y != strip.y+1 for _, y, _ in quad):
                continue
            xs, _, zs = zip(*quad)
            for x in range(min(xs), max(xs)):
                for z in range(min(zs), max(zs)):
                    key = (x-strip.x, z-strip.z)
                    self.assertNotIn(key, tops)
                    tops[key] = tuple(round(c*255) for c in colors[i][:3])
        expected = {(dx, dz): BLOCK_RGB[dragstrips.pavement_block(abs(dx), dz)]
                    for dx in range(-7, 8) for dz in range(dragstrips.FLAT_START, dragstrips.FLAT_END+1)}
        self.assertEqual(tops, expected)
