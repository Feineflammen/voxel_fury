"""Persistent drivable vehicles, powered tools and staged, inertial rockets."""
from dataclasses import dataclass, field
import math
from ursina import Vec3, Entity, color, camera, held_keys
from blocks.block_definitions import (VEHICLE_ITEM_IDS, ITEM_FUEL_ID, ITEM_ROCKET_FUEL_ID, ITEM_FISH_ID,
    ITEM_SULFUR_ID, block_is_solid, base_content, block_boxes, WALK_SPEED)

# speed, footprint half-width, half-length, fuel capacity, fuel/second
SPECS = {
    'car': (22, .8, 1.5, 60, .10), 'truck': (16, 1.1, 2.5, 140, .20),
    'excavator': (6, 1.2, 1.7, 100, .18), 'airplane': (65, 1., 2.2, 180, .35),
    'tank': (13, 1.25, 2., 180, .30), 'helicopter': (32, .8, 1.8, 140, .40),
    'rover': (12, .9, 1.3, 300, .8), 'rocket': (500, 1.3, 1.3, 1000, 0),
    'tractor': (9, .9, 1.4, 80, .12), 'bus': (17, 1.1, 3., 160, .22),
    'bulldozer': (5, 1.3, 1.8, 140, .22),
    'rockcrawler': (11, 1.4, 1.85, 120, .19),
    'jet': (180, 1., 3.1, 400, 1.1),
    'dragster': (92, 1., 2.65, 72, .38), 'supercar': (77, 1., 1.95, 78, .30),
}
RACE_CARS = ('car', 'dragster', 'supercar')
RACE_TUNING = {'dragster': (32., .20, 33.), 'supercar': (23., .23, 55.)}
FIXED_WING = ('airplane', 'jet')
AIRCRAFT = (*FIXED_WING, 'helicopter', 'rocket')
JET_AFTERBURNER_SPEED = 300.
vehicles = []
riding = None
_hud = None
target_index = 0
MAX_GROUND_STEP = 1.0
COLLISION_SKIN = .001


@dataclass
class Vehicle:
    kind: str
    position: Vec3
    rotation: Vec3 = field(default_factory=Vec3)
    velocity: Vec3 = field(default_factory=Vec3)
    fuel: float = 0.
    throttle: float = 0.
    engine: bool = False
    stage: int = 0
    sas: bool = True
    angular_velocity: Vec3 = field(default_factory=Vec3)
    ground: float = 0.
    node: object = None
    rotor: object = None
    tool: object = None
    tool_angle: float = 0.
    destination_prompted: bool = False
    lights_on: bool = False
    lamps: list = field(default_factory=list)
    turret: object = None
    tool_cooldown: float = 0.
    afterburner: bool = False
    exhaust: object = None

    @property
    def capacity(self):
        return SPECS[self.kind][3]


def thrust_direction(rotation):
    pitch, yaw, roll = (math.radians(v) for v in rotation)
    # Local +Y is the rocket axis. Yaw rotates pitch/roll steering in space.
    x, y, z = -math.sin(roll)*math.cos(pitch), math.cos(roll)*math.cos(pitch), math.sin(pitch)
    return Vec3(x*math.cos(yaw)+z*math.sin(yaw), y, z*math.cos(yaw)-x*math.sin(yaw)).normalized()


def rocket_step(v, dt, gravity=9.81, radius=6000., atmosphere=True):
    """Semi-implicit two-body flight, fuel mass, atmospheric drag and thrust."""
    center = Vec3(0, v.ground-radius, 0)
    radial = v.position-center
    r = max(radius*.5, radial.length())
    acceleration = -radial.normalized()*(gravity*radius*radius/(r*r))
    dry_mass = 2300. if v.stage < 2 else 1500.
    thrust = 100000. if v.stage < 2 else 65000.
    if v.engine and v.stage and v.fuel > 0:
        burn_rate = thrust*v.throttle/(260.*9.81)
        burn = min(v.fuel, burn_rate*dt)
        if dt > 0:
            acceleration += thrust_direction(v.rotation)*(burn*260.*9.81/(dt*(dry_mass+v.fuel-burn*.5)))
        v.fuel -= burn
    density = math.exp(-max(0., r-radius)/700.) if atmosphere else 0.
    acceleration -= v.velocity*(v.velocity.length()*.000035*density)
    v.velocity += acceleration*dt
    v.position += v.velocity*dt


def orbit(v, gravity=9.81, radius=6000.):
    radial = v.position-Vec3(0, v.ground-radius, 0)
    r = max(1., radial.length())
    mu = gravity*radius*radius
    energy = v.velocity.length_squared()/2-mu/r
    momentum = radial.cross(v.velocity).length_squared()
    eccentricity = math.sqrt(max(0., 1+2*energy*momentum/(mu*mu)))
    periapsis = momentum/(mu*(1+eccentricity))-radius
    apoapsis = math.inf if energy >= 0 else -mu/(2*energy)*(1+eccentricity)-radius
    return r-radius, periapsis, apoapsis


