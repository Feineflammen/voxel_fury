"""Real input for unlimited Creative food, cannon sighting and jet afterburner."""
import sys
import runpy
import tempfile
import __main__
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, camera, mouse, Vec3, scene, Entity, color, destroy
from panda3d.core import Filename, PNMImage

real_app = Ursina


def offscreen_app(**kwargs):
    kwargs.update(window_type='offscreen', size=(1200, 750))
    app = real_app(**kwargs)
    application.asset_folder = Path(__file__).resolve().parents[1]
    camera.ui_lens.set_film_size(32, 20)
    app.run = lambda: None
    return app


with patch('ursina.Ursina', side_effect=offscreen_app), patch.object(type(mouse), 'locked',
        property(lambda s: False, lambda s, v: None)), patch.object(mouse, 'update'), \
        patch.object(type(mouse), 'x', property(lambda s: 0)), patch.object(type(mouse), 'y', property(lambda s: 0)):
    game = runpy.run_path(str(Path(__file__).resolve().parents[1]/'main.py'), run_name='__main__')
    __main__.input = game['input']
    app, w, pc, menu, inv, gp, vehicles = (game[k] for k in ('app', 'w', 'pc', 'menu', 'inv', 'gp', 'vehicles'))
    from blocks.block_definitions import ITEM_DONER_ID, VEHICLE_ITEM_IDS
    from entities import sheep
    from systems import day_night, menu_background
    from ui import localization as loc

    def send(key):
        app.input(key, is_raw=True)

    def capture(name):
        day_night.apply()
        w.process_destroy(10000)
        for _ in range(4):
            app.graphicsEngine.render_frame()
        picture = PNMImage()
        app.win.get_screenshot(picture)
        path = Path(tempfile.gettempdir())/('memecraft-'+name+'.png')
        picture.write(Filename.from_os_specific(str(path)))
        print(name, path, flush=True)

    menu.destroy_menu_ui()
    menu_background.hide()
    w.clear_world_data()
    w.current_mode = 'game'
    gp.reset(gp.CREATIVE)
    pc.player.enabled = True
    pc.player.position = Vec3(0, 2, 0)
    w.selected_block = ITEM_DONER_ID
    for _ in range(3):
        send('right mouse down')
    assert pc.doners_carried == 0 and pc.doner_flight_active()
    print('PASS: three actual right clicks eat Creative doners from empty stock and grant flight', flush=True)

    tank = vehicles.Vehicle('tank', Vec3(0, 1, 0), rotation=Vec3(0, 35, 0), fuel=100)
    vehicles.build(tank)
    vehicles.vehicles.append(tank)
    vehicles.riding = tank
    pc.player.enabled = False
    pc.update_hand_item()
    camera.parent = scene
    camera.position = (0, 7, -12)
    victim = SimpleNamespace(position=Vec3(3, 1, 12))
    sheep.sheep_list.append(victim)
    target = Entity(model='cube', color=color.orange, position=victim.position+Vec3(0, .65, 0), scale=(1.3, 1.7, 1.3))
    camera.look_at(target)
    vehicles.aim_tank(tank)
    origin, direction = vehicles.tank_direction(tank)
    assert tank.tool.forward.dot(direction) > .9999
    assert (tank.tool.world_position-origin).length() < .001
    assert ((tank.tool.world_position+tank.tool.forward*2.6)-(origin+direction*2.6)).length() < .001
    with patch.object(sheep, 'remove_sheep') as hit:
        send('left mouse down')
        hit.assert_called_once_with(victim, drop_doner=True)
    capture('tank-crosshair-aim')
    sheep.sheep_list.clear()
    destroy(target)
    vehicles.clear()
    w.process_destroy(10000)
    for effect in tuple(w.mob_root.children):
        destroy(effect)
    print('PASS: actual mouse fire hits the crosshair creature; barrel pivot and muzzle follow the shot', flush=True)

    jet = vehicles.Vehicle('jet', Vec3(0, 1, 0), fuel=400, engine=True, throttle=1., velocity=Vec3(0, 0, 180))
    vehicles.build(jet)
    vehicles.vehicles.append(jet)
    vehicles.riding = jet
    camera.position = (10, 6, -10)
    camera.look_at(Vec3(0, 2, 0))
    day_night.set_time_of_day(.25)
    vehicles.update(0)
    assert vehicles._hud.gauges[2].maximum == 1200
    assert not jet.exhaust.enabled
    capture('jet-afterburner-off')
    send('j')
    vehicles.update(0)
    assert jet.exhaust.enabled and vehicles.afterburner_active(jet)
    assert loc.t('afterburner_on') in vehicles._hud.flight.text
    low, high = jet.exhaust.get_tight_bounds(jet.node)
    assert low.z < -4 and high.z < -2.6, (low, high)
    capture('jet-afterburner-on')
    send('j')
    vehicles.update(0)
    assert not jet.exhaust.enabled
    send('j')
    send('x')
    vehicles.update(0)
    assert not jet.exhaust.enabled and not jet.afterburner
    assert any(slot.block_id == VEHICLE_ITEM_IDS['jet'] for slot in inv.inventory_ui.slots)
    print('PASS: real J toggles rear exhaust and cockpit status, X cuts it off, jet has an inventory slot', flush=True)
