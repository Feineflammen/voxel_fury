import math
from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
from ursina.shaders import unlit_shader
import world.world as w
from blocks.block_definitions import (BLOCK_DEFS, PLACE_DIST, block_is_solid, WATER_ID, ITEM_GRASS_ROD_ID,
    FLOWER_IDS, BID_SUNFLOWER, SUNFLOWER_STEM_ID, SUNFLOWER_TOP_ID, DONER_SPIT_ID, B,
    ITEM_DEFS, ITEM_WATER_BUCKET_ID, ITEM_BUCKET_ID, ITEM_SHEEP_EGG_ID,
    ITEM_DONER_ID, ITEM_TREE_WAND_ID)
import systems.water as water
import systems.gameplay as gp
from systems import sounds
from blocks.block_definitions import (MATERIAL_ITEMS, ITEM_BREAD_ID, ITEM_MEAT_ID, DONER_SPIT_CAPACITY,
    LIQUID_IDS, CONDENSATE_ID, ITEM_CONDENSATE_BUCKET_ID, base_content, related_content,
    ITEM_PURPLE_DONER_ID, DONER_ITEM_IDS)
from blocks.block_definitions import (PICKAXE_TIERS, BED_IDS, CHAIR_IDS, TABLE_IDS, DONER_BED_ID,
                                      SNOW_LAYER_IDS, block_height)
from systems import chairs, item_state, tools, performance_debug
from blocks.block_definitions import ITEM_ROTTEN_DONER_ID, ITEM_EXPLOSIVE_DONER_ID, SPECIAL_DONER_IDS
from blocks.block_definitions import (block_boxes, LAVA_ID, ITEM_LAVA_BUCKET_ID, ITEM_BOAT_ID, ITEM_SUBMARINE_ID, SIGN_ID,
    ITEM_RIFT_SHARD_ID, ITEM_FISH_ID, ITEM_DRIED_KELP_ID)

player = None
_sneak_checker = None
_ceiling_checker = None
spawn_xz = Vec2(0, 0)
highlight = None
standing_camera_y = 1.62 #1.62
sneak_camera_drop = 1 / 3
hand_lure = None
view_rig = None
_hand_item_id = None
DEFAULT_JUMP_HEIGHT = 1.2
DONER_BOOST_DURATION = 5.0
DONER_FLIGHT_DURATION = 10.0
doner_boost_remaining = 0.0
doner_flight_remaining = 0.0
doners_eaten = 0
doner_meal_ages = []
doners_carried = 0

def eat_doner(iid=ITEM_DONER_ID):
    global doner_boost_remaining, doner_flight_remaining, doners_eaten, doners_carried
    if iid not in DONER_ITEM_IDS or not gp.consume(iid):
        return False
    sounds.play('player/eat')
    if iid == ITEM_ROTTEN_DONER_ID:
        gp.damage(1, 'rotten_doner')
        return True
    if iid == ITEM_EXPLOSIVE_DONER_ID:
        from entities.sheep import ExplosionEffect
        ExplosionEffect(player.world_position + Vec3(0, .7, 0))
        gp.damage(gp.health, 'explosive_doner')
        return True
    if iid == ITEM_PURPLE_DONER_ID:
        gp.grant_purple_doner()
        sounds.play('doner/shadow')
    from blocks.block_definitions import ALIEN_DONER_IDS
    if iid in ALIEN_DONER_IDS:
        effect = ('rust', 'frost', 'crystal')[ALIEN_DONER_IDS.index(iid)]
        gp.alien_effects[effect] = 45. if effect == 'frost' else 30.
        gp.eat(8)
        gp.message('effect_'+effect)
        return True
    gp.eat(8)
    sounds.play('doner/speed')
    doner_boost_remaining = DONER_BOOST_DURATION
    doner_meal_ages.append(0.0)
    doners_eaten = len(doner_meal_ages)
    if doners_eaten >= 3:
        doner_meal_ages.clear()
        doners_eaten = 0
        doner_flight_remaining = DONER_FLIGHT_DURATION
        sounds.play('doner/flight')
    return True

def update_doner_effects(dt):
    global doner_boost_remaining, doner_flight_remaining, doners_eaten
    was_active = doner_boost_remaining > 0 or doner_flight_remaining > 0
    doner_boost_remaining = max(0.0, doner_boost_remaining - dt)
    doner_flight_remaining = max(0.0, doner_flight_remaining - dt)
    if was_active and not (doner_boost_remaining > 0 or doner_flight_remaining > 0):
        sounds.play('doner/end')
    # Only meals inside the rolling time window count toward the next flight.
    doner_meal_ages[:] = [age + dt for age in doner_meal_ages
                          if age + dt < DONER_BOOST_DURATION]
    doners_eaten = len(doner_meal_ages)
    if player:
        player.jump_height = 3.2 if gp.alien_effects['crystal'] > 0 else 2.0 if doner_boost_remaining > 0 else DEFAULT_JUMP_HEIGHT

def doner_speed_active():
    return doner_boost_remaining > 0

def doner_flight_active():
    return doner_flight_remaining > 0

def solid_block_at(x, y, z):
    bid = w.world.get((int(x), int(y), int(z)), 0)
    return bid != 0 and block_is_solid(bid)


def player_touching_cactus():
    """Include contact with sides and tops, just outside the collision skin."""
    if player is None:
        return False
    radius = player.footprint_radius + .025
    for x in range(math.floor(player.x-radius), math.floor(player.x+radius)+1):
        for z in range(math.floor(player.z-radius), math.floor(player.z+radius)+1):
            for y in range(math.floor(player.y-.025), math.floor(player.y+player.height-.001)+1):
                if base_content(w.world.get((x, y, z), 0)) == B('cactus'):
                    return True
    return False

