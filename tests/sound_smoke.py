"""Geräuschwerk integration smoke test with Panda3D audio and an offscreen game."""
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ursina import Ursina, application, mouse, Vec3

app = Ursina(window_type='offscreen', development_mode=False, size=(640, 480), editor_ui_enabled=False)
application.asset_folder = Path(__file__).resolve().parents[1]
patch.object(type(mouse), 'locked', property(lambda s: False, lambda s, v: None)).start()
from systems import sounds, vehicles, weather, commands
from world import dimensions
from blocks.block_definitions import B
from ui import render_settings, localization as loc, sound_debug
import world.world as w
import player.player_controller as pc
import geraeuschwerk as gw

w.init_engine_objects()
pc.init_player()
w.current_mode = 'game'
w.current_seed = 42
pc.player.position = Vec3(.5, 100, .5)
pc.player.grounded = True
w.world[(0, 99, 0)] = B('grass')
dimensions.reset()

sounds.start()
sounds._worker.join(60)
assert sounds._ready
assert all(len(gw.ready_paths(key)) == gw.count(key) for key in gw.names())
print('All WAV variants available:', sum(gw.count(key) for key in gw.names()), flush=True)
sounds.play('ui/click')
assert sounds._voices, 'Panda3D could not load a synthesized WAV'
entry = sounds.history[-1]
assert entry.key == 'ui/click' and not entry.loop
assert entry.sound_id == next(sound_id for variant, _, sound_id in gw.ready_variants(entry.key)
                              if variant == entry.variant)
sounds.play('missing/sound')
assert sounds.history[-1] == entry
w.selected_block = B('oak_planks')
position = (2, 100, 2)
pc.place_selected_block(position)
assert w.world[position] == B('oak_planks')
assert sounds.history[-1].key == 'block/wood/place'
assert sounds._voices[-1].get_volume() > .5
assert pc.mine_block(position)
assert sounds.history[-1].key == 'block/wood/break'
assert sounds._voices[-1].get_volume() > .5
sounds.update(.016, True)
assert 'ambient' in sounds._loops
assert any(event.loop and event.key == sounds._loops['ambient'][0] for event in sounds.history)
history_length = len(sounds.history)
sounds.update(.016, True)
assert len(sounds.history) == history_length, 'Updating a loop must not record a new playback'
pc.player.x += .85
sounds.update(.016, True)
vehicle = vehicles.Vehicle('car', Vec3(1, 100, 1), fuel=30, engine=True)
vehicles.riding = vehicle
sounds.update(.016, True)
assert 'engine' in sounds._loops
vehicle.engine = False
sounds.update(.016, True)
assert 'engine' not in sounds._loops
vehicles.riding = None
weather.kind, weather.rain_amount = 'rain', .8
sounds.update(.5, True)
assert 'weather' in sounds._loops
sounds.update(.1, False)
assert not sounds._loops
sounds.reset()
assert not sounds._voices
assert sounds.history, 'Sound history must survive stopping the effects'
with patch.object(commands, 'cheats_enabled', False):
    assert commands.execute('/debug_g') == loc.t('sound_debug_on')
    sound_debug.update(True)
    assert sound_debug._panel.enabled
    assert sound_debug.format_entry(sounds.history[-1]) in sound_debug._label.text
    assert sound_debug.format_entry(sounds.history[-1]) in commands.execute('/debug_g list')
    assert commands.execute('/debug_g off') == loc.t('sound_debug_off')
    sound_debug.update(True)
    assert not sound_debug._panel.enabled

with tempfile.TemporaryDirectory() as directory:
    with patch.object(gw, '_base', Path(directory)):
        assert gw._read() == {}
    with patch.object(loc, 'SETTINGS_PATH', str(Path(directory) / 'settings.json')):
        render_settings.open()
        render_settings.toggle_sound()
        assert not sounds.enabled
        assert json.loads(Path(loc.SETTINGS_PATH).read_text(encoding='utf-8'))['sound_enabled'] is False
        render_settings.close()
        render_settings.load()
        assert not sounds.enabled

print('PASS: playback, ambience, motor lifecycle, pause, missing JS, sound settings and debug history', flush=True)
app.destroy()
