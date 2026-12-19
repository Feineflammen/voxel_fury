"""Grid traversal for block picking, without thousands of physics triangles."""
import math
from types import SimpleNamespace
from ursina import Vec3
from blocks.block_definitions import BLOCK_DEFS, PLANT_IDS, BED_IDS, block_boxes


def _box_hit(origin, ray, position, height, bounds=None):
    near, far, normal = 0.0, math.inf, Vec3(0, 0, 0)
    for axis in range(3):
        low = position[axis] + (bounds[axis] if bounds else 0)
        high = position[axis] + bounds[axis+3] if bounds else low + (height if axis == 1 else 1)
        component = ray[axis]
        if abs(component) < 1e-10:
            if origin[axis] < low or origin[axis] > high:
                return None
            continue
        a, b = (low-origin[axis])/component, (high-origin[axis])/component
        sign = -1 if component > 0 else 1
        if a > b:
            a, b = b, a
        if a >= near:
            near, normal = a, Vec3(0, 0, 0)
            normal[axis] = sign
        far = min(far, b)
        if near > far:
            return None
    return (near, normal) if far >= 0 else None


def _plant_hit(origin, ray, position, bid):
    import world.world as w
    x, y, z = position
    _, low, high = w.plant_render_data(bid, y)
    result = None
    for face in w.plant_cross_faces(x, z, low, high, bid):
        edge = face[1]-face[0]
        normal = Vec3(edge.z, 0, -edge.x).normalized()
        denominator = ray.dot(normal)
        if abs(denominator) < 1e-10:
            continue
        distance = (face[0]-origin).dot(normal)/denominator
        if distance < 0:
            continue
        point = origin+ray*distance
        fraction = (point.x-face[0].x)/edge.x
        if 0 <= fraction <= 1 and face[0].y <= point.y <= face[2].y:
            if result is None or distance < result[0]:
                result = (distance, normal if denominator < 0 else -normal)
    return result


def raycast_blocks(origin, direction, distance):
    import world.world as w
    origin, ray = Vec3(origin), Vec3(direction)
    if ray.length_squared() < 1e-12:
        return SimpleNamespace(hit=False)
    ray = ray.normalized()
    cell = [math.floor(value) for value in origin]
    step = [1 if value > 0 else -1 if value < 0 else 0 for value in ray]
    delta = [abs(1/value) if value else math.inf for value in ray]
    boundary = [((cell[i]+(step[i] > 0)-origin[i])/ray[i]) if step[i] else math.inf for i in range(3)]
    travelled = 0.0
    while travelled <= distance:
        position = tuple(cell)
        bid = w.world.get(position, 0)
        definition = BLOCK_DEFS.get(bid)
        if definition is not None and definition.has_collider:
            if bid in PLANT_IDS:
                hit = _plant_hit(origin, ray, position, bid)
            else:
                hits = [_box_hit(origin, ray, position, .5, box) for box in
                        (((0, 0, 0, 1, .5, 1),) if bid in BED_IDS else block_boxes(bid, position, w.world.get))]
                hit = min((h for h in hits if h is not None), key=lambda h: h[0], default=None)
            if hit is not None and travelled-1e-5 <= hit[0] <= distance:
                return SimpleNamespace(hit=True, distance=hit[0], world_point=origin+ray*hit[0],
                                       world_normal=hit[1], entity=None, voxel=position)
        axis = min(range(3), key=boundary.__getitem__)
        travelled = boundary[axis]
        cell[axis] += step[axis]
        boundary[axis] += delta[axis]
    return SimpleNamespace(hit=False)