def block_would_intersect_player(x, y, z, bid):
    if not block_is_solid(bid):
        return False

    bx, by, bz = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
    r = player.footprint_radius
    skin = player.collision_skin

    player_min_x = player.x - r + skin
    player_max_x = player.x + r - skin
    player_min_y = player.y + skin
    player_max_y = player.y + player.height - skin
    player_min_z = player.z - r + skin
    player_max_z = player.z + r - skin

    return any(bx+lo_x < player_max_x and bx+hi_x > player_min_x
               and by+lo_y < player_max_y and by+hi_y > player_min_y
               and bz+lo_z < player_max_z and bz+hi_z > player_min_z
               for lo_x, lo_y, lo_z, hi_x, hi_y, hi_z in block_boxes(bid, (bx, by, bz), w.world.get))

def player_in_water(liquids=(WATER_ID,)):
    """Return True while any meaningful part of the player's body is in water."""
    if player is None:
        return False

    radius = player.footprint_radius
    skin = player.collision_skin
    min_x = int(math.floor(player.x - radius + skin))
    max_x = int(math.floor(player.x + radius - skin))
    min_y = int(math.floor(player.y + skin))
    max_y = int(math.floor(player.y + player.height - skin))
    min_z = int(math.floor(player.z - radius + skin))
    max_z = int(math.floor(player.z + radius - skin))

    for bx in range(min_x, max_x + 1):
        for by in range(min_y, max_y + 1):
            for bz in range(min_z, max_z + 1):
                if water.liquid_at((bx, by, bz)) in liquids:
                    return True
    return False


def player_in_condensate():
    return player_in_water((CONDENSATE_ID,))

def condensate_motion(velocity, direction, speed, dt):
    """A simple low-drag gameplay model: momentum survives releasing movement."""
    result = velocity + direction * speed * max(0.0, dt) * 2.0
    limit = speed * 1.5
    if result.length() > limit:
        result = result.normalized() * limit
    return result

class MimecraftPlayer(FirstPersonController):
    footprint_radius = 0.32
    head_clearance = 0.03
    collision_skin = 0.001
    max_collision_step = 0.12
    gravity_acceleration = 28.0
    void_bounce_heights = (20, 10, 5, 3)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.vertical_velocity = 0.0
        self.direction = Vec3(0, 0, 0)
        self.void_bounce_index = len(self.void_bounce_heights)
        self.fall_peak_y = self.y

    def finish_fall(self):
        from systems import airgear
        if airgear.deployed and self.vertical_velocity >= -7:
            self.fall_peak_y = self.y
            return
        if not player_in_water() and not doner_flight_active():
            distance = max(0.0, self.fall_peak_y - self.y - self.collision_skin)
            if self.air_time > .12:
                sounds.play('player/hard_land' if distance > 3 else 'player/land', .7, external=True)
            gp.fall_damage(distance)
        self.fall_peak_y = self.y

    def start_void_bounce(self):
        self.void_bounce_index = 0

    def try_void_bounce(self):
        if self.void_bounce_index >= len(self.void_bounce_heights):
            return False

        height = self.void_bounce_heights[self.void_bounce_index]
        self.void_bounce_index += 1
        gravity_scale = self.gravity if isinstance(self.gravity, (int, float)) and self.gravity > 0 else 1.0
        self.vertical_velocity = math.sqrt(2 * self.gravity_acceleration * gravity_scale * height)
        self.grounded = False
        self.air_time = 0
        return True

    def collides_at(self, px, py, pz, *, height=None):
        r = self.footprint_radius
        skin = self.collision_skin
        height = self.height if height is None else height

        if not w.world_contains(px, pz, r):
            return True

        min_x = int(math.floor(px - r + skin))
        max_x = int(math.floor(px + r - skin))
        min_y = int(math.floor(py + skin))
        max_y = int(math.floor(py + height - skin))
        min_z = int(math.floor(pz - r + skin))
        max_z = int(math.floor(pz + r - skin))

        for bx in range(min_x, max_x + 1):
            for by in range(min_y, max_y + 1):
                for bz in range(min_z, max_z + 1):
                    bid = w.world.get((bx, by, bz), 0)
                    if by < 0 and w.ground_platform_contains(bx+.5, bz+.5):
                        return True
                    if block_is_solid(bid):
                        for lx, ly, lz, hx, hy, hz in block_boxes(bid, (bx, by, bz), w.world.get):
                            if (bx+lx < px+r-skin and bx+hx > px-r+skin
                                    and by+ly < py+height-skin and by+hy > py+skin
                                    and bz+lz < pz+r-skin and bz+hz > pz-r+skin):
                                return True
        from entities import aliens
        from entities import villagers
        return (aliens.collides_player(px, py, pz, r, height, skin)
                or villagers.collides_player(px, py, pz, r, height, skin))

    def _move_axis(self, axis, amount):
        if abs(amount) <= 1e-6:
            return True

        remaining = amount
        while abs(remaining) > 1e-6:
            step = max(-self.max_collision_step, min(self.max_collision_step, remaining))
            start = getattr(self, axis)
            setattr(self, axis, start + step)

            if not self.collides_at(self.x, self.y, self.z):
                remaining -= step
                continue

            if axis in ('x', 'z') and getattr(self, 'grounded', False):
                original_y = self.y
                for rise in (.125, .25, .375, .5):
                    self.y = original_y + rise
                    if not self.collides_at(self.x, self.y, self.z):
                        break
                else:
                    self.y = original_y
                if self.y != original_y:
                    remaining -= step
                    continue

            lo, hi = 0.0, 1.0
            for _ in range(10):
                mid = (lo + hi) * 0.5
                setattr(self, axis, start + step * mid)
                if self.collides_at(self.x, self.y, self.z):
                    hi = mid
                else:
                    lo = mid

            setattr(self, axis, start + step * lo)
            return False

        return True

    def resolve_penetration(self):
        self.x, self.z = w.clamp_to_world(self.x, self.z, self.footprint_radius + self.collision_skin)
        if not self.collides_at(self.x, self.y, self.z):
            return

        original = Vec3(self.x, self.y, self.z)
        horizontal_candidates = []
        for distance in (0.03, 0.06, 0.1, 0.16, 0.24, 0.34, 0.48, 0.64, 0.84, 1.05):
            for dx in (-distance, 0, distance):
                for dz in (-distance, 0, distance):
                    if dx == 0 and dz == 0:
                        continue
                    horizontal_candidates.append((dx * dx + dz * dz, dx, dz))

        horizontal_candidates.sort(key=lambda item: item[0])
        for _, dx, dz in horizontal_candidates:
            nx, ny, nz = original.x + dx, original.y, original.z + dz
            if not self.collides_at(nx, ny, nz):
                self.position = Vec3(nx, ny, nz)
                self.vertical_velocity = min(0, self.vertical_velocity)
                return

        for dy in (0.03, 0.06, 0.1, 0.16, 0.24, 0.34, 0.48, 0.64, 0.84, 1.05):
            ny = original.y + dy
            if not self.collides_at(original.x, ny, original.z):
                self.position = Vec3(original.x, ny, original.z)
                self.vertical_velocity = min(0, self.vertical_velocity)
                return

        self.position = original

    @performance_debug.stage('Player movement and collision')
    def update(self):
        self.rotation_y += mouse.velocity[0] * self.mouse_sensitivity[1]
        self.camera_pivot.rotation_x -= mouse.velocity[1] * self.mouse_sensitivity[0]
        self.camera_pivot.rotation_x = clamp(self.camera_pivot.rotation_x, -90, 90)

        if chairs.keep_seated(self):
            return

        from systems import boats, vehicles, airgear, city_traffic
        if boats.riding is not None or vehicles.riding is not None or city_traffic.riding is not None:
            airgear.stop_gliding()
            self.vertical_velocity = 0.
            return

        self.resolve_penetration()

        self.direction = Vec3(
            self.forward * (held_keys['w'] - held_keys['s'])
            + self.right * (held_keys['d'] - held_keys['a'])
        ).normalized()

        dt = min(time.dt, 0.05)
        if player_in_condensate():
            velocity = condensate_motion(getattr(self, 'condensate_velocity', Vec3(0, 0, 0)),
                                         self.direction, self.speed, dt)
            if not self._move_axis('x', velocity.x * dt):
                velocity.x = 0
            if not self._move_axis('z', velocity.z * dt):
                velocity.z = 0
            self.condensate_velocity = velocity
        elif not airgear.gliding:
            self.condensate_velocity = Vec3(0, 0, 0)
            move = self.direction * self.speed * dt
            self._move_axis('x', move.x)
            self._move_axis('z', move.z)

        if player_in_water() or not self.gravity or doner_flight_active():
            self.fall_peak_y = self.y
        else:
            self.fall_peak_y = max(self.fall_peak_y, self.y)

        if not self.gravity:
            self.grounded = False
            self.air_time = 0
            self.vertical_velocity = 0.0
            return

        gravity_delta = self.gravity_acceleration * self.gravity * dt
        self.vertical_velocity -= gravity_delta
        # Integrate displacement over the frame, preserving jump height at low FPS.
        vertical_move = (self.vertical_velocity + gravity_delta*.5) * dt
        falling_velocity = self.vertical_velocity
        from systems import airgear
        airgear.apply_flight(self, dt)
        if self.vertical_velocity != falling_velocity:
            vertical_move = self.vertical_velocity * dt
        was_grounded = self.grounded
        self.grounded = False

        if not self._move_axis('y', vertical_move):
            if vertical_move < 0:
                if not was_grounded:
                    self.finish_fall()
                    self.land()
                    if self.try_void_bounce():
                        return
                self.grounded = True
                airgear.deployed = False
                airgear.stop_gliding()
                self.vertical_velocity = 0.0
                self.fall_peak_y = self.y
            else:
                self.vertical_velocity = 0.0

        if not self.grounded:
            self.air_time += dt

    def jump(self):
        if not self.grounded or chairs.seat is not None:
            return

        self.grounded = False
        self.air_time = 0
        self.vertical_velocity = math.sqrt(2 * self.gravity_acceleration * self.jump_height)
        sounds.play('player/jump', .5, external=True)

    def move_y_with_collision(self, amount):
        if not self._move_axis('y', amount):
            self.vertical_velocity = 0.0
            return False
        return True

