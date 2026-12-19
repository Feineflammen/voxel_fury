"""Render and interact with directional furniture in the real engine."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, camera, held_keys, mouse, scene, Vec3, Sky, DirectionalLight, AmbientLight
from panda3d.core import PNMImage, StringStream

app = Ursina(window_type='offscreen', development_mode=False, size=(1200, 750), vsync=False)
application.asset_folder = Path(__file__).resolve().parents[1]
camera.ui_lens.set_film_size(32, 20)
with patch.object(type(mouse), 'locked', property(lambda self: False, lambda self, value: None)), \
        patch.object(mouse, 'update', lambda: None):
    import world.world as w
    import player.player_controller as pc
    from blocks.block_definitions import (B, BLOCK_DEFS, CHAIR_ID, DONER_BED_ID, FLOWER_IDS, ITEM_STICK_ID,
                                          SUNFLOWER_IDS, TABLE_ID, base_content, purple_content)
    from systems import beds, chairs, crafting, facing, storage, gameplay as gp, day_night
    from world import villages
    from world.save_load import dimension_snapshot
    w.init_engine_objects()
    for bid in BLOCK_DEFS:
        texture = w.get_block_texture(bid)
        assert texture is not None, BLOCK_DEFS[bid].name
        assert not texture.filtering
        if bid not in FLOWER_IDS and base_content(bid) not in (*SUNFLOWER_IDS, B('grass')):
            assert tuple(texture.size) == (16, 16), BLOCK_DEFS[bid].name
    pc.init_player()
    w.current_mode = 'game'
    gp.game_mode = gp.CREATIVE
    day_night.init(DirectionalLight(), AmbientLight(), w.world_root, w.mob_root, w.ground_plane, Sky())
    day_night.set_time_of_day(.25)
    for x in range(-3, 20):
        for z in range(-6, 10):
            w.set_block(x, 0, z, B('grass'), rebuild=False)
    for turn in range(4):
        x = turn*5
        pc.player.position = Vec3(x+.5, 1, -2)
        pc.player.rotation_y = turn*90
        w.selected_block = B('crate')
        pc.place_selected_block((x, 1, 0))
        assert facing.get((x, 1, 0)) == turn
        for y in (1, 2):
            w.set_block(x, y, 1, B('stone'), rebuild=False)
            w.set_block(x+1, y, 1, B('wood'), rebuild=False)
        pc.player.position = Vec3(x+.5, 1, 3)
        assert beds.place((x, 1, -4), DONER_BED_ID, turns=turn)
        base, head = beds.cells((x, 1, -4), DONER_BED_ID)
        for part in beds.entities[base].children:
            point = part.world_position
            assert min(base[0], head[0])-.001 <= point.x-part.scale_x/2
            assert point.x+part.scale_x/2 <= max(base[0], head[0])+1.001
            assert min(base[2], head[2])-.001 <= point.z-part.scale_z/2
            assert point.z+part.scale_z/2 <= max(base[2], head[2])+1.001
        assert storage.open_chest((x, 1, 0))
        assert facing.get((x, 1, 0)) == turn
        if turn % 2 == 0:
            storage.close_chest((x, 1, 0))
    gp.game_mode = gp.SURVIVAL
    gp.add(B('oak_planks'), 6)
    gp.add(ITEM_STICK_ID, 4)
    gp.add(purple_content(B('oak_planks')), 6)
    gp.add(purple_content(ITEM_STICK_ID), 4)
    pc.player.enabled = True
    for turn in range(4):
        x, y, z = chair = (turn*5, 1, 6)
        dx, dz = facing.DIRECTIONS[turn]
        pc.player.position = Vec3(x+.5+2*dx, y, z+.5+2*dz)
        pc.player.rotation_y = (turn+2)*90
        bid = CHAIR_ID if turn % 2 == 0 else purple_content(CHAIR_ID)
        assert crafting.craft(bid)
        w.selected_block = bid
        pc.place_selected_block(chair)
        assert w.world[chair] == bid and facing.get(chair) == turn
        assert gp.quantity(bid) == 0
        w.set_block(x, y+1, z, B('stone'), rebuild=False)
        assert chairs.sit(pc.player, chair) and chairs.seat is None
        w.set_block(x, y+1, z, 0, rebuild=False)
        w.set_block(x, y+2, z, B('stone'), rebuild=False)  # Two-block room.
        pc.view_rig.update()
        camera.look_at(Vec3(x+.5, y+.5, z+.5))
        assert tuple(pc.get_targeted_voxel()[0]) == chair
        pc.try_place()
        seated_position = Vec3(*chairs.seat_position(chair))
        assert chairs.seat == chair and (pc.player.position-seated_position).length() < .001
        pc.player.camera_pivot.y = chairs.EYE_HEIGHT
        pc.view_rig.cycle()
        assert pc.view_rig.avatar.enabled
        assert all(leg.rotation_x == -90 for leg in pc.view_rig.legs)
        with patch.dict(held_keys, {'w': 1, 'left shift': 1}):
            pc.player.update()
            pc._sneak_checker.update()
        assert (pc.player.position-seated_position).length() < .001
        expected_exit = (x+.5+dx, y, z+.5+dz)
        assert dimension_snapshot(pc.player)['player']['pos'] == list(expected_exit)
        pc.try_place()
        assert chairs.seat is None and tuple(pc.player.position) == expected_exit
        pc.view_rig.mode = 0
        pc.player.camera_pivot.y = pc.standing_camera_y
        w.set_block(x, y+2, z, 0, rebuild=False)
    assert chairs.sit(pc.player, chair) and chairs.seat == chair
    assert pc.mine_block(chair) and gp.quantity(bid) == 1
    pc.player.update()
    assert chairs.seat is None
    pc.player.position = Vec3(*expected_exit)
    pc.player.rotation_y = (turn+2)*90
    pc.place_selected_block(chair)
    assert w.world[chair] == bid

    village = villages.Village(42, 0, 17, 'plains')
    hx, hz = villages.HOUSES[0]
    hx, hz = village.x+hx, village.z+hz
    for (x, y, z), bid in dict(villages.layout(village)).items():
        if bid and abs(x-hx) <= 4 and abs(z-hz) <= 4:
            w.set_block(x, y, z, bid, rebuild=False)
    assert w.world[hx, 1, hz+1] == TABLE_ID
    for side, turn in ((-1, 1), (1, 3)):
        chair = (hx+side, 1, hz+1)
        pc.player.position = Vec3(chair[0]+.5, 1, hz-.5)
        pc.view_rig.update()
        camera.look_at(Vec3(chair[0]+.5, 1.5, chair[2]+.5))
        assert tuple(pc.get_targeted_voxel()[0]) == chair
        pc.try_place()
        assert chairs.seat == chair and pc.player.rotation_y == turn*90
        pc.try_place()
        assert chairs.seat is None and not pc.player.collides_at(*pc.player.position)
    pc.view_rig.update()
    for key in tuple(w.chunk_block_data):
        w.rebuild_chunk(*key)
    assert len(beds.entities) == 5
    camera.parent = scene
    camera.position = Vec3(hx+.5, 3.2, hz-2.45)
    camera.look_at(Vec3(hx+.5, 1.62, hz+1.45))
    pc.player.cursor.enabled = False
    day_night.apply()
    w.process_destroy(10000)
    for _ in range(4):
        app.graphicsEngine.render_frame()
    screenshot = PNMImage()
    app.win.get_screenshot(screenshot)
    path = Path(tempfile.gettempdir())/'memecraft-furniture-facing.png'
    pixels = StringStream()
    assert screenshot.write(pixels, path.name)
    path.write_bytes(pixels.get_data())
    print('PASS: four furniture directions and working seats at a table in a generated village house')
    print(path)
app.destroy()
