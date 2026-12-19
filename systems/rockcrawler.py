"""Off-road buggy model and four-point terrain attitude."""
import math
from ursina import Entity, Vec3, color
from ursina.models.procedural.cylinder import Cylinder
from blocks.world_shader import world_shader
from blocks.block_definitions import block_boxes, block_is_solid
from systems.vehicle_textures import hull_texture, vehicle_material


def crawler_texture(style='paint'):
    return hull_texture('rockcrawler') if style == 'paint' else vehicle_material('offroad')


def build_crawler(v):
    v.crawler_wheels = []
    paint = (216, 155, 53)
    body = crawler_texture()
    tire = crawler_texture('tire')

    def part(pos, scale, rgb=None, rotation=(0, 0, 0), style=None, parent=None):
        texture = vehicle_material(style) if style else body if rgb is None else vehicle_material('trim')
        return Entity(parent=parent or v.node, model='cube', position=pos, scale=scale,
                      rotation=rotation, color=color.rgb32(*(rgb or paint)), shader=world_shader, texture=texture)
    dark = (45, 49, 56)
    part((0, .73, 0), (1.55, .27, 2.7))
    part((0, 1.03, .85), (1.45, .35, .9))  # short, sloping bonnet
    part((0, 1.08, 1.6), (1.65, .18, .22), dark)
    part((0, .94, -1.4), (1.65, .20, .20), dark)
    for side in (-1, 1):
        for along in (-1, 1):
            part((side*.71, 1.54, along*.65), (.10, 1.10, .10), dark,
                 rotation=(along*13, 0, side*9))
        part((side*.68, 2.08, 0), (.12, .12, 1.65), dark)
        part((side*.74, 1.12, -.15), (.10, .10, 1.8), dark, rotation=(20, 0, 0))
        part((side*.40, 1.12, -.35), (.48, .65, .35), (38, 42, 47))
        part((side*.48, 1.22, 1.10), (.40, .25, .45), dark)
        lamp = part((side*.48, 1.27, 1.35), (.35, .22, .10), (250, 239, 175), style='lens')
        v.lamps.append(lamp)
    part((0, 2.10, 0), (1.55, .10, 1.7))
    part((0, 1.49, .77), (1.32, .55, .06), (72, 137, 162), style='glass')
    part((0, 1.13, 1.75), (.55, .18, .22), (65, 68, 72))  # winch
    for z in (-1.15, 1.15):
        part((0, .60, z), (2.4, .16, .16), dark)
        for side in (-1, 1):
            wheel = Entity(parent=v.node, position=(side*1.10, .62, z))
            v.crawler_wheels.append(wheel)
            Entity(parent=wheel, model=Cylinder(resolution=12, start=-.5),
                   scale=(1.22, .55, 1.22), rotation_z=90, texture=tire,
                   color=color.rgb32(82, 79, 87), shader=world_shader)
            part((side*.29, 0, 0), (.07, .53, .53), (152, 158, 165), style='hub', parent=wheel)
            part((side*.34, 0, 0), (.08, .20, .20), (220, 154, 48), parent=wheel)
            for n in range(12):
                angle = n*math.tau/12
                part((0, math.cos(angle)*.60, math.sin(angle)*.60), (.57, .12, .22),
                     (48, 51, 55), rotation=(math.degrees(angle), 0, 0),
                     style='offroad', parent=wheel)


def wheel_support(x, z, height):
    import world.world as w
    bx, bz = math.floor(x), math.floor(z)
    for by in range(math.floor(height), math.floor(height)-5, -1):
        bid = w.world.get((bx, by, bz), 0)
        if block_is_solid(bid):
            for lx, ly, lz, hx, hy, hz in block_boxes(bid, (bx, by, bz), w.world.get):
                top = by+hy
                if bx+lx <= x <= bx+hx and bz+lz <= z <= bz+hz and top <= height+.01:
                    return top
    return height


def terrain_pose(v):
    angle = math.radians(v.rotation.y)
    c, s = math.cos(angle), math.sin(angle)
    heights = {(side, end): wheel_support(v.position.x+side*1.10*c+end*1.15*s,
                v.position.z-side*1.10*s+end*1.15*c, v.position.y)
               for side in (-1, 1) for end in (-1, 1)}
    front = sum(h for (side, end), h in heights.items() if end == 1)/2
    rear = sum(h for (side, end), h in heights.items() if end == -1)/2
    left = sum(h for (side, end), h in heights.items() if side == -1)/2
    right = sum(h for (side, end), h in heights.items() if side == 1)/2
    return -math.degrees(math.atan2(front-rear, 2.3)), -math.degrees(math.atan2(right-left, 2.2)), sum(heights.values())/4


def update_pose(v, dt):
    pitch, roll, height = terrain_pose(v)
    blend = min(1., max(0., dt)*10)
    v.rotation.x += (pitch-v.rotation.x)*blend
    v.rotation.z += (roll-v.rotation.z)*blend
    v.node.rotation = v.rotation
    v.node.y = height
    angle = math.radians(v.rotation.y)
    speed = v.velocity.dot(Vec3(math.sin(angle), 0, math.cos(angle)))
    for wheel in getattr(v, 'crawler_wheels', ()):
        wheel.rotation_x -= math.degrees(speed*dt/.62)
