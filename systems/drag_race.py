"""Staging lights, timed quarter-mile passes and resident opponents."""
import math
import random
from dataclasses import dataclass

from ursina import Entity, Vec3, camera, color, held_keys
from ursina.shaders import unlit_shader

from blocks.block_definitions import RACE_LIGHT_ID, base_content
from world import dragstrips

GREEN = 2.
MAX_RUN_SECONDS = 75.
LIGHT_COLORS = ((255, 164, 39),)*3 + ((73, 255, 107), (255, 50, 67))
lights = {}  # Block position -> official strip, if generated.
scenery = {}
invited = None
race = None
_scenery_timer = 0.


@dataclass(frozen=True)
class Driver:
    key: str
    name: str
    appearance: dict


@dataclass
class Run:
    vehicle: object
    light: tuple
    origin: Vec3
    direction: Vec3
    side: Vec3
    lane: float
    previous: float
    driver: Driver | None = None
    opponent: object = None
    official: bool = False
    clock: float = 0.
    started: float | None = None
    opponent_started: float | None = None
    opponent_finish: float | None = None
    opponent_reaction: float = .28
    opponent_power: float = 1.
    elapsed: float | None = None
    result: str | None = None
    result_seconds: float = 0.


def _delete(node):
    import world.world as w
    if node is not None:
        w.enqueue_destroy(node)


def _remove_scenery(pos):
    entry = scenery.pop(pos, None)
    if entry:
        _delete(entry[0])


def clear():
    global invited, race, _scenery_timer
    if race is not None and race.opponent is not None:
        _delete(race.opponent.node)
    for pos in tuple(scenery):
        _remove_scenery(pos)
    lights.clear()
    invited = race = None
    _scenery_timer = 0.


def sync(pos, bid):
    import world.world as w
    if base_content(bid) != RACE_LIGHT_ID:
        lights.pop(pos, None)
        _remove_scenery(pos)
        return
    if pos not in lights:
        x, _, z = pos
        nearby = dragstrips.in_box(x, z, x, z, w.current_seed)
        lights[pos] = next((strip for strip in nearby if strip.light == pos), None)


def invite(driver):
    global invited
    from systems import gameplay as gp
    if invited is not None or race is not None and race.result is None:
        gp.message('race_invite_busy')
    elif random.random() < .5:
        invited = driver
        gp.message('race_invite_yes', name=driver.name)
    else:
        gp.message('race_invite_no', name=driver.name)
    return True


def invite_villager(person):
    return invite(Driver(person.key, person.name, dict(person.avatar.appearance)))


def invite_host():
    """Alternative resident at an official strip, within the usual reach."""
    if not scenery or not (held_keys['left shift'] or held_keys['right shift']):
        return False
    from world.voxel_raycast import _box_hit, raycast_blocks
    origin, ray = camera.world_position, camera.forward
    wall = raycast_blocks(origin, ray, 5)
    reach = min(5., wall.distance) if wall.hit else 5.
    for _, _, host, driver in scenery.values():
        if host is None or not host.enabled:
            continue
        x, y, z = host.world_position
        hit = _box_hit(origin, ray, (0, 0, 0), 1, (x-.32, y, z-.32, x+.32, y+1.82, z+.32))
        if hit and hit[0] < reach:
            return invite(driver)
    return False


def _nearest_light(vehicle):
    if not lights:
        return None
    pos = min(lights, key=lambda p: (Vec3(*p)+Vec3(.5, 0, .5)-vehicle.position).length_squared())
    return pos if (Vec3(*pos)+Vec3(.5, 0, .5)-vehicle.position).length() <= 15 else None


def _progress(run, vehicle):
    from systems import vehicles
    yaw = math.radians(vehicle.rotation.y)
    nose = vehicles.footprint(vehicle)[1]
    facing = Vec3(math.sin(yaw), 0, math.cos(yaw))
    return (vehicle.position-run.origin).dot(run.direction)+nose*facing.dot(run.direction)