class SneakChecker(Entity):
    support_margin = 0.18
    overhang = 0.72

    def is_solid_stand_at(self, bx, stand_y, bz):
        return solid_block_at(bx, stand_y, bz) or (stand_y < 0 and w.ground_platform_contains(bx + 0.5, bz + 0.5))

    def keep_player_on_sneak_support(self, stand_y):
        player.y = max(player.y, stand_y + 1)
        player.finish_fall()
        player.grounded = True
        player.air_time = 0

    def update(self):
        if w.current_mode != "game" or chairs.seat is not None: return
        is_sneak = held_keys['left shift'] or held_keys['right shift']
        if not is_sneak or player_in_water(): return
        stand_y = int(math.floor(player.y - 0.01))

        min_x = player.x - self.support_margin
        max_x = player.x + self.support_margin
        min_z = player.z - self.support_margin
        max_z = player.z + self.support_margin

        support_cells = []
        for bx in range(int(math.floor(min_x)), int(math.floor(max_x)) + 1):
            for bz in range(int(math.floor(min_z)), int(math.floor(max_z)) + 1):
                if self.is_solid_stand_at(bx, stand_y, bz):
                    support_cells.append((bx, bz))

        if not support_cells:
            nearest = None
            nearest_dist = None
            for dx in range(-1, 2):
                for dz in range(-1, 2):
                    bx = int(math.floor(player.x)) + dx
                    bz = int(math.floor(player.z)) + dz
                    if not self.is_solid_stand_at(bx, stand_y, bz):
                        continue
                    cx = bx + 0.5
                    cz = bz + 0.5
                    dist = (player.x - cx) ** 2 + (player.z - cz) ** 2
                    if nearest is None or dist < nearest_dist:
                        nearest = (bx, bz)
                        nearest_dist = dist
            if nearest:
                bx, bz = nearest
                player.x = max(bx + 0.5 - self.overhang, min(bx + 0.5 + self.overhang, player.x))
                player.z = max(bz + 0.5 - self.overhang, min(bz + 0.5 + self.overhang, player.z))
                self.keep_player_on_sneak_support(stand_y)
            return

        allowed_min_x = min(bx + 0.5 - self.overhang for bx, _ in support_cells)
        allowed_max_x = max(bx + 0.5 + self.overhang for bx, _ in support_cells)
        allowed_min_z = min(bz + 0.5 - self.overhang for _, bz in support_cells)
        allowed_max_z = max(bz + 0.5 + self.overhang for _, bz in support_cells)

        player.x = max(allowed_min_x, min(allowed_max_x, player.x))
        player.z = max(allowed_min_z, min(allowed_max_z, player.z))
        self.keep_player_on_sneak_support(stand_y)

