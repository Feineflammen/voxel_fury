"""Human villagers, bounded walking and persistent inventories of trade offers."""
import math
from dataclasses import dataclass
from ursina import Entity, Vec3, color, camera, held_keys
from ursina.shaders import unlit_shader
from blocks.block_definitions import (B, ITEM_IRON_ID, ITEM_COAL_ID, ITEM_COPPER_ID,
    ITEM_BREAD_ID, ITEM_FIBER_ID, ITEM_LEATHER_ID, ITEM_MEAT_ID,
    ITEM_IRON_PICKAXE_ID, ITEM_PARACHUTE_ID, ITEM_FISH_ID, block_is_solid, block_boxes)
from player.avatar import CharacterAvatar

residents = []
records = {}
_spawn_timer = 0.
_attack_remaining = 0.
MAX_ACTIVE = 40
ROLES = ('farmer', 'smith', 'merchant', 'resident', 'resident')
NAMES = ('Mara', 'Tarek', 'Lina', 'Noah', 'Ida', 'Emil', 'Nora', 'Jonas')


@dataclass(frozen=True)
class Offer:
    give: tuple
    receive: tuple


OFFERS = {
    'farmer': (Offer(((ITEM_IRON_ID, 1),), ((ITEM_BREAD_ID, 4),)),
               Offer(((ITEM_FIBER_ID, 6),), ((ITEM_IRON_ID, 1),)),
               Offer(((ITEM_MEAT_ID, 3),), ((ITEM_IRON_ID, 2),)),
               Offer(((ITEM_LEATHER_ID, 2),), ((ITEM_BREAD_ID, 5),))),
    'smith': (Offer(((ITEM_IRON_ID, 8),), ((ITEM_IRON_PICKAXE_ID, 1),)),
              Offer(((ITEM_COAL_ID, 4),), ((ITEM_IRON_ID, 1),)),
              Offer(((ITEM_COPPER_ID, 3),), ((ITEM_IRON_ID, 2),)),
              Offer(((ITEM_COAL_ID, 2), (ITEM_COPPER_ID, 2)), ((ITEM_LEATHER_ID, 3),))),
    'merchant': (Offer(((ITEM_IRON_ID, 18),), ((ITEM_PARACHUTE_ID, 1),)),
                 Offer(((ITEM_IRON_ID, 2),), ((B('glass'), 8),)),
                 Offer(((ITEM_FISH_ID, 4),), ((ITEM_IRON_ID, 2),)),
                 Offer(((ITEM_LEATHER_ID, 4),), ((ITEM_FIBER_ID, 12),))),
}


def clear():
    global _spawn_timer, _attack_remaining
    import world.world as w
    from ui import trading
    trading.close(resume=False)
    for person in residents:
        person.enabled = False
        w.enqueue_destroy(person)
    residents.clear()
    records.clear()
    _spawn_timer = 0.
    _attack_remaining = 0.


def walkable(x, y, z):
    import world.world as w
    if not w.world_contains(x, z, .3):
        return None
    for by in range(math.floor(y+1), math.floor(y-2), -1):
        bid = w.world.get((math.floor(x), by, math.floor(z)), 0)
        if not block_is_solid(bid):
            continue
        for lx, ly, lz, hx, hy, hz in block_boxes(bid, (math.floor(x), by, math.floor(z)), w.world.get):
            top = by+hy
            if abs(top-y) > 1.01:
                continue
            blocked = any(block_is_solid(w.world.get((math.floor(x+dx), math.floor(top+dy), math.floor(z+dz)), 0))
                          for dx in (-.26, .26) for dz in (-.26, .26) for dy in (.05, .85, 1.75))
            if not blocked:
                return top
    return None


