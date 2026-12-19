import random, math
from ursina import *
from ursina.shaders import unlit_shader
from blocks.world_shader import world_shader
import world.world as w
from blocks.block_definitions import (B, block_is_solid, SHEEP_PICK_DIST, ITEM_GRASS_ROD_ID,
    BID_DANDELION, DONER_SPIT_ID, WORLD_MIN_Y, base_content,
    ITEM_DONER_ID, ITEM_PURPLE_DONER_ID, purple_content, block_height)
import player.player_controller as pc
import systems.gameplay as gp
from systems import item_state

sheep_list = []
doner_list = []
spit_pickup_list = []
SHEEP_DANDELIONS_TO_BURST = 50
SHEEP_GROWTH_PER_FLOWER = 0.006
SHEEP_TOP_OFFSET = 1.08
SHEEP_RIDE_RADIUS = 0.72
SHEEP_RIDE_Y_TOLERANCE = 0.35
SHEEP_FOLLOW_DISTANCE = 12.0
SHEEP_STOP_DISTANCE = 1.7
SHEEP_RIDDEN_SPEED = 3.0
SHEEP_FOLLOW_SPEED = 1.6
SHEEP_MAX_STEP = 1.1
SHEEP_RADIUS_X = 0.45
SHEEP_RADIUS_Z = 0.55
SHEEP_COLLISION_SKIN = 0.001
PROPELLER_SHEEP_CHANCE = 0.01
PROPELLER_FLIGHT_TIME = 10.0
PROPELLER_FLIGHT_HEIGHT = 40.0
PROPELLER_MIN_RPM = 1.0
PROPELLER_MAX_RPM = 50.0
PROPELLER_MAX_RPM_TIME = 9.0
_natural_spawn_remaining = 0.
MAX_NATURAL_SHEEP = 24


def update_natural_spawning(dt):
    global _natural_spawn_remaining
    from world import dimensions, chunks
    if dimensions.active != 'overworld' or pc.player is None:
        return
    _natural_spawn_remaining -= max(0., dt)
    if _natural_spawn_remaining > 0:
        return
    _natural_spawn_remaining = 4.
    for s in tuple(sheep_list):
        if getattr(s, 'natural', False) and (s.position-pc.player.position).length_squared() > 100**2:
            remove_sheep(s)
    if len(sheep_list) >= MAX_NATURAL_SHEEP:
        return
    if spawn_pasture_sheep():
        return
    for _ in range(18):
        angle, radius = random.uniform(0, math.tau), random.uniform(12, 30)
        x, z = pc.player.x+math.sin(angle)*radius, pc.player.z+math.cos(angle)*radius
        if not w.world_contains(x, z, .7):
            continue
        if w.streaming_active and chunks.pos_to_chunk(x, z) not in w.generated_chunks:
            continue
        y = w.solid_ground_y(x, z)
        bid = base_content(w.world.get((math.floor(x), math.floor(y)-1, math.floor(z)), 0))
        from blocks.block_definitions import LIQUID_IDS
        if bid not in (B('grass'), B('dirt'), B('snow')) or abs(y-pc.player.y) > 20:
            continue
        if any(w.world.get((math.floor(x), math.floor(y)+dy, math.floor(z)), 0) in LIQUID_IDS for dy in (0, 1)):
            continue
        if not sheep_can_stand_at(x, y, z) or any(distance_xz(s.position, Vec3(x, y, z)) < 2 for s in sheep_list):
            continue
        s = Sheep(Vec3(x, y, z))
        s.natural = True
        sheep_list.append(s)
        if len(sheep_list) >= MAX_NATURAL_SHEEP:
            break
        if sum(1 for a in sheep_list if getattr(a, 'natural', False)) % 3 == 0:
            break

