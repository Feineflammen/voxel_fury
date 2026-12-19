"""Ocean ecology, structure seams, liquids, building interactions and portal saves."""
import json
import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from ursina import Vec3
from blocks.block_definitions import *
from world import terrain, structures, dimensions as dim, chunks, save_load as sl
from world.voxel_raycast import raycast_blocks
from systems import water, ocean, boats, building, crafting, gameplay as gp, item_state, volcanoes
from entities import aquatic
import world.world as w
import player.player_controller as pc


class PlayerProbe:
    height, footprint_radius, collision_skin = 1.8, .32, .001
    rotation_x = rotation_y = rotation_z = 0
    collides_at = pc.MimecraftPlayer.collides_at

    def __init__(self):
        self.position = (30, 70, 30)

    @property
    def position(self):
        return Vec3(self.x, self.y, self.z)

    @position.setter
    def position(self, value):
        self.x, self.y, self.z = value


def find_landmark(rare=False, kind=None):
    return next(s for gx in range(-12, 13) for gz in range(-12, 13)
                if (s := structures.landmark(gx, gz, 42, rare)) and (kind is None or s.kind == kind))


class OceanExpansionTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        chunks.unload_all_chunks()
        for module, name, value in (
            (w, 'world_root', None), (w, 'current_mode', 'game'), (w, 'current_seed', 42),
            (w, 'current_world_name', None), (w, 'terrain_generation', 2),
            (dim, 'active', dim.OVERWORLD), (dim, 'states', {}), (dim, 'local_portals', []),
            (dim, 'portals', []), (gp, 'game_mode', gp.SURVIVAL), (gp, 'inventory', {}),
            (gp, 'health', 20.), (gp, 'hunger', 20.), (pc, 'player', PlayerProbe()),
            (gp, 'purple_doner_remaining', 0.),
        ):
            mocked = patch.object(module, name, value)
            mocked.start()
            self.addCleanup(mocked.stop)
        for target in ('world.world.rebuild_chunk', 'world.world.rebuild_plant_chunk',
                       'player.player_controller.update_hand_item', 'ui.menu.update_sel_text',
                       'world.save_load._restore_sheep'):
            mocked = patch(target)
            mocked.start()
            self.addCleanup(mocked.stop)
        self.addCleanup(w.clear_world_data)
        self.addCleanup(chunks.unload_all_chunks)
        item_state.reset()

    def pool(self, width=8):
        for x in range(-width, width+1):
            for z in range(-width, width+1):
                w.set_block(x, 0, z, B('stone'), rebuild=False)
                w.set_block(x, 1, z, WATER_ID, rebuild=False)

    def test_oceans_are_deep_broad_and_contain_all_habitats(self):
        locations = {}
        for x in range(-3000, 3001, 64):
            for z in range(-3000, 3001, 64):
                biome, h = terrain.profile(x, z, 42)
                if biome in terrain.OCEAN_BIOMES and biome not in locations:
                    locations[biome] = (x, z, h)
        self.assertEqual(set(locations), set(terrain.OCEAN_BIOMES))
        self.assertLess(locations['deep_ocean'][2], WATER_LEVEL-25)
        abyss = next((x, z) for x in range(-3000, 3001, 64) for z in range(-3000, 3001, 64)
                     if terrain.profile(x, z, 42) == ('deep_ocean', 2))
        data = terrain.generate_chunk(abyss[0]//16, abyss[1]//16, 42)
        self.assertTrue(block_is_solid(data[abyss[0], 2, abyss[1]]))
        self.assertEqual(data[abyss[0], 4, abyss[1]], WATER_ID)
        for biome in ('coral_reef', 'kelp_forest'):
            x, z, h = locations[biome]
            data = terrain.generate_chunk(x//16, z//16, 42)
            expected = (605, 606, 607) if biome == 'coral_reef' else (608,)
            self.assertTrue(any(bid in expected for bid in data.values()), biome)
            self.assertGreater(sum(bid == WATER_ID for bid in data.values()), 500)

    def test_structure_footprints_cross_chunks_without_order_dependence(self):
        s = find_landmark(kind='shipwreck')
        keys = {(x//16, z//16) for (x, y, z), bid in structures.structure_blocks(s)}
        self.assertGreater(len(keys), 1)
        forward = {key: terrain.generate_chunk(*key, 42) for key in sorted(keys)}
        reverse = {key: terrain.generate_chunk(*key, 42) for key in sorted(keys, reverse=True)}
        self.assertEqual(forward, reverse)
        self.assertEqual(forward[s.x//16, s.z//16][s.x, s.y+6, s.z], B('wood'))
        self.assertTrue(any(B('treasure_cache') in data.values() for data in forward.values()))

    def test_sanctums_are_much_rarer_than_ordinary_landmarks(self):
        rare = sum(structures.landmark(gx, gz, 42, True) is not None for gx in range(-8, 9) for gz in range(-8, 9))
        common = sum(structures.landmark(gx, gz, 42) is not None for gx in range(-8, 9) for gz in range(-8, 9))
        self.assertGreater(rare, 0)
        self.assertGreater(common/192**2, rare/1024**2*20)

    def test_aquatic_plants_keep_native_water_and_do_not_wash_out(self):
        w.world[0, 1, 0] = B('kelp')
        w.world[1, 1, 0] = purple_content(B('seagrass'))
        self.assertEqual(water.liquid_at((0, 1, 0)), WATER_ID)
        self.assertEqual(water.liquid_at((1, 1, 0)), CONDENSATE_ID)
        water.update(20)
        self.assertEqual(w.world[0, 1, 0], B('kelp'))
        self.assertEqual(w.world[1, 1, 0], purple_content(B('seagrass')))

    def test_kelp_replanting_requires_water_keeps_source_and_breaks_unsupported_column(self):
        self.pool()
        gp.add(B('kelp'), 3)
        w.selected_block = B('kelp')
        pc.place_selected_block((0, 1, 0))
        self.assertEqual(w.world[0, 1, 0], B('kelp'))
        self.assertEqual(water.liquid_at((0, 1, 0)), WATER_ID)
        self.assertIn((0, 1, 0), water.water_sources)
        self.assertEqual(gp.quantity(B('kelp')), 2)
        pc.place_selected_block((0, 2, 0))
        self.assertEqual(gp.quantity(B('kelp')), 2)
        w.set_block(0, 2, 0, WATER_ID, rebuild=False)
        pc.place_selected_block((0, 2, 0))
        self.assertEqual(w.world[0, 2, 0], B('kelp'))
        w.set_block(0, 1, 0, 0, rebuild=False)
        self.assertNotEqual(w.world.get((0, 2, 0)), B('kelp'))

    def test_lava_is_slower_than_water_and_has_shorter_reach(self):
        for x in range(-10, 11):
            for z in range(-10, 11):
                w.world[x, 0, z] = B('stone')
        w.set_block(0, 1, 0, LAVA_ID, rebuild=False)
        water.update(.2)
        self.assertNotIn((1, 1, 0), w.world)
        for _ in range(10):
            water.update(.66)
        self.assertEqual(w.world[3, 1, 0], LAVA_ID)
        self.assertNotEqual(w.world.get((4, 1, 0)), LAVA_ID)

    def test_lava_contact_cools_sources_and_flow_in_either_placement_order(self):
        for water_first in (True, False):
            w.clear_world_data()
            for pos, bid in (((0, 1, 0), WATER_ID), ((1, 1, 0), LAVA_ID))[::1 if water_first else -1]:
                w.set_block(*pos, bid, rebuild=False)
            for _ in range(5):
                water.update(.2)
            self.assertEqual(w.world[1, 1, 0], B('obsidian'))
            self.assertNotIn((1, 1, 0), water.water_sources)
            self.assertEqual(w.player_changes[1, 1, 0], B('obsidian'))
        w.world[3, 1, 0] = LAVA_ID
        w.world[4, 1, 0] = WATER_ID
        water._cool_contact((3, 1, 0), set())
        self.assertEqual(w.world[3, 1, 0], B('basalt'))

    def test_lava_bucket_round_trip_keeps_identity(self):
        w.set_block(0, 1, 0, LAVA_ID, rebuild=False)
        gp.add(ITEM_BUCKET_ID)
        with patch.object(pc, 'find_water_along_ray', return_value=(0, 1, 0)), \
                patch.object(pc, 'get_targeted_voxel', return_value=(None, None, None)), \
                patch.object(pc, 'camera', SimpleNamespace(world_position=Vec3(0, 1, 0))):
            pc.use_item(ITEM_BUCKET_ID)
        self.assertEqual(gp.quantity(ITEM_LAVA_BUCKET_ID), 1)
        with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(3, 0, 0), Vec3(3, 1, 0), 1)):
            pc.use_item(ITEM_LAVA_BUCKET_ID)
        self.assertEqual(w.world[3, 1, 0], LAVA_ID)
        self.assertEqual(gp.quantity(ITEM_BUCKET_ID), 1)

    def test_door_placement_toggle_collision_and_top_mining_return_one_door(self):
        w.set_block(0, 0, 0, B('stone'), rebuild=False)
        gp.add(B('oak_door'))
        self.assertTrue(building.place((0, 1, 0), B('oak_door')))
        self.assertEqual(gp.quantity(B('oak_door')), 0)
        self.assertTrue(pc.player.collides_at(.5, 1, .2))
        self.assertFalse(pc.player.collides_at(.5, 1, .6))
        building.interact((0, 2, 0))
        self.assertFalse(pc.player.collides_at(.6, 1, .6))
        self.assertTrue(pc.player.collides_at(.2, 1, .6))
        self.assertEqual(base_content(w.world[0, 1, 0]), 632)
        pc.mine_block((0, 2, 0))
        self.assertNotIn((0, 1, 0), w.world)
        self.assertEqual(gp.quantity(B('oak_door')), 1)

    def test_door_cannot_close_into_player_and_lost_support_removes_both_halves(self):
        w.set_block(0, 0, 0, B('stone'), rebuild=False)
        w.set_block(0, 1, 0, 632, rebuild=False, _update_plants=False)
        w.set_block(0, 2, 0, 636, rebuild=False, _update_plants=False)
        pc.player.position = (.5, 1, .15)
        building.interact((0, 1, 0))
        self.assertEqual(w.world[0, 1, 0], 632)
        w.set_block(0, 0, 0, 0, rebuild=False)
        self.assertNotIn((0, 1, 0), w.world)
        self.assertNotIn((0, 2, 0), w.world)

    def test_trapdoors_have_matching_visual_collision_and_picking_bounds(self):
        w.set_block(0, 1, 0, B('oak_trapdoor'), rebuild=False)
        self.assertFalse(pc.player.collides_at(.5, 1.2, .5))
        hit = raycast_blocks(Vec3(.5, 3, .5), Vec3(0, -1, 0), 4)
        self.assertAlmostEqual(hit.world_point.y, 1.1875)
        building.interact((0, 1, 0))
        self.assertFalse(raycast_blocks(Vec3(.5, 3, .5), Vec3(0, -1, 0), 4).hit)
        self.assertTrue(pc.player.collides_at(.5, 1, .1))

    def test_trapdoor_hinges_follow_placement_and_survive_a_world_reload(self):
        closed = B('oak_trapdoor')
        opened = B('oak_trapdoor_open')
        hinges = ((.5, .0625), (.0625, .5), (.5, .9375), (.9375, .5))
        y = 300
        for turn, (hx, hz) in enumerate(hinges):
            x = 2 * turn
            with self.subTest(yaw=90 * turn):
                bid = purple_content(closed) if turn % 2 else closed
                w.set_block(x, y-1, 0, B('stone'), rebuild=False)
                gp.add(bid)
                pc.player.rotation_y = 90 * turn
                with patch.object(w, 'selected_block', bid):
                    pc.place_selected_block((x, y, 0))
                self.assertEqual(gp.quantity(bid), 0)
                pc.player.position = (x+hx, y+.1875, hz)
                building.interact((x, y, 0))
                self.assertEqual(w.world[x, y, 0], bid)
                pc.player.position = (5, y, 5)
                building.interact((x, y, 0))
                self.assertEqual(w.world[x, y, 0], related_content(bid, opened))

        with tempfile.TemporaryDirectory() as folder, patch.object(sl, 'WORLDS_DIR', folder):
            sl.save_world_to('trapdoors', pc.player)
            data = json.loads((Path(folder)/'trapdoors.json').read_text(encoding='utf-8'))
        w.clear_world_data()
        sl.restore_dimension_terrain(data['dimensions'][dim.OVERWORLD])

        for turn, (hx, hz) in enumerate(hinges):
            x = 2 * turn
            with self.subTest(reloaded_yaw=90 * turn):
                pos = (x, y, 0)
                building.interact(pos)
                self.assertEqual(base_content(w.world[pos]), closed)
                building.interact(pos)
                hit = raycast_blocks(Vec3(x+hx, y+2, hz), Vec3(0, -1, 0), 1.5)
                self.assertEqual(hit.voxel, pos)
                self.assertFalse(raycast_blocks(Vec3(x+.5, y+2, .5), Vec3(0, -1, 0), 1.5).hit)
                self.assertTrue(pc.player.collides_at(x+hx, y, hz))
                self.assertFalse(pc.player.collides_at(x+.5, y, .5))

    def test_boats_float_on_water_avoid_lava_and_walls(self):
        self.pool()
        self.assertTrue(boats.can_float(.5, 2, .5))
        w.set_block(1, 2, 1, B('stone'), rebuild=False)
        self.assertFalse(boats.can_float(.5, 2, .5))
        w.set_block(1, 2, 1, 0, rebuild=False)
        w.world[0, 1, 0] = LAVA_ID
        self.assertIsNone(boats.water_surface(.5, .5, 2))

    def test_submarine_needs_clear_water_and_supplies_air(self):
        for x in range(-4, 5):
            for z in range(-4, 5):
                for y in range(1, 7):
                    w.world[x, y, z] = WATER_ID
        self.assertTrue(boats.can_submerge(.5, 3.5, .5, 0))
        self.assertTrue(boats.can_submerge(.5, 6.5, .5, 45))
        self.assertFalse(boats.can_submerge(.5, 7.5, .5, 0))
        w.world[0, 3, 1] = B('stone')
        self.assertFalse(boats.can_submerge(.5, 3.5, .5, 0))
        w.world[0, 3, 1] = WATER_ID
        pc.player.position = (.5, 3.5, .5)
        camera = SimpleNamespace(world_position=Vec3(.5, 4.5, .5), world_y=4.5)
        craft = SimpleNamespace(item_id=ITEM_SUBMARINE_ID)
        with patch.object(boats, 'riding', craft), patch('ursina.camera', camera):
            ocean.update(30)
            self.assertEqual(ocean.air, ocean.AIR_SECONDS)
            self.assertEqual(gp.health, 20)

    def test_camera_immersion_uses_eye_position_and_air_helmet_prevents_early_drowning(self):
        self.pool()
        self.assertTrue(ocean.camera_submerged((.5, 1.8, .5)))
        self.assertFalse(ocean.camera_submerged((.5, 2.1, .5)))
        cam = SimpleNamespace(world_position=Vec3(.5, 1.5, .5), world_y=1.5)
        with patch('ursina.camera', cam):
            ocean.update(5)
            self.assertEqual(ocean.air, 0)
            self.assertEqual(gp.health, 20)
            ocean.update(1)
            self.assertEqual(gp.health, 18)
            ocean.reset()
            gp.health = 20
            gp.add(ITEM_DIVING_HELMET_ID)
            ocean.update(6)
            self.assertGreater(ocean.air, 0)
            self.assertEqual(gp.health, 20)
            cam.world_position = Vec3(.5, 2.1, .5)
            ocean.update(3)
            self.assertEqual(ocean.air, ocean.AIR_SECONDS)

    def test_swimming_requires_liquid_on_all_sides(self):
        for x in range(-2, 3):
            for y in range(1, 5):
                for z in range(-2, 3):
                    w.world[x, y, z] = WATER_ID
        self.assertTrue(aquatic.swimmable(Vec3(.5, 2, .5)))
        w.world[0, 2, 0] = B('stone')
        self.assertFalse(aquatic.swimmable(Vec3(.5, 2, .5)))
        w.world[0, 2, 0] = LAVA_ID
        self.assertFalse(aquatic.swimmable(Vec3(.5, 2, .5)))

    def test_anglerfish_and_eels_stay_near_the_seabed(self):
        low, high = aquatic.swim_height_range('anglerfish', 2)
        self.assertEqual(low, 4)
        self.assertLessEqual(high, 10)
        self.assertLessEqual(high, WATER_LEVEL-20)
        for kind in ('eel', 'electric_eel'):
            self.assertIn(kind, aquatic.SPECIES)
            self.assertTrue(any(kind in kinds for kinds in aquatic.HABITATS.values()))
            self.assertLessEqual(aquatic.swim_height_range(kind, 2)[1], 14)

    def test_eels_hurt_submerged_players_and_respect_attack_cooldown(self):
        for x in range(-3, 4):
            for y in range(3, 10):
                for z in range(-3, 4):
                    w.world[x, y, z] = WATER_ID
        pc.player.position = (.5, 5, .5)
        for kind, damage in (('eel', 2), ('electric_eel', 4)):
            gp.health = 20
            animal = SimpleNamespace(kind=kind, phase=0., turn_timer=10., sting_timer=0.,
                                     position=Vec3(.5, 5, 1.), heading=0., speed=1.5, appendages=[])
            with patch.object(terrain, 'profile', return_value=('deep_ocean', 2)):
                aquatic.SeaCreature.swim(animal, .1)
                self.assertEqual(gp.health, 20-damage)
                aquatic.SeaCreature.swim(animal, .1)
                self.assertEqual(gp.health, 20-damage)
                animal.sting_timer = 0.
                with patch.object(pc, 'player_in_water', return_value=False):
                    aquatic.SeaCreature.swim(animal, .1)
                self.assertEqual(gp.health, 20-damage)

    def test_lava_immersion_tracks_the_camera_and_clears_on_exit(self):
        w.world[0, 1, 0] = LAVA_ID
        cam = SimpleNamespace(world_position=Vec3(.5, 1.5, .5), world_y=1.5)
        with patch('ursina.camera', cam):
            ocean.update(.3)
            self.assertEqual(ocean.lava_immersion, 1)
            self.assertEqual(ocean.immersion, 0)
            cam.world_position = Vec3(.5, 2.5, .5)
            ocean.update(.3)
            self.assertEqual(ocean.lava_immersion, 0)

    def test_submersion_time_is_frame_independent_and_resets_in_air(self):
        self.pool()
        cam = SimpleNamespace(world_position=Vec3(.5, 1.5, .5), world_y=1.5)
        with patch('ursina.camera', cam):
            for step in (.05, .2, 1.):
                ocean.reset()
                gp.health = 20
                for _ in range(round(6/step)):
                    ocean.update(step)
                self.assertAlmostEqual(gp.health, 18)
            cam.world_position = Vec3(.5, 2.5, .5)
            ocean.update(.05)
            self.assertEqual(ocean.air, 5)

    def test_volcanic_bombs_clear_the_crater_and_reach_beyond_the_cone(self):
        v = next(v for gx in range(-8, 9) for gz in range(-8, 9)
                 if (v := terrain.volcano(gx, gz, 42)) and not v[5])
        x, z, ground, radius, summit, sea = v
        start_y = terrain.profile(x, z, 42)[1]+2.15
        land_y = terrain.profile(x, z+round(radius+5), 42)[1]+1
        elapsed = (volcanoes.BOMB_UP_SPEED + math.sqrt(volcanoes.BOMB_UP_SPEED**2 +
                   2*volcanoes.BOMB_GRAVITY*(start_y-land_y)))/volcanoes.BOMB_GRAVITY
        self.assertGreater(volcanoes.BOMB_HORIZONTAL_SPEED*elapsed, radius+5)

    def test_salvage_is_consumed_once_and_saved_in_journal(self):
        w.set_block(0, 1, 0, B('treasure_cache'), rebuild=False)
        self.assertTrue(building.interact((0, 1, 0)))
        stock = dict(gp.inventory)
        self.assertFalse(building.interact((0, 1, 0)))
        self.assertEqual(gp.inventory, stock)
        self.assertEqual(w.player_changes[0, 1, 0], 0)
        self.assertGreater(gp.quantity(ITEM_PEARL_ID), 0)

    def test_shard_recipe_is_expensive_and_failed_activation_never_spends_it(self):
        entry = crafting.RECIPES[ITEM_RIFT_SHARD_ID]
        self.assertGreaterEqual(sum(count for iid, count in entry.ingredients), 70)
        gp.add(ITEM_RIFT_SHARD_ID)
        w.set_block(0, 1, 0, B('rift_core'), rebuild=False)
        self.assertFalse(dim.activate((0, 1, 0)))
        self.assertEqual(gp.quantity(ITEM_RIFT_SHARD_ID), 1)

    def test_natural_altar_requires_arch_opens_return_and_survives_roundtrip_and_reload(self):
        s = find_landmark(rare=True, kind='rift_sanctum')
        w.generate_terrain_data(42, (s.x, s.z))
        gp.add(ITEM_RIFT_SHARD_ID)
        arch = (s.x-3, s.y+2, s.z+2)
        w.set_block(*arch, 0, rebuild=False)
        self.assertFalse(dim.activate(s.core))
        self.assertEqual(gp.quantity(ITEM_RIFT_SHARD_ID), 1)
        w.set_block(*arch, B('obsidian'), rebuild=False)
        self.assertTrue(dim.activate(s.core))
        self.assertEqual(gp.quantity(ITEM_RIFT_SHARD_ID), 0)
        self.assertEqual(w.world[s.core], B('awakened_rift_core'))
        portal = dim.local_portals[0]
        pc.player.position = (s.x+.5, s.y+2, s.z+2.5)
        with patch.object(dim, 'travel') as travel, patch.object(dim, '_cooldown', 0), patch.object(dim, '_armed', True):
            self.assertTrue(dim.update(.1, pc.player))
            travel.assert_called_once_with(portal, pc.player)
        dim.travel(portal, pc.player)
        self.assertEqual(dim.active, dim.SHADOW)
        self.assertEqual(w.world[s.core], purple_content(B('awakened_rift_core')))
        self.assertFalse(pc.player.collides_at(*pc.player.position))
        dim.travel(dim.local_portals[0], pc.player)
        self.assertEqual(dim.active, dim.OVERWORLD)
        self.assertEqual(w.world[s.core], B('awakened_rift_core'))
        with tempfile.TemporaryDirectory() as directory, patch.object(sl, 'WORLDS_DIR', directory):
            sl.save_world_to('ocean', pc.player)
            saved = json.loads((Path(directory)/'ocean.json').read_text())
            self.assertEqual(saved['version'], sl.SAVE_VERSION)
            self.assertIn('boats', saved['dimensions']['overworld'])
            dim.reset()
            self.assertTrue(sl.load_world_from('ocean', pc.player))
            self.assertTrue(dim.local_portals)
            self.assertEqual(w.world[s.core], B('awakened_rift_core'))

    def test_both_volcano_types_have_magma_sulfur_and_repeatable_eruption_cycles(self):
        found = {}
        for gx in range(-12, 13):
            for gz in range(-12, 13):
                v = terrain.volcano(gx, gz, 42)
                if v:
                    found.setdefault(v[5], v)
        self.assertEqual(set(found), {False, True})
        for sea, v in found.items():
            data = terrain.generate_chunk(v[0]//16, v[1]//16, 42)
            self.assertIn(B('magma'), data.values())
            self.assertIn(LAVA_ID, data.values())
            self.assertIn(B('sulfur_ore'), data.values())
            phase, period = volcanoes.eruption_phase(v, 0, 42)
            self.assertAlmostEqual(volcanoes.eruption_phase(v, period, 42)[0], phase)


if __name__ == '__main__':
    unittest.main()