def build(v, paint=None):
    import world.world as w
    v.node = Entity(parent=w.mob_root, position=v.position, rotation=v.rotation)
    v.lamps = []
    if v.kind == 'rockcrawler':
        from systems.rockcrawler import build_crawler
        build_crawler(v)
    else:
        from systems.vehicle_models import build as build_model
        build_model(v, paint=paint)
    update_lamps(v)


def update_lamps(v):
    for lamp in v.lamps:
        lamp.set_shader_input('material_glow', float(v.lights_on))


def afterburner_active(v):
    return v.kind == 'jet' and v.afterburner and v.engine and v.fuel > 0 and v.throttle > .01


def clear():
    global riding
    import world.world as w
    for v in vehicles:
        if v.node is not None:
            w.enqueue_destroy(v.node)
    vehicles.clear()
    riding = None
    if _hud is not None:
        _hud.enabled = False


def launch(iid, pos):
    from systems import gameplay as gp
    import world.world as w
    kind = next((name for name, item in VEHICLE_ITEM_IDS.items() if item == iid), None)
    if kind is None or len(vehicles) >= 64 or not gp.available(iid):
        return False
    v = Vehicle(kind, Vec3(pos)+Vec3(.5, 0, .5))
    if kind in RACE_TUNING:
        import player.player_controller as pc
        if pc.player is not None:
            v.rotation.y = round(pc.player.rotation_y/90)*90
    v.ground = v.position.y
    if not clear_at(v, v.position):
        gp.message('vehicle_no_room')
        return False
    v.fuel = 0. if gp.survival() else v.capacity
    build(v)
    vehicles.append(v)
    gp.consume(iid)
    gp.message('vehicle_placed')
    return True


def footprint(v):
    _, width, length, *_ = SPECS[v.kind]
    return (4.5 if v.kind == 'airplane' else 3.8 if v.kind == 'jet' else width), length


def overlaps_footprint(v, pos, low_x, low_z, high_x, high_z):
    """2-D separating-axis test between the yawed vehicle and a voxel box."""
    width, length = footprint(v)
    angle = math.radians(v.rotation.y)
    c, s = math.cos(angle), math.sin(angle)
    dx, dz = (low_x+high_x)*.5-pos.x, (low_z+high_z)*.5-pos.z
    hx, hz = (high_x-low_x)*.5, (high_z-low_z)*.5
    skin = COLLISION_SKIN
    return (abs(dx) < width*abs(c)+length*abs(s)+hx-skin
            and abs(dz) < width*abs(s)+length*abs(c)+hz-skin
            and abs(dx*c-dz*s) < width+hx*abs(c)+hz*abs(s)-skin
            and abs(dx*s+dz*c) < length+hx*abs(s)+hz*abs(c)-skin)


def solid_boxes(v, pos, bottom, top):
    """Physical bounds shared by ground support and body clearance."""
    import world.world as w
    width, length = footprint(v)
    angle = math.radians(v.rotation.y)
    extent_x = width*abs(math.cos(angle))+length*abs(math.sin(angle))
    extent_z = width*abs(math.sin(angle))+length*abs(math.cos(angle))
    for x in range(math.floor(pos.x-extent_x), math.ceil(pos.x+extent_x)):
        for z in range(math.floor(pos.z-extent_z), math.ceil(pos.z+extent_z)):
            for y in range(math.floor(bottom), math.ceil(top)):
                bid = w.world.get((x, y, z), 0)
                if not block_is_solid(bid):
                    continue
                for lx, ly, lz, hx, hy, hz in block_boxes(bid, (x, y, z), w.world.get):
                    if overlaps_footprint(v, pos, x+lx, z+lz, x+hx, z+hz):
                        yield y+ly, y+hy


def clear_at(v, pos):
    import world.world as w
    width, length = footprint(v)
    angle = math.radians(v.rotation.y)
    ex = width*abs(math.cos(angle))+length*abs(math.sin(angle))
    ez = width*abs(math.sin(angle))+length*abs(math.cos(angle))
    if not (w.world_contains(pos.x-ex, pos.z-ez)
            and w.world_contains(pos.x+ex, pos.z+ez)):
        return False
    if w.streaming_active:
        from world import terrain
        # Unknown terrain is safe only well above its surface. Near the ground
        # wait for real collision data instead of flying through unloaded hills.
        for cx in range(math.floor((pos.x-ex)/16), math.floor((pos.x+ex)/16)+1):
            for cz in range(math.floor((pos.z-ez)/16), math.floor((pos.z+ez)/16)+1):
                if (cx, cz) not in w.generated_chunks:
                    x, z = max(cx*16, min((cx+1)*16-1, math.floor(pos.x))), max(cz*16, min((cz+1)*16-1, math.floor(pos.z)))
                    if pos.y <= terrain.profile(x, z, w.current_seed)[1]+24:
                        return False
    height = 7 if v.kind == 'rocket' else 2.3
    return not any(low < pos.y+height-COLLISION_SKIN and high > pos.y+COLLISION_SKIN
                   for low, high in solid_boxes(v, pos, pos.y, pos.y+height))


