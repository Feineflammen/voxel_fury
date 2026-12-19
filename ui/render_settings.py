"""Shared settings and wardrobe, accessible from the menu and F8 in game."""
import json
import builtins
from ursina import Entity, Button, Text, camera, color, destroy, mouse
from world import chunks
from ui import localization as loc

overlay = None
label = None
_player_was_enabled = False
wardrobe = None
music_button = None
sound_button = None
monster_button = None


def load():
    try:
        with builtins.open(loc.SETTINGS_PATH, encoding='utf-8') as stream:
            settings = json.load(stream)
            chunks.set_render_distance(settings.get('render_distance', 3))
            from systems import music, sounds
            music.enabled = settings.get('music_enabled', True) is not False
            sounds.enabled = settings.get('sound_enabled', True) is not False
    except (OSError, ValueError, AttributeError):
        chunks.set_render_distance(3)


def change(amount):
    chunks.set_render_distance(chunks.render_distance + amount)
    if label is not None:
        label.text = loc.t('render_distance_value', chunks=chunks.render_distance,
                           blocks=chunks.render_distance * chunks.CHUNK_SIZE)
    save()


def save():
    from systems import music, sounds
    settings = {}
    try:
        with builtins.open(loc.SETTINGS_PATH, encoding='utf-8') as stream:
            settings = json.load(stream)
        if not isinstance(settings, dict):
            settings = {}
    except (OSError, ValueError):
        pass
    settings['render_distance'] = chunks.render_distance
    settings['music_enabled'] = music.enabled
    settings['sound_enabled'] = sounds.enabled
    with builtins.open(loc.SETTINGS_PATH, 'w', encoding='utf-8') as stream:
        json.dump(settings, stream, ensure_ascii=False, indent=2)


def open():
    global overlay, label, _player_was_enabled, music_button, sound_button, monster_button
    if overlay is not None:
        close()
        return
    import player.player_controller as pc
    _player_was_enabled = bool(pc.player and pc.player.enabled)
    if pc.player is not None:
        pc.player.enabled = False
    mouse.locked = False
    overlay = Entity(parent=camera.ui, z=-1)
    Button(parent=overlay, scale=(2, 1), color=color.rgba32(0, 0, 0, 190), z=.2, on_click=close)
    from ui.materials import material, skin
    Entity(parent=overlay, model='quad', texture=material('panel'), scale=(.92, .80), color=color.rgb32(48, 47, 57), z=.1)
    Text(parent=overlay, text=loc.t('settings'), origin=(0, 0), y=.33, scale=1.5, font='VeraMono.ttf')
    Text(parent=overlay, text=loc.t('language_title'), origin=(0, 0), y=.25, scale=.8)
    from ursina import Func
    for index, code in enumerate(loc.SUPPORTED_LANGUAGES):
        button = Button(parent=overlay, text=loc.language_name(code), position=(-.26+index*.26, .185),
                        scale=(.24, .05), text_size=.8, on_click=Func(change_language, code))
        if code == loc.current_language:
            button.text = '['+button.text+']'
    from systems import music, sounds
    music_button = Button(parent=overlay, text=loc.t('music_on' if music.enabled else 'music_off'), position=(-.19, .08),
                          scale=(.35, .06), on_click=toggle_music)
    sound_button = Button(parent=overlay, text=loc.t('sound_on' if sounds.enabled else 'sound_off'), position=(.19, .08),
                          scale=(.35, .06), on_click=toggle_sound)
    Text(parent=overlay, text=loc.t('render_distance'), origin=(0, 0), y=0, scale=1)
    label = Text(parent=overlay, origin=(0, 0), y=-.06, scale=.9)
    label.text = loc.t('render_distance_value', chunks=chunks.render_distance, blocks=chunks.render_distance*16)
    Button(parent=overlay, text='-', position=(-.36, -.06), scale=(.07, .06), on_click=lambda: change(-1))
    Button(parent=overlay, text='+', position=(.36, -.06), scale=(.07, .06), on_click=lambda: change(1))
    Button(parent=overlay, text=loc.t('wardrobe'), y=-.17, scale=(.55, .06), on_click=open_wardrobe)
    import world.world as w
    from systems import commands
    monster_button = None
    if w.current_mode == 'game':
        monster_button = Button(parent=overlay, text=loc.t('monsters_on' if commands.rules['domobspawning'] else 'monsters_off'),
                                y=-.245, scale=(.55, .06), on_click=toggle_monsters)
    Button(parent=overlay, text=loc.t('close'), y=-.33, scale=(.23, .05), on_click=close)
    skin(overlay)


def change_language(code):
    global overlay, label, _player_was_enabled
    if code not in loc.SUPPORTED_LANGUAGES or code == loc.current_language:
        return
    if not loc.set_language(code):
        return
    was_enabled = _player_was_enabled
    close_wardrobe()
    destroy(overlay)
    overlay = label = None
    import world.world as w
    from ui import menu, inventory
    if w.current_mode == 'menu':
        menu.create_menu_ui()
    else:
        menu.create_game_ui()
        menu.update_sel_text()
    if inventory.inventory_ui is not None:
        inventory.inventory_ui.refresh_language()
    open()
    _player_was_enabled = was_enabled


def toggle_music():
    from systems import music
    music.enabled = not music.enabled
    if not music.enabled:
        music.stop()
    music_button.text = loc.t('music_on' if music.enabled else 'music_off')
    save()


def toggle_sound():
    from systems import sounds
    sounds.enabled = not sounds.enabled
    if sounds.enabled:
        sounds.start()
        sounds.play('ui/confirm')
    else:
        sounds.reset()
    sound_button.text = loc.t('sound_on' if sounds.enabled else 'sound_off')
    save()


def toggle_monsters():
    from systems import commands
    commands.set_rule('domobspawning', not commands.rules['domobspawning'])
    monster_button.text = loc.t('monsters_on' if commands.rules['domobspawning'] else 'monsters_off')


def open_wardrobe():
    global wardrobe
    from ui.wardrobe import Wardrobe
    if wardrobe is None:
        wardrobe = Wardrobe(on_close=close_wardrobe)


def close_wardrobe():
    global wardrobe
    if wardrobe is not None:
        destroy(wardrobe)
        wardrobe = None


def close():
    global overlay, label
    if overlay is None:
        return
    close_wardrobe()
    destroy(overlay)
    overlay = label = None
    import player.player_controller as pc
    import world.world as w
    if w.current_mode == 'game' and _player_was_enabled:
        pc.player.enabled = True
        mouse.locked = True