def spawn_pasture_sheep():
    """Populate loaded, intact village pastures using the normal animal lifecycle."""
    from world import villages
    added = False
    for v in villages.nearby(pc.player.x, pc.player.z, w.current_seed, 60):
        x0, x1, z0, z1 = villages.PASTURE
        if w.streaming_active and any(
                (cx, cz) not in w.generated_chunks
                for cx in range((v.x+x0)//16, (v.x+x1)//16+1)
                for cz in range((v.z+z0)//16, (v.z+z1)//16+1)):
            continue
        if any(w.world.get(pos, 0) != bid for pos, bid in villages.pasture_fence(v)):
            continue
        count = sum(v.x+x0 < s.position.x < v.x+x1+1
                    and v.z+z0 < s.position.z < v.z+z1+1
                    and abs(s.position.y-(v.y+1)) < 2 for s in sheep_list)
        for dx, dz in villages.PASTURE_SHEEP:
            if count >= len(villages.PASTURE_SHEEP) or len(sheep_list) >= MAX_NATURAL_SHEEP:
                break
            x, y, z = v.x+dx+.5, v.y+1, v.z+dz+.5
            if base_content(w.world.get((math.floor(x), v.y, math.floor(z)), 0)) != B('grass'):
                continue
            if not sheep_can_stand_at(x, y, z) or any(
                    distance_xz(s.position, Vec3(x, y, z)) < 2 for s in sheep_list):
                continue
            s = Sheep(Vec3(x, y, z), propeller=False)
            s.natural = True
            sheep_list.append(s)
            count += 1
            added = True
    return added


def ground_height_at(x, z):
    return w.solid_ground_y(x, z)


def sheep_footprint_cells(x, z):
    min_x = math.floor(x - SHEEP_RADIUS_X + SHEEP_COLLISION_SKIN)
    max_x = math.floor(x + SHEEP_RADIUS_X - SHEEP_COLLISION_SKIN)
    min_z = math.floor(z - SHEEP_RADIUS_Z + SHEEP_COLLISION_SKIN)
    max_z = math.floor(z + SHEEP_RADIUS_Z - SHEEP_COLLISION_SKIN)
    for bx in range(min_x, max_x + 1):
        for bz in range(min_z, max_z + 1):
            yield bx, bz


def sheep_ground_height_at(x, z):
    # Step up as soon as the footprint touches the higher block, and step
    # down only once the footprint has cleared it.
    return max(w.solid_ground_y(bx, bz) for bx, bz in sheep_footprint_cells(x, z))


def sheep_can_stand_at(x, y, z):
    if not w.world_contains(x, z, max(SHEEP_RADIUS_X, SHEEP_RADIUS_Z)):
        return False
    min_y = int(math.floor(y + 0.05))
    max_y = int(math.floor(y + 1.18))

    for bx, bz in sheep_footprint_cells(x, z):
        for by in range(min_y, max_y + 1):
            bid = w.world.get((bx, by, bz), 0)
            if block_is_solid(bid) and by + block_height(bid) > y + SHEEP_COLLISION_SKIN:
                return False
    return True


def local_footing(x, y, z, max_step=SHEEP_MAX_STEP):
    """Footprint-wide local steps also work beneath cave roofs."""
    tops = []
    for bx, bz in sheep_footprint_cells(x, z):
        for by in range(math.floor(y-max_step)-1, math.floor(y+max_step)+1):
            bid = w.world.get((bx, by, bz), 0)
            top = by + block_height(bid)
            if block_is_solid(bid) and abs(top-y) <= max_step:
                tops.append(top)
    if not tops:
        return None
    top = max(tops)
    return top if sheep_can_stand_at(x, top, z) else None

def player_holding_lure():
    return w.selected_block == ITEM_GRASS_ROD_ID and gp.available(ITEM_GRASS_ROD_ID)

def sheep_top_y(sheep_obj):
    return sheep_obj.y + SHEEP_TOP_OFFSET

def player_standing_on_sheep(sheep_obj):
    if pc.player.vertical_velocity > 0.1:
        return False

    top_y = sheep_top_y(sheep_obj)
    if not (top_y - SHEEP_RIDE_Y_TOLERANCE <= pc.player.y <= top_y + SHEEP_RIDE_Y_TOLERANCE):
        return False

    return distance_xz(Vec3(pc.player.x, 0, pc.player.z), Vec3(sheep_obj.x, 0, sheep_obj.z)) <= SHEEP_RIDE_RADIUS

def player_over_sheep(sheep_obj, radius=SHEEP_RIDE_RADIUS):
    return distance_xz(Vec3(pc.player.x, 0, pc.player.z), Vec3(sheep_obj.x, 0, sheep_obj.z)) <= radius

def support_player_on_sheep(sheep_obj):
    pc.player.y = sheep_top_y(sheep_obj)
    pc.player.finish_fall()
    pc.player.grounded = True
    pc.player.air_time = 0
    pc.player.vertical_velocity = 0.0

class ExplosionEffect(Entity):
    def __init__(self, pos):
        from systems import sounds
        sounds.play('ambient/explosion', position=pos, radius=65., external=True)
        super().__init__(parent=w.mob_root, position=pos, model='quad',
                         texture=w.EXPLOSION_TEX, shader=unlit_shader,
                         color=color.white, scale=0.5, billboard=True,
                         double_sided=True)
        self.collider = None
        self.age = 0.0
        self.duration = 0.65

    def update(self):
        self.age += time.dt
        t = min(self.age / self.duration, 1.0)
        self.scale = 0.5 + t * 4.0
        self.rotation_z = t * 12.0
        self.color = color.rgba(255, 255, 255, int(255 * (1.0 - t)))
        if t >= 1.0:
            w.enqueue_destroy(self)

class DonerPickup(Entity):
    def __init__(self, pos, item_id=ITEM_DONER_ID):
        texture = w.PURPLE_DONER_TEX if item_id == ITEM_PURPLE_DONER_ID else w.DONER_TEX
        super().__init__(parent=w.mob_root, position=pos, model='quad',
                         texture=texture, shader=unlit_shader,
                         color=color.white, scale=0.7, billboard=True,
                         double_sided=True)
        self.base_y = pos.y
        self.item_id = item_id
        from blocks.block_definitions import ITEM_DEFS, SPECIAL_DONER_IDS
        if item_id in SPECIAL_DONER_IDS:
            self.color = color.rgb32(*ITEM_DEFS[item_id]['rgb'])
        self.age = 0.0
        self.collider = None

    def update(self):
        if not self.enabled or w.current_mode != "game" or not pc.player:
            return
        import ui.inventory as inv
        if inv.inventory_ui is not None and inv.inventory_ui.enabled:
            return
        self.age += time.dt
        if self.age >= item_state.FOOD_LIFETIME:
            self.enabled = False
            if self in doner_list:
                doner_list.remove(self)
            w.enqueue_destroy(self)
            return
        self.rotation_z = math.sin(self.age * 2.5) * 8.0
        self.y = self.base_y + math.sin(self.age * 3.5) * 0.08
        if (self.world_position - pc.player.world_position).length() <= 1.0:
            self.enabled = False
            pc.collect_doner(getattr(self, 'item_id', ITEM_DONER_ID), fresh_for=item_state.FOOD_LIFETIME - self.age)
            if self in doner_list:
                doner_list.remove(self)
            w.enqueue_destroy(self)

def pickup_ground_height_at(pos):
    # Search below the drop so cave ceilings cannot lift pickups to the surface.
    x, z = math.floor(pos.x), math.floor(pos.z)
    for y in range(math.floor(pos.y), WORLD_MIN_Y - 1, -1):
        if block_is_solid(w.world.get((x, y, z), 0)):
            return y + 1.0
    return pos.y


def spawn_doner(pos, item_id=ITEM_DONER_ID):
    ground_y = pickup_ground_height_at(pos)
    position = Vec3(pos.x, ground_y + 0.4, pos.z)
    pickup = DonerPickup(position, item_id) if item_id != ITEM_DONER_ID else DonerPickup(position)
    doner_list.append(pickup)

class SpitPickup(Entity):
    def __init__(self, pos):
        from world import dimensions
        block_id = purple_content(DONER_SPIT_ID) if dimensions.is_shadow() else DONER_SPIT_ID
        super().__init__(parent=w.mob_root, position=pos, model='quad', texture=w.get_block_texture(block_id),
                         shader=unlit_shader, color=color.white, scale=(0.45, 0.9),
                         billboard=True, double_sided=True)
        self.block_id = block_id
        self.base_y = pos.y
        self.age = 0.0
        self.collider = None

    def update(self):
        if not self.enabled or w.current_mode != "game" or not pc.player:
            return
        self.age += time.dt
        self.y = self.base_y + math.sin(self.age * 3.0) * 0.08
        self.rotation_z = math.sin(self.age * 2.0) * 5.0
        if (self.world_position - pc.player.world_position).length() <= 1.15:
            gp.add(self.block_id)
            from systems import sounds
            sounds.play('inventory/pickup')
            w.selected_block = self.block_id
            try:
                import ui.menu as menu
                menu.update_sel_text()
            except Exception:
                pass
            if self in spit_pickup_list:
                spit_pickup_list.remove(self)
            self.enabled = False
            w.enqueue_destroy(self)

def spawn_spit_pickup(pos):
    ground_y = pickup_ground_height_at(pos)
    pickup = SpitPickup(Vec3(pos.x, ground_y + 0.6, pos.z))
    spit_pickup_list.append(pickup)

class Sheep(Entity):
    def __init__(self, pos=Vec3(0,1,0), propeller=None, propeller_elapsed=0.0, flowers_eaten=0):
        super().__init__(parent=w.mob_root, position=pos)
        self.is_sheep = True
        self.speed = 0.8
        self.flowers_eaten = max(0, int(flowers_eaten))
        self.eat_cooldown = random.uniform(0.0, 0.5)
        self.turn_timer = random.uniform(1.0, 3.0)
        self.dir = Vec3(random.uniform(-1,1), 0, random.uniform(-1,1))
        if self.dir.length() < 0.01: self.dir = Vec3(1,0,0)
        self.dir = self.dir.normalized()

        self.body = Entity(parent=self, model='cube', scale=(0.9,0.7,1.2), y=0.7,
                          color=color.white, shader=world_shader, texture=w.SHEEP_BODY_TEX, collider='box')
        self.body.is_sheep_part = True; self.body.sheep_owner = self

        self.head = Entity(parent=self, model='cube', scale=(0.38,0.38,0.38), position=(0,0.85,0.78),
                          color=color.white, shader=world_shader, texture=w.SHEEP_HEAD_TEX, collider='box')
        self.head.is_sheep_part = True; self.head.sheep_owner = self

        self.face = Entity(parent=self, model='quad', scale=(0.38,0.38), position=(0,0.85,0.98),
                          color=color.white, shader=world_shader, texture=w.SHEEP_FACE_TEX, double_sided=True)
        self.face.is_sheep_part = True; self.face.sheep_owner = self

        leg_pos = [(-0.25,0.25,-0.35),(0.25,0.25,-0.35),(-0.25,0.25,0.35),(0.25,0.25,0.35)]
        self.legs = []
        for p in leg_pos:
            leg = Entity(parent=self, model='cube', scale=(0.14,0.5,0.14), position=p,
                        color=color.white, shader=world_shader, texture=w.SHEEP_LEG_TEX, collider='box')
            leg.is_sheep_part = True; leg.sheep_owner = self
            self.legs.append(leg)
        self.walk_phase = random.uniform(0, math.tau)
        self.has_propeller = random.random() < PROPELLER_SHEEP_CHANCE if propeller is None else bool(propeller)
        self.propeller_active = self.has_propeller
        self.propeller_elapsed = max(0.0, float(propeller_elapsed))
        self.propeller_start_y = self.y - PROPELLER_FLIGHT_HEIGHT * min(self.propeller_elapsed / PROPELLER_FLIGHT_TIME, 1.0)
        self.propeller_spin = 0.0
        self.propeller_root = None
        if self.has_propeller:
            self.make_propeller()
        self.apply_growth()

    def apply_growth(self):
        growth = 1.0 + self.flowers_eaten * SHEEP_GROWTH_PER_FLOWER
        self.scale = (growth, 1.0 + (growth - 1.0) * 0.35, growth)

    def try_eat_dandelion(self, dt):
        self.eat_cooldown = max(0.0, self.eat_cooldown - dt)
        if self.eat_cooldown > 0:
            return False
        cx, cy, cz = int(round(self.x)), int(math.floor(self.y)), int(round(self.z))
        for dx in (-1, 0, 1):
            for dz in (-1, 0, 1):
                for dy in (0, 1):
                    pos = (cx + dx, cy + dy, cz + dz)
                    if base_content(w.world.get(pos)) != BID_DANDELION:
                        continue
                    if distance_xz(Vec3(*pos), self.position) > 1.45:
                        continue
                    w.set_block(*pos, 0)
                    self.flowers_eaten += 1
                    self.eat_cooldown = 0.65
                    self.apply_growth()
                    if self.flowers_eaten >= SHEEP_DANDELIONS_TO_BURST:
                        ExplosionEffect(self.world_position + Vec3(0, 0.6, 0))
                        spawn_spit_pickup(self.world_position)
                        remove_sheep(self)
                        return True
                    return False
        return False

    def make_propeller(self):
        self.propeller_root = Entity(parent=self, position=(0, 1.18, -0.08), scale=1.0)
        hub = Entity(parent=self.propeller_root, model='cube', scale=(0.18, 0.08, 0.18),
                     color=color.dark_gray, shader=unlit_shader)
        blade_a = Entity(parent=self.propeller_root, model='cube', scale=(1.15, 0.035, 0.12),
                         color=color.light_gray, shader=unlit_shader)
        blade_b = Entity(parent=self.propeller_root, model='cube', scale=(0.12, 0.035, 1.15),
                         color=color.light_gray, shader=unlit_shader)
        mast = Entity(parent=self, model='cube', position=(0, 1.02, -0.08), scale=(0.08, 0.26, 0.08),
                      color=color.gray, shader=unlit_shader)
        for part in (self.propeller_root, hub, blade_a, blade_b, mast):
            part.collider = None
            part.is_sheep_part = True
            part.sheep_owner = self

    def propeller_rpm(self):
        t = min(self.propeller_elapsed / PROPELLER_MAX_RPM_TIME, 1.0)
        eased = t * t * (3.0 - 2.0 * t)
        return PROPELLER_MIN_RPM + (PROPELLER_MAX_RPM - PROPELLER_MIN_RPM) * eased

    def update_propeller_flight(self, dt):
        if not self.propeller_active:
            return False

        self.propeller_elapsed += dt
        t = min(self.propeller_elapsed / PROPELLER_FLIGHT_TIME, 1.0)
        self.y = self.propeller_start_y + PROPELLER_FLIGHT_HEIGHT * t
        self.propeller_spin = (self.propeller_spin + self.propeller_rpm() * 6.0 * dt) % 360.0
        if self.propeller_root:
            self.propeller_root.rotation_y = self.propeller_spin

        leg_angle = math.sin(self.propeller_elapsed * 18.0) * 24.0
        for i, leg in enumerate(self.legs):
            leg.rotation_x = leg_angle if i % 2 == 0 else -leg_angle

        if self.propeller_elapsed >= PROPELLER_FLIGHT_TIME:
            ExplosionEffect(self.world_position)
            remove_sheep(self)
        return True

    def choose_new_direction(self):
        angle = random.uniform(0, math.tau)
        self.dir = Vec3(math.cos(angle), 0, math.sin(angle)).normalized()
        self.turn_timer = random.uniform(1.5, 4.0)

    def update_sheep(self, dt):
        if self.update_propeller_flight(dt):
            return
        if self.try_eat_dandelion(dt):
            return

        riding_before_move = player_standing_on_sheep(self)
        old_pos = Vec3(self.x, self.y, self.z)

        move_speed = self.speed
        controlled = False
        moved = False

        if riding_before_move and player_holding_lure():
            look_dir = Vec3(camera.forward.x, 0, camera.forward.z)
            if look_dir.length() > 0.01:
                self.dir = look_dir.normalized()
                move_speed = SHEEP_RIDDEN_SPEED
                controlled = True
        elif player_holding_lure():
            to_player = Vec3(pc.player.x - self.x, 0, pc.player.z - self.z)
            dist_to_player = to_player.length()
            if SHEEP_STOP_DISTANCE < dist_to_player <= SHEEP_FOLLOW_DISTANCE:
                self.dir = to_player.normalized()
                move_speed = SHEEP_FOLLOW_SPEED
                controlled = True

        if not controlled:
            self.turn_timer -= dt
            if self.turn_timer <= 0: self.choose_new_direction()
        elif player_holding_lure():
            self.lure_use_elapsed = getattr(self, 'lure_use_elapsed', 0.0) + dt
            if self.lure_use_elapsed >= 1.0:
                item_state.wear(ITEM_GRASS_ROD_ID)
                self.lure_use_elapsed %= 1.0

        nx = self.x + self.dir.x * move_speed * dt
        nz = self.z + self.dir.z * move_speed * dt
        ng = sheep_ground_height_at(nx, nz)
        height_delta = ng - self.y

        can_move_height = abs(height_delta) <= SHEEP_MAX_STEP or (riding_before_move and height_delta < -SHEEP_MAX_STEP)
        # Sheep can climb ordinary terrain, but cannot step onto fences or shut gates.
        if height_delta > SHEEP_COLLISION_SKIN and any(
                base_content(w.world.get((bx, math.floor(ng)-1, bz), 0))
                in (B('oak_fence'), B('oak_gate')) for bx, bz in sheep_footprint_cells(nx, nz)):
            can_move_height = False

        if can_move_height and sheep_can_stand_at(nx, ng, nz):
            self.x = nx; self.z = nz; self.y = ng
            moved = True
        elif not controlled:
            self.choose_new_direction()
        else:
            move_speed = 0.0

        if riding_before_move:
            pc.player.x += self.x - old_pos.x
            pc.player.z += self.z - old_pos.z
            pc.player.x, pc.player.z = w.clamp_to_world(pc.player.x, pc.player.z, pc.player.footprint_radius)
            if player_over_sheep(self):
                support_player_on_sheep(self)

        if player_standing_on_sheep(self):
            support_player_on_sheep(self)

        if distance_xz(Vec3(self.x,0,self.z), Vec3(pc.player.x,0,pc.player.z)) > 18:
            tp = Vec3(pc.player.x-self.x, 0, pc.player.z-self.z)
            if tp.length() > 0.01: self.dir = (-tp).normalized()
        if self.dir.length() > 0.01:
            self.rotation_y = math.degrees(math.atan2(self.dir.x, self.dir.z))
        previous_phase = self.walk_phase
        self.walk_phase += (move_speed if moved else 0.0) * dt * 10.0
        if moved and int(previous_phase/math.pi) != int(self.walk_phase/math.pi):
            from systems import sounds
            sounds.play('mob/hoof', .25, position=(self.x, self.y, self.z), radius=10., external=True, cooldown=.18)
        a = math.sin(self.walk_phase) * 20
        self.legs[0].rotation_x = a; self.legs[1].rotation_x = -a
        self.legs[2].rotation_x = -a; self.legs[3].rotation_x = a

def distance_xz(a, b):
    dx = a.x - b.x; dz = a.z - b.z
    return math.sqrt(dx*dx + dz*dz)

def spawn_sheep_near_player():
    for _ in range(16):
        sx = round(pc.player.x + random.randint(-3,3))
        sz = round(pc.player.z + random.randint(-3,3))
        if not w.world_contains(sx, sz, 0.55):
            continue
        sy = ground_height_at(sx, sz)
        if distance(Vec3(sx,sy,sz), pc.player.position) > 1.5:
            s = Sheep(Vec3(sx,sy,sz)); sheep_list.append(s); return
    sx, sz = w.clamp_to_world(round(pc.player.x + 2), round(pc.player.z), 1.0)
    s = Sheep(Vec3(sx, ground_height_at(sx, sz), sz))
    sheep_list.append(s)

def remove_sheep(sheep_obj, drop_doner=False):
    if sheep_obj not in sheep_list or not sheep_obj.enabled:
        return
    if drop_doner:
        from systems import sounds
        sounds.play('mob/death', position=sheep_obj.world_position, external=True)
        from world import dimensions
        if dimensions.is_shadow():
            spawn_doner(sheep_obj.world_position, ITEM_PURPLE_DONER_ID)
        else:
            spawn_doner(sheep_obj.world_position)
    if sheep_obj in sheep_list: sheep_list.remove(sheep_obj)
    sheep_obj.enabled = False
    w.enqueue_destroy(sheep_obj)


def strike_by_lightning(sheep_obj):
    """One strike kills the sheep and leaves exactly one ordinary/native doner."""
    if sheep_obj not in sheep_list or not sheep_obj.enabled:
        return False
    LightningEffect(sheep_obj.world_position)
    remove_sheep(sheep_obj, drop_doner=True)
    return True


class LightningEffect(Entity):
    def __init__(self, pos):
        points = [pos + Vec3(0, .6, 0), pos + Vec3(.8, 7, .2),
                  pos + Vec3(-.6, 13, 0), pos + Vec3(.5, 24, -.5), pos + Vec3(0, 60, 0)]
        super().__init__(parent=w.mob_root, model=Mesh(vertices=points, mode='line', thickness=5),
                         shader=unlit_shader, color=color.rgb32(225, 239, 255), collider=None)
        self.age = 0

    def update(self):
        self.age += time.dt
        if self.age > .35:
            self.enabled = False
            w.enqueue_destroy(self)

def clear_sheep():
    global _natural_spawn_remaining
    _natural_spawn_remaining = 0.
    for s in list(sheep_list): remove_sheep(s)


def clear_pickups():
    for pickups in (doner_list, spit_pickup_list):
        for pickup in pickups:
            w.enqueue_destroy(pickup)
        pickups.clear()

def ray_hit_sheep():
    return raycast(camera.world_position, camera.forward, distance=SHEEP_PICK_DIST,
                   ignore=(pc.player, w.ground_plane, pc.highlight, w.world_root))

def get_looked_at_sheep():
    hit = ray_hit_sheep()
    if not hit.hit: return None
    ent = hit.entity
    if ent is None: return None
    if getattr(ent, "is_sheep", False): return ent
    owner = getattr(ent, "sheep_owner", None)
    if owner and getattr(owner, "is_sheep", False): return owner
    return None
