"""Small schools and distinct voxel sea creatures, simulated only near the player."""
import math
import random
from ursina import Entity, Vec3, color
from blocks.world_shader import world_shader
from blocks.block_definitions import WATER_ID, WATER_LEVEL, ITEM_FISH_ID, ITEM_PEARL_ID, block_is_solid

aquatic_list = []
MAX_AQUATIC = 36
_spawn_timer = 0.
_attack_timer = 0.
SPECIES = ('fish', 'reef_fish', 'jellyfish', 'squid', 'ray', 'crab', 'turtle', 'anglerfish', 'eel', 'electric_eel')
HABITATS = {
    'coral_reef': ('reef_fish', 'reef_fish', 'turtle', 'crab', 'jellyfish', 'eel'),
    'kelp_forest': ('fish', 'fish', 'squid', 'ray', 'jellyfish', 'eel', 'electric_eel'),
    'deep_ocean': ('anglerfish', 'squid', 'jellyfish', 'ray', 'eel', 'electric_eel'),
    'underwater_volcano': ('anglerfish', 'crab', 'squid', 'electric_eel'),
}


def swim_height_range(kind, floor):
    """Anglerfish stay near the deep seabed; eels prefer the lower water."""
    low, high = floor+2., WATER_LEVEL-1.5
    if kind == 'anglerfish':
        high = min(floor+8., WATER_LEVEL-20.)
    elif kind in ('eel', 'electric_eel'):
        high = min(floor+12., WATER_LEVEL-3.)
    return low, high


def clear():
    global _spawn_timer, _attack_timer
    import world.world as w
    for animal in aquatic_list:
        w.enqueue_destroy(animal)
    aquatic_list.clear()
    _spawn_timer, _attack_timer = .5, 0.


def swimmable(pos, radius=.3):
    from systems.water import liquid_at
    for dx, dy, dz in ((0, 0, 0), (radius, 0, 0), (-radius, 0, 0), (0, radius, 0),
                       (0, -radius, 0), (0, 0, radius), (0, 0, -radius)):
        if liquid_at((math.floor(pos[0]+dx), math.floor(pos[1]+dy), math.floor(pos[2]+dz))) != WATER_ID:
            return False
    return True


