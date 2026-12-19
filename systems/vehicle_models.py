"""Distinct voxel vehicle silhouettes with shaped hulls and mechanical details."""
import math
from functools import lru_cache
from ursina import Entity, Mesh, color
from ursina.models.procedural.cylinder import Cylinder
from blocks.world_shader import world_shader
from systems.vehicle_textures import hull_texture, vehicle_material


@lru_cache(maxsize=32)
def tapered(bottom, top, height, sides=16):
    top = max(.001, top)  # A tiny nose cap avoids degenerate triangles/normals.
    vertices, uvs, triangles = [], [], []
    for i in range(sides):
        a, b = i*math.tau/sides, (i+1)*math.tau/sides
        n = len(vertices)
        vertices.extend([(math.cos(a)*bottom, 0, math.sin(a)*bottom),
                         (math.cos(b)*bottom, 0, math.sin(b)*bottom),
                         (math.cos(b)*top, height, math.sin(b)*top),
                         (math.cos(a)*top, height, math.sin(a)*top)])
        uvs.extend([(i/sides, 0), ((i+1)/sides, 0), ((i+1)/sides, 1), (i/sides, 1)])
        triangles.extend([(n, n+2, n+1), (n, n+3, n+2)])
    # Closed, separately normaled end caps: turret/nozzle tops cannot be seen through.
    for y, radius, reverse in ((0, bottom, True), (height, top, False)):
        center = len(vertices)
        vertices.append((0, y, 0))
        uvs.append((.5, .5))
        for i in range(sides):
            a = i*math.tau/sides
            vertices.append((math.cos(a)*radius, y, math.sin(a)*radius))
            uvs.append((.5+math.cos(a)*.5, .5+math.sin(a)*.5))
        for i in range(sides):
            a, b = center+1+i, center+1+(i+1)%sides
            triangles.append((center, a, b) if reverse else (center, b, a))
    mesh = Mesh(vertices=vertices, uvs=uvs, triangles=triangles, static=True)
    mesh.generate_normals()
    return mesh


def _planar_uvs(vertices, horizontal, vertical):
    left = min(vertex[horizontal] for vertex in vertices)
    bottom = min(vertex[vertical] for vertex in vertices)
    width = max(vertex[horizontal] for vertex in vertices)-left
    height = max(vertex[vertical] for vertex in vertices)-bottom
    return [((vertex[horizontal]-left)/width, (vertex[vertical]-bottom)/height) for vertex in vertices]


