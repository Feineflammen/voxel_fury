"""Free Survival invariants, deterministic villages, trade and custom skin data."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from ursina import Vec3
from blocks.block_definitions import *
from systems import gameplay as gp, commands, facing, item_state, crafting, tools
from player import appearance, pixel_skin
from world import chunks, villages, terrain, dimensions, save_load as sl
from entities import villagers, sheep
import player.player_controller as pc
import world.world as w


class FreeSurvivalTests(unittest.TestCase):
    def setUp(self):
        for module, name, value in ((gp, 'game_mode', gp.FREE_SURVIVAL), (gp, 'inventory', {}),
            (gp, 'health', 20.), (gp, 'hunger', 20.), (gp, 'purple_doner_remaining', 0.),
            (gp, 'alien_effects', dict(rust=0., frost=0., crystal=0.)), (pc, 'doners_carried', 0)):
            p = patch.object(module, name, value)
            p.start()
            self.addCleanup(p.stop)
        item_state.reset()

    def test_free_resources_do_not_disable_survival_damage_and_hunger(self):
        gp.damage(5, 'fall')
        self.assertEqual(gp.health, 15)
        gp.update(30)
        self.assertEqual(gp.hunger, 19)
        self.assertTrue(gp.survival())

    def test_empty_virtual_stock_supports_blocks_food_fuel_crafting_and_tiered_mining(self):
        for iid in (B('stone'), ITEM_BREAD_ID, ITEM_FUEL_ID, ITEM_DONER_ID, ITEM_IRON_PICKAXE_ID):
            self.assertTrue(gp.available(iid, 10000))
            self.assertTrue(gp.consume(iid, 10000))
            self.assertEqual(gp.quantity(iid), 0)
        self.assertTrue(crafting.craft(ITEM_IRON_PICKAXE_ID))
        self.assertTrue(tools.can_mine(B('iron_ore'), ITEM_IRON_PICKAXE_ID))
        self.assertFalse(tools.can_mine(B('iron_ore'), B('dirt')))
        self.assertFalse(gp.available(-1))
        self.assertFalse(gp.available(B('stone'), -1))

    def test_switching_by_commands_keeps_finite_stacks_and_tool_wear(self):
        gp.game_mode = gp.SURVIVAL
        gp.add(ITEM_IRON_ID, 7)
        gp.add(ITEM_IRON_PICKAXE_ID)
        item_state.wear(ITEM_IRON_PICKAXE_ID, 10)
        uses = item_state.remaining_uses(ITEM_IRON_PICKAXE_ID)
        for command in ('/gamemode free_survival', '/spielmodus frei', '/gamemode 2'):
            commands.execute(command)
            self.assertEqual(gp.game_mode, gp.FREE_SURVIVAL)
            gp.consume(ITEM_IRON_ID, 999)
            item_state.wear(ITEM_IRON_PICKAXE_ID, 999)
        commands.execute('/gamemode survival')
        self.assertEqual(gp.quantity(ITEM_IRON_ID), 7)
        self.assertEqual(item_state.remaining_uses(ITEM_IRON_PICKAXE_ID), uses)
        self.assertFalse(gp.creative_flight)

    def test_free_mode_world_creation_and_mode_restore_are_supported(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(sl, 'WORLDS_DIR', folder):
            self.assertTrue(sl.create_world('free', gp.FREE_SURVIVAL))
            self.assertEqual(sl._read_world_file('free')['game_mode'], gp.FREE_SURVIVAL)
        gp.reset(gp.FREE_SURVIVAL, {ITEM_IRON_ID: 9}, 8, 4)
        self.assertEqual(gp.game_mode, gp.FREE_SURVIVAL)
        self.assertEqual((gp.health, gp.hunger), (8, 4))


class VillageTests(unittest.TestCase):
    def setUp(self):
        w.clear_world_data()
        self.addCleanup(w.clear_world_data)
        for module, name, value in ((dimensions, 'active', 'overworld'), (w, 'current_seed', 42),
            (gp, 'game_mode', gp.SURVIVAL), (gp, 'inventory', {}), (pc, 'doners_carried', 0),
            (pc, 'player', SimpleNamespace(position=Vec3(0), x=0, y=0, z=0))):
            p = patch.object(module, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.v = villages.nearest(0, 0, 42)
        self.assertIsNotNone(self.v)

    def person(self, role='farmer'):
        pos = Vec3(self.v.x, self.v.y+1, self.v.z-5)
        p = SimpleNamespace(role=role, position=pos, health=20, key=self.v.key+':0', village=self.v,
                            index=0, rotation_y=10)
        villagers.residents.append(p)
        pc.player.position = Vec3(pos)
        return p

    def test_layout_has_closed_houses_open_doors_and_a_supported_public_square(self):
        data = dict(villages.layout(self.v))
        x, y, z = self.v.x, self.v.y, self.v.z
        self.assertEqual(data[x-4, y, z-4], B('gravel'))
        for hx, hz in villages.HOUSES:
            self.assertEqual(data[x+hx, y+1, z+hz-3], B('oak_door_open'))
            self.assertEqual(data[x+hx, y+2, z+hz-3], B('oak_door_open_top'))
            self.assertEqual(data[x+hx, y+2, z+hz], 0)
            self.assertNotEqual(data[x+hx, y+5, z+hz], 0)
            table = (x+hx, y+1, z+hz+1)
            self.assertEqual(data[table], TABLE_ID)
            for dx in (-1, 1):
                chair = (table[0]+dx, table[1], table[2])
                self.assertIn(data[chair], CHAIR_IDS)
                self.assertEqual(facing.DIRECTIONS[facing.get(chair, data[chair])], (-dx, 0))
                self.assertEqual(data[chair[0], chair[1], chair[2]-1], 0)

    def test_generated_dining_set_keeps_its_orientation_and_respects_removed_furniture(self):
        hx, hz = villages.HOUSES[0]
        x, y, z = (self.v.x+hx, self.v.y+1, self.v.z+hz+1)
        left, table, right = (x-1, y, z), (x, y, z), (x+1, y, z)
        keys = {chunks.pos_to_chunk(pos[0], pos[2]) for pos in (left, table, right)}
        for key in keys:
            w.ensure_chunk_data(*key)
        self.assertEqual(w.world[table], TABLE_ID)
        self.assertEqual((facing.get(left), facing.get(right)), (1, 3))
        self.assertEqual(gp.block_drop(w.world[left]), CHAIR_ID)
        self.assertEqual(gp.block_drop(purple_content(w.world[right])), purple_content(CHAIR_ID))
        with patch.object(w, 'current_mode', 'game'):
            self.assertTrue(pc.mine_block(left))
        self.assertEqual(gp.quantity(CHAIR_ID), 1)
        self.assertEqual(w.player_changes[left], 0)
        for key in keys:
            w.forget_chunk_data(*key)
        for key in keys:
            w.ensure_chunk_data(*key)
        self.assertIsNone(w.world.get(left))
        self.assertEqual(w.world[table], TABLE_ID)
        self.assertEqual(facing.get(right), 3)
        self.assertFalse(facing.snapshot())

    def test_village_clips_consistently_across_chunk_edges_and_preserves_rooms(self):
        x, y, z = self.v.x, self.v.y, self.v.z
        keys = {(bx//16, bz//16) for (bx, by, bz), _ in villages.layout(self.v)}
        expected = dict(villages.layout(self.v))
        combined = {}
        for cx, cz in sorted(keys, reverse=True):
            data = {}
            for _ in villages.decorate_chunk_steps(data, cx, cz, 42):
                pass
            self.assertTrue(all(cx*16 <= p[0] < cx*16+16 and cz*16 <= p[2] < cz*16+16 for p in data))
            combined.update(data)
        for pos, bid in expected.items():
            self.assertEqual(combined.get(pos, 0), bid, pos)

    def test_pasture_has_grass_clear_headroom_and_a_closed_fence_with_gate(self):
        data = dict(villages.layout(self.v))
        x0, x1, z0, z1 = villages.PASTURE
        for dx in range(x0, x1+1):
            for dz in range(z0, z1+1):
                x, y, z = self.v.x+dx, self.v.y, self.v.z+dz
                self.assertEqual(data[x, y, z], B('grass'))
                self.assertEqual(data[x, y+2, z], 0)
                self.assertEqual(data[x, y+3, z], 0)
                if dx in (x0, x1) or dz in (z0, z1):
                    self.assertIn(data[x, y+1, z], (B('oak_fence'), B('oak_gate')))
                else:
                    self.assertEqual(data[x, y+1, z], 0)
        self.assertEqual(sum(bid == B('oak_gate') for bid in data.values()), 1)

    def test_pasture_corner_fences_connect_along_both_axes(self):
        data = dict(villages.layout(self.v))
        x0, x1, z0, z1 = villages.PASTURE
        for dx in (x0, x1):
            for dz in (z0, z1):
                pos = (self.v.x+dx, self.v.y+1, self.v.z+dz)
                boxes = block_boxes(B('oak_fence'), pos, data.get)
                self.assertTrue(any((b[3] == 1 if dx == x0 else b[0] == 0) for b in boxes))
                self.assertTrue(any((b[5] == 1 if dz == z0 else b[2] == 0) for b in boxes))

    def test_pasture_spawns_three_normal_sheep_without_duplicating_existing_flock(self):
        w.world.update({p: bid for p, bid in villages.layout(self.v) if bid})
        pc.player.position = Vec3(self.v.x, self.v.y+1, self.v.z)
        pc.player.x, pc.player.y, pc.player.z = pc.player.position
        with patch.object(sheep, 'sheep_list', []), patch.object(sheep, 'Sheep',
                side_effect=lambda pos, **kw: SimpleNamespace(position=pos)) as create:
            self.assertTrue(sheep.spawn_pasture_sheep())
            self.assertEqual(len(sheep.sheep_list), 3)
            self.assertTrue(all(s.natural for s in sheep.sheep_list))
            self.assertTrue(all(call.kwargs == {'propeller': False} for call in create.call_args_list))
            self.assertFalse(sheep.spawn_pasture_sheep())
            self.assertEqual(len(sheep.sheep_list), 3)

    def test_pasture_spawning_waits_for_loaded_chunks_and_respects_cap_and_broken_fence(self):
        w.world.update({p: bid for p, bid in villages.layout(self.v) if bid})
        pc.player.x, pc.player.z = self.v.x, self.v.z
        with patch.object(sheep, 'sheep_list', []), patch.object(sheep, 'Sheep') as create:
            with patch.object(w, 'streaming_active', True), patch.object(w, 'generated_chunks', set()):
                self.assertFalse(sheep.spawn_pasture_sheep())
            with patch.object(sheep, 'MAX_NATURAL_SHEEP', 0):
                self.assertFalse(sheep.spawn_pasture_sheep())
            pos, _ = next(villages.pasture_fence(self.v))
            w.world.pop(pos)
            self.assertFalse(sheep.spawn_pasture_sheep())
            create.assert_not_called()

    def test_villages_only_spawn_in_overworld_and_have_reproducible_locations(self):
        self.assertEqual(self.v, villages.nearest(0, 0, 42))
        for body in ('shadow', 'luna', 'ares', 'frost'):
            dimensions.active = body
            self.assertIsNone(villages.nearest(0, 0, 42))
        dimensions.active = 'overworld'
        output = commands.execute('/locate village')
        self.assertIn(str(self.v.x), output)

    def test_entrances_use_the_villages_seed_independently_of_live_world_state(self):
        expected = list(villages.layout(self.v))
        with patch.object(w, 'current_seed', 999999):
            self.assertEqual(list(villages.layout(self.v)), expected)

    def test_trade_selling_for_iron_then_buying_food(self):
        person = self.person()
        gp.add(ITEM_FIBER_ID, 12)
        self.assertTrue(villagers.trade(person, 1))
        self.assertEqual(gp.quantity(ITEM_FIBER_ID), 6)
        self.assertEqual(gp.quantity(ITEM_IRON_ID), 1)
        self.assertTrue(villagers.trade(person, 0))
        self.assertEqual(gp.quantity(ITEM_IRON_ID), 0)
        self.assertEqual(gp.quantity(ITEM_BREAD_ID), 4)

    def test_barter_with_multiple_inputs_is_atomic_and_trades_require_proximity(self):
        person = self.person('smith')
        gp.add(ITEM_COAL_ID, 2)
        before = dict(gp.inventory)
        self.assertFalse(villagers.trade(person, 3))
        self.assertEqual(gp.inventory, before)
        gp.add(ITEM_COPPER_ID, 2)
        self.assertTrue(villagers.trade(person, 3))
        self.assertEqual(gp.quantity(ITEM_LEATHER_ID), 3)
        self.assertEqual(gp.quantity(ITEM_COPPER_ID), 0)
        pc.player.position += Vec3(10, 0, 0)
        gp.add(ITEM_COAL_ID, 100)
        self.assertFalse(villagers.trade(person, 1))
        self.assertEqual(gp.quantity(ITEM_COAL_ID), 100)

    def test_non_traders_invalid_indices_and_dead_residents_cannot_trade(self):
        person = self.person('resident')
        self.assertFalse(villagers.trade(person, 0))
        person.role = 'farmer'
        gp.add(ITEM_IRON_ID, 10)
        for index in (-1, 999, True, '0'):
            self.assertFalse(villagers.trade(person, index))
        person.health = 0
        self.assertFalse(villagers.trade(person, 0))

    def test_resident_position_and_death_tombstone_roundtrip_without_respawning(self):
        p = self.person()
        p.health = 0
        saved = villagers.snapshot()
        villagers.restore(saved)
        self.assertFalse(villagers.residents)
        self.assertEqual(villagers.records[p.key]['health'], 0)
        self.assertEqual(villagers.snapshot(), saved)


class PixelSkinTests(unittest.TestCase):
    def setUp(self):
        self.template = pixel_skin.template(appearance.DEFAULT_APPEARANCE)

    def test_all_36_faces_are_disjoint_and_every_pixel_can_be_edited(self):
        used = set()
        data = self.template
        for part in pixel_skin.PARTS:
            for face in pixel_skin.FACES:
                ox, oy, width, height = pixel_skin.rectangle(part, face)
                for y in range(height):
                    for x in range(width):
                        point = ox+x, oy+y
                        self.assertNotIn(point, used)
                        used.add(point)
                data = pixel_skin.paint(data, part, face, width-1, height-1, (1, 50, 255))
                self.assertEqual(pixel_skin.read_pixel(data, part, face, width-1, height-1), (1, 50, 255))
        self.assertTrue(pixel_skin.valid(data))

    def test_existing_skin_pixels_align_with_the_render_atlas_uvs(self):
        for part in pixel_skin.PARTS:
            data = self.template
            colors = [(31+index, 115, 209) for index in range(len(pixel_skin.FACES))]
            for face, rgb in zip(pixel_skin.FACES, colors):
                _, _, w, h = pixel_skin.rectangle(part, face)
                data = pixel_skin.paint(data, part, face, w-1, h-1, rgb)
            atlas = pixel_skin.texture(data)._cached_image
            mesh = pixel_skin.cube_mesh(part)
            for index, rgb in enumerate(colors):
                u, v = mesh.uvs[index*4+1]
                px = round(u*atlas.width)-1
                py = round((1-v)*atlas.height)-1
                self.assertEqual(atlas.getpixel((px, py)), (*rgb, 255))

    def test_stroke_interpolation_undo_redo_and_redo_invalidation(self):
        draft = pixel_skin.SkinDraft(self.template)
        draft.begin()
        draft.line('body', 'front', (0, 0), (7, 11), (1, 2, 3))
        draft.finish()
        painted = draft.data
        self.assertEqual(len(draft.undo_stack), 1)
        self.assertEqual(pixel_skin.read_pixel(draft.data, 'body', 'front', 7, 11), (1, 2, 3))
        draft.undo()
        self.assertEqual(draft.data, self.template)
        draft.redo()
        self.assertEqual(draft.data, painted)
        draft.undo()
        draft.fill('head', 'back', (255, 0, 0))
        self.assertFalse(draft.redo_stack)

    def test_skin_preferences_roundtrip_and_reject_invalid_or_oversized_pixel_data(self):
        for invalid in ('bad', 'g'*len(self.template), self.template+'00', [0]*4096, None):
            self.assertNotIn('pixel_skin', appearance.normalize_appearance({'pixel_skin': invalid}))
        with tempfile.TemporaryDirectory() as folder, patch.object(appearance, 'SETTINGS_PATH', Path(folder)/'settings.json'), \
                patch.object(appearance, 'current_appearance', dict(appearance.DEFAULT_APPEARANCE)):
            path = Path(appearance.SETTINGS_PATH)
            path.write_text(json.dumps(dict(language='de', music_enabled=False)))
            self.assertTrue(appearance.save_appearance(dict(appearance.DEFAULT_APPEARANCE, pixel_skin=self.template)))
            self.assertEqual(appearance.load_appearance()['pixel_skin'], self.template)
            self.assertFalse(json.loads(path.read_text())['music_enabled'])


if __name__ == '__main__':
    unittest.main()
