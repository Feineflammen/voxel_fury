"""Content actions and camera collision checks without a game window."""
import unittest
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
from ursina import Vec3

from blocks.block_definitions import (
    B, BLOCK_DEFS, ITEM_IDS, NEW_BLOCK_STYLES, SELECTABLE_IDS, WATER_ID,
    ITEM_BUCKET_ID, ITEM_WATER_BUCKET_ID, ITEM_DONER_ID, ITEM_PICKAXE_ID,
    ITEM_TREE_WAND_ID, WORLD_HALF,
    DONER_SPIT_ID, DONER_SPIT_CAPACITY, FLOWER_IDS, SUNFLOWER_IDS,
    ITEM_PARACHUTE_ID, ITEM_SKYDIVE_SUIT_ID, ITEM_SPACE_SUIT_ID, VEHICLE_ITEM_IDS,
)
from blocks import pixel_art
from blocks.textures import make_block_texture
from player.view import camera_clearance
import player.player_controller as pc
import entities.sheep as sheep
import ui.localization as loc
import world.world as w
import world.save_load as save_load
from systems import gameplay as gp


class ContentTests(unittest.TestCase):
    def setUp(self):
        for name, value in (('doners_eaten', 0), ('doner_meal_ages', []), ('doners_carried', 0),
                            ('doner_boost_remaining', 0), ('doner_flight_remaining', 0)):
            state_patch = patch.object(pc, name, value)
            state_patch.start()
            self.addCleanup(state_patch.stop)
        self.mode = w.current_mode
        self.selected = w.selected_block
        self.language = loc.current_language
        w.clear_world_data()
        w.current_mode = 'game'
        self.player_patch = patch.object(pc, 'player', SimpleNamespace(
            x=30, y=10, z=30, height=1.8, footprint_radius=0.32, collision_skin=0.001))
        self.player_patch.start()
        self.rebuild_patch = patch.object(w, 'rebuild_chunk')
        self.rebuild_patch.start()
        self.hand_patch = patch.object(pc, 'update_hand_item')
        self.hand_patch.start()
        self.addCleanup(self.hand_patch.stop)

    def tearDown(self):
        self.rebuild_patch.stop()
        self.player_patch.stop()
        w.clear_world_data()
        w.current_mode = self.mode
        w.selected_block = self.selected
        loc.current_language = self.language

    def test_content_has_valid_textures_and_translations(self):
        self.assertGreaterEqual(len(NEW_BLOCK_STYLES), 58)
        self.assertGreaterEqual(len(ITEM_IDS), 64)
        self.assertEqual(len(SELECTABLE_IDS), len(set(SELECTABLE_IDS)))
        for bid in NEW_BLOCK_STYLES:
            texture = make_block_texture(bid)
            self.assertEqual(tuple(texture.size), (16, 16))
            self.assertFalse(texture.filtering)
            self.assertIn(bid, BLOCK_DEFS)
        for language in loc.SUPPORTED_LANGUAGES:
            loc.current_language = language
            for bid in SELECTABLE_IDS:
                if bid in ITEM_IDS:
                    self.assertNotEqual(loc.item_name(bid), f'Item {bid}')
                    self.assertNotEqual(loc.t(f'item_use.{bid}'), f'item_use.{bid}')
                else:
                    self.assertNotEqual(loc.block_name(bid), f'block.{bid}')

    def test_sprites_materials_and_cockpit_faces_use_native_16_pixel_tiles(self):
        from entities.aliens import SPECIES, goat_texture
        from systems.rockcrawler import crawler_texture
        from ui.equipment_icons import equipment_texture
        from ui.materials import material
        from ui.vehicle_hud import dial_texture
        from ui.vehicle_icons import vehicle_texture

        named = ('doner_bed_icon', 'doner_spit', 'explosion',
                 'sheep_body', 'sheep_face', 'sheep_head', 'sheep_leg')
        textures = [pixel_art.sprite_texture(name) for name in named]
        textures += [material(style) for style in ('metal', 'glass', 'rubber', 'panel', 'fabric', 'crust')]
        textures += [crawler_texture('paint'), crawler_texture('tire')]
        textures += [goat_texture(body, 0) for body in SPECIES]
        textures += [vehicle_texture(kind) for kind in VEHICLE_ITEM_IDS]
        textures += [equipment_texture(iid) for iid in (ITEM_PARACHUTE_ID, ITEM_SKYDIVE_SUIT_ID, ITEM_SPACE_SUIT_ID)]
        textures += [dial_texture(kind) for kind in ('thrust', 'fuel', 'speed')]
        for texture in textures:
            self.assertEqual(tuple(texture.size), (16, 16))
            self.assertFalse(texture.filtering)
            self.assertIsNotNone(texture._cached_image.getbbox())
        self.assertEqual(len({texture._cached_image.tobytes() for texture in textures}), len(textures))

    def test_flower_atlas_uses_16_pixel_cells_and_keeps_sunflower_parts_connected(self):
        atlas = pixel_art.make_flower_atlas()._cached_image
        for bid in (*FLOWER_IDS, *SUNFLOWER_IDS):
            u0, v0, u1, v1 = w.plant_uv_rect(bid)
            cell = atlas.crop((u0*atlas.width, (1-v1)*atlas.height, u1*atlas.width, (1-v0)*atlas.height))
            self.assertEqual(cell.size, (16, 16))
            self.assertNotEqual(cell.getpixel((7, 15))[3], 0)
        for index, (lower, upper) in enumerate(zip(SUNFLOWER_IDS, SUNFLOWER_IDS[1:])):
            self.assertEqual(w.plant_render_data(lower, index)[2], w.plant_render_data(upper, index+1)[1])
        self.assertNotEqual(w.plant_uv_rect(SUNFLOWER_IDS[0]), w.plant_uv_rect(SUNFLOWER_IDS[0], inventory=True))

    def test_original_doner_and_grass_rod_sprites_keep_their_pixels_and_resolution(self):
        root = Path(__file__).resolve().parents[1]
        for name, filename in (('doner', 'döner.png'), ('grass_rod', 'angel.png')):
            with self.subTest(sprite=name):
                with Image.open(root / filename) as original:
                    expected = original.convert('RGBA')
                texture = pixel_art.sprite_texture(name)
                self.assertEqual(tuple(texture.size), (32, 32))
                self.assertEqual(texture._cached_image.tobytes(), expected.tobytes())

    def test_inventory_vehicle_visuals_use_original_48_pixel_icons(self):
        icons = set()
        with patch.object(pc, 'Entity') as entity:
            for kind, bid in VEHICLE_ITEM_IDS.items():
                with self.subTest(vehicle=kind):
                    pc.make_item_visual(None, bid, inventory=True)
                    icon = entity.call_args.kwargs['texture']
                    self.assertEqual(tuple(icon.size), (48, 48))
                    self.assertFalse(icon.filtering)
                    icons.add(icon._cached_image.tobytes())
                    pc.make_item_visual(None, bid)
                    self.assertEqual(tuple(entity.call_args.kwargs['texture'].size), (16, 16))
        self.assertEqual(len(icons), len(VEHICLE_ITEM_IDS))

    def test_tree_grows_and_records_save_changes(self):
        w.set_block(0, 0, 0, B('grass'), rebuild=False)
        self.assertTrue(pc.grow_tree((0, 1, 0)))
        self.assertEqual(w.world[(0, 4, 0)], B('wood'))
        self.assertEqual(w.world[(0, 5, 0)], B('leaves'))
        self.assertEqual(w.player_changes[(0, 4, 0)], B('wood'))

    def test_blocked_tree_is_atomic(self):
        w.set_block(0, 0, 0, B('grass'), rebuild=False)
        w.set_block(1, 3, 0, B('glass'), rebuild=False)
        before = dict(w.world)
        self.assertFalse(pc.grow_tree((0, 1, 0)))
        self.assertEqual(w.world, before)

    def test_tree_requires_soil_and_stays_inside_border(self):
        self.assertFalse(pc.grow_tree((0, 1, 0)))
        w.set_block(WORLD_HALF - 1, 0, 0, B('dirt'), rebuild=False)
        before = dict(w.world)
        self.assertFalse(pc.grow_tree((WORLD_HALF - 1, 1, 0)))
        self.assertEqual(w.world, before)

    def test_tree_cannot_trap_player(self):
        pc.player.x, pc.player.y, pc.player.z = 0.5, 1, 0.5
        w.set_block(0, 0, 0, B('dirt'), rebuild=False)
        self.assertFalse(pc.grow_tree((0, 1, 0)))

    def test_bucket_places_water_and_becomes_empty(self):
        with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(0, 0, 0), Vec3(0, 1, 0), 2)), \
                patch.object(pc, 'select_item') as select:
            pc.use_item(ITEM_WATER_BUCKET_ID)
        self.assertEqual(w.world[(0, 1, 0)], WATER_ID)
        select.assert_called_once_with(ITEM_BUCKET_ID)

    def test_bucket_does_not_replace_occupied_cell(self):
        w.set_block(0, 1, 0, B('bricks'), rebuild=False)
        with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(0, 0, 0), Vec3(0, 1, 0), 2)), \
                patch.object(pc, 'select_item') as select:
            pc.use_item(ITEM_WATER_BUCKET_ID)
        self.assertEqual(w.world[(0, 1, 0)], B('bricks'))
        select.assert_not_called()

    def test_bucket_collects_water_but_cannot_reach_through_wall(self):
        for wall_distance in (None, 0.5):
            with self.subTest(wall_distance=wall_distance):
                w.set_block(0, 1, 1, WATER_ID, rebuild=False)
                hit = None if wall_distance is None else Vec3(0, 1, 0)
                with patch.object(pc, 'get_targeted_voxel', return_value=(hit, None, wall_distance)), \
                        patch.object(pc, 'find_water_along_ray', return_value=(0, 1, 1)), \
                        patch.object(pc, 'camera', SimpleNamespace(world_position=Vec3(0, 1, 0))), \
                        patch.object(pc, 'select_item') as select:
                    pc.use_item(ITEM_BUCKET_ID)
                if wall_distance is None:
                    self.assertNotIn((0, 1, 1), w.world)
                    select.assert_called_once_with(ITEM_WATER_BUCKET_ID)
                else:
                    self.assertEqual(w.world[(0, 1, 1)], WATER_ID)
                    select.assert_not_called()

    def test_pickaxe_mines_target_face_only(self):
        from systems import actions
        w.selected_block = ITEM_PICKAXE_ID
        for x in range(-1, 2):
            for z in range(-1, 2):
                w.set_block(x, 0, z, B('stone'), rebuild=False)
                w.set_block(x, -1, z, B('stone'), rebuild=False)
        with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(0, 0, 0), Vec3(0, 1, 0), 2)):
            pc.use_item(ITEM_PICKAXE_ID)
            self.assertEqual(len(w.world), 18)
            actions.update(10)
        self.assertTrue(all(y == -1 for x, y, z in w.world))
        self.assertEqual(len(w.world), 9)

    def test_three_doners_within_window_grant_flight(self):
        pc.doners_carried = 3
        pc.use_item(ITEM_DONER_ID)
        pc.update_doner_effects(pc.DONER_BOOST_DURATION * 0.4)
        pc.use_item(ITEM_DONER_ID)
        pc.update_doner_effects(pc.DONER_BOOST_DURATION * 0.4)
        self.assertFalse(pc.doner_flight_active())
        pc.use_item(ITEM_DONER_ID)
        self.assertTrue(pc.doner_flight_active())
        self.assertTrue(pc.doner_speed_active())
        self.assertEqual(pc.doners_eaten, 0)

    def test_two_doners_do_not_grant_flight(self):
        pc.doners_carried = 2
        for _ in range(2):
            pc.use_item(ITEM_DONER_ID)
        self.assertFalse(pc.doner_flight_active())
        self.assertEqual(pc.doners_eaten, 2)

    def test_doners_outside_window_do_not_grant_flight(self):
        pc.doners_carried = 4
        pc.use_item(ITEM_DONER_ID)
        pc.update_doner_effects(pc.DONER_BOOST_DURATION * 0.6)
        pc.use_item(ITEM_DONER_ID)
        pc.update_doner_effects(pc.DONER_BOOST_DURATION * 0.6)
        pc.use_item(ITEM_DONER_ID)
        self.assertFalse(pc.doner_flight_active())
        self.assertEqual(pc.doners_eaten, 2)
        # The last three meals still qualify once they share a time window.
        pc.use_item(ITEM_DONER_ID)
        self.assertTrue(pc.doner_flight_active())

    def test_meals_expire_at_time_limit(self):
        pc.doners_carried = 3
        pc.use_item(ITEM_DONER_ID)
        pc.use_item(ITEM_DONER_ID)
        pc.update_doner_effects(pc.DONER_BOOST_DURATION)
        self.assertEqual(pc.doners_eaten, 0)
        pc.use_item(ITEM_DONER_ID)
        self.assertFalse(pc.doner_flight_active())
        self.assertEqual(pc.doners_eaten, 1)

    def test_flight_expires_and_requires_three_new_meals(self):
        pc.doners_carried = 6
        for _ in range(3):
            pc.use_item(ITEM_DONER_ID)
        pc.update_doner_effects(pc.DONER_FLIGHT_DURATION)
        self.assertFalse(pc.doner_flight_active())
        for _ in range(2):
            pc.use_item(ITEM_DONER_ID)
        self.assertFalse(pc.doner_flight_active())
        pc.use_item(ITEM_DONER_ID)
        self.assertTrue(pc.doner_flight_active())

    def test_picking_up_three_doners_equips_without_eating(self):
        pickups = [SimpleNamespace(world_position=Vec3(0, 0, 0), base_y=0, age=0,
                                   enabled=True) for _ in range(3)]
        with patch.object(pc, 'player', SimpleNamespace(world_position=Vec3(0, 0, 0))), \
                patch.object(pc, 'update_hand_item'), patch('ui.menu.update_sel_text'), \
                patch.object(sheep, 'doner_list', pickups.copy()), \
                patch.object(sheep.time, 'dt', 0.1, create=True), \
                patch.object(w, 'enqueue_destroy') as destroy:
            for pickup in pickups:
                sheep.DonerPickup.update(pickup)
                self.assertFalse(pickup.enabled)
                sheep.DonerPickup.update(pickup)
            self.assertEqual(sheep.doner_list, [])
            self.assertEqual(destroy.call_count, 3)
        self.assertEqual(w.selected_block, ITEM_DONER_ID)
        self.assertEqual(pc.doners_carried, 3)
        self.assertEqual(pc.doners_eaten, 0)
        self.assertFalse(pc.doner_flight_active())
        self.assertFalse(pc.doner_speed_active())

    @patch.object(gp, 'game_mode', gp.SURVIVAL)
    def test_one_pickup_can_only_be_eaten_once(self):
        pc.collect_doner()
        self.assertEqual(pc.doners_carried, 1)
        for _ in range(5):
            pc.use_item(ITEM_DONER_ID)
        self.assertEqual(pc.doners_carried, 0)
        self.assertEqual(pc.doners_eaten, 1)
        self.assertFalse(pc.doner_flight_active())
        pc.update_doner_effects(pc.DONER_BOOST_DURATION)
        pc.use_item(ITEM_DONER_ID)
        self.assertFalse(pc.doner_speed_active())

    @patch.object(gp, 'game_mode', gp.SURVIVAL)
    def test_selecting_doner_without_pickup_cannot_feed_player(self):
        pc.select_item(ITEM_DONER_ID)
        for _ in range(3):
            pc.use_item(ITEM_DONER_ID)
        self.assertEqual(pc.doners_carried, 0)
        self.assertEqual(pc.doners_eaten, 0)
        self.assertFalse(pc.doner_speed_active())
        self.assertFalse(pc.doner_flight_active())

    @patch.object(gp, 'game_mode', gp.SURVIVAL)
    def test_three_collected_doners_are_consumed_for_flight(self):
        for _ in range(3):
            pc.collect_doner()
        for remaining in (2, 1, 0):
            pc.use_item(ITEM_DONER_ID)
            self.assertEqual(pc.doners_carried, remaining)
        self.assertTrue(pc.doner_flight_active())
        self.assertEqual(pc.doners_eaten, 0)
        pc.use_item(ITEM_DONER_ID)
        self.assertEqual(pc.doners_eaten, 0)

    @patch.object(gp, 'game_mode', gp.SURVIVAL)
    def test_empty_doner_hand_is_hidden(self):
        self.hand_patch.stop()
        hand = SimpleNamespace(enabled=False)
        w.selected_block = ITEM_DONER_ID
        with patch.object(pc, 'hand_lure', hand), \
                patch.object(pc, '_hand_item_id', ITEM_DONER_ID), \
                patch.object(pc, 'view_rig', None), \
                patch.object(pc, 'player', SimpleNamespace(enabled=True)):
            pc.doners_carried = 1
            pc.update_hand_item()
            self.assertTrue(hand.enabled)
            self.assertTrue(pc.eat_doner())
            pc.update_hand_item()
            self.assertFalse(hand.enabled)

    @patch.object(gp, 'game_mode', gp.SURVIVAL)
    def test_doner_stock_survives_saving_and_old_saves_start_empty(self):
        player = SimpleNamespace(x=30, y=30, z=30, rotation_x=0, rotation_y=0, rotation_z=0,
                                 footprint_radius=0.32, collision_skin=0.001,
                                 collides_at=lambda *args: False)
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(save_load, 'WORLDS_DIR', directory), \
                patch.object(save_load, '_serialize_sheep', return_value=[]), \
                patch.object(save_load, '_restore_sheep'), \
                patch.object(w, 'generate_terrain_data', side_effect=lambda seed, center=(0, 0), **kwargs: w.world.update(
                    {pos: bid for pos, bid in w.player_changes.items() if bid})), \
                patch.object(save_load.chunks, 'unload_all_chunks'), \
                patch.object(save_load.chunks, 'get_chunks_in_range', return_value=[]), \
                patch.object(save_load.chunks, 'update_chunks'):
            pc.doners_carried = 2
            spit_pos = (0, 1, 0)
            w.set_block(*spit_pos, DONER_SPIT_ID, rebuild=False)
            for _ in range(4):
                w.take_doner_from_spit(spit_pos)
            save_load.save_world_to('stock', player)
            pc.doners_carried = 0
            self.assertTrue(save_load.load_world_from('stock', player))
            self.assertEqual(pc.doners_carried, 2)
            self.assertEqual(w.doner_spit_remaining[spit_pos], 6)
            for _ in range(6):
                self.assertTrue(w.take_doner_from_spit(spit_pos))
            pc.use_item(ITEM_DONER_ID)
            save_load.save_world_to('stock', player)
            pc.doners_carried = 10
            self.assertTrue(save_load.load_world_from('stock', player))
            self.assertEqual(pc.doners_carried, 1)
            self.assertNotIn(spit_pos, w.world)
            self.assertNotIn(spit_pos, w.doner_spit_remaining)
            path = Path(save_load.world_path('stock'))
            data = json.loads(path.read_text(encoding='utf-8'))
            del data['doners_carried']
            path.write_text(json.dumps(data), encoding='utf-8')
            self.assertTrue(save_load.load_world_from('stock', player))
            self.assertEqual(pc.doners_carried, 0)

    def test_items_are_never_placed_as_blocks(self):
        with patch.object(pc, 'use_item') as use, \
                patch.object(pc, 'get_targeted_voxel', return_value=(None, None, None)):
            for bid in ITEM_IDS:
                w.selected_block = bid
                pc.try_place()
                use.assert_called_with(bid)
        self.assertFalse(w.world)

    def test_spit_delivers_ten_doners_even_after_they_are_collected(self):
        pos = (0, 1, 0)
        w.set_block(*pos, DONER_SPIT_ID, rebuild=False)
        with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(*pos), Vec3(0, 1, 1), 2)), \
                patch.object(w, 'rebuild_plant_chunk'), \
                patch.object(sheep, 'spawn_doner', side_effect=lambda pos: pc.collect_doner()) as spawn:
            for index in range(DONER_SPIT_CAPACITY):
                pc.try_place()
                self.assertEqual(pc.doners_carried, index + 1)
                self.assertEqual(spawn.call_count, index + 1)
                if index < DONER_SPIT_CAPACITY - 1:
                    self.assertEqual(w.world[pos], DONER_SPIT_ID)
                    self.assertEqual(w.doner_spit_remaining[pos], 9 - index)
            self.assertNotIn(pos, w.world)
            self.assertNotIn(pos, w.doner_spit_remaining)
            self.assertEqual(w.player_changes[pos], 0)
            self.assertEqual(pc.doners_eaten, 0)
            pc.try_place()
            self.assertEqual(spawn.call_count, DONER_SPIT_CAPACITY)

    def test_cave_spit_drops_all_portions_on_local_floor(self):
        pos = (-1, 11, -2)
        w.set_block(-1, 10, -2, B('stone'), rebuild=False)
        w.set_block(-1, 40, -2, B('stone'), rebuild=False)
        w.set_block(*pos, DONER_SPIT_ID, rebuild=False)
        with patch.object(pc, 'get_targeted_voxel', return_value=(Vec3(*pos), None, 2)), \
                patch.object(w, 'rebuild_plant_chunk'), \
                patch.object(sheep, 'doner_list', []), \
                patch.object(sheep, 'DonerPickup', side_effect=lambda position: SimpleNamespace(position=position)):
            for _ in range(DONER_SPIT_CAPACITY):
                pc.try_place()
                pickup = sheep.doner_list[-1]
                self.assertAlmostEqual(pickup.position.x, -0.5)
                self.assertAlmostEqual(pickup.position.y, 11.4, places=5)
                self.assertAlmostEqual(pickup.position.z, -1.5)
            self.assertEqual(len(sheep.doner_list), DONER_SPIT_CAPACITY)
        self.assertNotIn(pos, w.world)

    def test_spit_shrinks_after_each_serving_and_stays_on_the_ground(self):
        pos = (0, 1, 0)
        w.set_block(*pos, DONER_SPIT_ID, rebuild=False)
        previous_width = previous_height = 2
        with patch.object(w, 'rebuild_plant_chunk'):
            for _ in range(DONER_SPIT_CAPACITY):
                vertices = [v for face in w.plant_cross_faces(0, 0, 1, 2, DONER_SPIT_ID) for v in face]
                width = max(v.x for v in vertices) - min(v.x for v in vertices)
                height = max(v.y for v in vertices) - min(v.y for v in vertices)
                self.assertLess(width, previous_width)
                self.assertLess(height, previous_height)
                self.assertEqual(min(v.y for v in vertices), 1)
                self.assertAlmostEqual((max(v.x for v in vertices) + min(v.x for v in vertices)) / 2, 0.5)
                previous_width, previous_height = width, height
                self.assertTrue(w.take_doner_from_spit(pos))
        self.assertNotIn(pos, w.world)
        self.assertFalse(w.take_doner_from_spit(pos))

    def test_spits_have_independent_portions_and_replacement_starts_full(self):
        first, second = (0, 1, 0), (2, 1, 0)
        for pos in (first, second):
            w.set_block(*pos, DONER_SPIT_ID, rebuild=False)
        with patch.object(w, 'rebuild_plant_chunk'):
            w.take_doner_from_spit(first)
            w.take_doner_from_spit(first)
            w.take_doner_from_spit(second)
        self.assertEqual(w.doner_spit_remaining[first], 8)
        self.assertEqual(w.doner_spit_remaining[second], 9)
        w.set_block(*first, 0, rebuild=False)
        w.set_block(*first, DONER_SPIT_ID, rebuild=False)
        self.assertNotIn(first, w.doner_spit_remaining)
        with patch.object(w, 'rebuild_plant_chunk'):
            w.take_doner_from_spit(first)
        self.assertEqual(w.doner_spit_remaining[first], 9)

    @patch.object(gp, 'game_mode', gp.SURVIVAL)
    def test_doner_in_hand_is_eaten_when_not_aiming_at_spit(self):
        pc.collect_doner()
        with patch.object(pc, 'get_targeted_voxel', return_value=(None, None, None)):
            pc.try_place()
        self.assertEqual(pc.doners_carried, 0)
        self.assertEqual(pc.doners_eaten, 1)

    def test_camera_has_full_distance_in_open_space_and_water(self):
        w.world[(0, 2, -2)] = WATER_ID
        self.assertEqual(camera_clearance(Vec3(0.5, 2.5, 0.5), Vec3(0, 0, -1)), 4.5)

    def test_camera_stops_before_solid_block_in_both_directions(self):
        for sign in (-1, 1):
            with self.subTest(sign=sign):
                w.world.clear()
                w.world[(0, 2, sign * 2)] = B('glass')
                d = camera_clearance(Vec3(0.5, 2.5, 0.5), Vec3(0, 0, sign))
                self.assertGreater(d, 0.5)
                self.assertLess(d, 2.0)

    def test_camera_volume_stops_at_wall_even_if_center_misses(self):
        w.world[(1, 2, -2)] = B('stone')
        self.assertLess(camera_clearance(Vec3(0.9, 2.5, 0.5), Vec3(0, 0, -1)), 2.0)

    def test_camera_does_not_go_below_ground_plane(self):
        self.assertLess(camera_clearance(Vec3(0.5, 1.5, 0.5), Vec3(0, -1, 0)), 2.0)


if __name__ == '__main__':
    unittest.main()