class Targeter(Entity):
    @performance_debug.stage('Block targeting')
    def update(self):
        from systems import boats
        if not highlight or w.current_mode != "game" or not player.enabled or boats.is_submarine(boats.riding):
            if highlight: highlight.visible = False
            return
        
        vox_remove, vox_place, dist = get_targeted_voxel()
        water_pos = find_water_along_ray()
        
        target = None
        if water_pos:
            wp = Vec3(*water_pos)
            water_dist = (wp + Vec3(0.5,0.5,0.5) - camera.world_position).length()
            if not vox_remove or water_dist < dist:
                target = wp
        
        if not target and vox_remove:
            target = vox_remove
            
        if target:
            highlight.visible = True
            highlight.position = target + Vec3(0.5, 0.5, 0.5)
        else:
            highlight.visible = False

def init_player():
    global player, _sneak_checker, _ceiling_checker, highlight, hand_lure, view_rig
    player = MimecraftPlayer()
    player.height = 1.8 #1.8
    player.camera_pivot.y = standing_camera_y
    player.gravity = 1 #1
    player.jump_height = DEFAULT_JUMP_HEIGHT
    player.speed = 5 #5
    player.position = Vec3(0, 3, 0)
    player.enabled = False
    mouse.locked = False

    _sneak_checker = SneakChecker()
    _ceiling_checker = None
    Targeter()

    highlight = Entity(model='cube', scale=1.02, color=color.rgba(255,255,255,160),
                       shader=unlit_shader, wireframe=True, visible=False)
    highlight.collider = None
    highlight.always_on_top = True

    hand_lure = make_grass_rod_visual(camera.ui, scale=1.45, position=(0.48, -0.35, -0.2), enabled=False)
    from player.view import PlayerView
    view_rig = PlayerView(player)

def update_hand_item():
    global hand_lure, _hand_item_id
    if _hand_item_id != w.selected_block:
        if hand_lure:
            destroy(hand_lure)
        hand_lure = None
        if w.selected_block in ITEM_DEFS:
            hand_lure = make_item_visual(camera.ui, w.selected_block, scale=1.45,
                                         position=(0.48, -0.35, -0.2), enabled=False)
        _hand_item_id = w.selected_block
    if hand_lure:
        from systems import boats
        hand_lure.enabled = (w.current_mode == "game" and player.enabled
                             and gp.available(w.selected_block)
                             and not boats.is_submarine(boats.riding)
                             and (view_rig is None or view_rig.mode == 0))

def make_grass_rod_visual(parent, scale=1.0, position=(0, 0, 0), enabled=True):
    from blocks.pixel_art import sprite_texture
    root = Entity(parent=parent, position=position, scale=scale, enabled=enabled)
    Entity(parent=root, model='quad', texture=sprite_texture('grass_rod'), scale=(0.42, 0.42),
           color=color.white, shader=unlit_shader, z=-0.01, double_sided=True)

    return root


