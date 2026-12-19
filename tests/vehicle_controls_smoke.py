"""Dispatch real engine input through main.py; never open or save user worlds."""
import sys
import runpy
import tempfile
import __main__
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, camera, mouse, Vec3, held_keys

real_app = Ursina
def offscreen_app(**kwargs):
    kwargs.update(window_type='offscreen', size=(960, 600))
    app = real_app(**kwargs)
    application.asset_folder = Path(__file__).resolve().parents[1]
    camera.ui_lens.set_film_size(32, 20)
    app.run = lambda: None
    return app

with patch('ursina.Ursina', side_effect=offscreen_app), patch.object(type(mouse), 'locked',
        property(lambda s: False, lambda s, v: None)), patch.object(mouse, 'update'):
    game = runpy.run_path(str(Path(__file__).resolve().parents[1]/'main.py'), run_name='__main__')
    __main__.input = game['input']
    app, w, pc, menu, inv = (game[k] for k in ('app', 'w', 'pc', 'menu', 'inv'))
    # Ursina accepts printable keyboard events only through its raw event path.
    def send(key):
        app.input(key, is_raw=True)
    vehicles, music = game['vehicles'], game['music']
    menu.destroy_menu_ui()
    w.clear_world_data()
    w.current_mode = 'game'
    for x in range(-12, 13):
        for z in range(-12, 13):
            w.world[x, 0, z] = game['B']('stone')
    for kind in vehicles.AIRCRAFT:
        for height in (1, 600):
            for key in ('left shift', 'right shift', 'z'):
                vehicles.clear()
                v = vehicles.Vehicle(kind, Vec3(.5, height, .5), fuel=500)
                vehicles.build(v)
                vehicles.vehicles.append(v)
                pc.player.enabled = True
                with patch.object(vehicles, 'looked_at', return_value=v):
                    assert vehicles.interact()
                v.velocity = Vec3(0, 0 if height == 1 else 30, 0)
                vehicles.update(0)
                pc.view_rig.update()
                send(key)
                assert vehicles.riding is None, (kind, height, key)
                send(key+' up')
                assert pc.player.enabled and pc.player.gravity > 0 and pc.player.speed > 0
                assert not pc.player.collides_at(*pc.player.position)
                vehicles.update(.02)
                assert vehicles.riding is None
    print('PASS: 18 real input exits, all aircraft, ground and flight', flush=True)

    v = vehicles.Vehicle('rocket', Vec3(.5, 3000, .5), velocity=Vec3(0, 250, 0),
                         fuel=500, throttle=1, engine=True, stage=1)
    vehicles.vehicles.append(v)
    vehicles.riding = v
    menu.create_game_ui()
    menu.update_status()
    assert all(not e.enabled for e in menu.game_ui_elements if getattr(e, 'hide_while_driving', False))
    send('left control')
    for _ in range(30):
        vehicles.update(1/60)
    send('left control up')
    assert v.velocity.y < 200
    send('x')
    assert v.throttle == 0 and v.velocity.length() == 0
    send('x up')
    send('left shift')
    send('left shift up')
    assert vehicles.riding is None
    menu.update_status()
    assert all(e.enabled for e in menu.game_ui_elements if getattr(e, 'hide_while_driving', False))
    print('PASS: real Ctrl visibly slows the rocket, X stops it, Shift exits', flush=True)

    # Real decoded audio must survive the actual inventory and menu transitions.
    music.enabled = True
    with patch.object(music, 'context', return_value='speed'):
        music.update(.1)
        music.update(1)
    audio = music._audio
    assert audio is not None and audio.volume > 0
    with patch.object(music, 'context', return_value='speed'):
        send('e')
        assert inv.inventory_ui.enabled
        music.update(.1)
        assert music._audio is audio and audio.volume > 0
        send('e')
    menu.return_to_menu()
    music.update(.1)
    assert music._audio is audio and audio.volume > 0
    music.stop()
    print('PASS: decoded music continues through inventory and main menu', flush=True)
