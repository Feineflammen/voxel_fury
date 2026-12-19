"""Floating, steerable boats with safe boarding, collision and saved positions."""
import math
from ursina import Entity, Vec3, color, camera, held_keys
from blocks.block_definitions import WATER_ID, ITEM_BOAT_ID, ITEM_SUBMARINE_ID, block_is_solid
from blocks.world_shader import world_shader
from systems.vehicle_textures import vehicle_material

boats = []
riding = None


def clear():
    global riding
    import world.world as w
    for boat in boats:
        w.enqueue_destroy(boat)
    boats.clear()
    riding = None


def water_surface(x, z, around_y):
    from systems.water import liquid_at
    bx, bz = math.floor(x), math.floor(z)
    for y in range(math.floor(around_y)+3, max(-1, math.floor(around_y)-5), -1):
        if liquid_at((bx, y, bz)) == WATER_ID and liquid_at((bx, y+1, bz)) != WATER_ID:
            return y+1.
    return None


def can_float(x, y, z):
    import world.world as w
    if not w.world_contains(x, z, 1.2):
        return False
    for dx in (-.85, 0, .85):
        for dz in (-.85, 0, .85):
            surface = water_surface(x+dx, z+dz, y)
            if surface is None or abs(surface-y) > .6:
                return False
            if any(block_is_solid(w.world.get((math.floor(x+dx), math.floor(y)+dy, math.floor(z+dz)), 0)) for dy in (0, 1)):
                return False
    return True


class Boat(Entity):
    item_id = ITEM_BOAT_ID
    boarding_height = .32

    def __init__(self, pos, yaw=0):
        import world.world as w
        super().__init__(parent=w.mob_root, position=pos, rotation_y=yaw)
        self.velocity = 0.
        rgb = (161, 109, 55)
        planks = vehicle_material('wood')
        for position, scale in (((0, -.12, 0), (1.7, .18, 2.3)),
                                 ((-.82, .08, 0), (.16, .4, 2.3)), ((.82, .08, 0), (.16, .4, 2.3)),
                                 ((0, .08, -1.08), (1.7, .4, .16)), ((0, .08, 1.08), (1.7, .4, .16)),
                                 ((0, .13, .2), (1.55, .16, .35))):
            Entity(parent=self, model='cube', position=position, scale=scale,
                   color=color.rgb32(*rgb), texture=planks, shader=world_shader)
        self.oars = [Entity(parent=self, model='cube', position=(side, .25, 0),
                           rotation_z=side*20, scale=(1.2, .06, .16),
                           color=color.rgb32(198, 147, 78), texture=planks, shader=world_shader) for side in (-1, 1)]


def can_submerge(x, y, z, yaw):
    """Keep the entire hull clear of terrain and its lower half in water."""
    import world.world as w
    from systems.water import liquid_at
    angle = math.radians(yaw)
    span_x = .8*abs(math.cos(angle)) + 1.45*abs(math.sin(angle))
    span_z = .8*abs(math.sin(angle)) + 1.45*abs(math.cos(angle))
    if not w.world_contains(x, z, max(span_x, span_z)):
        return False
    bottom = math.floor(y-.6)
    for bx in range(math.floor(x-span_x), math.floor(x+span_x)+1):
        for bz in range(math.floor(z-span_z), math.floor(z+span_z)+1):
            if liquid_at((bx, bottom, bz)) != WATER_ID:
                return False
            for by in range(bottom, math.floor(y+1.1)+1):
                pos = (bx, by, bz)
                if block_is_solid(w.world.get(pos, 0)) or liquid_at(pos) not in (None, WATER_ID):
                    return False
    return liquid_at((math.floor(x), math.floor(y), math.floor(z))) == WATER_ID


