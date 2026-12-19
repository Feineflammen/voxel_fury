"""A short translucent red pulse, triggered only by real health loss."""
from ursina import Entity, camera, color
overlay = None


def update(dt):
    global overlay
    from systems import gameplay as gp
    import world.world as w
    gp.damage_flash = max(0., gp.damage_flash-max(0., dt))
    active = w.current_mode == 'game' and gp.damage_flash > 0
    if active and overlay is None:
        overlay = Entity(parent=camera.ui, model='quad', scale=(4, 2), z=-20,
                         color=color.rgba32(225, 15, 20, 0), collider=None)
    if overlay is not None:
        overlay.enabled = active
        overlay.color = color.rgba32(225, 15, 20, round(90*gp.damage_flash/.28))
