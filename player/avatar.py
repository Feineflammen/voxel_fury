"""Shared character geometry for the dressing room and the in-game player."""
from ursina import Entity, Mesh, color, destroy
from ursina.shaders import unlit_shader
from player import appearance
from ui.materials import material


class CharacterAvatar(Entity):
    def __init__(self, skin=None, **kwargs):
        super().__init__(**kwargs)
        self.color_parts = {field: [] for field in appearance.COLOR_FIELDS}
        self.appearance = None
        self._base_parts = []
        self._pixel_parts = []
        self._cube(self, (0, 1.02, 0), (0.5, 0.62, 0.28), 'shirt')
        self.head = Entity(parent=self, y=1.53)
        self._cube(self.head, (0, 0, 0), (0.48, 0.48, 0.48), 'skin')
        self.hair_root = Entity(parent=self.head)
        self.eyes_root = Entity(parent=self.head)
        self._cube(self.head, (0, -0.13, 0.25), (0.14, 0.035, 0.02), rgb=(91, 53, 35))
        self.arms, self.legs = [], []
        for side in (-1, 1):
            arm = Entity(parent=self, position=(side * 0.36, 1.29, 0))
            self._cube(arm, (0, -0.16, 0), (0.21, 0.3, 0.24), 'shirt')
            self._cube(arm, (0, -0.43, 0), (0.21, 0.26, 0.24), 'skin')
            self.arms.append(arm)
            leg = Entity(parent=self, position=(side * 0.13, 0.7, 0))
            self._cube(leg, (0, -0.31, 0), (0.23, 0.62, 0.27), 'pants')
            self._cube(leg, (0, -0.65, 0.025), (0.24, 0.1, 0.32), 'shoes')
            self.legs.append(leg)
        self.apply_appearance(skin if skin is not None else appearance.current_appearance)
        self._equipment = None
        self._equipment_parts = []

    def set_equipment(self, kind):
        if kind == self._equipment:
            return
        for part in self._equipment_parts:
            destroy(part)
        self._equipment_parts.clear()
        self._equipment = kind
        self.hair_root.enabled = kind != 'space' and not self.appearance.get('pixel_skin')
        if kind is None:
            return
        rgb = (42, 139, 195) if kind == 'wingsuit' else (225, 233, 241)
        def cover(parent, pos, size, tint=rgb):
            part = self._cube(parent, pos, size, rgb=tint, base=False)
            self._equipment_parts.append(part)
            return part
        cover(self, (0, 1.02, 0), (.53, .65, .31))
        for arm, leg in zip(self.arms, self.legs):
            cover(arm, (0, -.29, 0), (.235, .59, .27))
            cover(leg, (0, -.31, 0), (.25, .64, .30))
        if kind == 'wingsuit':
            for i, arm in enumerate(self.arms):
                side = -1 if i == 0 else 1
                # Each membrane shares its arm's animated shoulder transform.
                wing = Entity(parent=arm, model=Mesh(vertices=[(0, 0, -.04),
                    (0, -.59, -.04), (-side*.49, -.62, -.04)], triangles=[(0, 1, 2)]),
                    double_sided=True, color=color.rgb32(35, 103, 166), shader=unlit_shader)
                self._equipment_parts.append(wing)
            cover(self, (0, 1.04, -.24), (.30, .48, .20), (51, 57, 68))
            membrane = Entity(parent=self, model=Mesh(vertices=[(-.23, .15, -.02),
                (.23, .15, -.02), (0, .65, -.02)], triangles=[(0, 1, 2)]),
                double_sided=True, color=color.rgb32(35, 103, 166), shader=unlit_shader)
            self._equipment_parts.append(membrane)
        else:
            cover(self.head, (0, .01, 0), (.55, .55, .55))
            cover(self.head, (0, .01, .287), (.44, .30, .035), (43, 91, 122))
            cover(self, (0, 1.05, -.31), (.48, .62, .34), (137, 158, 178))
            cover(self, (0, 1.08, .18), (.30, .25, .06), (48, 143, 167))

    def _cube(self, parent, position, scale, field=None, rgb=(255, 255, 255), base=True, **kwargs):
        if field in ('shirt', 'pants', 'shoes'):
            kwargs.setdefault('texture', material('rubber' if field == 'shoes' else 'fabric'))
        part = Entity(parent=parent, model='cube', position=position, scale=scale,
                      color=color.rgb32(*rgb), shader=unlit_shader, **kwargs)
        if field:
            self.color_parts[field].append(part)
        if base:
            self._base_parts.append(part)
        return part

    def _make_hair(self, style):
        for part in tuple(self.hair_root.children):
            destroy(part)
        self.color_parts['hair'].clear()
        if style == 'bald':
            return
        self._cube(self.hair_root, (0, 0.205, -0.01), (0.49, 0.09, 0.49), 'hair')
        self._cube(self.hair_root, (0, 0.17, 0.247), (0.49, 0.09, 0.025), 'hair')
        self._cube(self.hair_root, (0, 0.04, -0.225), (0.49, 0.29, 0.045), 'hair')
        if style == 'crest':
            for z, height in ((-0.15, 0.16), (0, 0.23), (0.15, 0.18)):
                self._cube(self.hair_root, (0, 0.24 + height / 2, z), (0.16, height, 0.15), 'hair')

    def _make_eyes(self, shape):
        for part in tuple(self.eyes_root.children):
            destroy(part)
        self.color_parts['eyes'].clear()
        for side in (-1, 1):
            x = side * 0.11
            if shape == 'round':
                white = self._cube(self.eyes_root, (x, 0.025, 0.25), (0.105, 0.105, 0.025))
                white.model = 'sphere'
                pupil = self._cube(self.eyes_root, (x, 0.025, 0.27), (0.055, 0.065, 0.018), 'eyes')
                pupil.model = 'sphere'
            else:
                height = 0.032 if shape == 'sleepy' else 0.075
                tilt = side * 14 if shape == 'angry' else 0
                self._cube(self.eyes_root, (x, 0.025, 0.25), (0.1, height, 0.02),
                           rotation_z=tilt)
                self._cube(self.eyes_root, (x, 0.025, 0.265), (0.04, height * 0.8, 0.015),
                           'eyes', rotation_z=tilt)
                if shape == 'angry':
                    self._cube(self.eyes_root, (x, 0.08, 0.27), (0.12, 0.023, 0.02),
                               rgb=(46, 36, 45), rotation_z=tilt)

    def apply_appearance(self, skin):
        skin = appearance.normalize_appearance(skin)
        if self.appearance is None or skin['hair_style'] != self.appearance['hair_style']:
            self._make_hair(skin['hair_style'])
        if self.appearance is None or skin['eye_shape'] != self.appearance['eye_shape']:
            self._make_eyes(skin['eye_shape'])
        for field, parts in self.color_parts.items():
            for part in parts:
                part.color = color.rgb32(*skin[field])
        pixels = skin.get('pixel_skin')
        self._base_parts = [part for part in self._base_parts if not part.is_empty()]
        for part in self._base_parts:
            part.enabled = not bool(pixels)
        self.hair_root.enabled = not pixels and getattr(self, '_equipment', None) != 'space'
        self.eyes_root.enabled = not bool(pixels)
        if pixels:
            from player import pixel_skin
            if not self._pixel_parts:
                placements = ((self.head, (0, 0, 0), (.48, .48, .48)),
                              (self, (0, 1.02, 0), (.5, .62, .28)),
                              (self.arms[1], (0, -.29, 0), (.21, .58, .24)),
                              (self.arms[0], (0, -.29, 0), (.21, .58, .24)),
                              (self.legs[1], (0, -.35, .015), (.24, .72, .30)),
                              (self.legs[0], (0, -.35, .015), (.24, .72, .30)))
                for name, (parent, pos, size) in zip(pixel_skin.PARTS, placements):
                    self._pixel_parts.append(Entity(parent=parent, model=pixel_skin.cube_mesh(name),
                        position=pos, scale=size, color=color.white, shader=unlit_shader, double_sided=True))
            if self.appearance is None or pixels != self.appearance.get('pixel_skin'):
                texture = pixel_skin.texture(pixels)
                for part in self._pixel_parts:
                    part.texture = texture
        for part in self._pixel_parts:
            part.enabled = bool(pixels)
        self.appearance = skin