class Submarine(Entity):
    item_id = ITEM_SUBMARINE_ID
    boarding_height = .18

    def __init__(self, pos, yaw=0):
        import world.world as w
        super().__init__(parent=w.mob_root, position=pos, rotation_y=yaw)
        self.velocity = 0.
        metal = vehicle_material('metal')

        def part(position, scale, rgb, **kwargs):
            return Entity(parent=self, model='cube', position=position, scale=scale,
                          color=color.rgb32(*rgb), texture=metal, shader=world_shader, **kwargs)

        yellow = (215, 164, 47)
        part((0, 0, 0), (1.45, 1.0, 2.15), yellow)
        part((0, 0, 1.16), (1.12, .78, .35), yellow)
        part((0, 0, -1.16), (1.12, .78, .35), yellow)
        part((0, -.49, 0), (1.2, .18, 2.2), (60, 67, 73))
        part((0, .60, -.16), (.68, .37, .88), yellow)
        part((0, .84, -.32), (.18, .18, .18), (62, 72, 81))
        part((0, .88, -.22), (.18, .12, .35), (62, 72, 81))
        for side in (-1, 1):
            for z in (-.58, .12, .78):
                part((side*.731, .07, z), (.045, .34, .36), (43, 62, 73))
                part((side*.76, .07, z), (.025, .24, .26), (101, 193, 221))
            part((side*.46, -.02, 1.34), (.18, .18, .06), (249, 238, 166))
            part((side*.67, -.18, -.95), (.16, .08, .55), (64, 71, 79))
        part((0, -.04, 1.345), (.68, .38, .035), (65, 143, 175))
        self.propeller = Entity(parent=self, position=(0, 0, -1.39))
        for angle in (0, 90):
            Entity(parent=self.propeller, model='cube', scale=(.68, .12, .08),
                   rotation_z=angle, color=color.rgb32(65, 70, 76), shader=world_shader)


def is_submarine(boat):
    return boat is not None and getattr(boat, 'item_id', ITEM_BOAT_ID) == ITEM_SUBMARINE_ID


def launch(pos, item_id=ITEM_BOAT_ID):
    import world.world as w
    import player.player_controller as pc
    from systems import gameplay as gp
    x, z = pos[0]+.5, pos[2]+.5
    submarine = item_id == ITEM_SUBMARINE_ID
    y = pos[1]+.5 if submarine else water_surface(x, z, pos[1])
    yaw = pc.player.rotation_y
    valid = can_submerge(x, y, z, yaw) if submarine else y is not None and can_float(x, y, z)
    if not valid or not gp.available(item_id):
        gp.message('submarine_needs_water' if submarine else 'boat_needs_water')
        return False
    if any((b.position-Vec3(x, y, z)).length() < (3. if submarine or is_submarine(b) else 2.5) for b in boats):
        return False
    boat = (Submarine if submarine else Boat)((x, y, z), yaw)
    boats.append(boat)
    gp.consume(item_id)
    return True


def looked_at():
    if not boats:
        return None
    import player.player_controller as pc
    from world.voxel_raycast import raycast_blocks
    wall = raycast_blocks(camera.world_position, camera.forward, 5)
    for boat in sorted(boats, key=lambda b: (b.position-camera.world_position).length_squared()):
        delta = boat.position+Vec3(0, .15, 0)-camera.world_position
        projection = delta.dot(camera.forward)
        if 0 < projection < 5 and (delta-camera.forward*projection).length() < 1.2:
            if not wall.hit or wall.distance > projection-1:
                return boat
    return None


def interact():
    global riding
    import player.player_controller as pc
    from systems import gameplay as gp
    if riding is not None:
        return True
    boat = looked_at()
    if boat is None:
        return False
    riding = boat
    pc.player.position = boat.position+Vec3(0, boat.boarding_height, 0)
    pc.player.vertical_velocity = 0.
    if is_submarine(boat):
        pc.player.rotation_y = boat.rotation_y
        pc.player.camera_pivot.rotation_x = 0
    gp.message('submarine_controls' if is_submarine(boat) else 'boat_controls')
    return True


def dismount():
    global riding
    import player.player_controller as pc
    if riding is None:
        return False
    boat = riding
    from systems import gameplay as gp
    if is_submarine(boat):
        # A swimmer needs less space above their feet than the old,
        # raised boat exit allowed. Try both sides of the actual hull.
        directions = (boat.right*1.35, -boat.right*1.35, boat.forward*1.95, -boat.forward*1.95)
        exits = [boat.position+offset+Vec3(0, height, 0)
                 for height in (-.65, 0., .65) for offset in directions]
        exits.extend((boat.position+Vec3(0, 1., 0),
                      boat.position+Vec3(0, -.7, 0)))
    else:
        exits = [boat.position+Vec3(dx, .65, dz)
                 for dx, dz in ((2, 0), (-2, 0), (0, -2), (0, 2), (0, 0))]
    for point in exits:
        if not pc.player.collides_at(*point):
            pc.player.position = point
            pc.player.fall_peak_y = point.y
            pc.player.vertical_velocity = 0.
            pc.player.air_time = 0.
            pc.player.grounded = False
            boat.velocity = 0.
            riding = None
            return True
    if is_submarine(boat):
        gp.message('vehicle_exit_blocked')
    return False


