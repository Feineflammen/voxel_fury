"""Live pixel cockpit instruments, modelled on the supplied Pixel-HUD reference."""
import math
from functools import lru_cache
from PIL import Image, ImageDraw
from ursina import Entity, Text, Mesh, camera, color
from blocks.pixel_art import TILE_SIZE, pixel_texture
from ui.materials import material
from ui import localization as loc

FONT = 'VeraMono.ttf'


@lru_cache(maxsize=3)
def dial_texture(kind):
    image = Image.new('RGBA', (TILE_SIZE, TILE_SIZE))
    d = ImageDraw.Draw(image)
    d.ellipse((0, 0, 15, 15), fill='#20232d')
    d.ellipse((1, 1, 14, 14), fill='#838895')
    d.ellipse((2, 2, 13, 13), fill='#262932')
    d.ellipse((4, 4, 11, 11), fill='#1a1d27')
    for step in range(27):
        f = step/26
        angle = math.radians(-130+260*f)
        tint = '#00dce8' if kind == 'speed' else (
            ('#ff3b40' if f < .15 else '#f4d72c' if f < .3 else '#56ef23') if kind == 'fuel'
            else ('#56ef23' if f < .6 else '#f4d72c' if f < .8 else '#ff3b40'))
        x, y = 7.5+math.sin(angle)*5.5, 7.5-math.cos(angle)*5.5
        d.point((round(x), round(y)), fill=tint)
    return pixel_texture(image)


class Gauge(Entity):
    def __init__(self, parent, x, kind, maximum, label):
        super().__init__(parent=parent, x=x)
        self.kind, self.label_key = kind, label
        self.maximum = None
        Entity(parent=self, model='quad', texture=dial_texture(kind), scale=.24, y=.026)
        Entity(parent=self, model='quad', texture=material('panel'), scale=(.204, .052),
               color=color.rgb32(78, 78, 92), y=-.111, z=-.05)
        self.marks = []
        for index in range(6):
            angle = math.radians(-130+52*index)
            self.marks.append(Text(parent=self, origin=(0, 0), x=.067*math.sin(angle),
                                   y=.026+.067*math.cos(angle), z=-.07, font=FONT, scale=.52))
        self.needle = Entity(parent=self, y=.026, z=-.1)
        Entity(parent=self.needle, model=Mesh(vertices=[(-.007, -.01, 0), (.007, -.01, 0),
               (.003, .080, 0), (0, .092, 0), (-.003, .080, 0)], triangles=[(0, 1, 2), (0, 2, 4), (2, 3, 4)]),
               color=color.rgb32(255, 55, 55), double_sided=True)
        Entity(parent=self, model='quad', scale=.019, y=.026, z=-.15, color=color.rgb32(150, 150, 167))
        self.label = Text(parent=self, origin=(0, 0), y=-.111, z=-.2, font=FONT, scale=.75)
        self.value = Text(parent=self, origin=(0, 0), y=-.048, z=-.2, font=FONT, scale=.72)
        self.set_maximum(maximum)

    def set(self, value):
        self.needle.rotation_z = -130+260*min(1., max(0., value/self.maximum))
        self.label.text = loc.t(self.label_key).upper()
        self.value.text = f'{value:.0f} '+('km/h' if self.kind == 'speed' else '%')

    def set_maximum(self, maximum):
        if self.maximum != maximum:
            self.maximum = maximum
            for index, mark in enumerate(self.marks):
                mark.text = str(round(maximum*index/5))


class VehicleHUD(Entity):
    def __init__(self):
        super().__init__(parent=camera.ui, x=-camera.aspect_ratio/2+.255, y=-.36, scale=.55, z=-.6)
        self.gauges = (Gauge(self, -.26, 'thrust', 100, 'hud_thrust'),
                       Gauge(self, 0, 'fuel', 100, 'hud_fuel'),
                       Gauge(self, .26, 'speed', 500, 'hud_speed'))
        self.title = Text(parent=self, origin=(0, 0), y=.185, font=FONT, scale=.75, background=True)
        self.flight = Text(parent=self, origin=(0, 0), y=.16, font=FONT, scale=.62, background=True)
        self.race = Text(parent=self, origin=(0, 0), y=.215, font=FONT, scale=.64, background=True)
        self.keys = []
        for i, (key, action) in enumerate((('WASD', 'hud_steer'), ('SHIFT / Z', 'hud_exit'),
                                          ('X', 'hud_brake'), ('ALT / CTRL', 'hud_throttle'), ('SPACE', 'hud_boost'))):
            panel = Entity(parent=self, model='quad', texture=material('panel'),
                           color=color.rgb32(65, 64, 76), position=(-.35+i*.175, -.193), scale=(.167, .065))
            Text(parent=panel, text=key, origin=(0, 0), y=.17, z=-.1, font=FONT,
                 scale=(5.2, 13.4), color=color.rgb32(255, 250, 222))
            text = Text(parent=panel, origin=(0, 0), y=-.23, z=-.1, font=FONT, scale=(4.3, 11))
            self.keys.append((text, action))

    def refresh(self, v):
        self.x = -camera.aspect_ratio/2+.255
        from blocks.block_definitions import VEHICLE_ITEM_IDS
        self.gauges[2].set_maximum(1200 if v.kind == 'jet' else 500)
        self.gauges[0].set(abs(v.throttle)*100 if v.engine and v.fuel > 0 else 0)
        self.gauges[1].set(v.fuel/v.capacity*100)
        self.gauges[2].set(v.velocity.length()*3.6)
        self.title.text = loc.content_name(VEHICLE_ITEM_IDS[v.kind])
        from systems import drag_race, vehicles
        self.race.text = drag_race.hud_text(v) if v.kind in vehicles.RACE_CARS else ''
        self.flight.text = 'V: '+loc.t('vehicle_lights_on' if v.lights_on else 'vehicle_lights_off') if v.lamps else ''
        if v.kind == 'tank':
            self.flight.text += ' | U / LMB: '+loc.t('tank_fire')
        if v.kind == 'jet':
            from systems.vehicles import afterburner_active
            self.flight.text += ' | J: '+loc.t('afterburner_on' if afterburner_active(v) else 'afterburner_off')
        if v.kind == 'rocket':
            from systems.vehicles import orbit
            from world import planets
            self.flight.text = loc.t('hud_altitude', height=round(orbit(v, *planets.physics())[0]))+' | TAB: '+loc.t('flight_menu')
        for text, action in self.keys:
            text.text = loc.t(action)