def make_item_visual(parent, bid, scale=1.0, position=(0, 0, 0), enabled=True, *, inventory=False):
    if bid == ITEM_GRASS_ROD_ID:
        return make_grass_rod_visual(parent, scale, position, enabled)
    root = Entity(parent=parent, position=position, scale=scale, enabled=enabled)
    from blocks.block_definitions import ITEM_PARACHUTE_ID, ITEM_SKYDIVE_SUIT_ID, ITEM_SPACE_SUIT_ID
    if bid in (ITEM_PARACHUTE_ID, ITEM_SKYDIVE_SUIT_ID, ITEM_SPACE_SUIT_ID):
        from ui.equipment_icons import equipment_texture
        Entity(parent=root, model='quad', texture=equipment_texture(bid), scale=.44, z=-.03,
               shader=unlit_shader, double_sided=True)
        return root
    from blocks.block_definitions import VEHICLE_ITEM_IDS
    vehicle_kind = next((kind for kind, iid in VEHICLE_ITEM_IDS.items() if iid == base_content(bid)), None)
    if vehicle_kind is not None:
        from ui.vehicle_icons import vehicle_texture
        Entity(parent=root, model='quad', texture=vehicle_texture(vehicle_kind, inventory=inventory),
               scale=.44, z=-.03, shader=unlit_shader, double_sided=True,
               color=color.rgb32(190, 115, 235) if bid != base_content(bid) else color.white)
        return root
    if bid in BED_IDS:
        from systems import beds
        visual = beds.make_visual(root, bid, position=(-0.12, -0.08, 0), scale=0.25, collider=False)
        visual.rotation = (25, -25, -15)
        return root
    if bid in CHAIR_IDS or bid in TABLE_IDS or base_content(bid) == SIGN_ID:
        model = Entity(parent=root, rotation=(17, -30, 0), scale=.43)
        texture = w.get_block_texture(bid)
        for x0, y0, z0, x1, y1, z1 in block_boxes(bid):
            Entity(parent=model, model='cube', shader=unlit_shader,
                   position=((x0+x1)/2-.5, (y0+y1)/2-.5, (z0+z1)/2-.5),
                   scale=(x1-x0, y1-y0, z1-z0), texture=texture)
        return root

    def part(x, y, sx, sy, rgb, rotation=0, z=-0.01):
        return Entity(parent=root, model='quad', position=(x, y, z), scale=(sx, sy),
                      rotation_z=rotation, color=color.rgb32(*rgb), shader=unlit_shader,
                      double_sided=True)

    from blocks.block_definitions import ITEM_FLASHLIGHT_ID, ITEM_POWER_CELL_ID
    if bid == ITEM_FLASHLIGHT_ID:
        part(0, -.03, .15, .36, (63, 69, 76))
        part(0, .16, .26, .13, (214, 188, 72))
        part(0, .19, .18, .06, (237, 245, 207), z=-.03)
        part(0, -.02, .05, .07, (92, 183, 112), z=-.03)
        return root
    if bid == ITEM_POWER_CELL_ID:
        part(0, 0, .22, .34, (61, 115, 79))
        part(0, .19, .10, .04, (197, 206, 201))
        part(0, 0, .12, .22, (111, 212, 117), z=-.03)
        part(0, .02, .08, .025, (239, 241, 201), z=-.04)
        part(0, .02, .025, .08, (239, 241, 201), z=-.04)
        return root

    if bid == ITEM_SUBMARINE_ID:
        part(0, -.035, .40, .19, (205, 161, 52))
        part(-.18, -.035, .08, .13, (205, 161, 52))
        part(.18, -.035, .08, .13, (205, 161, 52))
        part(0, .085, .15, .12, (224, 181, 62))
        part(.015, .16, .035, .06, (67, 76, 80))
        for x in (-.11, 0, .11):
            part(x, -.015, .062, .062, (94, 185, 218), z=-.03)
        part(-.235, -.03, .025, .16, (67, 76, 80))
    elif bid == ITEM_BOAT_ID:
        part(0, -.04, .42, .15, (153, 98, 47))
        part(-.18, .04, .055, .2, (196, 143, 76), rotation=-15)
        part(.18, .04, .055, .2, (196, 143, 76), rotation=15)
        part(0, .12, .035, .35, (213, 173, 103), rotation=-30)
    elif bid == ITEM_RIFT_SHARD_ID:
        part(0, 0, .15, .35, (171, 66, 233), rotation=-24)
        part(-.02, .04, .04, .24, (236, 185, 255), rotation=-24, z=-.03)
    elif bid in (ITEM_BUCKET_ID, ITEM_WATER_BUCKET_ID, ITEM_CONDENSATE_BUCKET_ID, ITEM_LAVA_BUCKET_ID):
        part(0, -0.035, 0.27, 0.25, (88, 100, 116))
        part(0, -0.02, 0.21, 0.19, (175, 188, 199), z=-0.02)
        part(0, 0.07, 0.29, 0.035, (224, 231, 237), z=-0.03)
        part(-0.12, 0.13, 0.025, 0.12, (205, 214, 224))
        part(0.12, 0.13, 0.025, 0.12, (205, 214, 224))
        part(0, 0.19, 0.24, 0.025, (205, 214, 224))
        if bid in (ITEM_WATER_BUCKET_ID, ITEM_CONDENSATE_BUCKET_ID, ITEM_LAVA_BUCKET_ID):
            liquid_color = (255, 115, 20) if bid == ITEM_LAVA_BUCKET_ID else (167, 75, 239) if bid == ITEM_CONDENSATE_BUCKET_ID else (47, 151, 235)
            part(0, 0.03, 0.21, 0.055, liquid_color, z=-0.04)
    elif bid == ITEM_SHEEP_EGG_ID:
        Entity(parent=root, model='circle', scale=(0.26, 0.35),
               color=color.rgb32(239, 233, 214), shader=unlit_shader, double_sided=True)
        for x, y in ((-0.05, 0.06), (0.06, -0.02), (-0.035, -0.1)):
            part(x, y, 0.055, 0.05, (119, 107, 88), z=-0.02)
    elif bid in DONER_ITEM_IDS:
        texture = w.PURPLE_DONER_TEX if bid == ITEM_PURPLE_DONER_ID else w.DONER_TEX
        Entity(parent=root, model='quad', texture=texture, scale=(0.4, 0.4),
               shader=unlit_shader, double_sided=True,
               color=color.rgb32(*ITEM_DEFS[bid]['rgb']) if bid in SPECIAL_DONER_IDS else color.white)
    elif bid in MATERIAL_ITEMS:
        name, rgb, style = MATERIAL_ITEMS[bid]
        if style in ('stick', 'fiber'):
            for x in ((0,) if style == 'stick' else (-0.07, 0, 0.07)):
                part(x, 0, 0.045, 0.33, rgb, rotation=-25)
        elif style == 'gem':
            part(0, 0.01, 0.21, 0.27, rgb, rotation=45)
            part(-0.035, 0.07, 0.055, 0.1, tuple(min(255, c + 45) for c in rgb), z=-0.03)
        elif style == 'ingot':
            part(0, 0, 0.32, 0.16, rgb)
            part(0, 0.055, 0.29, 0.04, tuple(min(255, c + 25) for c in rgb), z=-0.02)
        elif style in ('round', 'bread', 'seeds'):
            for x in ((-0.08, 0, 0.08) if style == 'seeds' else (0,)):
                Entity(parent=root, model='circle', position=(x, abs(x), -0.01),
                       scale=(0.07, 0.1) if style == 'seeds' else (0.34, 0.21),
                       shader=unlit_shader, color=color.rgb32(*rgb), double_sided=True)
        else:
            part(0, 0, 0.25, 0.3, rgb)
            part(0, 0.07, 0.18, 0.025, tuple(max(0, c - 40) for c in rgb), z=-0.02)
    else:
        part(0, -0.025, 0.035, 0.36, (139, 91, 47), rotation=-30)
        if bid in PICKAXE_TIERS:
            rgb = ITEM_DEFS[bid]['rgb']
            part(0.03, 0.14, 0.28, 0.055, rgb, rotation=-15, z=-0.02)
            part(-0.1, 0.11, 0.045, 0.1, rgb, rotation=-15, z=-0.02)
        else:
            part(0.09, 0.14, 0.16, 0.16, (85, 199, 83), rotation=45, z=-0.02)
            part(0.09, 0.14, 0.065, 0.065, (194, 241, 111), z=-0.03)
    return root

