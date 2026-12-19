"""Paused destination selection, also reachable with Tab in a rocket."""
from ursina import Entity, Button, Text, Func, camera, color, destroy, mouse
from ui import localization as loc

overlay = None
status = None
_was_enabled = False


def open():
    global overlay, status, _was_enabled
    from systems import vehicles
    from world import planets
    import player.player_controller as pc
    if overlay is not None or vehicles.riding is None:
        return
    _was_enabled = pc.player.enabled
    pc.player.enabled = False
    mouse.locked = False
    overlay = Entity(parent=camera.ui, z=-3)
    Button(parent=overlay, scale=(4, 2), z=1, color=color.rgba32(4, 9, 18, 235))
    Text(parent=overlay, text=loc.t('flight_menu'), origin=(0, 0), y=.32, scale=1.6)
    for i, body in enumerate(planets.BODIES):
        Button(parent=overlay, text=planets.name(body)+(' *' if body == planets.active() else ''),
               scale=(.55, .065), y=.19-i*.085, on_click=Func(select, body))
    status = Text(parent=overlay, text=loc.t('flight_requirement'), origin=(0, 0), y=-.19, scale=.85)
    Button(parent=overlay, text=loc.t('close'), scale=(.3, .05), y=-.29, on_click=close)
    from ui.materials import skin
    skin(overlay)


def select(body):
    from world import planets
    from systems import vehicles
    if body == planets.active():
        return
    vehicles.target_index = tuple(planets.BODIES).index(body)
    if planets.travel(vehicles.riding, body):
        close()
    elif status is not None:
        status.text = loc.t('flight_needs_orbit')


def close():
    global overlay, status
    if overlay is None:
        return
    destroy(overlay)
    overlay = status = None
    import player.player_controller as pc
    pc.player.enabled = _was_enabled
    mouse.locked = bool(_was_enabled)
