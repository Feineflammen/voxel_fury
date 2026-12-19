"""Cancelable, elapsed-time mining, eating and sleep transitions."""
import math
from systems import sounds

EAT_SECONDS = 1.6
SLEEP_SECONDS = 4.5
current = None
_ui = None
_label = None
_bar = None
_fade = None


def busy():
    return current is not None


def sleeping():
    return current is not None and current['kind'] == 'sleep'


def _ensure_ui():
    global _ui, _label, _bar, _fade
    import world.world as w
    if _ui is not None or w.world_root is None:
        return
    from ursina import Entity, Text, camera, color
    from ursina.shaders import unlit_shader
    _ui = Entity(parent=camera.ui, enabled=False)
    _label = Text(parent=_ui, y=-.10, origin=(0, 0), scale=.9)
    Entity(parent=_ui, model='quad', y=-.14, scale=(.28, .012), color=color.black, shader=unlit_shader)
    _bar = Entity(parent=_ui, model='quad', x=-.14, y=-.14, origin_x=-.5,
                  scale=(0, .008), color=color.azure, shader=unlit_shader)
    _fade = Entity(parent=camera.ui, model='quad', scale=(20, 20), z=-10,
                   color=color.rgba32(0, 0, 0, 0), shader=unlit_shader, enabled=False)


def cancel():
    global current
    if sleeping() and current.get('visual'):
        from ursina import camera
        import player.player_controller as pc
        camera.parent = current['camera_parent']
        camera.position = current['camera_position']
        camera.rotation = current['camera_rotation']
        pc.player.enabled = current['player_enabled']
        pc.player.gravity = current['gravity']
    current = None
    if _ui is not None:
        _ui.enabled = _fade.enabled = False
    import player.player_controller as pc
    if pc.hand_lure is not None:
        pc.hand_lure.rotation_z = 0
        pc.hand_lure.position = (.48, -.35, -.2)


def start_mining(pos, place=None, button='left mouse'):
    global current
    import world.world as w
    from systems import tools
    pos = tuple(map(int, pos))
    bid = w.world.get(pos, 0)
    if busy() or not bid:
        return False
    if not tools.can_mine(bid, w.selected_block):
        import player.player_controller as pc
        pc.mine_block(pos)  # Show the existing requirement hint.
        return False
    sounds.block('hit', bid, pos)
    current = dict(kind='mine', elapsed=0., duration=tools.mining_seconds(bid, w.selected_block),
                   pos=pos, bid=bid, tool=w.selected_block, place=place, button=button)
    return True


def start_eating(iid):
    global current
    import systems.gameplay as gp
    if busy() or not gp.available(iid):
        return False
    sounds.play('player/eat', .65)
    current = dict(kind='eat', elapsed=0., duration=EAT_SECONDS, tool=iid, button='right mouse')
    return True


def start_sleep(base):
    global current
    if busy():
        return False
    from ursina import Vec3, camera, scene
    import player.player_controller as pc
    import world.world as w
    sounds.play('bed/sleep')
    if w.world_root is None:
        current = dict(kind='sleep', elapsed=0., duration=SLEEP_SECONDS, base=base, woke=False, visual=False)
        return True
    current = dict(kind='sleep', elapsed=0., duration=SLEEP_SECONDS, base=base, woke=False,
                   visual=True,
                   camera_parent=camera.parent, camera_position=Vec3(camera.position),
                   camera_rotation=Vec3(camera.rotation), player_enabled=pc.player.enabled,
                   gravity=pc.player.gravity, start_position=Vec3(camera.world_position),
                   start_rotation=Vec3(camera.world_rotation))
    # Detach before disabling the player so the lying-down view stays visible.
    camera.world_parent = scene
    pc.player.enabled = False
    pc.player.gravity = 0
    return True


def update(dt):
    global current
    if current is None:
        return
    import world.world as w
    import player.player_controller as pc
    import systems.gameplay as gp
    from ursina import Vec3, camera, color, lerp
    from systems import day_night
    from entities import hostiles
    a = current
    if w.current_mode != 'game':
        cancel()
        return
    if a['kind'] != 'sleep':
        from blocks.block_definitions import PICKAXE_TIERS
        needs_item = a['kind'] == 'eat' or a['tool'] in PICKAXE_TIERS
        if w.selected_block != a['tool'] or (needs_item and not gp.available(a['tool'])):
            cancel()
            return
        if a['kind'] == 'mine':
            target, _, _ = pc.get_targeted_voxel()
            from blocks.block_definitions import LIQUID_IDS
            if a['bid'] in LIQUID_IDS:
                target = pc.find_water_along_ray()
            if target is None or tuple(map(int, target)) != a['pos'] or w.world.get(a['pos']) != a['bid']:
                cancel()
                return
    previous = a['elapsed']
    a['elapsed'] += max(0, dt)
    if a['kind'] == 'mine' and int(previous/.32) != int(a['elapsed']/.32):
        sounds.block('hit', a['bid'], a['pos'])
    progress = min(1, a['elapsed'] / a['duration'])
    _ensure_ui()
    if _ui is not None:
        import ui.localization as loc
        _ui.enabled = a['kind'] != 'sleep'
        _label.text = loc.t('action_' + a['kind'])
        _bar.scale_x = .28 * progress
    if a['kind'] == 'sleep':
        base = a['base']
        from blocks.block_definitions import BED_IDS
        if w.world.get(tuple(base)) not in BED_IDS:
            cancel()
            return
        t = min(1, a['elapsed'] / 1.2)
        t = t * t * (3 - 2 * t)
        if a.get('visual'):
            from systems import facing
            turn = facing.get(base)
            x, z = facing.point(.5, 1.65, turn)
            camera.world_position = lerp(a['start_position'], Vec3(base[0]+x, base[1]+.62, base[2]+z), t)
            camera.world_rotation = lerp(a['start_rotation'], Vec3(-65, 180+90*turn, 12), t)
        darkness = min(1, a['elapsed'] / 1.7) if a['elapsed'] < 3 else max(0, (SLEEP_SECONDS-a['elapsed']) / 1.5)
        if _fade is not None:
            _fade.enabled = True
            _fade.color = color.rgba32(0, 0, 0, int(255 * darkness))
        if a['elapsed'] >= 2 and not a['woke']:
            day_night.skip_night()
            hostiles.clear()
            a['woke'] = True
        if progress >= 1:
            cancel()
            gp.message('slept')
        return
    if pc.hand_lure is not None:
        pc.hand_lure.rotation_z = math.sin(progress * math.tau * 3) * 16
        if a['kind'] == 'eat':
            pc.hand_lure.position = (.22, -.19 + math.sin(progress * math.pi * 6) * .025, -.2)
    if progress >= 1:
        cancel()
        if a['kind'] == 'eat':
            pc.finish_eating(a['tool'])
        elif a['place'] is None:
            pc.mine_block(a['pos'])
        else:
            pc.mine_area(a['pos'], a['place'], a['tool'])
        import ui.menu as menu
        menu.update_sel_text()


def release(button):
    if current is not None and current.get('button') == button:
        cancel()
