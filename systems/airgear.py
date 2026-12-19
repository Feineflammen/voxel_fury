"""Reusable parachute and steerable wingsuit, with swept player movement."""
import math
from ursina import Entity, Mesh, Vec3, color, camera, Text
from blocks.block_definitions import ITEM_PARACHUTE_ID, ITEM_SKYDIVE_SUIT_ID, ITEM_SPACE_SUIT_ID

deployed = False
suit = False
space_suit = False
gliding = False
bank = 0.
_velocity = Vec3(0)
_canopy = None
_label = None


def reset():
    global deployed, suit, space_suit, gliding, bank, _velocity
    deployed = suit = space_suit = gliding = False
    bank = 0.
    _velocity = Vec3(0)
    for visual in (_canopy, _label):
        if visual is not None:
            visual.enabled = False


def use(iid):
    global suit, space_suit
    from systems import gameplay as gp, vehicles, boats
    if vehicles.riding is not None or boats.riding is not None or not gp.available(iid):
        return False
    if iid == ITEM_SKYDIVE_SUIT_ID:
        suit = not suit
        stop_gliding()
        if suit:
            space_suit = False
        gp.message('suit_on' if suit else 'suit_off')
        return True
    if iid == ITEM_SPACE_SUIT_ID:
        space_suit = not space_suit
        if space_suit:
            suit = False
            stop_gliding()
        gp.message('space_suit_on' if space_suit else 'space_suit_off')
        return True
    if iid == ITEM_PARACHUTE_ID:
        return toggle_parachute()
    return False


def toggle_parachute():
    global deployed
    from systems import gameplay as gp, vehicles, boats
    import player.player_controller as pc
    if (pc.player is None or vehicles.riding is not None or boats.riding is not None
            or not gp.available(ITEM_PARACHUTE_ID)):
        return False
    if getattr(pc.player, 'grounded', True):
        gp.message('parachute_help')
        return False
    deployed = not deployed
    gp.message('parachute_open' if deployed else 'parachute_closed')
    return True


def space_protected():
    from systems import gameplay as gp
    return space_suit and gp.available(ITEM_SPACE_SUIT_ID)


def stop_gliding():
    global gliding, bank, _velocity
    gliding, bank, _velocity = False, 0., Vec3(0)


def steer_velocity(velocity, pitch, yaw, dt):
    """Aerodynamic turning redirects momentum; drag only removes energy.

    Gravity is integrated by the player before this step. There is no minimum
    airspeed or thrust: a pull-up spends speed against gravity and then stalls.
    """
    speed = velocity.length()
    if speed < .001:
        return Vec3(velocity)
    pitch, yaw = math.radians(pitch), math.radians(yaw)
    target = Vec3(math.sin(yaw)*math.cos(pitch), -math.sin(pitch), math.cos(yaw)*math.cos(pitch))
    direction = velocity/speed
    angle = math.acos(max(-1., min(1., direction.dot(target))))
    authority = max(0., min(1., (speed-7.)/15.))
    turn = min(angle, 1.8*authority*dt)
    # Spherical rotation also handles looking directly back into the airflow.
    tangent = target-direction*direction.dot(target)
    if tangent.length() < .0001:
        tangent = direction.cross(Vec3(1, 0, 0))
        if tangent.length() < .0001:
            tangent = direction.cross(Vec3(0, 1, 0))
    direction = direction*math.cos(turn)+tangent.normalized()*math.sin(turn)
    drag = .035+speed*.0015+angle*.025
    return direction*(speed*math.exp(-drag*dt))