def build(v, paint=None):
    from systems.vehicles import SPECS
    _, width, length, *_ = SPECS[v.kind]
    paint = paint or {'car': (191, 52, 43), 'truck': (54, 119, 178), 'bus': (232, 180, 43),
             'tractor': (55, 143, 66), 'rover': (206, 216, 226), 'tank': (79, 102, 60),
             'excavator': (231, 166, 34), 'bulldozer': (221, 151, 33),
             'airplane': (220, 225, 234), 'helicopter': (46, 133, 121),
             'rocket': (224, 229, 235), 'jet': (108, 125, 145),
             'dragster': (231, 103, 37), 'supercar': (58, 181, 174)}[v.kind]
    dark, glass, steel = (43, 48, 55), (77, 153, 185), (151, 161, 173)
    body = hull_texture(v.kind)
    components = {dark: 'trim', glass: 'glass', steel: 'metal'}

    def part(pos, scale, rgb=None, rotation=(0, 0, 0), parent=None, model='cube', style=None):
        style = style or components.get(rgb)
        texture = vehicle_material(style) if style else body
        rgb = rgb or paint
        # Entity reparents procedural NodePaths. Each part needs its own instance;
        # assigning a cached Mesh directly steals it from the previous vehicle.
        if isinstance(model, Mesh):
            model = model.copy_to(v.node)
        return Entity(parent=parent or v.node, model=model, position=pos, scale=scale,
                      rotation=rotation, texture=texture,
                      color=color.rgb32(*rgb), shader=world_shader, double_sided=True)

    def wheel(x, z, radius=.38, y=None):
        y = radius if y is None else y
        part((x, y, z), (radius*2, .28, radius*2), dark, rotation=(0, 0, 90),
             model=Cylinder(12, start=-.5), style='tire')
        part((x+(.16 if x > 0 else -.16), y, z), (.05, radius, radius), steel, style='hub')
        part((x+(.20 if x > 0 else -.20), y, z), (.06, radius*.34, radius*.34), dark)

    def headlights(z, y=.80):
        for side in (-1, 1):
            part((side*width*.67, y, z-.08), (.34, .24, .24), dark)
            lamp = part((side*width*.67, y, z+.05), (.28, .18, .04), (246, 237, 171), style='lens')
            v.lamps.append(lamp)
            if v.kind not in ('helicopter', 'airplane', 'jet'):
                part((side*width*.67, .78, -length+.08), (.28, .18, .24), dark)
                part((side*width*.67, .78, -length-.05), (.20, .12, .05), (184, 34, 37), style='lens')

    def cabin(z=0, y=1.52, cabin_width=None, cabin_length=1.25):
        cw = cabin_width or width*1.5
        floor = y-.40
        if floor > .90:
            part((0, (.90+floor)*.5, z), (cw*.94, floor-.90+.06, cabin_length*.94))
        part((0, y, z), (cw, .80, cabin_length))
        part((0, y+.08, z+cabin_length*.51), (cw*.83, .44, .045), glass, rotation=(-12, 0, 0))
        for side in (-1, 1):
            part((side*cw*.51, y+.08, z), (.045, .42, cabin_length*.75), glass)
            part((side*cw*.535, y-.14, z+.1), (cw*.13, .045, .08), steel)
            part((side*cw*.57, y-.14, z+.1), (.08, .06, .23), steel)
        part((0, y+.43, z), (cw*1.04, .10, cabin_length*1.06))

    def tracks():
        for side in (-1, 1):
            part((side*width*.82, .39, 0), (.54, .70, length*1.95), dark, style='tracks')
            for z in (-length*.70, 0, length*.70):
                wheel(side*(width+.015), z, .26, .39)
            for i in range(10):
                part((side*width*.85, .77, -length*.90+i*length*.20), (.60, .06, .10), steel)

    if v.kind == 'rocket':
        part((0, .65, 0), (1, 1, 1), model=tapered(.58, .58, 4.7))
        part((0, 5.35, 0), (1, 1, 1), model=tapered(.58, 0., 1.60))
        part((0, 0, 0), (1, 1, 1), dark, model=tapered(.43, .28, .65))
        for y in (1., 3.8, 5.1):
            part((0, y, 0), (1, 1, 1), (164, 47, 42), model=tapered(.60, .60, .16))
        part((0, 4.72, .57), (.35, .42, .05), glass)
        # Four solid radial fins, rooted inside the hull and resting on the pad.
        vertices = [(x, y, z) for z in (-.065, .065)
                    for x, y in ((.46, .05), (1.28, 0), (.46, 1.9))]
        fin = Mesh(vertices=vertices, uvs=_planar_uvs(vertices, 0, 1), triangles=[(0, 2, 1), (3, 4, 5),
            (0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5)])
        fin.generate_normals()
        for yaw in (0, 90, 180, 270):
            part((0, 0, 0), (1, 1, 1), (164, 47, 42), rotation=(0, yaw, 0), model=fin, style='wing')
        return

    if v.kind == 'jet':
        part((0, 1.03, 2.), (1, 1, 1), model=tapered(.52, .52, 4.3), rotation=(-90, 0, 0))
        part((0, 1.03, 2.), (1, 1, 1), dark, model=tapered(.52, .015, 1.), rotation=(90, 0, 0))
        part((0, 1.45, .55), (.88, .65, 1.65), glass, model='sphere')
        for side in (-1, 1):
            # Closed swept wings meet the fuselage on both their upper/lower faces.
            vertices = [(side*x, y, z) for y in (.85, .98)
                        for x, z in ((.35, .85), (3.8, -1.8), (.35, -1.25))]
            uvs = _planar_uvs(vertices, 0, 2)
            if side < 0:
                uvs = [(1-u, v) for u, v in uvs]
            wing = Mesh(vertices=vertices, uvs=uvs, triangles=[(0, 2, 1), (3, 4, 5),
                (0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5)])
            wing.generate_normals()
            part((0, 0, 0), (1, 1, 1), model=wing, style='wing')
            part((side*.52, 1.54, -1.65), (.12, 1.25, .95), rotation=(0, 0, side*18))
            part((side*.60, .98, .90), (.32, .55, .85), dark)
            part((side*.85, .50, -.45), (.12, .50, .12), steel)
            wheel(side*.85, -.45, .30)
        part((0, .50, 1.60), (.12, .50, .12), steel)
        wheel(0, 1.6, .30)
        part((0, 1.03, -2.25), (1, 1, 1), dark, model=tapered(.43, .32, .45), rotation=(-90, 0, 0))
        v.exhaust = Entity(parent=v.node, position=(0, 1.03, -2.68), enabled=False)
        from ursina.shaders import unlit_shader
        for radius, flame_length, rgb in ((.29, 1.65, (255, 128, 35)), (.18, 1.05, (111, 199, 255))):
            flame = part((0, 0, 0), (1, 1, 1), rgb, parent=v.exhaust,
                         model=tapered(radius, .015, flame_length), rotation=(-90, 0, 0))
            flame.shader = unlit_shader
        headlights(1.65, .83)
        return

    if v.kind == 'airplane':
        # The wide nose starts at +Z; the tapered tail extends back to -Z.
        part((0, .92, length), (1, 1, 1), model=tapered(.68, .38, length*2), rotation=(-90, 0, 0))
        part((0, 1.18, .30), (1.05, .62, 1.1), glass)
        vertices = [(-4.5, 0, -1), (-4.5, 0, -.2), (-.6, 0, 1.),
                    (.6, 0, 1), (4.5, 0, -.2), (4.5, 0, -1)]
        wing = Mesh(vertices=vertices, uvs=_planar_uvs(vertices, 0, 2),
                    triangles=[(0, 1, 2), (0, 2, 3), (0, 3, 5), (3, 4, 5)])
        part((0, .84, 0), (1, 1, 1), model=wing, style='wing')
        part((0, 1.06, -1.85), (3., .12, .65))
        part((0, 1.48, -1.85), (.16, 1.05, .68), (175, 52, 46))
        for side in (-1, 1):
            part((side*3.9, .87, -.45), (.55, .04, .7), (175, 52, 46))
            part((side*.75, .48, .6), (.12, .52, .12), steel, rotation=(0, 0, side*20))
            wheel(side*.85, .6, .25)
        part((0, .47, -1.4), (.12, .4, .12), steel)
        wheel(0, -1.4, .20)
        v.rotor = Entity(parent=v.node, position=(0, .93, length+.04))
        for angle in (0, 120, 240):
            part((0, 0, 0), (.12, 2.5, .10), dark, rotation=(0, 0, angle), parent=v.rotor)
        headlights(length+.1, .85)
        return

    if v.kind == 'helicopter':
        part((0, .95, .25), (1.40, 1.25, 2.20), model='sphere')
        part((0, 1.10, 1.10), (1.20, .80, .6), glass, model='sphere')
        part((0, 1.03, -1.8), (.26, .28, 2.5))
        part((0, 1.34, -2.8), (.14, .9, .5))
        for side in (-1, 1):
            part((side*.78, .23, .12), (.12, .12, 2.8), steel)
            for z in (-.6, .7):
                part((side*.62, .50, z), (.10, .68, .10), steel, rotation=(0, 0, side*20))
        part((0, 1.78, 0), (.14, .58, .14), steel)
        v.rotor = Entity(parent=v.node, y=2.1)
        for angle in (0, 90):
            part((0, 0, 0), (7., .08, .18), dark, rotation=(0, angle, 0), parent=v.rotor)
        part((.2, 1.32, -2.8), (.07, 1.1, .12), dark)
        part((.2, 1.32, -2.8), (.07, .12, 1.1), dark)
        part((.12, 1.32, -2.8), (.28, .12, .12), steel)
        part((0, .70, 1.18), (1.30, .25, .52), dark)
        headlights(1.42, .65)
        return

    if v.kind == 'dragster':
        part((0, .45, .07), (.88, .33, 5.02))
        part((0, .54, 1.39), (.60, .18, 2.27), (241, 161, 52))
        part((0, .69, -.77), (1.13, .57, 1.45), dark)
        part((0, 1.05, -.34), (.79, .37, .82), glass)
        part((0, 1.03, -1.32), (.49, .47, .63), steel)
        part((0, 1.49, -2.13), (1.93, .12, .72), dark)
        for side in (-1, 1):
            part((side*.39, 1.10, -2.10), (.10, .72, .17), steel)
            part((side*.59, .66, -1.23), (.24, .17, .85), steel)
            wheel(side*.78, -1.59, .57)
            wheel(side*.46, 1.73, .24, .24)
        part((0, .32, 2.52), (1.41, .15, .22), dark)
        headlights(2.42, .51)
        return

    if v.kind == 'supercar':
        part((0, .47, 0), (1.86, .34, 3.85), dark)
        part((0, .73, -.13), (1.93, .43, 3.48))
        part((0, .77, 1.35), (1.82, .30, 1.19), rotation=(-10, 0, 0))
        cabin(-.36, 1.05, cabin_width=1.38, cabin_length=1.30)
        part((0, 1.19, -1.68), (1.88, .11, .38), dark)
        for side in (-1, 1):
            part((side*.94, .64, -.6), (.11, .24, .65), dark)
            for z in (-1.20, 1.25):
                wheel(side*.91, z, .37)
        headlights(length, .69)
        return

    tracked = v.kind in ('tank', 'excavator', 'bulldozer')
    part((0, .64, 0), (width*1.7, .38, length*1.9))
    # Continuous upper deck and axles join cabins, platforms and running gear.
    part((0, .85, 0), (width*1.65, .22, length*1.85))
    if not tracked:
        for z in (-length*.70, length*.70):
            part((0, .37, z), (width*1.95, .14, .14), steel)
    if tracked:
        tracks()
    else:
        for side in (-1, 1):
            for end in (-1, 1):
                radius = .57 if v.kind == 'tractor' and end == -1 else .37
                wheel(side*width*.91, end*length*.70, radius)
            if v.kind in ('truck', 'rover'):
                wheel(side*width*.91, -length*.20, .37)
    if v.kind == 'car':
        cabin(-.20, 1.30, cabin_length=1.45)
        part((0, .94, 1.05), (1.5, .32, .8), rotation=(-9, 0, 0))
        part((0, .80, 1.53), (1.55, .16, .12), steel)
        part((0, .67, -1.52), (1.55, .13, .12), dark)
        headlights(length)
    elif v.kind == 'truck':
        cabin(length*.57, 1.40, cabin_length=1.5)
        part((0, 1.02, -.85), (width*1.8, .20, 2.9), (100, 107, 114), style='cargo')
        for side in (-1, 1):
            part((side*width*.86, 1.33, -.85), (.16, .62, 2.9))
        part((0, 1.33, -length*.93), (width*1.8, .6, .15))
        headlights(length)
    elif v.kind == 'bus':
        part((0, 1.34, 0), (width*1.9, 1.35, length*1.95))
        for side in (-1, 1):
            for i in range(7):
                part((side*width*.96, 1.59, -length*.79+i*length*.24), (.035, .48, .48), glass)
            part((side*width*.97, 1.05, 0), (.04, .13, length*1.83), dark)
        part((0, 1.60, length*.98), (width*1.65, .50, .04), glass)
        part((width*.98, 1.18, length*.62), (.04, 1.05, .05), dark)
        part((0, 2.05, 0), (width*1.95, .12, length*1.97))
        headlights(length)
    elif v.kind == 'tractor':
        part((0, 1.02, -.40), (1.15, .24, 1.0))
        cabin(-.40, 1.55, cabin_width=1.18, cabin_length=.95)
        part((0, 1.03, .65), (1., .56, 1.25))
        part((.38, 1.65, .68), (.13, 1.0, .13), dark)
        for side in (-1, 1):
            part((side*.75, 1.10, -.87), (.45, .13, 1.2))
        headlights(length*.95, 1.1)
    elif v.kind == 'rover':
        cabin(.3, 1.30, cabin_length=1.4)
        part((0, 1.79, -.6), (.85, .16, .6), steel)
        part((0, 1.89, -.6), (1.5, .08, .8), (99, 151, 216), style='solar')
        for x in (-.5, 0, .5):
            part((x, 1.94, -.6), (.025, .02, .8), steel)
        part((-.52, 1.83, -.7), (.08, .75, .08), steel)
        part((-.52, 2.15, -.7), (.40, .12, .40), glass, rotation=(20, 0, 0))
        headlights(length)
    elif v.kind == 'tank':
        v.turret = Entity(parent=v.node, y=.95)
        part((0, 0, 0), (1, 1, 1), model=tapered(.95, .70, .55, 8), parent=v.turret)
        v.tool = Entity(parent=v.turret, position=(0, .33, 0))
        part((0, 0, 1.40), (.20, .20, 2.4), dark, parent=v.tool)
        part((0, .60, -.15), (.75, .10, .75), dark, parent=v.turret)
        part((.48, .87, -.45), (.06, .70, .06), steel, parent=v.turret)
        headlights(length*.95)
    else:
        part((0, 1.0, -.45), (1.22, .24, 1.2))
        cabin(-.45, 1.49, cabin_width=1.22, cabin_length=1.2)
        part((.8, 1.05, -.55), (.65, .65, 1.6))
        if v.kind == 'excavator':
            v.tool = Entity(parent=v.node, position=(0, 1.1, .4))
            part((0, .50, .7), (.24, .24, 2.1), rotation=(-38, 0, 0), parent=v.tool)
            part((0, .90, 1.75), (.22, .22, 1.5), rotation=(52, 0, 0), parent=v.tool)
            part((0, .2, 2.30), (1.05, .55, .65), dark, parent=v.tool)
            for side in (-.35, .35):
                part((side, -.02, 2.7), (.18, .16, .3), steel, parent=v.tool)
        else:
            v.tool = part((0, .50, length+.22), (width*2.05, .95, .22), steel, rotation=(-12, 0, 0))
            for side in (-1, 1):
                part((side*.8, .60, length*.65), (.15, .15, 1.1), dark)
        headlights(length*.85, 1.02)
