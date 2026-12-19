"""Planet-only spawning, bounded herds and validated persistent goat variants."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from ursina import Vec3
from entities import aliens
from world import dimensions
import world.world as w
import player.player_controller as pc
from blocks.block_definitions import B


class AlienTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        for module, attr, value in ((w, 'streaming_active', False), (dimensions, 'active', 'frost'),
                                    (pc, 'player', SimpleNamespace(x=0, y=1, z=0, position=Vec3(0, 1, 0)))):
            p = patch.object(module, attr, value)
            p.start()
            self.addCleanup(p.stop)
        for x in range(-30, 31):
            for z in range(-30, 31):
                w.world[x, 0, z] = B('stone')
        w.rebuild_solid_column_tops()

    def test_planet_has_its_own_goat_species_and_variant_survives_save(self):
        def probe(position, body, variant=0, yaw=0):
            return SimpleNamespace(position=position, body_name=body, variant=variant, rotation_y=yaw)
        for body in aliens.SPECIES:
            dimensions.active = body
            with patch.object(aliens, 'GoatAlien', side_effect=probe):
                goat = aliens.spawn()
                self.assertIsNotNone(goat)
                self.assertEqual(goat.body_name, body)
                saved = aliens.snapshot()
                # Probe objects have no engine nodes to destroy.
                aliens.aliens.clear()
                aliens.restore(saved)
                self.assertEqual(aliens.snapshot(), saved)
                aliens.aliens.clear()

    def test_no_goats_in_overworld_or_at_orbital_height(self):
        dimensions.active = 'overworld'
        self.assertIsNone(aliens.spawn())
        dimensions.active = 'frost'
        pc.player.y = 10000
        self.assertIsNone(aliens.spawn())

    def test_spawn_cap_and_other_planet_entries_do_not_leak(self):
        with patch.object(aliens, 'aliens', [None]*aliens.MAX_ALIENS):
            self.assertIsNone(aliens.spawn())
        with patch.object(aliens, 'GoatAlien') as build:
            aliens.restore([dict(pos=[0, 1, 0], body='ares'), dict(pos=[0, float('nan'), 0], body='frost'),
                            dict(pos=[0, 1, 0], body='frost', variant=90)])
            build.assert_not_called()


if __name__ == '__main__':
    unittest.main()