def ray_hit_blocks():
    from world.voxel_raycast import raycast_blocks
    return raycast_blocks(camera.world_position, camera.forward, PLACE_DIST)

def intersect_plane_y0():
    o = camera.world_position; d = camera.forward
    if abs(d.y) < 1e-6: return None
    t = (0.0 - o.y) / d.y
    return o + d * t if t > 0 else None

def find_water_along_ray(max_dist=PLACE_DIST):
    origin = camera.world_position; direction = camera.forward
    checked = set(); t = 0.2
    while t < max_dist:
        p = origin + direction * t
        k = (int(math.floor(p.x)), int(math.floor(p.y)), int(math.floor(p.z)))
        if k not in checked:
            checked.add(k)
            if w.world.get(k) in LIQUID_IDS: return k
        t += 0.2
    return None

def get_targeted_voxel():
    hit = ray_hit_blocks()
    if hit.hit:
        vox_remove = Vec3(*hit.voxel)
        hp_out = hit.world_point + hit.world_normal * 0.01
        vox_place = Vec3(math.floor(hp_out.x), math.floor(hp_out.y), math.floor(hp_out.z))
        # A shaped face can lie inside its voxel. Place in the neighbour cell.
        if vox_place == vox_remove:
            axis = max(range(3), key=lambda i: abs(hit.world_normal[i]))
            vox_place[axis] += 1 if hit.world_normal[axis] > 0 else -1
        return vox_remove, vox_place, hit.distance
    return None, None, None

def flower_can_be_placed_on(vox_remove, vox_place):
    if w.selected_block not in FLOWER_IDS:
        return True

    support = tuple(map(int, vox_remove))
    target = tuple(map(int, vox_place))
    directly_above = target == (support[0], support[1] + 1, support[2])
    return directly_above and base_content(w.world.get(support, 0)) in (B('grass'), B('dirt'))

def select_item(bid):
    w.selected_block = bid
    update_hand_item()
    import ui.menu as menu
    menu.update_sel_text()


def collect_doner(iid=ITEM_DONER_ID, fresh_for=None):
    gp.add(iid, fresh_for=fresh_for)
    sounds.play('inventory/pickup')
    select_item(iid)


def grow_tree(base):
    """Validate the complete tree before changing anything in the world."""
    x, y, z = map(int, base)
    support = w.world.get((x, y - 1, z))
    if base_content(support) not in (B('grass'), B('dirt')):
        return False
    tree = {(x, y + dy, z): related_content(support, B('wood')) for dy in range(4)}
    for dy, radius in ((2, 2), (3, 2), (4, 1)):
        for dx in range(-radius, radius + 1):
            for dz in range(-radius, radius + 1):
                if abs(dx) == abs(dz) == radius:
                    continue
                tree.setdefault((x + dx, y + dy, z + dz), related_content(support, B('leaves')))
    for pos, bid in tree.items():
        if (not w.world_contains(pos[0], pos[2]) or w.world.get(pos, 0)
                or block_would_intersect_player(*pos, bid)):
            return False
    dirty_chunks = set()
    for pos, bid in tree.items():
        w.set_block(*pos, bid, rebuild=False)
        cx, cz = w.chunks.pos_to_chunk(pos[0], pos[2])
        dirty_chunks.add((cx, cz))
        if pos[0] % w.CHUNK_SIZE == 0: dirty_chunks.add((cx - 1, cz))
        if pos[0] % w.CHUNK_SIZE == w.CHUNK_SIZE - 1: dirty_chunks.add((cx + 1, cz))
        if pos[2] % w.CHUNK_SIZE == 0: dirty_chunks.add((cx, cz - 1))
        if pos[2] % w.CHUNK_SIZE == w.CHUNK_SIZE - 1: dirty_chunks.add((cx, cz + 1))
    for chunk in dirty_chunks:
        w.rebuild_chunk(*chunk)
    return True


def mine_block(pos):
    pos = tuple(map(int, pos))
    bid = w.world.get(pos, 0)
    if not bid:
        return False
    if not tools.can_mine(bid, w.selected_block):
        from blocks.block_definitions import PICKAXE_TIERS
        minimum = next(iid for iid, tier in PICKAXE_TIERS.items() if tier == tools.required_tier(bid))
        gp.message('need_pickaxe', name_id=minimum)
        return False
    tool_id = w.selected_block
    if bid in BED_IDS:
        from systems import beds
        removed = beds.remove(pos)
        if removed:
            sounds.block('break', bid, pos)
            item_state.wear(tool_id)
        return removed
    portions = w.doner_spit_remaining.get(pos, DONER_SPIT_CAPACITY)
    w.set_block(*pos, 0)
    sounds.block('break', bid, pos)
    if base_content(bid) == 613:
        from world import dimensions
        dimensions.build_portals()
    if not gp.survival():
        return True
    item_state.wear(tool_id)
    # A partly harvested spit returns its remaining filling; replacing it
    # must not refill it with ten free portions.
    if base_content(bid) == DONER_SPIT_ID and portions < DONER_SPIT_CAPACITY:
        gp.add(related_content(bid, ITEM_MEAT_ID), portions)
        return True
    drop = gp.block_drop(bid)
    if drop:
        gp.add(drop)
        if not gp.available(w.selected_block):
            select_item(drop)
    return True


