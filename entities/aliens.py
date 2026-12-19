"""Planet-native goat herds with bounded spawning and persistent appearances."""
import math
import random
from functools import lru_cache
from PIL import Image
from ursina import Entity, Vec3, color
from ursina.shaders import unlit_shader
from blocks.world_shader import world_shader
from blocks.block_definitions import block_is_solid, LIQUID_IDS
from blocks.pixel_art import TILE_SIZE, pixel_texture

SPECIES = {
    'luna': ('crystal_goat', (151, 128, 190), (191, 135, 255)),
    'ares': ('rust_goat', (164, 81, 51), (255, 175, 53)),
    'frost': ('ice_goat', (177, 222, 235), (80, 227, 255)),
}
aliens = []
MAX_ALIENS = 12
_spawn_remaining = 0.
_attack_remaining = 0.
_frost_contact = 0.


@lru_cache(maxsize=12)
def goat_texture(body, variant):
    base, accent = SPECIES[body][1:]
    image = Image.new('RGB', (TILE_SIZE, TILE_SIZE))
    for y in range(TILE_SIZE):
        for x in range(TILE_SIZE):
            patch = ((x//3*11+y//3*17+variant*7) % 7)-3
            if body == 'frost':
                vein = (x-y+2*(y//4)+variant) % 8
                pixel = accent if vein == 0 else base
                shade = (13 if vein == 1 else -15 if vein == 7 else 0) + patch*3
            elif body == 'ares':
                seam = (x+3*(y//4)+variant) % 8
                pixel = accent if seam == 1 and y % 4 == 2 else base
                shade = (-29 if y % 4 == 0 or seam == 0 else 15 if y % 4 == 1 else 0) + patch*4
            else:
                facet = (x+y//2+variant*2) % 8
                pixel = accent if facet == 1 and y % 5 in (1, 2) else base
                shade = (-23, 16, 8, 8, 0, 0, -9, -15)[facet] + patch*4
            image.putpixel((x, y), tuple(max(0, min(255, c+shade)) for c in pixel))
    return pixel_texture(image)


class GoatAlien(Entity):
    def __init__(self, position, body, variant=0, yaw=0, health=8.):
        import world.world as w
        super().__init__(parent=w.mob_root, position=position, rotation_y=yaw)
        self.body_name, self.variant = body, variant
        self.kind = SPECIES[body][0]
        self.health = health
        self.phase = random.uniform(0, math.tau)
        self.wander_time = random.uniform(1., 4.)
        self.walking = True
        self.visual = Entity(parent=self)
        self.legs = []
        texture = goat_texture(body, variant)
        glow = color.rgb32(*SPECIES[body][2])
        def part(pos, scale, rgb=None, rotation=(0, 0, 0), glow_part=False):
            return Entity(parent=self.visual, model='cube', position=pos, scale=scale,
                          rotation=rotation, texture=None if rgb else texture,
                          color=color.rgb32(*rgb) if rgb else color.white,
                          shader=unlit_shader if glow_part else world_shader)
        part((0, .95, 0), (.82, .70, 1.12))
        part((0, 1.35, .57), (.43, .68, .43), rotation=(-18, 0, 0))
        part((0, 1.65, .72), (.58, .45, .48))
        part((0, 1.50, 1.02), (.40, .23, .24), (61, 71, 87))
        part((0, 1.23, .89), (.18, .32, .13))  # beard
        part((0, 1.06, -.70), (.18, .26, .35), rotation=(32, 0, 0))
        for side in (-1, 1):
            part((side*.41, 1.70, .65), (.36, .13, .23), rotation=(0, side*20, side*15))
            # Split, swept-back horns keep every species recognisably goat-like.
            for level in range(3):
                horn_tint = SPECIES[body][2] if body != 'ares' else (70+level*35, 44+level*20, 30)
                part((side*(.19+level*.045), 1.98+level*.17, .60-level*.10),
                     (.14-level*.02, .26, .14), horn_tint,
                     rotation=(-28, 0, side*18), glow_part=body != 'ares')
            for z in (-.36, .38):
                leg = part((side*.27, .46, z), (.19, .72, .20))
                self.legs.append(leg)
                part((side*.27, .12, z+.02), (.23, .18, .26), (46, 57, 78))
            # Wide alien eyes, each with a horizontal goat pupil.
            part((side*.297, 1.71, .83), (.04, .14, .21), SPECIES[body][2], glow_part=True)
            part((side*.321, 1.71, .83), (.018, .035, .15), (23, 26, 45), glow_part=True)
        if body == 'frost':
            for i in range(5):
                part((0, 1.44+(.10 if i % 2 else 0), -.45+i*.20), (.16, .40, .16),
                     (125, 236, 255), rotation=(0, 0, 12 if i % 2 else -12))
        elif body == 'ares':
            for side in (-1, 1):
                part((side*.43, 1.05, -.15), (.14, .43, .82), (104, 58, 41))
                part((side*.51, 1.10, -.15), (.03, .07, .58), (255, 173, 56), glow_part=True)
        else:
            for side in (-1, 1):
                part((side*.37, 1.45, -.30), (.23, .36, .23), (195, 149, 249), rotation=(0, 35, side*25))
        self.name = self.kind

    def tick(self, dt):
        from entities.sheep import local_footing
        import player.player_controller as pc
        rider = pc.player is not None and standing_on(self, pc.player)
        self.wander_time -= dt
        if self.wander_time <= 0:
            self.wander_time = random.uniform(2., 5.)
            self.rotation_y += random.uniform(-100, 100)
            self.walking = random.random() < .8
        if not self.walking:
            return
        angle = math.radians(self.rotation_y)
        speed = .85 if self.body_name == 'frost' else 1.15
        x, z = self.x+math.sin(angle)*speed*dt, self.z+math.cos(angle)*speed*dt
        y = local_footing(x, self.y, z)
        if y is None or not goat_clearance(x, y, z):
            self.rotation_y += 90
            return
        previous = Vec3(self.position)
        self.position = Vec3(x, y, z)
        if rider:
            target = pc.player.position+self.position-previous
            if not pc.player.collides_at(*target):
                pc.player.position = target
        self.phase += dt*8
        self.visual.y = abs(math.sin(self.phase))*(.10 if self.body_name == 'luna' else .04)
        for i, leg in enumerate(self.legs):
            leg.rotation_x = math.sin(self.phase)*(22 if i % 2 else -22)


def goat_clearance(x, y, z):
    import world.world as w
    from entities.sheep import sheep_can_stand_at
    return (sheep_can_stand_at(x, y, z) and
            not any(block_is_solid(w.world.get((math.floor(x), by, math.floor(z)), 0))
                    for by in range(math.floor(y+1.2), math.ceil(y+2.5))))


def spawn():
    import world.world as w
    import player.player_controller as pc
    from world import dimensions, chunks
    body = dimensions.active
    if body not in SPECIES or pc.player is None or len(aliens) >= MAX_ALIENS:
        return None
    for _ in range(12):
        angle, distance = random.uniform(0, math.tau), random.uniform(8, 23)
        x, z = pc.player.x+math.sin(angle)*distance, pc.player.z+math.cos(angle)*distance
        if not w.world_contains(x, z, .7):
            continue
        if w.streaming_active and chunks.pos_to_chunk(x, z) not in w.generated_chunks:
            continue
        y = w.solid_ground_y(x, z)
        if abs(y-pc.player.y) > 12 or not goat_clearance(x, y, z):
            continue
        if (w.world.get((math.floor(x), math.floor(y), math.floor(z)), 0) in LIQUID_IDS
                or not block_is_solid(w.world.get((math.floor(x), math.floor(y)-1, math.floor(z)), 0))):
            continue
        if any((goat.position-Vec3(x, y, z)).length() < 2 for goat in aliens):
            continue
        goat = GoatAlien(Vec3(x, y, z), body, random.randrange(3), random.uniform(0, 360))
        aliens.append(goat)
        return goat
    return None


def clear():
    global _spawn_remaining, _attack_remaining, _frost_contact
    import world.world as w
    for goat in aliens:
        goat.enabled = False
        w.enqueue_destroy(goat)
    aliens.clear()
    _spawn_remaining = 0.
    _attack_remaining = _frost_contact = 0.


def update(dt):
    global _spawn_remaining, _attack_remaining, _frost_contact
    import player.player_controller as pc
    from world import dimensions
    if dimensions.active not in SPECIES or pc.player is None:
        return
    contact_dt = max(0., dt)
    dt = min(.1, contact_dt)
    _attack_remaining = max(0., _attack_remaining-dt)
    if any(g.body_name == 'frost' and standing_on(g, pc.player) for g in aliens):
        _frost_contact += contact_dt
        while _frost_contact >= 1.-1e-8:
            from systems import gameplay as gp
            gp.damage(1, 'frost_goat')
            _frost_contact = max(0., _frost_contact-1.)
    else:
        _frost_contact = 0.
    _spawn_remaining -= dt
    if _spawn_remaining <= 0:
        _spawn_remaining = 2.
        spawn()
    for goat in tuple(aliens):
        distance = (goat.position-pc.player.position).length_squared()
        if distance > 96**2:
            import world.world as w
            aliens.remove(goat)
            goat.enabled = False
            w.enqueue_destroy(goat)
        elif distance < 48**2:
            goat.tick(dt)


def snapshot():
    return [dict(pos=list(g.position), body=g.body_name, variant=g.variant, yaw=g.rotation_y,
                 health=getattr(g, 'health', 8.)) for g in aliens]


def restore(data):
    clear()
    import world.world as w
    from world import dimensions
    for entry in data[:MAX_ALIENS] if isinstance(data, list) else []:
        try:
            body = entry['body']
            position = [float(n) for n in entry['pos']]
            yaw = float(entry.get('yaw', 0))
            variant = int(entry.get('variant', 0))
            health = float(entry.get('health', 8.))
            if (body != dimensions.active or body not in SPECIES or len(position) != 3
                    or not all(math.isfinite(n) for n in (*position, yaw, health)) or not 0 < health <= 8 or variant not in range(3)
                    or not -32 <= position[1] <= 50000 or not w.world_contains(position[0], position[2], .7)):
                continue
            if goat_clearance(*position):
                goat = GoatAlien(Vec3(*position), body, variant, yaw % 360)
                goat.health = health
                aliens.append(goat)
        except (KeyError, TypeError, ValueError, OverflowError):
            continue


def collision_boxes(goat):
    """The same body/head volumes support feet, block walking and receive hits."""
    c, s = math.cos(math.radians(goat.rotation_y)), math.sin(math.radians(goat.rotation_y))
    ex, ez = abs(c)*.43+abs(s)*.58, abs(s)*.43+abs(c)*.58
    yield (goat.x-ex, goat.y, goat.z-ez, goat.x+ex, goat.y+1.32, goat.z+ez)
    hx, hz = goat.x+s*.75, goat.z+c*.75
    yield (hx-.30, goat.y+1.32, hz-.30, hx+.30, goat.y+1.90, hz+.30)


def collides_player(x, y, z, radius, height, skin=.001):
    return any(lx < x+radius-skin and hx > x-radius+skin and ly < y+height-skin and hy > y+skin
               and lz < z+radius-skin and hz > z-radius+skin
               for goat in aliens for lx, ly, lz, hx, hy, hz in collision_boxes(goat))


def standing_on(goat, player):
    if getattr(player, 'vertical_velocity', 0) > .1:
        return False
    r = player.footprint_radius
    return any(abs(player.y-hy) < .08 and lx < player.x+r and hx > player.x-r
               and lz < player.z+r and hz > player.z-r
               for lx, ly, lz, hx, hy, hz in collision_boxes(goat))


def looked_at():
    from ursina import camera
    from world.voxel_raycast import _box_hit, raycast_blocks
    wall = raycast_blocks(camera.world_position, camera.forward, 4.5)
    nearest, result = wall.distance if wall.hit else 4.5, None
    for goat in aliens:
        for bounds in collision_boxes(goat):
            hit = _box_hit(camera.world_position, camera.forward, (0, 0, 0), 1, bounds)
            if hit is not None and 0 <= hit[0] < nearest:
                nearest, result = hit[0], goat
    return result


def attack(goat):
    global _attack_remaining
    from systems import gameplay as gp, item_state
    from blocks.block_definitions import PICKAXE_TIERS, ALIEN_DONER_IDS
    import world.world as w
    import player.player_controller as pc
    if goat not in aliens or _attack_remaining > 0:
        return False
    if (goat.position-pc.player.position).length() > 4.5:
        return False
    from entities.hostiles import line_clear
    if not line_clear(pc.player.position+Vec3(0, 1.2, 0), goat.position+Vec3(0, 1, 0)):
        return False
    _attack_remaining = .35
    tier = PICKAXE_TIERS.get(w.selected_block, 0) if gp.available(w.selected_block) else 0
    if tier:
        item_state.wear(w.selected_block)
    damage(goat, 2+tier*.75)
    return True


def damage(goat, amount):
    import world.world as w
    from blocks.block_definitions import ALIEN_DONER_IDS
    if goat not in aliens:
        return
    goat.health -= max(0., amount)
    if amount > 0:
        from systems import sounds
        sounds.play('mob/death' if goat.health <= 0 else 'mob/hit', position=goat.position, external=True)
    if goat.health <= 0:
        from entities.sheep import spawn_doner
        drop = dict(zip(('ares', 'frost', 'luna'), ALIEN_DONER_IDS))[goat.body_name]
        spawn_doner(goat.position, drop)
        aliens.remove(goat)
        goat.enabled = False
        w.enqueue_destroy(goat)


def try_attack():
    goat = looked_at() if aliens else None
    if goat is None:
        return False
    attack(goat)
    return True
