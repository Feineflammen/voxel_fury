"""Weather transitions, pausing, shelter, lightning and save compatibility."""
import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from systems import weather, gameplay as gp
import world.world as w
import player.player_controller as pc
from entities import sheep


class WeatherTests(unittest.TestCase):
    def setUp(self):
        saved = weather.snapshot()
        self.addCleanup(lambda: weather.reset(0, saved))
        weather.reset(271)
        for module, name, value in (
            (w, 'solid_column_tops', {}), (w, 'world_root', None), (w, 'mob_root', None),
            (gp, 'game_mode', gp.SURVIVAL), (gp, 'health', 20), (gp, 'notice', None),
            (pc, 'player', SimpleNamespace(x=.5, y=1, z=.5, height=1.8)),
            (sheep, 'sheep_list', []),
        ):
            mocked = patch.object(module, name, value)
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_weather_changes_automatically_and_does_not_repeat(self):
        seen = {weather.kind}
        for _ in range(35):
            old = weather.kind
            weather.update(weather.remaining + .1)
            self.assertNotEqual(weather.kind, old)
            self.assertTrue(70 <= weather.remaining <= 180)
            seen.add(weather.kind)
        self.assertEqual(seen, set(weather.KINDS))

    def test_transitions_are_gradual_and_converge(self):
        weather.set_weather('storm', duration=240)
        self.assertEqual(weather.rain_amount, 0)
        weather.update(1)
        self.assertTrue(0 < weather.rain_amount < .2)
        weather.update(60)
        self.assertGreater(weather.rain_amount, .99)
        weather.set_weather('clear')
        weather.update(1)
        self.assertGreater(weather.rain_amount, .8)
        weather.update(60)
        self.assertLess(weather.rain_amount, .001)

    def test_weather_pauses_in_menu_inventory_sleep_and_shadow(self):
        weather.set_weather('storm', instant=True)
        before = weather.snapshot()
        with patch.object(weather, '_strike_near_player') as strike:
            weather.update(300, active=False)
            weather.update(300, shadow=True)
            self.assertEqual(before, weather.snapshot())
            strike.assert_not_called()

    def test_fog_density_changes_randomly_within_bounds(self):
        weather.set_weather('fog', duration=240, instant=True)
        densities = set()
        for _ in range(6):
            weather.update(36)
            self.assertTrue(.012 <= weather.fog_density <= .09)
            densities.add(round(weather.fog_density, 4))
        self.assertGreater(len(densities), 4)

    def test_only_thunderstorms_create_strikes(self):
        with patch.object(weather, '_strike_near_player') as strike:
            for kind in ('clear', 'cloudy', 'rain', 'fog'):
                weather.set_weather(kind, instant=True)
                weather.strike_remaining = .01
                weather.update(1)
            strike.assert_not_called()
            weather.set_weather('storm', instant=True)
            weather.strike_remaining = .01
            weather.update(.1)
            strike.assert_called_once()
            self.assertEqual(weather.flash, 0)

    def test_lightning_hurts_an_exposed_survival_player(self):
        self.assertTrue(weather.strike_at((.5, 1, .5)))
        self.assertEqual(gp.health, 12)
        self.assertEqual(weather.flash, 1)
        weather.update(.3)
        self.assertEqual(weather.flash, 0)

    def test_roof_and_cave_ceiling_protect_player(self):
        w.solid_column_tops[(0, 0)] = 8
        self.assertFalse(weather.strike_at((.5, 1, .5)))
        self.assertTrue(weather.strike_at((.5, 9, .5)))
        self.assertEqual(gp.health, 20)

    def test_far_strikes_do_not_damage_player_and_creative_stays_invulnerable(self):
        weather.strike_at((15, 1, 15))
        self.assertEqual(gp.health, 20)
        gp.game_mode = gp.CREATIVE
        weather.strike_at((.5, 1, .5))
        self.assertEqual(gp.health, 20)

    def test_lightning_still_kills_exposed_sheep_and_drops_doner(self):
        animal = SimpleNamespace(x=1, y=1, z=1, enabled=True)
        sheep.sheep_list.append(animal)
        with patch.object(sheep, 'remove_sheep') as remove:
            weather.strike_at((1, 1, 1))
            remove.assert_called_once_with(animal, drop_doner=True)
            remove.reset_mock()
            w.solid_column_tops[(1, 1)] = 6
            weather.strike_at((1, 7, 1))
            remove.assert_not_called()

    def test_save_round_trip_restores_weather_and_partial_transition(self):
        weather.set_weather('rain')
        weather.update(3)
        saved = weather.snapshot()
        weather.set_weather('clear', instant=True)
        weather.reset(271, saved)
        self.assertEqual(weather.snapshot(), saved)

    def test_legacy_and_invalid_weather_restore_safely(self):
        weather.set_weather('storm', instant=True)
        weather.reset(42)
        self.assertEqual(weather.kind, 'clear')
        self.assertEqual(weather.rain_amount, 0)
        weather.reset(42, dict(kind=[], remaining=float('nan'), rain_amount=float('inf'), fog_density=-5))
        self.assertEqual(weather.kind, 'clear')
        self.assertTrue(math.isfinite(weather.remaining))
        self.assertEqual(weather.rain_amount, 0)
        self.assertEqual(weather.fog_density, 0)


if __name__ == '__main__':
    unittest.main()