def arm(vehicle, light=None):
    global race, invited
    from systems import gameplay as gp, vehicles
    import world.world as w
    if vehicle.kind not in vehicles.RACE_CARS:
        gp.message('race_need_car')
        return False
    if race is not None and race.result is None:
        gp.message('race_active')
        return False
    light = _nearest_light(vehicle) if light is None else light
    if light not in lights:
        gp.message('race_no_light')
        return False
    if not vehicle.engine or vehicle.fuel <= 0:
        gp.message('race_engine')
        return False
    official = lights[light]
    yaw = 0 if official is not None else round(vehicle.rotation.y/90)*90
    heading_error = abs((vehicle.rotation.y-yaw+180) % 360-180)
    angle = math.radians(yaw)
    direction = Vec3(round(math.sin(angle)), 0, round(math.cos(angle)))
    side = Vec3(direction.z, 0, -direction.x)
    origin = Vec3(light[0]+.5, light[1], light[2]+.5)
    lane = (vehicle.position-origin).dot(side)
    run = Run(vehicle, light, origin, direction, side, lane, 0.,
              driver=invited, official=official is not None)
    run.previous = _progress(run, vehicle)
    if (heading_error > 15 or not -8 <= run.previous < -.04 or not 1.5 <= abs(lane) <= 11
            or abs(vehicle.position.y-origin.y) > 2 or vehicle.velocity.length() > .5):
        gp.message('race_stage_wrong')
        return False
    if official is not None and abs(vehicle.position.x-(official.x+.5)) < 1:
        gp.message('race_stage_wrong')
        return False
    end = origin+side*lane+direction*dragstrips.QUARTER_MILE
    if not w.world_contains(end.x, end.z, 3):
        gp.message('race_border')
        return False
    if invited is not None:
        # Stage a matching car in the other lane, with its own reaction time.
        if official is not None:
            offset = -2.5 if vehicle.position.x > official.x+.5 else 2.5
            other_lane = official.x+.5+offset-origin.x
        else:
            other_lane = lane+math.copysign(5., lane) if abs(lane) < 6 else lane-math.copysign(5., lane)
        opponent_kind = vehicle.kind
        length = vehicles.SPECS[opponent_kind][2]
        start = origin+side*other_lane-direction*(length+.85)
        start.y = vehicle.position.y
        opponent = vehicles.Vehicle(opponent_kind, start, rotation=Vec3(0, yaw, 0),
                                    engine=True, fuel=vehicles.SPECS[opponent_kind][3])
        supported = vehicles.ground_position(opponent, start)
        if supported is None:
            gp.message('race_second_lane')
            return False
        opponent.position = supported
        if w.mob_root is not None:
            from player.avatar import CharacterAvatar
            vehicles.build(opponent, paint=(126, 87, 206))
            CharacterAvatar(parent=opponent.node, skin=invited.appearance,
                            position=(0, .33, .10), scale=.62)
        run.opponent = opponent
        run.opponent_reaction = random.uniform(.20, .42)
        run.opponent_power = random.uniform(.86, .98)
    if race is not None and race.opponent is not None:
        _delete(race.opponent.node)
    invited = None
    race = run
    gp.message('race_staged')
    return True


def interact():
    from systems import vehicles
    from world.voxel_raycast import raycast_blocks
    if vehicles.riding is None or not lights:
        return False
    hit = raycast_blocks(camera.world_position, camera.forward, 10)
    if hit.hit and hit.voxel in lights:
        arm(vehicles.riding, hit.voxel)
        return True
    return False


def _crossing(before, after, marker, old_clock, dt):
    if before < marker <= after:
        return old_clock+dt*(marker-before)/(after-before)
    return None


def _drive_opponent(run, old_clock, dt):
    from systems import vehicles
    import world.world as w
    from world import chunks
    opponent = run.opponent
    go = GREEN+run.opponent_reaction
    driving_time = max(0., run.clock-max(old_clock, go))
    if not driving_time or run.opponent_finish is not None:
        return
    previous = _progress(run, opponent)
    speed = vehicles.ground_speed(opponent.kind, opponent.velocity.length(), 1.,
                                  driving_time, True, power_factor=run.opponent_power)
    distance = speed*driving_time
    steps = max(1, math.ceil(distance/.45))
    for _ in range(steps):
        pos = opponent.position+run.direction*distance/steps
        if not w.world_contains(pos.x, pos.z, 2):
            speed = 0.
            break
        cx, cz = chunks.pos_to_chunk(pos.x, pos.z)
        if not w.streaming_active or (cx, cz) in w.generated_chunks:
            # Use real collision where the road has streamed in. Far down an
            # official strip the procedural layout supplies the same flat lane.
            supported = vehicles.ground_position(opponent, pos)
            if supported is None:
                # The center can be loaded a frame before the tip of the hull.
                length = vehicles.footprint(opponent)[1]+.5
                ends = (pos+run.direction*length, pos-run.direction*length)
                pending = w.streaming_active and any(
                    chunks.pos_to_chunk(p.x, p.z) not in w.generated_chunks for p in ends)
                if not (run.official and pending):
                    speed = 0.
                    break
            else:
                pos = supported
        elif not run.official:
            # Custom tracks need their physical blocks to support the driver.
            speed = 0.
            break
        opponent.position = pos
    opponent.velocity = run.direction*speed
    current = _progress(run, opponent)
    start_clock = max(old_clock, go)
    if run.opponent_started is None:
        run.opponent_started = _crossing(previous, current, 0., start_clock, driving_time)
    run.opponent_finish = _crossing(previous, current, dragstrips.QUARTER_MILE, start_clock, driving_time)
    if opponent.node is not None:
        opponent.node.position = opponent.position


