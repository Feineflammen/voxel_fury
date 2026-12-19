"""Four-line editor for a wooden sign."""
from ursina import Entity, Text, Button, camera, color, destroy, mouse
from systems import signs
from ui import localization as loc

overlay = None
position = None
fields = []
_was_enabled = False


def open(pos):
    global overlay, position, _was_enabled
    import player.player_controller as pc
    from systems import actions
    from ui.menu import ScrollingInputField
    from ui.materials import skin
    if overlay is not None:
        return
    actions.cancel()
    position = tuple(pos)
    _was_enabled = pc.player.enabled
    pc.player.enabled = False
    pc.highlight.visible = False
    mouse.locked = False
    overlay = Entity(parent=camera.ui, z=-4)
    Button(parent=overlay, scale=(4, 2), color=color.rgba32(5, 9, 15, 190), z=.2,
           highlight_color=color.rgba32(5, 9, 15, 190))
    Entity(parent=overlay, model='quad', scale=(.86, .65), color=color.rgb32(145, 104, 57), z=.1)
    Text(parent=overlay, text=loc.t('sign_edit'), y=.25, origin=(0, 0), scale=1.35)
    Button(parent=overlay, text=loc.t('sign_save'), position=(-.19, -.235), scale=(.32, .06), on_click=save)
    Button(parent=overlay, text=loc.t('close'), position=(.19, -.235), scale=(.32, .06), on_click=close)
    skin(overlay)
    for index, line in enumerate(signs.lines_at(position)):
        fields.append(ScrollingInputField(parent=overlay, default_value=line,
                      visible_characters=signs.LINE_LENGTH, character_limit=signs.LINE_LENGTH,
                      position=(0, .13-index*.083), scale=(.73, .065), active=False))
    for index, field in enumerate(fields):
        field.next_field = fields[(index+1) % len(fields)]
    fields[0].active = True


def save():
    if overlay is not None:
        signs.set_lines(position, [field.text for field in fields])
        close()


def close():
    global overlay, position
    if overlay is None:
        return
    import player.player_controller as pc
    for field in fields:
        field.active = False
    fields.clear()
    destroy(overlay)
    overlay = position = None
    if pc.player is not None:
        pc.player.enabled = _was_enabled
    mouse.locked = _was_enabled


def input(key):
    if key == 'escape':
        close()
    elif key == 'enter':
        save()
