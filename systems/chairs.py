"""Seating and collision-checked exits for wooden chairs."""
import math

from ursina import Vec3
from blocks.block_definitions import CHAIR_IDS, CHAIR_SEAT_HEIGHT
from systems import facing, gameplay as gp


seat = None
EYE_HEIGHT = .94


def clear():
    global seat
    seat = None


def seat_position(pos):
    x, y, z = pos
    sx, sz = facing.point(.5, .58, facing.get(pos))
    return x + sx, y + CHAIR_SEAT_HEIGHT, z + sz


def exit_position(player, pos):
    x, y, z = pos
    dx, dz = facing.DIRECTIONS[facing.get(pos)]
    for ox, oz in ((dx, dz), (dz, -dx), (-dz, dx), (-dx, -dz)):
        for height in (y, y + CHAIR_SEAT_HEIGHT):
            point = (x + .5 + ox, height, z + .5 + oz)
            if not player.collides_at(*point) and player.collides_at(point[0], height - .04, point[2]):
                return point
    point = seat_position(pos)
    return None if player.collides_at(*point) else point


def _move(player, point):
    player.position = Vec3(*point)
    player.vertical_velocity = player.air_time = 0.
    player.fall_peak_y = player.y
    player.grounded = False
    player.direction = player.condensate_velocity = Vec3(0, 0, 0)


def sit(player, pos):
    global seat
    from systems import airgear
    import world.world as w

    if w.world.get(pos, 0) not in CHAIR_IDS:
        return False
    point = seat_position(pos)
    if math.dist((player.x, player.y, player.z), point) > 4:
        gp.message('chair_too_far')
    elif player.collides_at(*point, height=1.2) or exit_position(player, pos) is None:
        gp.message('chair_needs_space')
    else:
        seat = pos
        _move(player, point)
        player.rotation_y = 90 * facing.get(pos)
        player.camera_pivot.rotation_x = 0
        airgear.deployed = False
        airgear.stop_gliding()
        gp.message('chair_controls')
    return True


def stand(player):
    if seat is None:
        return False
    point = exit_position(player, seat)
    if point is None:
        gp.message('chair_needs_space')
    else:
        clear()
        _move(player, point)
    return True


def keep_seated(player):
    import world.world as w
    if seat is None:
        return False
    if w.world.get(seat, 0) not in CHAIR_IDS:
        clear()
        return False
    player.position = Vec3(*seat_position(seat))
    return True