class SeaCreature(Entity):
    def __init__(self, pos, kind='fish'):
        import world.world as w
        super().__init__(parent=w.mob_root, position=pos)
        self.kind = kind
        self.phase = random.random()*math.tau
        self.heading = random.random()*math.tau
        self.turn_timer = 1.
        self.sting_timer = 0.
        self.speed = {'jellyfish': .35, 'squid': 1.1, 'ray': 1.2, 'crab': .4, 'turtle': .6}.get(kind, 1.5)
        self.appendages = []
        self.health = 6 if kind in ('ray', 'turtle', 'squid', 'electric_eel') else 4 if kind == 'eel' else 2

        def part(pos, size, rgb, model='cube'):
            return Entity(parent=self, model=model, position=pos, scale=size,
                          color=color.rgb32(*rgb), shader=world_shader)

        palette = {'fish': (103, 168, 196), 'reef_fish': (245, 166, 52), 'jellyfish': (202, 149, 237),
                   'squid': (72, 97, 136), 'ray': (98, 119, 133), 'crab': (193, 86, 56),
                   'turtle': (78, 135, 83), 'anglerfish': (73, 90, 119),
                   'eel': (98, 111, 58), 'electric_eel': (51, 88, 111)}
        rgb = palette[kind]
        if kind in ('jellyfish', 'squid'):
            self.body = part((0, .12, 0), (.75, .5 if kind == 'jellyfish' else .9, .75), rgb)
            if kind == 'jellyfish':
                self.body.transparent = True
                self.body.alpha = .72
            for i in range(8):
                angle = i*math.tau/8
                tentacle = part((math.sin(angle)*.25, -.52, math.cos(angle)*.25), (.07, .85, .07), rgb)
                self.appendages.append(tentacle)
        elif kind in ('eel', 'electric_eel'):
            self.body = part((0, 0, .62), (.27, .28, .4), rgb)
            for i in range(6):
                width = .25-i*.025
                segment = part((0, 0, .28-i*.28), (width, width, .34), rgb)
                segment.rest_x = segment.x
                self.appendages.append(segment)
                if kind == 'electric_eel':
                    stripe = part((0, width*.5, .28-i*.28), (.08, .035, .24), (121, 226, 241))
                    stripe.set_shader_input('material_glow', .7)
                    stripe.eel_segment = segment
                    self.appendages.append(stripe)
        elif kind == 'ray':
            self.body = part((0, 0, 0), (.6, .17, 1.1), rgb)
            for side in (-1, 1):
                wing = part((side*.6, 0, -.1), (.85, .08, .8), rgb)
                self.appendages.append(wing)
            part((0, -.02, -.9), (.08, .08, 1.1), rgb)
        elif kind == 'crab':
            self.body = part((0, 0, 0), (.65, .24, .45), rgb)
            for side in (-1, 1):
                for dz in (-.2, 0, .2):
                    self.appendages.append(part((side*.43, -.1, dz), (.4, .065, .07), rgb))
                part((side*.4, .1, .35), (.22, .18, .22), rgb)
        elif kind == 'turtle':
            self.body = part((0, 0, 0), (.9, .4, 1.1), rgb)
            part((0, 0, .65), (.3, .25, .4), (118, 166, 93))
            for side in (-1, 1):
                for dz in (-.35, .35):
                    self.appendages.append(part((side*.55, -.15, dz), (.4, .08, .28), (118, 166, 93)))
        else:
            self.body = part((0, 0, 0), (.35, .42, .75), rgb)
            part((0, 0, -.5), (.07, .48, .28), rgb)
            part((0, .28, -.1), (.06, .25, .4), rgb)
            if kind == 'reef_fish':
                for dz in (-.16, .16):
                    part((0, 0, dz), (.365, .43, .09), (241, 236, 206))
            if kind == 'anglerfish':
                part((0, .43, .25), (.045, .5, .045), rgb)
                light = part((0, .66, .25), (.16, .16, .16), (161, 247, 193))
                light.set_shader_input('material_glow', 1.)
        if kind != 'jellyfish':
            for side in (-1, 1):
                eel = kind in ('eel', 'electric_eel')
                part((side*(.14 if eel else .19), .1, .78 if eel else .34 if kind != 'crab' else .2),
                     (.075, .075, .08), (15, 22, 30))

    def swim(self, dt):
        import player.player_controller as pc
        import world.world as w
        from systems import gameplay as gp
        from world.terrain import profile
        self.phase += dt*3
        self.turn_timer -= dt
        self.sting_timer = max(0., self.sting_timer-dt)
        if self.turn_timer <= 0:
            self.heading += random.uniform(-1, 1)
            self.turn_timer = random.uniform(1, 4)
        distance = (self.position-pc.player.position).length()
        speed = self.speed
        if distance < 4 and self.kind in ('fish', 'reef_fish', 'squid'):
            delta = self.position-pc.player.position
            self.heading = math.atan2(delta.x, delta.z)
            speed *= 1.7
        if distance < 5 and self.kind in ('eel', 'electric_eel') and pc.player_in_water():
            delta = pc.player.position-self.position
            self.heading = math.atan2(delta.x, delta.z)
        dy = math.sin(self.phase*.4)*.2
        if self.kind == 'jellyfish':
            dy = math.sin(self.phase)*.28
            self.body.scale_x = self.body.scale_z = .75+math.sin(self.phase)*.09
        candidate = self.position+Vec3(math.sin(self.heading)*speed, dy, math.cos(self.heading)*speed)*dt
        if self.kind in ('anglerfish', 'eel', 'electric_eel'):
            floor = profile(math.floor(candidate.x), math.floor(candidate.z), w.current_seed)[1]
            low, high = swim_height_range(self.kind, floor)
            if high < low:
                self.heading += math.pi*.65
                candidate = Vec3(self.position)
            else:
                candidate.y = max(low, min(high, candidate.y))
        if self.kind == 'crab':
            bx, bz = math.floor(candidate.x), math.floor(candidate.z)
            for y in range(math.floor(self.y)+1, math.floor(self.y)-3, -1):
                if block_is_solid(w.world.get((bx, y, bz), 0)):
                    candidate.y = y+1.25
                    break
        if swimmable(candidate, .18 if self.kind == 'crab' else .3):
            self.position = candidate
        else:
            self.heading += math.pi*.65
        self.rotation_y = math.degrees(self.heading)
        for i, limb in enumerate(self.appendages):
            if self.kind in ('eel', 'electric_eel'):
                segment = getattr(limb, 'eel_segment', None)
                if segment is not None:
                    limb.x = segment.x
                    limb.rotation_y = segment.rotation_y
                else:
                    limb.x = math.sin(self.phase*2-i*.65)*(.05+i*.018)
                    limb.rotation_y = math.cos(self.phase*2-i*.65)*18
            else:
                limb.rotation_z = math.sin(self.phase+i*.8)*18
        if self.kind == 'jellyfish' and distance < 1 and self.sting_timer <= 0:
            gp.damage(2, 'jellyfish')
            self.sting_timer = 1.5
        if self.kind in ('eel', 'electric_eel') and pc.player_in_water() and self.sting_timer <= 0:
            electric = self.kind == 'electric_eel'
            if distance < (2.2 if electric else 1.2):
                gp.damage(4 if electric else 2, self.kind)
                self.sting_timer = 1.5