class Villager(Entity):
    def __init__(self, key, v, index, pos):
        import world.world as w
        from player import appearance
        super().__init__(parent=w.mob_root, position=pos)
        self.key, self.village, self.index = key, v, index
        self.role = ROLES[index]
        self.name = NAMES[(v.x*7+v.z+index)%len(NAMES)]
        self.health = 20.
        self.phase = 0.
        self.turn_index = 0
        self.walk_timer = .5
        self.target = Vec3(pos)
        colors = {'farmer': (133, 158, 61), 'smith': (79, 90, 108),
                  'merchant': (73, 111, 173), 'resident': (160, 83, 100)}
        skin = dict(appearance.DEFAULT_APPEARANCE, shirt=colors[self.role],
                    skin=((211, 163, 119), (131, 84, 55), (232, 190, 152))[index%3],
                    hair=(61, 43, 34), pants=(51, 55, 69), shoes=(62, 45, 35),
                    hair_style='short' if index%2 else 'bald', eye_shape='square')
        self.avatar = CharacterAvatar(parent=self, skin=skin)
        # Human body, arms, legs and face; no animal geometry or sheep base class.
        if self.role in OFFERS:
            Entity(parent=self.avatar, model='cube', position=(0, .93, .155),
                   scale=(.40, .45, .035), color=color.rgb32(97, 69, 47), shader=unlit_shader)
        if self.role == 'farmer':
            Entity(parent=self.avatar.head, model='cube', y=.24, scale=(.72, .07, .68),
                   color=color.rgb32(211, 175, 80), shader=unlit_shader)
        if self.role == 'smith':
            Entity(parent=self.avatar.head, model='cube', y=.25, scale=(.51, .10, .50),
                   color=color.rgb32(67, 75, 86), shader=unlit_shader)

    def tick(self, dt):
        import player.player_controller as pc
        from systems import day_night
        from world.terrain import hash2
        self.walk_timer -= dt
        if self.walk_timer <= 0:
            self.turn_index += 1
            self.walk_timer = 3+hash2(self.index, int(self.phase*10), self.village.x)*3
            if day_night.is_night():
                from world.villages import HOUSES
                hx, hz = HOUSES[self.index%4]
                self.target = Vec3(self.village.x+hx, self.village.y+1, self.village.z+hz-4)
            else:
                angle = hash2(self.turn_index, self.index, self.village.z)*math.tau
                self.target = Vec3(self.village.x+math.sin(angle)*9, self.y,
                                   self.village.z+math.cos(angle)*9)
        delta = self.target-self.position
        delta.y = 0
        speed = min(1.25*dt, delta.length())
        if speed > .015:
            move = delta.normalized()*speed
            point = self.position+move
            floor = walkable(point.x, self.y, point.z)
            close_player = pc.player is not None and (point-pc.player.position).length() < .85
            close_other = any(other is not self and (point-other.position).length() < .65 for other in residents)
            if floor is not None and not close_player and not close_other:
                self.position = (point.x, floor, point.z)
                self.rotation_y = math.degrees(math.atan2(move.x, move.z))
                self.phase += speed*7
            else:
                self.walk_timer = 0
        for i in range(2):
            swing = math.sin(self.phase)*22 if speed > .015 else 0
            self.avatar.legs[i].rotation_x = swing if i == 0 else -swing
            self.avatar.arms[i].rotation_x = -swing if i == 0 else swing


def update(dt):
    global _spawn_timer, _attack_remaining
    import player.player_controller as pc
    import world.world as w
    from world import villages, dimensions, chunks
    if pc.player is None or dimensions.active != 'overworld':
        return
    dt = min(.1, max(0., dt))
    _attack_remaining = max(0., _attack_remaining-dt)
    _spawn_timer -= dt
    if _spawn_timer <= 0:
        _spawn_timer = 1.
        active_keys = {p.key for p in residents}
        for v in villages.nearby(pc.player.x, pc.player.z, w.current_seed, 75):
            for i, (dx, dz) in enumerate(((-4, -4), (4, -4), (4, 4), (-4, 4), (0, -7))):
                key = v.key+f':{i}'
                if key in active_keys or len(residents) >= MAX_ACTIVE:
                    continue
                old = records.get(key, {})
                if old.get('health', 20) <= 0:
                    continue
                pos = Vec3(*old.get('pos', (v.x+dx+.5, v.y+1, v.z+dz+.5)))
                if (pos-pc.player.position).length() > 96:
                    continue
                if w.streaming_active and chunks.pos_to_chunk(pos.x, pos.z) not in w.generated_chunks:
                    continue
                floor = walkable(pos.x, pos.y, pos.z)
                if floor is None:
                    continue
                person = Villager(key, v, i, Vec3(pos.x, floor, pos.z))
                person.rotation_y = old.get('yaw', 0)
                person.health = old.get('health', 20.)
                residents.append(person)
        for person in tuple(residents):
            if (person.position-pc.player.position).length() > 120:
                records[person.key] = serialize(person)
                residents.remove(person)
                person.enabled = False
                w.enqueue_destroy(person)
    for person in residents:
        person.tick(dt)


