"""Energy conservation, lamp shadows, waterlogging and command side effects."""
import copy
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from ursina import Vec3
from blocks.block_definitions import *
from systems import power, commands, gameplay as gp, lighting, crafting, water, weather, day_night
from world import chunks, dimensions, save_load as sl
import world.world as w
import player.player_controller as pc
from ui import localization as loc


class PowerTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        gp.reset(gp.SURVIVAL)
        commands.restore_rules()
        self.player = SimpleNamespace(x=2.5, y=2, z=.5, position=Vec3(2.5, 2, .5),
                                      rotation_x=0, rotation_y=0, rotation_z=0,
                                      collides_at=lambda *args: False)
        for module, key, value in ((pc, 'player', self.player), (w, 'world_root', None),
                                   (w, 'current_mode', 'game'), (w, 'current_world_name', None),
                                   (dimensions, 'active', dimensions.OVERWORLD),
                                   (loc, 'current_language', 'en')):
            mocked = patch.object(module, key, value)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.addCleanup(w.clear_world_data)
        self.addCleanup(power.reset_portable)
        self.addCleanup(commands.restore_rules)
        day_night.set_time_of_day(.25)
        weather.reset(42)

    def put(self, x, name, y=2, z=0):
        with patch.object(w, 'rebuild_chunk'):
            w.set_block(x, y, z, B(name), rebuild=False)
        return (x, y, z)

    def test_solar_requires_day_and_open_sky_including_glass_roofs(self):
        panel = self.put(0, 'solar_panel')
        self.assertEqual(power.solar_output(panel), 8)
        self.put(0, 'glass', y=4)
        self.assertEqual(power.solar_output(panel), 0)
        w.set_block(0, 4, 0, 0, rebuild=False)
        day_night.set_time_of_day(.75)
        self.assertEqual(power.solar_output(panel), 0)
        day_night.set_time_of_day(.25)
        weather.cloud_cover = 1
        self.assertLess(power.solar_output(panel), 8)
        dimensions.active = dimensions.SHADOW
        self.assertEqual(power.solar_output(panel), 0)

    def test_solar_battery_lamp_conserves_energy_and_discharge_at_night(self):
        self.put(0, 'solar_panel')
        self.put(1, 'cable')
        battery = self.put(2, 'battery')
        lamp = self.put(3, 'electric_lamp')
        power.update(10)
        self.assertAlmostEqual(power.states[battery]['energy'], 60)
        self.assertEqual(power.powered[lamp], 1)
        day_night.set_time_of_day(.75)
        power.update(10)
        self.assertAlmostEqual(power.states[battery]['energy'], 40)
        power.update(30)
        self.assertEqual(power.states[battery]['energy'], 0)
        self.assertAlmostEqual(power.powered[lamp], 2/3)
        power.update(1)
        self.assertEqual(power.powered[lamp], 0)

    def test_switch_disconnects_and_reconnects_without_free_energy(self):
        battery = self.put(0, 'battery')
        switch = self.put(1, 'power_switch')
        lamp = self.put(2, 'electric_lamp')
        power.states[battery]['energy'] = 100
        power.update(1)
        self.assertEqual(power.states[battery]['energy'], 98)
        power.interact(switch)
        power.update(5)
        self.assertEqual(power.powered[lamp], 0)
        self.assertEqual(power.states[battery]['energy'], 98)
        power.interact(switch)
        power.update(1)
        self.assertEqual(power.powered[lamp], 1)

    def test_generator_uses_real_coal_and_finite_fuel(self):
        generator = self.put(0, 'coal_generator')
        battery = self.put(1, 'battery')
        power.interact(generator)
        power.update(1)
        self.assertEqual(power.states[battery]['energy'], 0)
        gp.add(ITEM_COAL_ID)
        power.interact(generator)
        self.assertEqual(gp.quantity(ITEM_COAL_ID), 0)
        power.update(10)
        self.assertEqual(power.states[battery]['energy'], 120)
        self.assertEqual(power.states[generator]['fuel'], 110)

    def test_charger_transfers_battery_energy_to_cells_only_within_range(self):
        battery = self.put(0, 'battery')
        self.put(1, 'cable')
        self.put(2, 'charging_station')
        power.states[battery]['energy'] = 100
        gp.add(ITEM_POWER_CELL_ID)
        self.assertEqual(power.portable_energy(), 0)
        power.update(10)
        self.assertEqual(power.portable_energy(), 60)
        self.assertEqual(power.states[battery]['energy'], 40)
        self.player.x = 30
        power.update(10)
        self.assertEqual(power.portable_energy(), 60)

    def test_flashlight_needs_crafting_and_charge_and_runs_empty(self):
        self.assertFalse(lighting.toggle())
        for iid, count in crafting.RECIPES[ITEM_FLASHLIGHT_ID].ingredients:
            gp.add(iid, count)
        self.assertTrue(crafting.craft(ITEM_FLASHLIGHT_ID))
        gp.add(ITEM_POWER_CELL_ID)
        self.assertFalse(lighting.toggle())
        power.cell_charges[0] = 1
        self.assertTrue(lighting.toggle())
        power.update(1)
        self.assertEqual(power.portable_energy(), .5)
        self.assertTrue(lighting.flashlight_on)
        power.update(1)
        self.assertFalse(lighting.flashlight_on)
        self.assertEqual(power.portable_energy(), 0)

    def test_flashlight_works_in_creative_and_deluxe_without_items_or_charge(self):
        for mode in (gp.CREATIVE, gp.FREE_SURVIVAL):
            with self.subTest(mode=mode):
                gp.reset(mode)
                power.reset_portable()
                w.selected_block = ITEM_FLASHLIGHT_ID
                pc.use_item(ITEM_FLASHLIGHT_ID)
                self.assertTrue(lighting.flashlight_on)
                power.update(10000)
                self.assertTrue(lighting.flashlight_on)
                self.assertEqual(gp.inventory, {})
                self.assertEqual(power.cell_charges, [])
                pc.use_item(ITEM_FLASHLIGHT_ID)
                self.assertFalse(lighting.flashlight_on)

    def test_creative_flashlight_preserves_survival_charge_and_obeys_mode_switch(self):
        gp.add(ITEM_FLASHLIGHT_ID)
        gp.add(ITEM_POWER_CELL_ID)
        power.prepare_cells()
        power.cell_charges[0] = 123.
        commands.execute('/gamemode creative')
        self.assertTrue(lighting.toggle())
        power.update(1000)
        self.assertEqual(power.cell_charges, [123.])
        commands.execute('/gamemode survival')
        power.update(2)
        self.assertEqual(power.cell_charges, [122.])
        self.assertTrue(lighting.flashlight_on)
        gp.inventory.clear()
        power.update(1)
        self.assertFalse(lighting.flashlight_on)

    def test_powered_heater_warms_but_unpowered_heater_does_not(self):
        battery = self.put(0, 'battery')
        self.put(1, 'electric_heater')
        gp.cold_exposure = .9
        power.update(1)
        gp.update_cold(.1, True)
        self.assertGreater(gp.cold_exposure, .9)
        power.states[battery]['energy'] = 100
        power.update(1)
        gp.update_cold(.5, True)
        self.assertLess(gp.cold_exposure, .5)

    def test_power_state_survives_save_offscreen_chunks_and_world_restore(self):
        battery = self.put(0, 'battery')
        power.states[battery]['energy'] = 321
        gp.add(ITEM_FLASHLIGHT_ID)
        gp.add(ITEM_POWER_CELL_ID)
        power.prepare_cells()
        power.cell_charges[0] = 123
        power.sync(battery, B('battery'), unload=True)
        self.assertEqual(power.snapshot_world()[0]['energy'], 321)
        with tempfile.TemporaryDirectory() as directory, patch.object(sl, 'WORLDS_DIR', directory):
            sl.save_world_to('electrical', self.player)
            import json
            saved = json.loads((Path(directory)/'electrical.json').read_text())
        self.assertEqual(saved['power_inventory'], [123])
        self.assertEqual(saved['dimensions']['overworld']['power'][0]['energy'], 321)
        power.clear_world()
        power.sync(battery, B('battery'))
        power.restore_world(saved['power'])
        power.restore_inventory(saved['power_inventory'])
        self.assertEqual(power.states[battery]['energy'], 321)
        self.assertEqual(power.portable_energy(), 123)
        w.set_block(*battery, 0, rebuild=False)
        self.assertEqual(power.snapshot_world(), [])

    def test_lantern_light_reaches_neighbours_and_is_blocked_by_solid_walls(self):
        self.put(0, 'lantern')
        field = lighting.build_light_field((-12, -10, -12), 25)
        self.assertGreater(field[2, 2, 0][0], 100)
        self.assertGreater(field[2, 2, 0][0], field[2, 2, 0][2])
        for y in range(-10, 15):
            for z in range(-12, 13):
                w.world[1, y, z] = B('stone')
        field = lighting.build_light_field((-12, -10, -12), 25)
        self.assertNotIn((2, 2, 0), field)
        w.world[1, 2, 0] = B('glass')
        self.assertIn((2, 2, 0), lighting.build_light_field((-12, -10, -12), 25))

    def test_corals_are_waterlogged_place_in_water_and_refill_after_mining(self):
        for name in ('pink_coral', 'blue_coral', 'golden_coral'):
            self.put(0, 'stone', y=0)
            self.put(1, 'stone', y=0)
            w.set_block(0, 1, 0, WATER_ID, rebuild=False)
            w.selected_block = B(name)
            gp.add(B(name))
            with patch.object(w, 'rebuild_chunk'):
                pc.place_selected_block((0, 1, 0))
            self.assertEqual(w.world[0, 1, 0], B(name))
            self.assertEqual(water.liquid_at((0, 1, 0)), WATER_ID)
            self.assertIn((0, 1, 0), water.water_positions_in_chunk(0, 0))
            self.assertIn((0, 1, 0), water.water_sources)
            with patch.object(w, 'rebuild_chunk'):
                w.set_block(1, 1, 0, WATER_ID, rebuild=False)
                w.set_block(0, 1, 0, 0, rebuild=False)
            for _ in range(3):
                water.update(.15)
            self.assertEqual(water.liquid_at((0, 1, 0)), WATER_ID)
            self.assertEqual(water.liquid_at((2, 3, 4)), None)
            w.world[2, 3, 4] = purple_content(B(name))
            self.assertEqual(water.liquid_at((2, 3, 4)), CONDENSATE_ID)
            w.world.pop((2, 3, 4))

    def test_commands_change_weather_time_mode_inventory_and_rules(self):
        self.assertIn('Weather:', commands.execute('/weather rain 200'))
        self.assertEqual(weather.kind, 'rain')
        self.assertEqual(weather.remaining, 200)
        commands.execute('/time set 18:30')
        self.assertAlmostEqual(day_night.get_time_of_day(), (18.5/24-.25) % 1)
        commands.execute('/time set noon')
        self.assertEqual(day_night.get_time_of_day(), .25)
        commands.execute('/gamemode creative')
        self.assertFalse(gp.survival())
        commands.execute('/give cable 8')
        self.assertEqual(gp.quantity(B('cable')), 8)
        commands.execute('/gamemode survival')
        self.assertTrue(gp.survival())
        self.assertEqual(gp.quantity(B('cable')), 8)
        commands.execute('/gamerule daylightcycle false')
        commands.execute('/gamerule weathercycle false')
        day_night.update(5)
        self.assertEqual(day_night.get_time_of_day(), .25)
        self.assertEqual(weather.remaining, 200)

    def test_invalid_commands_do_not_mutate_game_state(self):
        before = (gp.game_mode, dict(gp.inventory), day_night.get_time_of_day(), weather.kind, copy.copy(commands.rules))
        for command in ('/time set nan', '/time set 24:99', '/weather fire', '/give cable -1',
                        '/gamemode cheat', '/gamerule daylightcycle maybe', '/tp nan 1 2',
                        '/give cable 999999999', '/give "', '/__import__("os")'):
            commands.execute(command)
            self.assertEqual(before, (gp.game_mode, dict(gp.inventory), day_night.get_time_of_day(), weather.kind, commands.rules))
        self.assertIn('You:', commands.execute('hello'))
        self.assertIn('/time', commands.execute('/help'))

    def test_monster_spawn_rule_disables_spawning_and_restoring(self):
        from entities import hostiles
        self.assertEqual(commands.execute('/gamerule doMobSpawning false'), 'domobspawning = false')
        self.assertIsNone(hostiles.spawn())
        with patch.object(hostiles, 'spawn') as spawn:
            hostiles.update(100)
            spawn.assert_not_called()
        with patch.object(hostiles, 'HostileSheep') as enemy:
            hostiles.restore([{'x': 1, 'y': 2, 'z': 3, 'kind': 'bat'}])
            enemy.assert_not_called()
        rules = dict(commands.rules)
        commands.restore_rules()
        self.assertTrue(commands.rules['domobspawning'])
        commands.restore_rules(rules)
        self.assertFalse(commands.rules['domobspawning'])
        commands.execute('/gamerule doMobSpawning true')
        self.assertTrue(commands.rules['domobspawning'])


if __name__ == '__main__':
    unittest.main()