def use_item(bid):
    if not gp.available(bid):
        return
    from blocks.block_definitions import ITEM_PARACHUTE_ID, ITEM_SKYDIVE_SUIT_ID, ITEM_SPACE_SUIT_ID
    if bid in (ITEM_PARACHUTE_ID, ITEM_SKYDIVE_SUIT_ID, ITEM_SPACE_SUIT_ID):
        from systems import airgear
        airgear.use(bid)
        return
    from blocks.block_definitions import ITEM_FLASHLIGHT_ID
    if bid == ITEM_FLASHLIGHT_ID:
        from systems import lighting
        lighting.toggle()
        return
    if base_content(bid) in (ITEM_BREAD_ID, ITEM_MEAT_ID, ITEM_FISH_ID, ITEM_DRIED_KELP_ID):
        from systems import actions
        actions.start_eating(bid)
        return
    if bid in MATERIAL_ITEMS:
        return
    if bid == ITEM_GRASS_ROD_ID:
        return
    if bid in DONER_ITEM_IDS:
        if bid in (ITEM_DONER_ID, ITEM_PURPLE_DONER_ID):
            if eat_doner(bid):
                select_item(bid)
        else:
            from systems import actions
            actions.start_eating(bid)
        return
    vox_remove, vox_place, dist = get_targeted_voxel()
    from blocks.block_definitions import VEHICLE_ITEM_IDS
    if bid in VEHICLE_ITEM_IDS.values():
        if vox_place is not None:
            from systems import vehicles
            vehicles.launch(bid, vox_place)
        return
    if bid == ITEM_RIFT_SHARD_ID:
        if vox_remove is not None:
            from world import dimensions
            dimensions.activate(tuple(map(int, vox_remove)))
        else:
            gp.message('rift_needs_sanctum')
        return
    if bid in (ITEM_BOAT_ID, ITEM_SUBMARINE_ID):
        water_pos = find_water_along_ray()
        if water_pos is not None:
            water_dist = (Vec3(*water_pos)+Vec3(.5, .5, .5)-camera.world_position).length()
            if vox_remove is None or water_dist < dist:
                from systems import boats
                boats.launch(water_pos, bid)
        elif bid == ITEM_SUBMARINE_ID:
            gp.message('submarine_needs_water')
        return
    if bid == ITEM_BUCKET_ID:
        water_pos = find_water_along_ray()
        if water_pos is not None:
            water_dist = (Vec3(*water_pos) + Vec3(0.5, 0.5, 0.5) - camera.world_position).length()
            if vox_remove is None or water_dist < dist:
                bucket = {CONDENSATE_ID: ITEM_CONDENSATE_BUCKET_ID, LAVA_ID: ITEM_LAVA_BUCKET_ID}.get(water.liquid_at(water_pos), ITEM_WATER_BUCKET_ID)
                w.set_block(*water_pos, 0)
                item_state.swap_bucket(ITEM_BUCKET_ID, bucket)
                sounds.play({ITEM_LAVA_BUCKET_ID: 'lava/fill', ITEM_CONDENSATE_BUCKET_ID: 'condensate/bucket'}.get(bucket, 'water/fill'))
                select_item(bucket)
        return
    if bid in PICKAXE_TIERS:
        if vox_remove is not None:
            from systems import actions
            actions.start_mining(vox_remove, vox_place, button='right mouse')
        return
    if vox_place is None:
        p = intersect_plane_y0()
        if p is None or (p - camera.world_position).length() > PLACE_DIST:
            return
        vox_place = Vec3(math.floor(p.x), 0, math.floor(p.z))
    target = tuple(map(int, vox_place))
    if not w.world_contains(target[0], target[2]):
        return
    if bid in (ITEM_WATER_BUCKET_ID, ITEM_CONDENSATE_BUCKET_ID, ITEM_LAVA_BUCKET_ID):
        if w.world.get(target, 0) == 0:
            liquid = LAVA_ID if bid == ITEM_LAVA_BUCKET_ID else CONDENSATE_ID if bid == ITEM_CONDENSATE_BUCKET_ID else WATER_ID
            w.set_block(*target, liquid)
            if w.world.get(target) == liquid:
                item_state.swap_bucket(bid, ITEM_BUCKET_ID)
                sounds.play({ITEM_LAVA_BUCKET_ID: 'lava/empty', ITEM_CONDENSATE_BUCKET_ID: 'condensate/bucket'}.get(bid, 'water/empty'))
                select_item(ITEM_BUCKET_ID)
    elif bid == ITEM_SHEEP_EGG_ID:
        import entities.sheep as sheep
        sx, sy, sz = target[0] + 0.5, target[1], target[2] + 0.5
        if sheep.sheep_can_stand_at(sx, sy, sz):
            s = sheep.Sheep(Vec3(sx, sy, sz))
            sheep.sheep_list.append(s)
            gp.consume(ITEM_SHEEP_EGG_ID)
    elif bid == ITEM_TREE_WAND_ID:
        if grow_tree(target):
            item_state.wear(ITEM_TREE_WAND_ID)


def place_selected_block(pos):
    bid = w.selected_block
    from systems import building
    if building.place(pos, bid):
        return
    if base_content(bid) == DONER_BED_ID:
        from systems import beds, facing
        if beds.place(pos, bid, turns=facing.placement(player.rotation_y, reverse=True)):
            sounds.block('place', bid, pos)
        return
    target = tuple(map(int, pos))
    from blocks.block_definitions import AQUATIC_PLANT_IDS, WATERLOGGED_BLOCK_IDS
    if base_content(bid) in WATERLOGGED_BLOCK_IDS:
        native_water = related_content(bid, WATER_ID)
        below = w.world.get((target[0], target[1]-1, target[2]), 0)
        if (gp.available(bid) and water.liquid_at(target) == native_water
                and w.world.get(target) == native_water
                and (block_is_solid(below) or base_content(below) in AQUATIC_PLANT_IDS)):
            w.set_block(*target, bid)
            gp.consume(bid)
            sounds.block('place', bid, target)
        return
    if base_content(bid) in SNOW_LAYER_IDS:
        old = w.world.get(target, 0)
        count = base_content(bid)-71
        if base_content(old) in SNOW_LAYER_IDS:
            count += base_content(old)-71
        elif old:
            return
        if count > 8 or not gp.available(bid):
            return
        below = w.world.get((target[0], target[1]-1, target[2]), 0)
        if not block_is_solid(below) or block_height(below) < 1:
            return
        new = related_content(bid, SNOW_LAYER_IDS[count-1])
        if block_would_intersect_player(*target, new):
            return
        w.set_block(*target, new)
        gp.consume(bid)
        sounds.block('place', bid, target)
        return
    if not gp.available(bid) or w.world.get(target, 0) != 0:
        return
    from systems import facing
    if base_content(bid) == SIGN_ID and not block_is_solid(w.world.get((target[0], target[1]-1, target[2]), 0)):
        return
    directional = facing.family(bid) in ('chest', 'chair', 'sign')
    if directional:
        facing.turns[target] = facing.placement(player.rotation_y, reverse=bid in CHAIR_IDS)
    if block_would_intersect_player(*target, bid):
        if directional:
            facing.turns.pop(target, None)
        return
    if base_content(bid) == BID_SUNFLOWER:
        stem = (target[0], target[1] + 1, target[2])
        top = (target[0], target[1] + 2, target[2])
        if w.world.get(stem, 0) or w.world.get(top, 0):
            return
    w.set_block(*target, bid)
    if w.world.get(target) != bid:
        if directional:
            facing.turns.pop(target, None)
        return
    gp.consume(bid)
    sounds.block('place', bid, target)
    if base_content(bid) == BID_SUNFLOWER:
        w.set_block(*stem, related_content(bid, SUNFLOWER_STEM_ID))
        w.set_block(*top, related_content(bid, SUNFLOWER_TOP_ID))
    import ui.menu as menu
    menu.update_sel_text()
    if base_content(bid) == SIGN_ID:
        from ui import sign_editor
        sign_editor.open(target)


