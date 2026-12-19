"""Live view and chat history of the effects that were actually started."""
from systems import sounds

enabled = False
_panel = None
_label = None
PAGE_SIZE = 6
LIVE_COUNT = 8


def format_entry(entry):
    loop = ' LOOP' if entry.loop else ''
    return f'#{entry.number}  ID {entry.sound_id}  {entry.key} [{entry.variant + 1}]{loop}'


def command(args):
    from ui.localization import t
    global enabled
    usage = '/debug_g | /debug_g on | /debug_g off | /debug_g list [1..]'
    if not args or args in (['on'], ['off']):
        enabled = not enabled if not args else args == ['on']
        return t('sound_debug_on' if enabled else 'sound_debug_off')
    if args[0] != 'list' or len(args) > 2:
        return usage
    try:
        page = int(args[1]) if len(args) == 2 else 1
    except ValueError:
        return usage
    if page < 1:
        return usage
    entries = list(reversed(sounds.history))
    if not entries:
        return t('sound_debug_empty')
    pages = (len(entries) + PAGE_SIZE - 1) // PAGE_SIZE
    page = min(page, pages)
    start = (page - 1) * PAGE_SIZE
    return '\n'.join([t('sound_debug_page', page=page, pages=pages)]
                     + [format_entry(entry) for entry in entries[start:start + PAGE_SIZE]])


def update(visible):
    global _panel, _label
    if not enabled or not visible:
        if _panel is not None:
            _panel.enabled = False
        return
    from ursina import Entity, Text, camera, color
    from ui.localization import t
    if _panel is None:
        _panel = Entity(parent=camera.ui, y=.27, z=-5)
        Entity(parent=_panel, model='quad', position=(.39, -.115, .01),
               scale=(.78, .23), color=color.rgba32(12, 17, 26, 215))
        _label = Text(parent=_panel, position=(.012, -.012), origin=(-.5, .5),
                      scale=.72, font='VeraMono.ttf', use_tags=False)
    _panel.enabled = True
    _panel.x = -camera.aspect_ratio / 2 + .025
    entries = list(reversed(sounds.history))[:LIVE_COUNT]
    text = '\n'.join([t('sound_debug_title')] + [format_entry(entry) for entry in entries])
    if not entries:
        text += '\n' + t('sound_debug_empty')
    if _label.text != text:
        _label.text = text