def spawn():
    import world.world as w
    import player.player_controller as pc
    from world.terrain import profile
    from world.dimensions import is_shadow
    if w.world_root is None or is_shadow():
        return
    for _ in range(10):
        x, z = math.floor(pc.player.x+random.uniform(-30, 30)), math.floor(pc.player.z+random.uniform(-30, 30))
        if w.streaming_active and (x//16, z//16) not in w.generated_chunks:
            continue
        biome, h = profile(x, z, w.current_seed)
        if biome not in HABITATS or h > WATER_LEVEL-4:
            continue
        kind = random.choice(HABITATS[biome])
        low, high = swim_height_range(kind, h)
        if high < low:
            continue
        y = h+1.25 if kind == 'crab' else random.uniform(low, high)
        pos = Vec3(x+.5, y, z+.5)
        if not swimmable(pos):
            continue
        for i in range(min(3 if kind in ('fish', 'reef_fish') else 1, MAX_AQUATIC-len(aquatic_list))):
            place = pos+Vec3(i*.8, 0, i*.6)
            if swimmable(place):
                aquatic_list.append(SeaCreature(place, kind))
        return


def update(dt):
    global _spawn_timer, _attack_timer
    import world.world as w
    import player.player_controller as pc
    dt = min(max(0., dt), .1)
    _attack_timer = max(0., _attack_timer-dt)
    for animal in tuple(aquatic_list):
        if (animal.position-pc.player.position).length_squared() > 75**2 or (
                w.streaming_active and (math.floor(animal.x)//16, math.floor(animal.z)//16) not in w.generated_chunks):
            aquatic_list.remove(animal)
            w.enqueue_destroy(animal)
        else:
            animal.swim(dt)
    _spawn_timer -= dt
    if _spawn_timer <= 0 and len(aquatic_list) < MAX_AQUATIC:
        _spawn_timer = 1.6
        spawn()


def try_attack():
    global _attack_timer
    if not aquatic_list:
        return False
    from ursina import camera
    from world.voxel_raycast import raycast_blocks
    from systems import gameplay as gp
    import world.world as w
    wall = raycast_blocks(camera.world_position, camera.forward, 4)
    for animal in sorted(aquatic_list, key=lambda a: (a.position-camera.world_position).length_squared()):
        delta = animal.position-camera.world_position
        along = delta.dot(camera.forward)
        if 0 < along < 4 and (delta-camera.forward*along).length() < .7 and (not wall.hit or wall.distance > along):
            if _attack_timer > 0:
                return True
            _attack_timer = .45
            animal.health -= 2
            from systems import sounds
            sounds.play('mob/death' if animal.health <= 0 else 'mob/fish_hit', position=animal.position, external=True)
            animal.heading += math.pi
            if animal.health <= 0:
                aquatic_list.remove(animal)
                w.enqueue_destroy(animal)
                from blocks.block_definitions import ITEM_BLUE_DYE_ID, ITEM_MEAT_ID
                gp.add({'crab': ITEM_PEARL_ID, 'jellyfish': ITEM_BLUE_DYE_ID,
                        'turtle': ITEM_MEAT_ID}.get(animal.kind, ITEM_FISH_ID))
            return True
    return False