def local_floor(v, pos):
    step = 3. if v.kind == 'rockcrawler' else MAX_GROUND_STEP
    floors = (high for low, high in solid_boxes(v, pos, pos.y-step-1,
                                               pos.y+step+COLLISION_SKIN)
              if pos.y-step-COLLISION_SKIN <= high <= pos.y+step+COLLISION_SKIN)
    return max(floors, default=None)


def ground_position(v, candidate):
    floor = local_floor(v, candidate)
    if floor is None:
        return None
    next_pos = Vec3(candidate.x, floor, candidate.z)
    # Check the upward sweep as well as the new footprint, so stepping up
    # cannot pass the back of the vehicle through a low ceiling.
    if floor > v.position.y+COLLISION_SKIN and not clear_at(v, Vec3(v.position.x, floor, v.position.z)):
        return None
    return next_pos if clear_at(v, next_pos) else None


def ground_speed(kind, speed, throttle, dt, thrust, boosted=False, brake=False, power_factor=1.):
    torque, drag, _ = RACE_TUNING.get(kind, (9., .3, 60.))
    speed += (throttle*torque*power_factor*(1.7 if boosted else 1.) if thrust else 0.)*dt
    speed *= math.exp(-dt*(drag if thrust and throttle else 2.5))
    if brake:
        speed *= math.exp(-dt*8)
    limit = SPECS[kind][0]*(1.3 if boosted else 1.)
    return max(-4., min(limit, speed))


def looked_at():
    if not vehicles:
        return None
    from world.voxel_raycast import raycast_blocks, _box_hit
    origin, direction = camera.world_position, Vec3(camera.forward).normalized()
    wall = raycast_blocks(origin, direction, 8)
    nearest = min(8., wall.distance) if wall.hit else 8.
    target = None
    for v in vehicles:
        angle = math.radians(v.rotation.y)
        c, s = math.cos(angle), math.sin(angle)
        delta = origin-v.position
        local_origin = Vec3(delta.x*c-delta.z*s, delta.y, delta.x*s+delta.z*c)
        local_ray = Vec3(direction.x*c-direction.z*s, direction.y, direction.x*s+direction.z*c)
        width, length = footprint(v)
        height = 7 if v.kind == 'rocket' else 2.3
        hit = _box_hit(local_origin, local_ray, (0, 0, 0), 1,
                       (-width, 0, -length, width, height, length))
        if hit is not None and hit[0] < nearest:
            nearest, target = hit[0], v
    return target


def reclaim():
    """Recover an unoccupied vehicle as one inventory item by left-clicking it."""
    if riding is not None:
        return False
    v = looked_at()
    if v is None:
        return False
    from systems import gameplay as gp
    import world.world as w
    vehicles.remove(v)
    if v.node is not None:
        v.node.enabled = False
        w.enqueue_destroy(v.node)
    gp.add(VEHICLE_ITEM_IDS[v.kind])
    return True


def refuel(v):
    from systems import gameplay as gp
    if v.kind == 'rover':
        gp.message('rover_charge')
        return
    iid = ITEM_ROCKET_FUEL_ID if v.kind == 'rocket' else ITEM_FUEL_ID
    amount = 100. if v.kind == 'rocket' else 20.
    if v.fuel < v.capacity and gp.available(iid) and gp.consume(iid):
        v.fuel = min(v.capacity, v.fuel+amount)
        gp.message('vehicle_refueled', fuel=round(v.fuel))
    else:
        gp.message('vehicle_needs_fuel')


def interact():
    global riding
    import player.player_controller as pc
    from systems import boats, gameplay as gp
    if riding is not None:
        return True
    v = looked_at()
    if v is None:
        return False
    if held_keys['left shift'] or held_keys['right shift']:
        refuel(v)
    else:
        boats.dismount()
        riding = v
        if v.kind in (*FIXED_WING, 'helicopter'):
            v.engine = True
            v.throttle = max(.25, v.throttle)
        pc.player.vertical_velocity = 0.
        gp.message('vehicle_boarded', name_id=VEHICLE_ITEM_IDS[v.kind])
    return True


