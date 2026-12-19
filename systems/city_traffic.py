"""Local traffic using the roads and stops in a generated city plan."""
import math

from ursina import Entity, Vec3, camera, color

from blocks.block_definitions import block_is_solid
from blocks.world_shader import world_shader
from player.avatar import CharacterAvatar
from world import cities

ACTIVE_RADIUS = 105
STOP_SECONDS = 7.
fleet = []
active_city = None
riding = None
exit_requested = False
_scan_timer = 0.


def detach():
    global riding, exit_requested
    riding = None
    exit_requested = False


def clear():
    global active_city, _scan_timer
    import world.world as w
    detach()
    for vehicle in fleet:
        w.enqueue_destroy(vehicle)
    fleet.clear()
    active_city = None
    _scan_timer = 0.


def route(lane):
    return ((lane, 0), (lane, lane), (-lane, lane),
            (-lane, 0), (-lane, -lane), (lane, -lane))


class TransitVehicle(Entity):
    def __init__(self, city, bus=False, start=0, variant=0):
        import world.world as w
        from entities.villagers import NAMES
        from player import appearance
        super().__init__(parent=w.mob_root)
        self.city, self.bus = city, bus
        self.route = route(cities.BUS_LANE if bus else cities.CAR_LANE)
        self.index = start
        self.leg_distance = 0.
        self.wait = STOP_SECONDS if bus else 0.
        self.speed = 7. if bus else 9.
        self.position, self.rotation_y = self.pose()
        width, length = (2.1, 5.2) if bus else (1.55, 3.2)
        roof_y = 2.5 if bus else 1.65
        body = (31, 150, 164) if bus else ((184, 67, 55), (224, 159, 57))[variant]
        dark = (40, 45, 54)

        def part(pos, scale, rgb):
            return Entity(parent=self, model='cube', position=pos, scale=scale,
                          color=color.rgb32(*rgb), shader=world_shader)

        part((0, .45, 0), (width, .5, length), body)
        cabin_length = length if bus else 1.8
        part((0, roof_y, 0), (width, .14, cabin_length), body)
        for side in (-1, 1):
            for end in (-1, 1):
                part((side*width*.43, .32, end*length*.32), (.30, .60, .63), dark)
                part((side*width*.47, (.68+roof_y)/2, end*cabin_length*.46),
                     (.14, roof_y-.68, .14), body)
            part((side*width*.31, .51, length/2+.015), (.24, .16, .03), (255, 236, 153))
            part((side*width*.31, .51, -length/2-.015), (.24, .16, .03), (228, 70, 61))
        if bus:
            part((-width*.46, 1.58, 0), (.1, .14, length), body)
            part((width*.46, 1.58, -.90), (.1, .14, length-1.8), body)
            for z in (-1.6, -.65):
                part((-.55, .81, z), (.65, .28, .54), dark)
                part((-.55, 1.13, z-.20), (.65, .57, .15), dark)
            self.door = part((width*.49, 1.49, .85), (.12, 1.55, .84), body)
            self.door.enabled = not self.at_stop
        skin = dict(appearance.DEFAULT_APPEARANCE, shirt=(62, 103, 158) if bus else body,
                    skin=((211, 163, 119), (131, 84, 55), (232, 190, 152))[
                        (city.seed+variant+int(bus)) % 3],
                    hair=(61, 43, 34), hair_style='short')
        driver_name = NAMES[(city.x*7+city.z+variant+2*int(bus)) % len(NAMES)]
        self.driver = CharacterAvatar(parent=self, skin=skin, name=driver_name,
                                      position=(-.33, .29, 1.65 if bus else .16),
                                      scale=.82 if bus else .69)
        for leg in self.driver.legs:
            leg.rotation_x = -78
        for arm in self.driver.arms:
            arm.rotation_x = -64
        part((-.33, 1.0 if bus else .91, 2.04 if bus else .55), (.28, .07, .19), dark)

    @property
    def at_stop(self):
        return self.bus and self.wait > 0

    def pose(self, leg_distance=None):
        x, z = self.route[self.index]
        nx, nz = self.route[(self.index+1) % len(self.route)]
        length = abs(nx-x)+abs(nz-z)
        fraction = (self.leg_distance if leg_distance is None else leg_distance)/length
        return (Vec3(self.city.x+x+(nx-x)*fraction+.5, self.city.y+1,
                     self.city.z+z+(nz-z)*fraction+.5),
                math.degrees(math.atan2(nx-x, nz-z)))

    def tick(self, dt, player):
        if self.at_stop:
            self.wait = max(0., self.wait-dt)
            self.door.enabled = not self.at_stop
            return
        x, z = self.route[self.index]
        nx, nz = self.route[(self.index+1) % len(self.route)]
        length = abs(nx-x)+abs(nz-z)
        distance = min(length, self.leg_distance+self.speed*dt)
        pos, yaw = self.pose(distance)
        if not road_clear(self, pos, yaw, player):
            return
        self.position, self.rotation_y = pos, yaw
        self.leg_distance = distance
        if distance >= length:
            self.index = (self.index+1) % len(self.route)
            self.leg_distance = 0.
            if self.bus and self.index in (0, 3):
                self.wait = STOP_SECONDS
                self.door.enabled = False