def input(key):
    if riding is None:
        return False
    if is_submarine(riding):
        # Support both keyboard layouts and the boarding mouse button.
        if key in ('z', 'y', 'right mouse down'):
            dismount()
            return True
    elif key in ('left shift', 'right shift'):
        dismount()
        return True
    return False


def reclaim():
    from systems import gameplay as gp
    import world.world as w
    boat = looked_at()
    if boat is None or boat is riding:
        return False
    boats.remove(boat)
    w.enqueue_destroy(boat)
    gp.add(boat.item_id)
    return True


def _update_submarine(boat, dt):
    import player.player_controller as pc
    from systems import sounds
    throttle = held_keys['w']-held_keys['s']
    turn = (held_keys['d']-held_keys['a'])*65*dt
    if turn and can_submerge(*boat.position, boat.rotation_y+turn):
        boat.rotation_y += turn
        pc.player.rotation_y += turn
    boat.velocity += throttle*6*dt
    boat.velocity *= math.exp(-dt*(.9 if throttle else 2.4))
    boat.velocity = max(-3., min(6., boat.velocity))
    vertical = held_keys['space']-bool(held_keys['left shift'] or held_keys['right shift'])
    move = boat.forward*boat.velocity*dt
    target = boat.position + move
    if can_submerge(*target, boat.rotation_y):
        boat.position = target
    elif abs(boat.velocity) > .3:
        sounds.play('boat/collision', .65, cooldown=.5)
        boat.velocity = 0.
    target = boat.position + Vec3(0, vertical*3*dt, 0)
    if vertical and can_submerge(*target, boat.rotation_y):
        boat.position = target
    boat.propeller.rotation_z += boat.velocity*dt*130
    pc.player.position = boat.position+Vec3(0, boat.boarding_height, 0)
    pc.player.vertical_velocity = 0.
    pc.player.fall_peak_y = pc.player.y


def update(dt):
    import player.player_controller as pc
    global riding
    for boat in boats:
        if boat is riding:
            dt = min(.05, max(0., dt))
            if is_submarine(boat):
                _update_submarine(boat, dt)
                continue
            throttle = held_keys['w']-held_keys['s']
            boat.rotation_y += (held_keys['d']-held_keys['a'])*75*dt
            boat.velocity += throttle*7*dt
            boat.velocity *= math.exp(-dt*(.8 if throttle else 2))
            boat.velocity = max(-3., min(8., boat.velocity))
            move = boat.forward*boat.velocity*dt
            nx, nz = boat.x+move.x, boat.z+move.z
            surface = water_surface(nx, nz, boat.y)
            if surface is not None and can_float(nx, surface, nz):
                boat.position = (nx, surface, nz)
            else:
                if abs(boat.velocity) > .6:
                    from systems import sounds
                    sounds.play('boat/collision', .65, external=True, cooldown=.5)
                boat.velocity = 0.
                if water_surface(boat.x, boat.z, boat.y) is None:
                    dismount()
            from systems import water
            for oar in boat.oars:
                oar.rotation_y = math.sin(water._flow_clock*5)*25*abs(throttle)
            pc.player.position = boat.position+Vec3(0, .32, 0)
            pc.player.vertical_velocity = 0.
            pc.player.fall_peak_y = pc.player.y


def snapshot():
    return [{'pos': list(b.position), 'yaw': b.rotation_y, 'kind': 'submarine' if is_submarine(b) else 'boat',
             'riding': is_submarine(b) and b is riding}
            for b in boats]


def restore(data, *, restore_rider=False):
    global riding
    clear()
    for entry in data if isinstance(data, list) else []:
        try:
            pos = [float(v) for v in entry['pos']]
            yaw = float(entry.get('yaw', 0))
            if len(pos) == 3 and all(math.isfinite(v) for v in (*pos, yaw)):
                cls = Submarine if entry.get('kind') == 'submarine' else Boat
                boat = cls(pos, yaw)
                boats.append(boat)
                if restore_rider and cls is Submarine and entry.get('riding') is True and can_submerge(*pos, yaw):
                    riding = boat
        except (KeyError, TypeError, ValueError):
            continue