def try_place():
    from systems import actions, city_traffic, drag_race, boats
    if boats.is_submarine(boats.riding) or actions.busy() or chairs.stand(player) or city_traffic.interact() or drag_race.interact() or drag_race.invite_host():
        return
    from entities import villagers
    if villagers.interact():
        return
    from systems import building, power, vehicles
    if vehicles.interact():
        return
    if boats.interact():
        return
    target, _, _ = get_targeted_voxel()
    placing_block = w.selected_block in BLOCK_DEFS
    sneak_building = placing_block and (held_keys['left shift'] or held_keys['right shift'])
    if target is not None and not sneak_building and chairs.sit(player, tuple(map(int, target))):
        return
    if target is not None and not sneak_building and power.interact(target, placing=placing_block):
        return
    if target is not None and not sneak_building and base_content(w.world.get(tuple(map(int, target)))) == SIGN_ID:
        from ui import sign_editor
        sign_editor.open(target)
        return
    if target is not None and building.interact(target):
        return
    from systems import beds
    if beds.entities:
        target, _, _ = get_targeted_voxel()
        if target is not None and w.world.get(tuple(map(int, target))) in BED_IDS:
            beds.sleep(tuple(map(int, target)))
            return
    if w.selected_block in ITEM_DEFS and w.selected_block not in DONER_ITEM_IDS:
        use_item(w.selected_block)
        return

    vox_remove, vox_place, dist = get_targeted_voxel()
    if vox_remove and base_content(w.world.get(tuple(map(int, vox_remove)))) == DONER_SPIT_ID:
        import entities.sheep as sheep
        spit = w.world[tuple(map(int, vox_remove))]
        if w.take_doner_from_spit(vox_remove):
            pos = vox_remove + Vec3(0.5, 0.2, 0.5)
            if spit != DONER_SPIT_ID:
                sheep.spawn_doner(pos, ITEM_PURPLE_DONER_ID)
            else:
                sheep.spawn_doner(pos)
        return
    if w.selected_block in DONER_ITEM_IDS:
        use_item(w.selected_block)
        return
    if vox_place:
        if base_content(w.selected_block) in SNOW_LAYER_IDS and vox_remove is not None:
            old = w.world.get(tuple(map(int, vox_remove)), 0)
            if base_content(old) in SNOW_LAYER_IDS and block_height(old) < 1:
                place_selected_block(vox_remove)
                return
        if not flower_can_be_placed_on(vox_remove, vox_place):
            return
        place_selected_block(vox_place)
        return
    p = intersect_plane_y0()
    if p is not None:
        if w.selected_block in FLOWER_IDS:
            return
        nx, ny, nz = math.floor(p.x), 0, math.floor(p.z)
        place_selected_block((nx, ny, nz))

def try_remove():
    from systems import actions, city_traffic, boats
    if actions.busy() or city_traffic.riding is not None or boats.is_submarine(boats.riding):
        return
    from systems import vehicles
    if vehicles.riding is not None or vehicles.reclaim():
        return
    from entities import aliens, villagers
    if villagers.try_attack():
        return
    if aliens.try_attack():
        return
    from entities import aquatic
    if boats.reclaim() or aquatic.try_attack():
        return
    from entities import hostiles
    if hostiles.hostile_list and hostiles.try_attack():
        return
    vox_remove, vox_place, dist = get_targeted_voxel()
    water_pos = find_water_along_ray()
    if water_pos:
        wp = Vec3(*water_pos)
        water_dist = (wp + Vec3(0.5,0.5,0.5) - camera.world_position).length()
        if not vox_remove or water_dist < dist:
            actions.start_mining(water_pos)
            return
    if vox_remove:
        pos = tuple(map(int, vox_remove))
        actions.start_mining(pos)
        import ui.menu as menu
        menu.update_sel_text()


def finish_eating(bid):
    if not gp.available(bid):
        return False
    if bid in DONER_ITEM_IDS:
        return eat_doner(bid)
    if base_content(bid) in (ITEM_BREAD_ID, ITEM_MEAT_ID, ITEM_FISH_ID, ITEM_DRIED_KELP_ID) and gp.consume(bid):
        sounds.play('player/swallow')
        gp.eat(5 if base_content(bid) == ITEM_BREAD_ID else 2 if bid == ITEM_DRIED_KELP_ID else 3)
        select_item(bid)
        return True
    return False


def mine_area(target, place, tool):
    if PICKAXE_TIERS[tool] < 6:
        return mine_block(target)
    normal = Vec3(*place) - Vec3(*target)
    axes = [i for i in range(3) if abs(normal[i]) < .5]
    if len(axes) != 2 or not mine_block(target):
        return False
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            if a == b == 0:
                continue
            pos = list(target)
            pos[axes[0]] += a
            pos[axes[1]] += b
            if gp.available(tool) and tools.can_mine(w.world.get(tuple(pos), 0), tool):
                mine_block(pos)
    return True