def road_clear(vehicle, pos, yaw, player):
    import world.world as w
    from world import chunks
    forward = Vec3(math.sin(math.radians(yaw)), 0, math.cos(math.radians(yaw)))
    right = Vec3(forward.z, 0, -forward.x)
    nose = 2.6 if vehicle.bus else 1.6
    if vehicle is not riding and abs(player.y-pos.y) < 1.5:
        offset = player.position-pos
        if abs(offset.dot(forward)) <= nose+.30 and abs(offset.dot(right)) <= (1.35 if vehicle.bus else 1.05):
            return False
    for ahead in (-nose, 0, nose):
        for side in (-.7, 0, .7):
            point = pos+forward*ahead+right*side
            x, y, z = math.floor(point.x), math.floor(point.y), math.floor(point.z)
            if chunks.pos_to_chunk(x, z) not in w.generated_chunks:
                continue
            if not block_is_solid(w.world.get((x, y-1, z), 0)):
                return False
            if any(block_is_solid(w.world.get((x, y+dy, z), 0))
                   for dy in range(3 if vehicle.bus else 2)):
                return False
    return True


def _seat_player(player):
    player.position = riding.position+riding.right*.20-riding.forward*.75+Vec3(0, .62, 0)
    player.vertical_velocity = 0.
    player.fall_peak_y = player.y
    player.grounded = False
    player.air_time = 0.


def _exit_at_stop(player):
    import world.world as w
    sign = 1 if riding.index == 0 else -1
    for dz in (0, 1, -1, 2, -2):
        x = riding.city.x+sign*cities.PAVEMENT+.5
        y = riding.city.y+1
        z = riding.city.z+dz+.5
        if block_is_solid(w.world.get((math.floor(x), y-1, math.floor(z)), 0)) and not player.collides_at(x, y, z):
            player.position = Vec3(x, y, z)
            player.fall_peak_y = y
            detach()
            return True
    return False


def request_exit():
    global exit_requested
    import player.player_controller as pc
    from systems import gameplay as gp
    if riding is None:
        return False
    if riding.at_stop and _exit_at_stop(pc.player):
        return True
    exit_requested = True
    gp.message('city_bus_exit_requested')
    return True


def interact():
    global riding
    if riding is not None:
        return True
    from systems import boats, vehicles, gameplay as gp
    from world.voxel_raycast import raycast_blocks
    import player.player_controller as pc
    if boats.riding is not None or vehicles.riding is not None:
        return False
    for vehicle in fleet:
        if not vehicle.at_stop:
            continue
        door = vehicle.position+vehicle.right*.98+vehicle.forward*.85+Vec3(0, 1.25, 0)
        offset = door-camera.world_position
        projection = offset.dot(camera.forward)
        if not 0 < projection < 5 or offset.length() >= 5:
            continue
        if (offset-camera.forward*projection).length() > 1.65:
            continue
        wall = raycast_blocks(camera.world_position, camera.forward, projection)
        if wall.hit and wall.distance < projection-.25:
            continue
        riding = vehicle
        _seat_player(pc.player)
        gp.message('city_bus_boarded')
        return True
    return False


def update(dt):
    global active_city, _scan_timer
    import player.player_controller as pc
    import world.world as w
    from world import chunks
    player = pc.player
    if player is None or w.mob_root is None or not cities.enabled():
        return
    dt = min(.05, max(0., dt))
    _scan_timer -= dt
    if _scan_timer <= 0 and riding is None:
        _scan_timer = .5
        nearby = min(cities.nearby(player.x, player.z, w.current_seed, ACTIVE_RADIUS),
                     key=lambda city: (city.x-player.x)**2+(city.z-player.z)**2, default=None)
        if nearby != active_city:
            clear()
            _scan_timer = .5
            if nearby is not None:
                active_city = nearby
                fleet.extend((TransitVehicle(nearby, bus=True), TransitVehicle(nearby, start=1),
                              TransitVehicle(nearby, start=4, variant=1)))
    for vehicle in fleet:
        vehicle.tick(dt, player)
        vehicle.visible = chunks.pos_to_chunk(vehicle.x, vehicle.z) in w.chunk_entities
        vehicle.driver.visible = ((vehicle.x-player.x)**2+(vehicle.z-player.z)**2 < 24**2
                                  and abs(vehicle.y-player.y) < 24)
    if riding is not None:
        if exit_requested and riding.at_stop and _exit_at_stop(player):
            return
        _seat_player(player)
