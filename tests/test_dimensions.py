"""Travel, native resources, liquid identity and independent saved worlds."""
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ursina import Vec3
from blocks.block_definitions import *
import world.world as w
import world.chunks as chunks
import world.dimensions as dim
import world.save_load as sl
import systems.crafting as crafting
import systems.gameplay as gp
import systems.water as water
import player.player_controller as pc
import entities.sheep as sheep


class PlayerProbe:
    footprint_radius = 0.32
    collision_skin = 0.001
    height = 1.8
    collides_at = pc.MimecraftPlayer.collides_at

    def __init__(self):
        self.position = (0.5, 70, 0.5)
        self.rotation = (0, 0, 0)

    @property
    def position(self):
        return Vec3(self.x, self.y, self.z)

    @position.setter
    def position(self, value):
        self.x, self.y, self.z = value

    @property
    def rotation(self):
        return Vec3(self.rotation_x, self.rotation_y, self.rotation_z)

    @rotation.setter
    def rotation(self, value):
        self.rotation_x, self.rotation_y, self.rotation_z = value


class DimensionTests(unittest.TestCase):
    def setUp(self):
        for module, name, value in (
            (dim, 'active', dim.OVERWORLD), (dim, 'states', {}), (dim, 'portals', []),
            (dim, '_cooldown', 0), (dim, '_armed', True),
            (w, 'WORLD_HALF', 24), (chunks, 'WORLD_HALF', 24),
            (w, 'terrain_generation', 2), (w, 'current_seed', 12345), (w, 'current_world_name', None),
            (w, 'current_mode', 'game'), (gp, 'inventory', {}),
            (gp, 'game_mode', gp.SURVIVAL), (pc, 'doners_carried', 0),
            (gp, 'cold_exposure', 0),
            (gp, 'purple_doner_remaining', 0), (gp, 'health', 20), (gp, 'hunger', 20),
            (pc, 'doner_meal_ages', []), (pc, 'doners_eaten', 0),
            (pc, 'doner_boost_remaining', 0), (pc, 'doner_flight_remaining', 0),
        ):
            mocked = patch.object(module, name, value)
            mocked.start()
            self.addCleanup(mocked.stop)
        for target in ('world.world.rebuild_chunk', 'world.world.rebuild_plant_chunk',
                       'world.save_load._restore_sheep', 'player.player_controller.update_hand_item',
                       'ui.menu.update_sel_text'):
            mocked = patch(target)
            mocked.start()
            self.addCleanup(mocked.stop)
        w.clear_world_data()
        chunks.unload_all_chunks()
        self.addCleanup(w.clear_world_data)
        self.addCleanup(chunks.unload_all_chunks)
        self.player = PlayerProbe()
        mocked = patch.object(pc, 'player', self.player)
        mocked.start()
        self.addCleanup(mocked.stop)

    def test_native_terrain_replaces_all_materials_and_liquid_before_edits(self):
        w.current_seed = 2  # This fixture includes a lake below sea level.
        w.generate_terrain_data(w.current_seed)
        original = dict(w.world)
        self.assertLessEqual(set(original.values()), NATURAL_BLOCK_IDS | {B('sandstone'), DONER_SPIT_ID})
        w.clear_world_data()
        dim.active = dim.SHADOW
        edit = (1, 65, 1)
        w.player_changes[edit] = B('wood')
        w.generate_terrain_data(w.current_seed)
        self.assertEqual(w.world[edit], B('wood'))
        self.assertEqual({pos: bid for pos, bid in w.world.items() if pos != edit},
                         {pos: purple_content(bid) for pos, bid in original.items() if pos != edit})
        self.assertIn(CONDENSATE_ID, set(w.world.values()))
        self.assertNotIn(WATER_ID, set(w.world.values()))
        self.assertTrue(water.water_sources)
        self.assertTrue(all(water.liquid_at(pos) == CONDENSATE_ID for pos in water.water_sources))

    def test_purple_crafting_needs_native_material_and_consumes_it(self):
        gp.add(B('wood'), 10)
        output = purple_content(B('oak_planks'))
        self.assertFalse(crafting.craft(output))
        gp.add(purple_content(B('wood')), 1)
        self.assertTrue(crafting.craft(output))
        self.assertEqual(gp.quantity(output), 4)
        self.assertEqual(gp.quantity(B('wood')), 10)
        self.assertEqual(gp.quantity(purple_content(B('wood'))), 0)
        for original, variant in PURPLE_BLOCKS.items():
            if variant not in SELECTABLE_IDS or variant in NATURAL_BLOCK_IDS:
                continue
            self.assertIn(variant, crafting.RECIPES)
            self.assertTrue(all(iid in BASE_CONTENT for iid, _ in crafting.RECIPES[variant].ingredients))

    def test_condensate_flows_as_condensate_and_has_its_own_contact_detection(self):
        for x in range(-9, 10):
            for z in range(-9, 10):
                w.world[(x, 0, z)] = purple_content(B('stone'))
        w.set_block(0, 1, 0, CONDENSATE_ID, rebuild=False)
        for _ in range(15):
            water.update(water.FLOW_STEP_SECONDS + 0.001)
        liquids = [bid for bid in w.world.values() if bid in LIQUID_IDS]
        self.assertGreater(len(liquids), 1)
        self.assertEqual(set(liquids), {CONDENSATE_ID})
        self.player.position = (0.5, 1, 0.5)
        self.assertFalse(pc.player_in_water())
        self.assertTrue(pc.player_in_condensate())
        w.set_block(4, 1, 0, WATER_ID, rebuild=False)
        for _ in range(5):
            water.update(water.FLOW_STEP_SECONDS + 0.001)
        self.assertEqual(w.world[(4, 1, 0)], WATER_ID)
        self.assertEqual(w.world[(0, 1, 0)], CONDENSATE_ID)

    def test_native_sunflower_can_be_placed_and_removed_completely(self):
        w.set_block(0, 0, 0, purple_content(B('dirt')), rebuild=False)
        sunflower = purple_content(BID_SUNFLOWER)
        gp.add(sunflower)
        with patch.object(w, 'selected_block', sunflower):
            pc.place_selected_block((0, 1, 0))
        self.assertEqual(w.world[(0, 2, 0)], purple_content(SUNFLOWER_STEM_ID))
        self.assertEqual(w.world[(0, 3, 0)], purple_content(SUNFLOWER_TOP_ID))
        pc.mine_block((0, 1, 0))
        self.assertNotIn((0, 2, 0), w.world)
        self.assertNotIn((0, 3, 0), w.world)
        self.assertEqual(gp.quantity(sunflower), 1)

    def test_purple_doner_requires_native_food_and_is_consumed_separately(self):
        ingredients = crafting.RECIPES[ITEM_PURPLE_DONER_ID].ingredients
        for iid, count in ingredients:
            gp.add(base_content(iid), count)
        self.assertFalse(crafting.craft(ITEM_PURPLE_DONER_ID))
        for iid, count in ingredients:
            gp.add(iid, count)
        self.assertTrue(crafting.craft(ITEM_PURPLE_DONER_ID))
        self.assertEqual(gp.quantity(ITEM_PURPLE_DONER_ID), 1)
        self.assertEqual(pc.doners_carried, 0)
        self.assertTrue(pc.eat_doner(ITEM_PURPLE_DONER_ID))
        self.assertEqual(gp.quantity(ITEM_PURPLE_DONER_ID), 0)
        self.assertFalse(pc.eat_doner(ITEM_PURPLE_DONER_ID))
        self.assertTrue(pc.doner_speed_active())

    def test_purple_doner_is_unlimited_in_creative_and_keeps_protection(self):
        gp.reset(gp.CREATIVE)
        self.assertTrue(gp.available(ITEM_PURPLE_DONER_ID))
        self.assertTrue(pc.eat_doner(ITEM_PURPLE_DONER_ID))
        self.assertTrue(crafting.craft(ITEM_PURPLE_DONER_ID))
        self.assertTrue(pc.eat_doner(ITEM_PURPLE_DONER_ID))
        self.assertTrue(pc.eat_doner(ITEM_PURPLE_DONER_ID))
        self.assertEqual(gp.quantity(ITEM_PURPLE_DONER_ID), 1)
        self.assertEqual(gp.purple_doner_remaining, gp.PURPLE_DONER_DURATION)

    def test_purple_spit_serves_ten_purple_doners_including_last_portion(self):
        pos = (-1, 11, -2)
        w.set_block(*pos, purple_content(DONER_SPIT_ID), rebuild=False)
        with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(*pos), None, 2)), \
                patch.object(sheep, 'spawn_doner', side_effect=lambda pos, iid: pc.collect_doner(iid)) as spawn:
            for index in range(DONER_SPIT_CAPACITY):
                pc.try_place()
                self.assertEqual(gp.quantity(ITEM_PURPLE_DONER_ID), index + 1)
                self.assertEqual(spawn.call_args.args[1], ITEM_PURPLE_DONER_ID)
        self.assertEqual(pc.doners_carried, 0)
        self.assertNotIn(pos, w.world)

    def test_condensate_climbs_walls_flows_further_and_drains_after_source_removal(self):
        for x in range(-20, 2):
            for z in range(-1, 2):
                w.world[(x, 0, z)] = B('stone')
                if z != 0 or x == 1:
                    for y in range(1, 9):
                        w.world[(x, y, z)] = B('stone')
        channel = dict(w.world)
        w.set_block(0, 1, 0, CONDENSATE_ID, rebuild=False)
        for _ in range(100):
            water.update(0.08)
        self.assertEqual(w.world.get((0, 5, 0)), CONDENSATE_ID)
        self.assertNotEqual(w.world.get((0, 6, 0)), CONDENSATE_ID)
        self.assertEqual(w.world.get((-10, 1, 0)), CONDENSATE_ID)
        self.assertNotEqual(w.world.get((-17, 1, 0)), CONDENSATE_ID)
        w.set_block(0, 1, 0, 0, rebuild=False)
        for _ in range(100):
            water.update(0.08)
        self.assertNotIn(CONDENSATE_ID, set(w.world.values()))
        w.clear_world_data()
        w.world.update(channel)
        w.set_block(0, 1, 0, WATER_ID, rebuild=False)
        for _ in range(40):
            water.update(0.15)
        self.assertNotEqual(w.world.get((0, 2, 0)), WATER_ID)
        self.assertNotEqual(w.world.get((-8, 1, 0)), WATER_ID)

    def test_condensate_preserves_momentum_and_contact_cold_recovers(self):
        velocity = Vec3(3, 0, 0)
        self.assertEqual(pc.condensate_motion(velocity, Vec3(0, 0, 0), 5, 0.5), velocity)
        self.assertLess(pc.condensate_motion(velocity, Vec3(-1, 0, 0), 5, 0.1).x, velocity.x)
        gp.update_cold(2, True)
        self.assertAlmostEqual(gp.cold_exposure, 0.6)
        gp.update_cold(2, False)
        self.assertEqual(gp.cold_exposure, 0)

    def test_condensate_bucket_preserves_liquid_when_collected_and_placed(self):
        w.set_block(0, 1, 0, CONDENSATE_ID, rebuild=False)
        gp.add(ITEM_BUCKET_ID)
        with patch.object(pc, 'camera', SimpleNamespace(world_position=Vec3(0, 1, 0))), \
                patch.object(pc, 'find_water_along_ray', return_value=(0, 1, 0)), \
                patch.object(pc, 'get_targeted_voxel', return_value=(None, None, None)):
            pc.use_item(ITEM_BUCKET_ID)
        self.assertEqual(gp.quantity(ITEM_CONDENSATE_BUCKET_ID), 1)
        self.assertEqual(gp.quantity(ITEM_BUCKET_ID), 0)
        with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(2, 0, 0), Vec3(2, 1, 0), 1)):
            pc.use_item(ITEM_CONDENSATE_BUCKET_ID)
        self.assertEqual(w.world[(2, 1, 0)], CONDENSATE_ID)
        self.assertIn((2, 1, 0), water.water_sources)
        self.assertEqual(gp.quantity(ITEM_CONDENSATE_BUCKET_ID), 0)
        self.assertEqual(gp.quantity(ITEM_BUCKET_ID), 1)

    def test_condensate_washes_native_flowers_without_turning_into_water(self):
        for x in range(-10, 11):
            for z in range(-10, 11):
                w.set_block(x, 0, z, purple_content(B('grass')), rebuild=False)
        for y, bid in enumerate(SUNFLOWER_IDS, 1):
            # SUNFLOWER_IDS lists the base, stem, and crown in that order.
            w.set_block(0, y, 0, purple_content(bid), rebuild=False)
        w.set_block(-1, 1, 0, CONDENSATE_ID, rebuild=False)
        for _ in range(45):
            water.update(water.FLOW_STEP_SECONDS + 0.001)
        self.assertEqual(w.world.get((0, 1, 0)), CONDENSATE_ID)
        self.assertNotIn((0, 2, 0), w.world)
        self.assertNotIn((0, 3, 0), w.world)
        self.assertNotIn(WATER_ID, set(w.world.values()))

    def test_exactly_one_seeded_rift_with_ground_or_floating_location(self):
        layout = dim.portal_layout(12345, w.WORLD_HALF)
        self.assertEqual(layout, dim.portal_layout(12345, w.WORLD_HALF))
        self.assertNotEqual(layout, dim.portal_layout(6789, w.WORLD_HALF))
        self.assertEqual(len(layout), 1)
        for portal in layout:
            self.assertLess(abs(portal.along), w.WORLD_HALF)
            self.player.position = portal.position(w.WORLD_HALF, self.player.footprint_radius)
            self.assertTrue(dim.touching(portal, self.player, w.WORLD_HALF))
            self.player.y = portal.bottom + 3
            self.assertFalse(dim.touching(portal, self.player, w.WORLD_HALF))
            self.player.y = portal.bottom - self.player.height - 0.1
            self.assertFalse(dim.touching(portal, self.player, w.WORLD_HALF))
        samples = [dim.portal_layout(seed, w.WORLD_HALF)[0] for seed in range(40)]
        self.assertEqual({(p.axis, p.side) for p in samples},
                         {('x', -1), ('x', 1), ('z', -1), ('z', 1)})
        self.assertGreater(max(p.bottom for p in samples), TERRAIN_BASE + TERRAIN_AMP + 3)

    def test_round_trip_and_reload_preserve_each_world_and_shared_inventory(self):
        from systems import weather
        original_weather = weather.snapshot()
        self.addCleanup(lambda: weather.reset(0, original_weather))
        weather.set_weather('rain', instant=True)
        rainy_weather = weather.snapshot()
        portal = dim.portal_layout(w.current_seed, w.WORLD_HALF)[0]
        w.generate_terrain_data(w.current_seed)
        normal_pos, shadow_pos, spit_pos = (1, 220, 1), (2, 220, 2), (3, 220, 3)
        w.set_block(*normal_pos, B('wood'), rebuild=False)
        dim.travel(portal, self.player)
        self.assertEqual(dim.active, dim.SHADOW)
        self.assertEqual(weather.kind, 'clear')
        self.assertNotIn(normal_pos, w.world)
        self.assertFalse(self.player.collides_at(*self.player.position))
        w.set_block(*shadow_pos, purple_content(B('stone')), rebuild=False)
        w.set_block(*spit_pos, purple_content(DONER_SPIT_ID), rebuild=False)
        w.take_doner_from_spit(spit_pos)
        gp.add(purple_content(B('wood')), 2)
        gp.add(ITEM_PURPLE_DONER_ID, 2)
        self.assertTrue(crafting.craft(purple_content(B('oak_planks'))))
        dim.travel(portal, self.player)
        self.assertEqual(dim.active, dim.OVERWORLD)
        self.assertEqual(weather.snapshot(), rainy_weather)
        self.assertEqual(w.world[normal_pos], B('wood'))
        self.assertNotIn(shadow_pos, w.world)
        self.assertEqual(gp.quantity(purple_content(B('oak_planks'))), 4)
        with tempfile.TemporaryDirectory() as directory, patch.object(sl, 'WORLDS_DIR', directory):
            sl.save_world_to('dimensions', self.player)
            saved = json.loads((Path(directory) / 'dimensions.json').read_text(encoding='utf-8'))
            self.assertEqual(set(saved['dimensions']), set(dim.DIMENSIONS))
            self.assertEqual(saved['weather'], rainy_weather)
            weather.set_weather('storm', instant=True)
            dim.reset()
            self.assertTrue(sl.load_world_from('dimensions', self.player))
            self.assertEqual(dim.active, dim.OVERWORLD)
            self.assertEqual(weather.snapshot(), rainy_weather)
            dim.travel(portal, self.player)
            self.assertEqual(weather.kind, 'clear')
            self.assertEqual(w.world[shadow_pos], purple_content(B('stone')))
            self.assertNotIn(normal_pos, w.world)
            self.assertEqual(w.doner_spit_remaining[spit_pos], 9)
            sl.save_world_to('dimensions', self.player)
            dim.reset()
            self.assertTrue(sl.load_world_from('dimensions', self.player))
            self.assertEqual(dim.active, dim.SHADOW)
            self.assertEqual(w.doner_spit_remaining[spit_pos], 9)
            self.assertEqual(gp.quantity(purple_content(B('oak_planks'))), 4)
            self.assertEqual(gp.quantity(ITEM_PURPLE_DONER_ID), 2)
            dim.travel(portal, self.player)
            self.assertEqual(w.world[normal_pos], B('wood'))


if __name__ == '__main__':
    unittest.main()
