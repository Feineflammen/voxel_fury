"""Local chat console with command history and isolated game controls."""
from time import perf_counter

panel = None
field = None
output = None
messages = []
history = []
_history_index = 0
_draft = ''
_player_was_enabled = True
_teleport_work = None
TELEPORT_LOAD_BUDGET = .008


def is_open():
    return panel is not None


def open_chat(prefix=''):
    global panel, field, output, _history_index, _player_was_enabled
    from ursina import Entity, Text, color, camera, mouse, invoke
    from ui.menu import ScrollingInputField
    from ui.localization import t
    from systems import actions
    import player.player_controller as pc
    if panel is not None:
        return
    actions.cancel()
    _player_was_enabled = pc.player.enabled
    pc.player.enabled = False
    pc.highlight.visible = False
    mouse.locked = False
    panel = Entity(parent=camera.ui, z=-4)
    width = min(1.65, camera.aspect_ratio-.08)
    left = -width/2+.04
    Entity(parent=panel, model='quad', position=(0, -.16, .1), scale=(width, .59), color=color.rgba32(13, 20, 30, 240))
    Text(parent=panel, text=t('chat_title'), position=(left, .095), scale=1.05)
    output = Text(parent=panel, text=' ', position=(left, .045), origin=(-.5, .5), scale=.85,
                  wordwrap=max(30, round(width*60)), use_tags=False)
    field = ScrollingInputField(parent=panel, visible_characters=max(24, round((width-.10)*56)), character_limit=240,
                                default_value=prefix, scale=(width-.10, .055), position=(0, -.40), active=False)
    Text(parent=panel, text=t('chat_help'), position=(left, -.46), scale=.7, color=color.light_gray)
    _history_index = len(history)
    refresh()
    invoke(_activate, delay=.02)


def _activate():
    if field is not None and _teleport_work is None:
        field.active = True


def refresh():
    if output is not None:
        output.text = '\n'.join(messages[-8:])


def submit():
    global _history_index
    if field is None or _teleport_work is not None:
        return
    from systems import commands
    text = field.text.strip()
    if not text:
        return
    history.append(text)
    del history[:-100]
    _history_index = len(history)
    messages.append('> '+text.replace('<', '').replace('>', ''))
    suggestions = []
    messages.extend(commands.execute(text, suggest=suggestions.append, start_teleport=_start_teleport).splitlines())
    del messages[:-100]
    field.text = suggestions[-1] if suggestions else ''
    refresh()
    from ui import menu
    menu.update_status()


def _start_teleport(work):
    global _teleport_work
    _teleport_work = work
    field.active = False


def update():
    global _teleport_work
    if _teleport_work is None:
        return
    deadline = perf_counter()+TELEPORT_LOAD_BUDGET
    try:
        while perf_counter() < deadline:
            next(_teleport_work)
    except StopIteration as finished:
        _teleport_work = None
        messages[-1] = finished.value
        field.active = True
        refresh()


def input(key):
    global _history_index, _draft
    if panel is None:
        return False
    if key == 'escape':
        close()
    elif _teleport_work is not None:
        return True
    elif key == 'enter':
        submit()
    elif key in ('up arrow', 'down arrow') and history:
        if _history_index == len(history):
            _draft = field.text
        _history_index = max(0, min(len(history), _history_index + (-1 if key == 'up arrow' else 1)))
        field.text = history[_history_index] if _history_index < len(history) else _draft
    return True


def close():
    global panel, field, output, _teleport_work
    if panel is None:
        return
    from ursina import destroy, mouse, held_keys
    import player.player_controller as pc
    import world.world as w
    if _teleport_work is not None:
        from ui.localization import t
        _teleport_work.close()
        _teleport_work = None
        messages[-1] = t('command_teleport_cancelled')
    field.active = False
    destroy(panel)
    panel = field = output = None
    # Typing W/E/Space must never become a movement or action on close.
    for key in ('w', 'a', 's', 'd', 'space', 'left mouse', 'right mouse'):
        held_keys[key] = 0
    pc.player.enabled = _player_was_enabled and w.current_mode == 'game'
    mouse.locked = w.current_mode == 'game'