def dismount():
    global riding
    import player.player_controller as pc
    from systems import gameplay as gp
    if riding is None:
        return False
    v = riding
    point = exit_position(v, pc.player)
    if point is None:
        gp.message('vehicle_exit_blocked')
        return False
    pc.player.position = point
    pc.player.vertical_velocity = 0.
    pc.player.fall_peak_y = point.y
    pc.player.air_time = 0.
    pc.player.grounded = pc.player.collides_at(point.x, point.y-.05, point.z)
    from world import planets
    pc.player.gravity = planets.physics()[0]/9.81
    pc.player.speed = WALK_SPEED
    v.engine = False
    v.throttle = 0.
    v.afterburner = False
    if v.kind not in AIRCRAFT:
        v.velocity = Vec3(0)
    riding = None
    if _hud is not None:
        _hud.enabled = False
    if pc.view_rig is not None:
        pc.view_rig.update()
    return True


def exit_position(v, player):
    """Find supported headroom outside the whole vehicle, relative to its yaw."""
    import world.world as w
    radius = player.footprint_radius
    width, length = footprint(v)
    angle = math.radians(v.rotation.y)
    c, s = math.cos(angle), math.sin(angle)
    for extra in (0., .75, 1.5):
        side, end = width+radius+.35+extra, length+radius+.35+extra
        for dx, dz in ((-side, 0), (side, 0), (0, -end), (0, end),
                       (-side, -end), (side, -end), (-side, end), (side, end)):
            x, z = v.position.x+dx*c+dz*s, v.position.z-dx*s+dz*c
            if not w.world_contains(x, z, radius):
                continue
            floors = set()
            for bx in range(math.floor(x-radius), math.floor(x+radius)+1):
                for bz in range(math.floor(z-radius), math.floor(z+radius)+1):
                    if w.streaming_active:
                        w.ensure_chunk_data(bx//16, bz//16)
                    for by in range(math.floor(v.position.y)-4, math.floor(v.position.y)+3):
                        bid = w.world.get((bx, by, bz), 0)
                        if not block_is_solid(bid):
                            continue
                        for lx, ly, lz, hx, hy, hz in block_boxes(bid, (bx, by, bz), w.world.get):
                            if (bx+lx < x+radius and bx+hx > x-radius
                                    and bz+lz < z+radius and bz+hz > z-radius):
                                floors.add(by+hy)
            for y in sorted(floors, key=lambda h: (abs(h-v.position.y), -h)):
                if not v.position.y-3 <= y <= v.position.y+2:
                    continue
                if player.collides_at(x, y, z):
                    continue
                if any(other is not v and abs(other.position.y-y) < 3 and
                       overlaps_footprint(other, other.position, x-radius, z-radius, x+radius, z+radius)
                       for other in vehicles):
                    continue
                return Vec3(x, y, z)
            if v.kind in AIRCRAFT and not player.collides_at(x, v.position.y, z):
                if not any(other is not v and abs(other.position.y-v.position.y) < 7 and
                           overlaps_footprint(other, other.position, x-radius, z-radius, x+radius, z+radius)
                           for other in vehicles):
                    return Vec3(x, v.position.y, z)
    return None


def tank_creatures():
    from entities import sheep, hostiles, aliens, aquatic
    return ([(g, 'alien') for g in aliens.aliens]
            + [(g, 'hostile') for g in hostiles.hostile_list]
            + [(g, 'sheep') for g in sheep.sheep_list if g not in hostiles.hostile_list]
            + [(g, 'aquatic') for g in aquatic.aquatic_list])


def tank_trace(origin, direction, limit, creatures):
    """Use the same nearest surface for the crosshair and the cannon shot."""
    from entities import aliens
    from world.voxel_raycast import raycast_blocks, _box_hit
    wall = raycast_blocks(origin, direction, limit)
    distance, hit_anything = (wall.distance, True) if wall.hit else (limit, False)
    for creature, kind in creatures:
        p = creature.position
        bounds = (aliens.collision_boxes(creature) if kind == 'alien' else
                  [(p.x-.65, p.y-.2, p.z-.65, p.x+.65, p.y+1.5, p.z+.65)])
        for box in bounds:
            hit = _box_hit(origin, direction, (0, 0, 0), 1, box)
            if hit is not None and 0 <= hit[0] < distance:
                distance, hit_anything = hit[0], True
    return distance, hit_anything


def tank_direction(v):
    origin = v.position+Vec3(0, 1.28, 0)
    forward = Vec3(math.sin(math.radians(v.rotation.y)), 0, math.cos(math.radians(v.rotation.y)))
    if v is riding:
        distance, _ = tank_trace(camera.world_position, camera.forward, 100, tank_creatures())
        target = camera.world_position+camera.forward*distance
        forward = (target-origin).normalized()
        # A chase camera can hit ground between itself and the turret. Such a
        # point is behind the gun and must never turn it back toward the camera.
        view = camera.forward
        if forward.x*view.x+forward.z*view.z <= .01:
            forward = Vec3(view).normalized()
    return origin, forward


def aim_tank(v):
    if v.turret is None:
        return
    _, direction = tank_direction(v)
    v.turret.rotation_y = math.degrees(math.atan2(direction.x, direction.z))-v.rotation.y
    v.tool.rotation_x = -math.degrees(math.atan2(direction.y, math.hypot(direction.x, direction.z)))


def fire_tank(v):
    """Nearest voxel/entity impact, finite ammo and a damaging blast."""
    import world.world as w
    from systems import gameplay as gp
    from entities import sheep, hostiles, aliens, aquatic
    if not gp.consume(ITEM_SULFUR_ID):
        gp.message('tank_needs_ammo')
        return False
    origin, direction = tank_direction(v)
    muzzle = origin+direction*2.6
    # Trace from the breech, too: the barrel cannot fire through a nearby wall.
    creatures = tank_creatures()
    distance, hit_anything = tank_trace(origin, direction, 80, creatures)
    impact = origin+direction*distance
    v.fuel = max(0., v.fuel-1)
    v.tool_cooldown = .8
    from systems import sounds
    sounds.play('vehicle/tank_fire', position=muzzle, radius=100., external=True)
    if v.node is not None:
        from ursina import Mesh, destroy, invoke
        from ursina.shaders import unlit_shader
        trace = Entity(parent=w.mob_root, model=Mesh(vertices=[muzzle, impact], mode='line', thickness=3),
                       color=color.rgb32(255, 203, 91), shader=unlit_shader)
        invoke(destroy, trace, delay=.12)
    if not hit_anything:
        return True
    sounds.play('vehicle/tank_hit', position=impact, radius=100., external=True)
    if v.node is not None:
        sheep.ExplosionEffect(impact)
    # Damage before removing cover; walls shield creatures behind the impact.
    blast_origin = impact-direction*.08
    for creature, kind in creatures:
        center = creature.position+Vec3(0, .65, 0)
        separation = (center-impact).length()
        if separation >= 4:
            continue
        if not hostiles.line_clear(blast_origin, center):
            continue
        amount = 20*(1-separation/4)
        if kind == 'alien':
            aliens.damage(creature, amount)
        elif kind == 'hostile':
            hostiles.damage(creature, amount)
        elif kind == 'sheep':
            sheep.remove_sheep(creature, drop_doner=True)
        else:
            creature.health -= amount
            if creature.health <= 0:
                aquatic.aquatic_list.remove(creature)
                creature.enabled = False
                w.enqueue_destroy(creature)
                gp.add(ITEM_FISH_ID)
    changed = set()
    x, y, z = (math.floor(n) for n in impact)
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            for dz in range(-2, 3):
                pos = (x+dx, y+dy, z+dz)
                if pos[1] <= 0 or dx*dx+dy*dy+dz*dz > 4 or not w.world.get(pos):
                    continue
                w.set_block(*pos, 0, rebuild=False)
                for ox, oz in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
                    changed.add(((pos[0]+ox)//16, (pos[2]+oz)//16))
    for key in changed:
        w.rebuild_chunk(*key)
    return True


def use_tool(v):
    import world.world as w
    from systems import gameplay as gp
    from world.voxel_raycast import raycast_blocks
    if v.kind not in ('tank', 'excavator', 'bulldozer', 'tractor') or v.fuel < 1 or v.tool_cooldown > 0:
        return
    if v.kind == 'tank':
        fire_tank(v)
        return
    forward = Vec3(math.sin(math.radians(v.rotation.y)), 0, math.cos(math.radians(v.rotation.y)))
    hit = raycast_blocks(v.position+Vec3(0, 1.2, 0)+forward*2, forward-Vec3(0, .2, 0), 5)
    if not hit.hit:
        return
    x, y, z = hit.voxel
    radius = 1 if v.kind == 'bulldozer' else 0
    changed = set()
    for dx in range(-radius, radius+1):
        for dy in range(-radius, radius+1):
            for dz in range(-radius, radius+1):
                pos = (x+dx, y+dy, z+dz)
                if pos[1] <= 0:
                    continue
                bid = w.world.get(pos, 0)
                if not bid:
                    continue
                if v.kind == 'tractor':
                    if base_content(bid) not in (8, 9):
                        continue
                    from blocks.block_definitions import B
                    w.set_block(*pos, B('dirt'), rebuild=False)
                else:
                    drop = gp.block_drop(bid)
                    if drop is not None:
                        gp.add(drop)
                    w.set_block(*pos, 0, rebuild=False)
                changed.add((pos[0]//16, pos[2]//16))
                for cx, cz in ((pos[0]-1, pos[2]), (pos[0]+1, pos[2]), (pos[0], pos[2]-1), (pos[0], pos[2]+1)):
                    changed.add((cx//16, cz//16))
    for key in changed:
        w.rebuild_chunk(*key)
    v.fuel -= 1
    v.tool_angle = 25.
    from systems import sounds
    sounds.play({'excavator': 'vehicle/dig', 'bulldozer': 'vehicle/grade', 'tractor': 'vehicle/plow'}[v.kind], external=True)
    if v.kind == 'excavator':
        sounds.play('vehicle/hydraulic', .4, external=True)


def input(key):
    global target_index
    v = riding
    if v is None:
        return False
    if key in ('z', 'left shift', 'right shift'):
        dismount()
    elif key == 'b':
        if not v.engine and v.fuel <= 0:
            from systems import sounds
            sounds.play('vehicle/start_fail')
        v.engine = not v.engine
        if not v.engine:
            v.afterburner = False
    elif key == 'n':
        v.sas = not v.sas
    elif key == 'u':
        use_tool(v)
    elif key == 'left mouse down' and v.kind == 'tank':
        use_tool(v)
    elif key == 'v':
        v.lights_on = not v.lights_on
        update_lamps(v)
    elif key == 'space' and v.kind == 'rocket':
        v.stage = min(2, v.stage+1)
        v.engine = True
        v.throttle = max(v.throttle, .65)
    elif key == 'tab' and v.kind == 'rocket':
        from ui import flight_menu
        flight_menu.open()
    elif key == 'j' and v.kind == 'jet':
        v.afterburner = not v.afterburner
        from systems import gameplay as gp
        gp.message('afterburner_on' if v.afterburner else 'afterburner_off')
    elif key == 'j' and v.kind == 'rocket':
        from world import planets
        planets.travel(v, tuple(planets.BODIES)[target_index])
    elif key == 'r':
        refuel(v)
    elif key == 'g' and v.kind in RACE_CARS:
        from systems import drag_race
        drag_race.arm(v)
    elif key == 'x':
        v.throttle = 0.
        v.afterburner = False
        v.velocity = Vec3(0)
        v.angular_velocity = Vec3(0)
    else:
        return False
    return True


def update(dt):
    global _hud
    import world.world as w
    import player.player_controller as pc
    from systems import gameplay as gp, power
    from world import planets
    dt = min(.25, max(0., dt))
    for v in vehicles:
        previous_position = Vec3(v.position)
        reloading = v.tool_cooldown > 0
        v.tool_cooldown = max(0., v.tool_cooldown-dt)
        if v is riding and v.kind == 'tank' and reloading and v.tool_cooldown == 0:
            from systems import sounds
            sounds.play('vehicle/tank_reload', .5)
        piloted = v is riding
        if v.kind == 'rover':
            for pos, charge in power.powered.items():
                if charge > 0 and base_content(power.nodes.get(pos)) in (656, 659) and (Vec3(*pos)-v.position).length() < 4:
                    # Energy is allocated by power.update, never created here.
                    v.fuel = min(v.capacity, v.fuel+power.vehicle_charge.pop(id(v), 0.))
        if not piloted and v.velocity.length() < .01 and v.kind not in AIRCRAFT:
            continue
        thrust = v.engine and v.fuel > 0
        if piloted:
            if v.kind in AIRCRAFT:
                old_throttle = v.throttle
                boost = max(held_keys['left alt'], held_keys['right alt'], held_keys['+'], held_keys['='], held_keys['space'])
                lower = max(held_keys['left control'], held_keys['right control'], held_keys['-'])
                if v.kind != 'rocket':
                    boost = max(boost, held_keys['space'])
                v.throttle = max(0., min(1., v.throttle+(boost-lower)*dt*.6))
                # Assisted rocket controls: reducing thrust also sheds momentum,
                # so the decrease is immediately perceptible at every altitude.
                if v.kind == 'rocket' and v.throttle < old_throttle:
                    v.velocity *= v.throttle/max(old_throttle, .001)
                if held_keys['x']:
                    v.throttle = 0.
                    v.velocity *= math.exp(-dt*16)
            else:
                v.throttle = held_keys['w']-held_keys['s']
                signed_speed = v.velocity.dot(Vec3(math.sin(math.radians(v.rotation.y)), 0, math.cos(math.radians(v.rotation.y))))
                direction = -1 if signed_speed < -.05 or (abs(signed_speed) <= .05 and v.throttle < 0) else 1
                steering = RACE_TUNING[v.kind][2]/(1+abs(signed_speed)/26) if v.kind in RACE_TUNING else 60
                v.rotation.y += (held_keys['d']-held_keys['a'])*direction*steering*dt*min(1., v.velocity.length()/2+.15)
        forward = Vec3(math.sin(math.radians(v.rotation.y)), 0, math.cos(math.radians(v.rotation.y)))
        if v.kind == 'rocket':
            controls = Vec3(held_keys['w']-held_keys['s'], held_keys['d']-held_keys['a'], held_keys['q']-held_keys['e']) if piloted else Vec3(0)
            v.angular_velocity += controls*35*dt
            if v.sas:
                v.angular_velocity *= math.exp(-4*dt)
            v.rotation += v.angular_velocity*dt
            gravity, radius = planets.physics()
            for _ in range(max(1, math.ceil(dt/.016))):
                rocket_step(v, dt/max(1, math.ceil(dt/.016)), gravity, radius, planets.BODIES[planets.active()][4])
        elif v.kind in (*FIXED_WING, 'helicopter'):
            if piloted:
                v.rotation.y += (held_keys['d']-held_keys['a'])*45*dt
            if v.kind == 'helicopter':
                lift = v.throttle*16 if thrust and planets.BODIES[planets.active()][4] else 0
                vertical = held_keys['space']-held_keys['left control'] if piloted else 0
                acceleration = forward*((held_keys['w']-held_keys['s'])*8 if piloted and thrust else 0)+Vec3(0, lift-planets.physics()[0]+(vertical*6 if thrust else 0), 0)-v.velocity*.3
            else:
                if piloted:
                    v.rotation.x = max(-45, min(45, v.rotation.x+(held_keys['s']-held_keys['w'])*35*dt))
                speed = max(0., v.velocity.dot(forward))
                drag = .08+speed*(.0025 if v.kind == 'jet' else .002)
                maximum = JET_AFTERBURNER_SPEED if afterburner_active(v) else SPECS[v.kind][0]
                engine_force = maximum*(.08+maximum*.0025) if v.kind == 'jet' else 15.
                acceleration = forward*(v.throttle*engine_force if thrust else 0)-v.velocity*drag
                lift = min(19., speed*speed*.018) if planets.BODIES[planets.active()][4] else 0.
                acceleration += Vec3(0, lift-planets.physics()[0]-math.sin(math.radians(v.rotation.x))*speed*.4, 0)
            v.velocity += acceleration*dt
            v.position += v.velocity*dt
        else:
            boosted = piloted and held_keys['space']
            speed = ground_speed(v.kind, v.velocity.dot(forward), v.throttle, dt, thrust,
                                 boosted, piloted and held_keys['x'])
            steps = max(1, math.ceil(abs(speed*dt)/.25))
            for _ in range(steps):
                next_pos = v.position+forward*speed*dt/steps
                next_pos = ground_position(v, next_pos)
                if next_pos is None:
                    if abs(speed) > 2:
                        from systems import sounds
                        sounds.play('vehicle/collision', position=v.position, external=True, cooldown=.5)
                    speed = 0.
                    break
                v.position = next_pos
            v.velocity = forward*speed
        if v.kind in AIRCRAFT:
            # Sweep each flight displacement; fast craft cannot tunnel through walls.
            previous = previous_position
            if v.velocity.y < 0:
                surface = ground_position(v, Vec3(v.position.x, previous.y, v.position.z))
                if surface is not None and v.position.y < surface.y <= previous.y+COLLISION_SKIN:
                    if v.velocity.y < -2:
                        from systems import sounds
                        sounds.play('vehicle/collision', .6, position=v.position, external=True, cooldown=.5)
                    v.position.y = surface.y
                    v.velocity.y = 0
            delta = v.position-previous
            count = max(1, math.ceil(delta.length()/.4))
            # Streaming columns bound all loaded solid blocks. In empty upper
            # air, avoid hundreds of repeated hull/voxel sweeps per frame.
            width, length = footprint(v)
            extent = math.hypot(width, length)
            low_x, high_x = min(previous.x, v.position.x)-extent, max(previous.x, v.position.x)+extent
            low_z, high_z = min(previous.z, v.position.z)-extent, max(previous.z, v.position.z)+extent
            empty = (w.streaming_active and w.world_contains(low_x, low_z)
                     and w.world_contains(high_x, high_z)
                     and all(w.solid_column_tops.get((x, z), -65)+1 < min(previous.y, v.position.y)
                             for x in range(math.floor(low_x), math.ceil(high_x)+1)
                             for z in range(math.floor(low_z), math.ceil(high_z)+1)))
            if empty:
                from world import terrain
                empty = all((cx, cz) in w.generated_chunks or
                            terrain.profile(cx*16+8, cz*16+8, w.current_seed)[1]+24 < min(previous.y, v.position.y)
                            for cx in range(math.floor(low_x/16), math.floor(high_x/16)+1)
                            for cz in range(math.floor(low_z/16), math.floor(high_z/16)+1))
            for i in (() if empty else range(1, count+1)):
                pos = previous+delta*(i/count)
                if not clear_at(v, pos):
                    # Gravity must not cancel runway acceleration. Slide along
                    # supported ground while rejecting walls with the full hull.
                    surface = ground_position(v, Vec3(pos.x, previous.y, pos.z)) if delta.y <= 0 else None
                    if surface is not None:
                        previous = surface
                        v.position = surface
                        v.velocity.y = 0
                        break
                    impact = v.velocity.length()
                    if impact > 2:
                        from systems import sounds
                        sounds.play('vehicle/collision', position=v.position, external=True, cooldown=.5)
                    v.position = previous+delta*((i-1)/count)
                    v.velocity = Vec3(0)
                    if impact > 10 and piloted:
                        gp.damage((impact-10)*.6, 'vehicle_crash')
                    break
        if thrust and v.kind != 'rocket':
            burn = SPECS[v.kind][4]*(3. if afterburner_active(v) else 1.)
            v.fuel = max(0., v.fuel-burn*max(.15, abs(v.throttle))*dt)
        if not v.engine or v.fuel <= 0:
            v.afterburner = False
        if v.node is not None:
            v.node.position, v.node.rotation = v.position, v.rotation
            if v.kind == 'rockcrawler':
                from systems.rockcrawler import update_pose
                update_pose(v, dt)
            if v.rotor is not None and thrust:
                if v.kind == 'helicopter':
                    v.rotor.rotation_y += 1300*dt
                else:
                    v.rotor.rotation_z += 1300*dt
            if v.tool is not None:
                v.tool_angle *= math.exp(-dt*3)
                if v.kind != 'tank':
                    v.tool.rotation_x = v.tool_angle
            if v.kind == 'tank' and piloted:
                aim_tank(v)
            if v.exhaust is not None:
                v.exhaust.enabled = afterburner_active(v)
        if piloted:
            pc.player.position = v.position+Vec3(0, 2 if v.kind == 'rocket' else .8, 0)
            pc.player.vertical_velocity = 0.
            pc.player.fall_peak_y = pc.player.y
            if v.kind == 'rocket':
                altitude = orbit(v, *planets.physics())[0]
                if altitude < 9900:
                    v.destination_prompted = False
                elif altitude >= 10000 and not v.destination_prompted:
                    v.destination_prompted = True
                    from ui import flight_menu
                    flight_menu.open()
    if riding is not None and _hud is None and w.mob_root is not None:
        from ui.vehicle_hud import VehicleHUD
        _hud = VehicleHUD()
    if _hud is not None:
        _hud.enabled = riding is not None
        if riding is not None:
            _hud.refresh(riding)


def snapshot():
    return [dict(kind=v.kind, pos=list(v.position), rotation=list(v.rotation), velocity=list(v.velocity),
                 fuel=v.fuel, throttle=v.throttle, engine=v.engine, stage=v.stage, sas=v.sas, ground=v.ground,
                 lights_on=v.lights_on, afterburner=v.afterburner)
            for v in vehicles]


def restore(data):
    clear()
    import world.world as w
    for entry in (data if isinstance(data, list) else [])[:64]:
        try:
            kind = entry['kind']
            if kind not in SPECS:
                continue
            vectors = [tuple(float(n) for n in entry.get(key, (0, 0, 0))) for key in ('pos', 'rotation', 'velocity')]
            numbers = [float(entry.get(key, 0)) for key in ('fuel', 'throttle', 'ground')]
            if any(len(v) != 3 for v in vectors) or not all(math.isfinite(n) for vector in vectors for n in vector) or not all(math.isfinite(n) for n in numbers):
                continue
            if not w.world_contains(vectors[0][0], vectors[0][2], 4):
                continue
            if not -32 <= vectors[0][1] <= 50000:
                continue
            v = Vehicle(kind, Vec3(*vectors[0]), Vec3(*(n % 360 for n in vectors[1])), Vec3(*(max(-1000., min(1000., n)) for n in vectors[2])),
                        max(0., min(SPECS[kind][3], numbers[0])))
            if kind in FIXED_WING:
                # Flight controls use signed pitch; 342 degrees is visually
                # -18, but would otherwise clamp to +45 on the next update.
                v.rotation.x = (v.rotation.x+180) % 360-180
            v.throttle, v.ground = max(0., min(1., numbers[1])), numbers[2]
            v.stage = max(0, min(2, int(entry.get('stage', 0))))
            v.sas = entry.get('sas', True) is True
            v.engine = entry.get('engine', False) is True
            v.lights_on = entry.get('lights_on', False) is True
            v.afterburner = kind == 'jet' and entry.get('afterburner', False) is True
            # Restored craft stay parked until boarded; preserve velocity for rockets.
            if v.kind not in AIRCRAFT:
                v.velocity = Vec3(0)
            build(v)
            vehicles.append(v)
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