def _finish(run, key, **values):
    from systems import gameplay as gp
    from ui.localization import t
    run.result = t(key, **values)
    run.result_seconds = 8.
    gp.message(key, **values)


def tick(dt, vehicle):
    global race
    if race is None:
        return
    run = race
    dt = min(.25, max(0., dt))
    if run.result is not None:
        run.result_seconds -= dt
        if run.result_seconds <= 0:
            if run.opponent is not None:
                _delete(run.opponent.node)
            race = None
        return
    if vehicle is not run.vehicle:
        _finish(run, 'race_cancelled')
        return
    if run.clock < GREEN and run.light not in lights:
        _finish(run, 'race_cancelled')
        return
    old_clock = run.clock
    run.clock += dt
    current = _progress(run, vehicle)
    crossed = _crossing(run.previous, current, 0., old_clock, dt)
    if crossed is not None and crossed < GREEN:
        _finish(run, 'race_false_start')
        return
    if abs((vehicle.position-run.origin).dot(run.side)-run.lane) > 2.3 or abs(vehicle.position.y-run.origin.y) > 4:
        _finish(run, 'race_left_lane')
        return
    if run.clock > MAX_RUN_SECONDS:
        _finish(run, 'race_cancelled')
        return
    if run.opponent is not None:
        _drive_opponent(run, old_clock, dt)
    if run.started is None and crossed is not None:
        run.started = crossed
    finished = _crossing(run.previous, current, dragstrips.QUARTER_MILE, old_clock, dt)
    run.previous = current
    if finished is None or run.started is None:
        return
    run.elapsed = finished-run.started
    values = dict(seconds=run.elapsed, speed=vehicle.velocity.length()*3.6,
                  reaction=run.started-GREEN)
    if run.driver is None:
        _finish(run, 'race_finished', **values)
    else:
        won = run.opponent_finish is None or finished <= run.opponent_finish
        _finish(run, 'race_won' if won else 'race_lost', name=run.driver.name, **values)


def hud_text(vehicle):
    from ui.localization import t
    if race is not None and race.vehicle is vehicle:
        if race.result is not None:
            return race.result
        if race.clock < GREEN:
            return t('race_countdown', seconds=max(1, math.ceil(GREEN-race.clock)))
        if race.started is None:
            return t('race_go')
        return t('race_progress', distance=max(0., race.previous), seconds=race.clock-race.started)
    if vehicle is not None and _nearest_light(vehicle) is not None:
        return t('race_ready', name=invited.name) if invited else t('race_ready_solo')
    return ''


def _make_scenery(pos, strip):
    import world.world as w
    node = Entity(parent=w.mob_root, position=pos)
    bulbs = [Entity(parent=node, model='cube', position=(.5, .93-i*.105, .5),
                    scale=(.524, .077, .524), shader=unlit_shader) for i in range(5)]
    host = driver = None
    if strip is not None:
        from player import appearance
        from player.avatar import CharacterAvatar
        from entities.villagers import NAMES
        skin = dict(appearance.DEFAULT_APPEARANCE, shirt=(181, 73, 39), hair_style='short')
        driver = Driver(f'strip:{strip.x}:{strip.z}', NAMES[(strip.x+strip.z) % len(NAMES)], skin)
        host = CharacterAvatar(parent=node, skin=skin, position=(1.5, -1, -5.5),
                               rotation_y=180)
    return node, bulbs, host, driver


def update(dt):
    global _scenery_timer
    from systems import vehicles
    import player.player_controller as pc
    import world.world as w
    tick(dt, vehicles.riding)
    if pc.player is None or w.mob_root is None:
        return
    _scenery_timer -= dt
    if _scenery_timer <= 0:
        _scenery_timer = .25
        within = ((pos, (pc.player.position-Vec3(*pos)).length_squared()) for pos in lights)
        visible = {pos for pos, dist in sorted(within, key=lambda item: item[1])[:4] if dist < 55**2}
        for pos in scenery.keys()-visible:
            _remove_scenery(pos)
        for pos in visible-scenery.keys():
            scenery[pos] = _make_scenery(pos, lights[pos])
    for pos, (_, bulbs, host, driver) in scenery.items():
        lit = set()
        if race and race.light == pos:
            if race.result is not None:
                lit.add(4 if race.elapsed is None else 3)
            elif race.clock >= GREEN:
                lit.add(3)
            else:
                lit.update(range(min(3, int(race.clock/.5))))
        for i, bulb in enumerate(bulbs):
            bulb.color = color.rgb32(*(LIGHT_COLORS[i] if i in lit else (59, 52, 48)))
        if host is not None:
            host.enabled = not (race and race.driver and race.driver.key == driver.key and race.opponent)