def bounds(person):
    p = person.position
    return p.x-.30, p.y, p.z-.30, p.x+.30, p.y+1.82, p.z+.30


def collides_player(x, y, z, radius, height, skin=.001):
    return any(lx < x+radius-skin and hx > x-radius+skin and ly < y+height-skin and hy > y+skin
               and lz < z+radius-skin and hz > z-radius+skin
               for lx, ly, lz, hx, hy, hz in (bounds(p) for p in residents))


def looked_at():
    from world.voxel_raycast import raycast_blocks, _box_hit
    wall = raycast_blocks(camera.world_position, camera.forward, 5)
    nearest, result = wall.distance if wall.hit else 5., None
    for person in residents:
        hit = _box_hit(camera.world_position, camera.forward, (0, 0, 0), 1, bounds(person))
        if hit is not None and 0 <= hit[0] < nearest:
            nearest, result = hit[0], person
    return result


def interact():
    from ui import trading
    from systems import gameplay as gp
    person = looked_at()
    if person is None:
        return False
    if held_keys['left shift'] or held_keys['right shift']:
        from systems import drag_race
        return drag_race.invite_villager(person)
    if person.role in OFFERS:
        trading.open(person)
    else:
        gp.message('villager_greeting', name=person.name)
        from systems import sounds
        sounds.play('trade/hello', position=person.position, external=True)
    return True


def try_attack():
    global _attack_remaining
    person = looked_at() if residents else None
    if person is None:
        return False
    if _attack_remaining <= 0:
        _attack_remaining = .4
        person.health = max(0., person.health-2)
        from systems import sounds
        sounds.play('mob/death' if person.health <= 0 else 'mob/hit', position=person.position, external=True)
        if person.health <= 0:
            import world.world as w
            records[person.key] = serialize(person)
            residents.remove(person)
            person.enabled = False
            w.enqueue_destroy(person)
    return True


def can_trade(person, index):
    from systems import gameplay as gp
    import player.player_controller as pc
    from world import dimensions
    offers = OFFERS.get(person.role, ())
    return (person in residents and person.health > 0 and dimensions.active == 'overworld'
            and type(index) is int and 0 <= index < len(offers) and pc.player is not None
            and (person.position-pc.player.position).length() <= 5
            and all(gp.available(iid, count) for iid, count in offers[index].give))


def trade(person, index):
    from systems import gameplay as gp
    if not can_trade(person, index):
        return False
    offer = OFFERS[person.role][index]
    for iid, count in offer.give:
        gp.consume(iid, count)
    for iid, count in offer.receive:
        gp.add(iid, count)
    return True


def serialize(person):
    return dict(key=person.key, village=[person.village.x, person.village.y, person.village.z, person.village.biome],
                index=person.index, pos=list(person.position), yaw=person.rotation_y, health=person.health)


def snapshot():
    result = dict(records)
    result.update({p.key: serialize(p) for p in residents})
    return list(result.values())


def restore(data):
    clear()
    import world.world as w
    from world import villages, dimensions
    if dimensions.active != 'overworld':
        return
    for entry in data[:4096] if isinstance(data, list) else []:
        try:
            coords, pos = entry['village'], [float(n) for n in entry['pos']]
            x, y, z = (int(n) for n in coords[:3])
            index, health, yaw = int(entry['index']), float(entry['health']), float(entry.get('yaw', 0))
            if (len(pos) != 3 or len(coords) != 4 or index not in range(5)
                    or not all(math.isfinite(n) for n in (*pos, health, yaw))
                    or not 0 <= health <= 20 or not w.world_contains(x, z, villages.RADIUS)
                    or not w.world_contains(pos[0], pos[2], .3) or abs(pos[1]-y) > 16
                    or math.hypot(pos[0]-x, pos[2]-z) > villages.RADIUS+5):
                continue
            v = villages.village(x//villages.CELL, z//villages.CELL, w.current_seed)
            if v is None or (v.x, v.y, v.z, v.biome) != (x, y, z, coords[3]):
                continue
            key = v.key+f':{index}'
            records[key] = dict(key=key, village=list(coords), index=index, pos=pos, health=health, yaw=yaw%360)
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