def apply_flight(player, dt):
    global deployed, suit, space_suit, gliding, bank, _velocity
    from systems import gameplay as gp
    import player.player_controller as pc
    if not gp.available(ITEM_PARACHUTE_ID):
        deployed = False
    if not gp.available(ITEM_SKYDIVE_SUIT_ID):
        suit = False
    if not gp.available(ITEM_SPACE_SUIT_ID):
        space_suit = False
    from world import planets
    atmosphere = planets.BODIES[planets.active()][4]
    if pc.player_in_water() or not player.gravity or not atmosphere:
        deployed = False
        stop_gliding()
        return
    if deployed:
        player.vertical_velocity = max(player.vertical_velocity, -5.)
        _velocity *= math.exp(-dt*3)
        gliding = False
        bank *= math.exp(-dt*6)
    elif suit and not getattr(player, 'grounded', False):
        if not gliding:
            # Ordinary jumps never deploy the wing or receive a speed boost.
            drop = getattr(player, 'fall_peak_y', player.y)-player.y
            if player.vertical_velocity > -8 or (drop < 3 and player.vertical_velocity > -16):
                return
            direction = getattr(player, 'direction', Vec3(0))
            _velocity = Vec3(direction.x*player.speed, player.vertical_velocity, direction.z*player.speed)
            gliding = True
        pitch = getattr(player.camera_pivot, 'rotation_x', 0.)
        _velocity.y = player.vertical_velocity
        horizontal = math.hypot(_velocity.x, _velocity.z)
        heading = math.degrees(math.atan2(_velocity.x, _velocity.z))
        yaw_error = (player.rotation_y-heading+180)%360-180
        target_bank = max(-35., min(35., -yaw_error*.65)) if horizontal > 5 else 0.
        bank += (target_bank-bank)*(1-math.exp(-dt*5))
        _velocity = steer_velocity(_velocity, pitch, player.rotation_y, dt)
        player.vertical_velocity = _velocity.y
        for axis in ('x', 'z'):
            if not player._move_axis(axis, getattr(_velocity, axis)*dt):
                setattr(_velocity, axis, 0.)
    else:
        stop_gliding()


def update_visuals():
    global _canopy, _label
    import player.player_controller as pc
    import world.world as w
    from systems import vehicles, boats
    from ui import localization as loc
    active = w.current_mode == 'game' and pc.player is not None and vehicles.riding is None and boats.riding is None
    if pc.player is None:
        return
    if active and (deployed or suit or space_suit) and _canopy is None:
        from ursina.shaders import unlit_shader
        _canopy = Entity(parent=pc.player, y=0)
        for i in range(9):
            x = (i-4)*.48
            Entity(parent=_canopy, model='cube', position=(x, 3.7-.13*(i-4)**2, 0),
                   scale=(.51, .12, 1.65), color=color.rgb32(*( (242, 130, 50) if i%2 else (240, 236, 208))),
                   shader=unlit_shader)
        for side in (-1, 1):
            for z in (-.7, .7):
                Entity(parent=_canopy, model=Mesh(vertices=[(side*.35, 1.1, z*.4), (side*1.7, 2.8, z)],
                       mode='line', thickness=2), color=color.white, shader=unlit_shader)
        _label = Text(parent=camera.ui, origin=(.5, 0), position=(camera.aspect_ratio/2-.02, -.43),
                      scale=.65, background=True)
    if _canopy is not None:
        _canopy.enabled = active and deployed
        _label.enabled = active and (deployed or suit or space_suit)
        _label.x = camera.aspect_ratio/2-.02
        _label.text = (loc.t('space_suit_on') if space_suit else
                       loc.t('parachute_open' if deployed else 'suit_on')+' | P: '+loc.t('parachute_toggle'))


def snapshot():
    return {'suit': suit, 'deployed': deployed, 'space_suit': space_suit}


def restore(data):
    global suit, deployed, space_suit
    from systems import gameplay as gp
    data = data if isinstance(data, dict) else {}
    suit = data.get('suit') is True and gp.available(ITEM_SKYDIVE_SUIT_ID)
    space_suit = data.get('space_suit') is True and gp.available(ITEM_SPACE_SUIT_ID)
    if space_suit:
        suit = False
    stop_gliding()
    deployed = data.get('deployed') is True and gp.available(ITEM_PARACHUTE_ID)
