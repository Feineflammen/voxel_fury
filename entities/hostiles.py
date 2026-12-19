"""Night-only zombie sheep and grounded explosive sheep, with bounded spawning."""
import math
import random
from ursina import Vec3, Entity, color, raycast
from ursina.shaders import unlit_shader
from blocks.block_definitions import (PICKAXE_TIERS, LIQUID_IDS,
    block_is_solid, ITEM_DONER_ID)
import world.world as w
import player.player_controller as pc
import systems.gameplay as gp
from systems import day_night, item_state, commands
from entities.sheep import Sheep, ExplosionEffect, sheep_can_stand_at, local_footing
from blocks.block_definitions import ITEM_ROTTEN_DONER_ID, ITEM_EXPLOSIVE_DONER_ID

hostile_list = []
MAX_HOSTILES = 12
SPAWN_INTERVAL = 8.0
SPAWN_MIN_DISTANCE = 14.0
SPAWN_MAX_DISTANCE = 28.0
EXPLOSION_RADIUS = 4.5
FUSE_SECONDS = 1.8
_spawn_remaining = 3.0
_attack_remaining = 0.0


def cave_roof_y(x, z):
    return w.opaque_column_tops.get((math.floor(x), math.floor(z)), w.solid_ground_y(x, z)-1) + 1


def line_clear(start, end):
    delta = end - start
    distance = delta.length()
    if distance < 0.01:
        return True
    for index in range(1, math.ceil(distance / 0.2)):
        point = start + delta * min(1.0, index * 0.2 / distance)
        if block_is_solid(w.world.get((math.floor(point.x), math.floor(point.y), math.floor(point.z)), 0)):
            return False
    return True


class HostileSheep(Sheep):
    def __init__(self, pos, kind='zombie', health=None, fuse=0):
        super().__init__(pos, propeller=False)
        self.is_hostile = True
        self.kind = kind if kind in ('zombie', 'exploder', 'bat') else 'zombie'
        self.health = float(health) if health is not None else (10 if self.kind == 'zombie' else 8)
        self.fuse = max(0.0, float(fuse))
        self.attack_remaining = 0.0
        self.speed = 1.8 if self.kind == 'zombie' else 2.2
        self.flight_phase = random.uniform(0, math.tau)
        self.wings = []
        tint = color.rgb32(94, 145, 77) if self.kind == 'zombie' else color.rgb32(190, 72, 53)
        self.body.color = self.head.color = tint
        self.face.color = color.rgb32(135, 205, 104) if self.kind == 'zombie' else color.rgb32(255, 126, 86)
        for side in (-0.10, 0.10):
            Entity(parent=self, model='cube', position=(side, 0.91, 0.985),
                   scale=(0.065, 0.05, 0.015), color=color.red, shader=unlit_shader)
        if self.kind == 'exploder':
            Entity(parent=self, model='cube', position=(0, 1.08, 0), scale=(0.16, 0.16, 0.6),
                   color=color.rgb32(45, 30, 22), shader=unlit_shader)
        elif self.kind == 'bat':
            self.speed = 3.4
            self.body.color = self.head.color = color.rgb32(65, 48, 83)
            from ursina import Mesh
            from blocks.world_shader import world_shader
            for side in (-1, 1):
                wing = Entity(parent=self, position=(side*.32, .83, .05),
                              model=Mesh(vertices=[(0, 0, 0), (side*1.45, .12, -.15),
                                                   (side*1.1, 0, -.8), (side*.6, 0, -.5), (0, 0, -.65)],
                                         triangles=[(0, 1, 2), (0, 2, 3), (0, 3, 4)]),
                              color=color.rgb32(77, 48, 98), shader=world_shader,
                              texture=w.SHEEP_BODY_TEX, double_sided=True)
                self.wings.append(wing)
            for side in (-.19, .19):
                Entity(parent=self, model='cube', position=(side, 1.17, .8),
                       scale=(.15, .35, .13), rotation_z=side*70,
                       color=color.rgb32(65, 48, 83))

    def fly(self, target, dt):
        self.flight_phase += dt * 9
        for i, wing in enumerate(self.wings):
            wing.rotation_z = math.sin(self.flight_phase) * (38 if i else -38)
        delta = target + Vec3(0, .25 + math.sin(self.flight_phase*.4)*.4, 0) - Vec3(self.x, self.y+.7, self.z)
        if delta.length() > .7:
            velocity = delta.normalized() * self.speed * dt
            for axis in ('x', 'z', 'y'):
                pos = Vec3(self.x, self.y, self.z)
                setattr(pos, axis, getattr(pos, axis) + getattr(velocity, axis))
                if sheep_can_stand_at(*pos):
                    self.position = pos
            # Climb around a low ledge instead of hovering against its face.
            if abs(velocity.y) < .02 and sheep_can_stand_at(self.x, self.y+dt, self.z):
                self.y += dt
            self.rotation_y = math.degrees(math.atan2(delta.x, delta.z))

    def update_hostile(self, dt):
        dt = max(0.0, min(dt, 0.1))
        self.attack_remaining = max(0.0, self.attack_remaining - dt)
        target = Vec3(pc.player.x, pc.player.y + 0.7, pc.player.z)
        center = Vec3(self.x, self.y + 0.7, self.z)
        distance = (target - center).length()
        visible = distance <= 32 and line_clear(center, target)
        if self.kind == 'bat':
            if visible and distance < 1.8 and self.attack_remaining <= 0:
                gp.damage(2, 'bat')
                self.attack_remaining = 1.5
            self.fly(target, dt)
            return
        if self.kind == 'exploder':
            if visible and distance < 2.5:
                if self.fuse <= 0:
                    from systems import sounds
                    sounds.play('mob/fuse', position=self.position, external=True)
                self.fuse += dt
            else:
                self.fuse = max(0.0, self.fuse - dt * 2)
            self.body.color = color.white if self.fuse > 0 and int(self.fuse * 8) % 2 else color.rgb32(190, 72, 53)
            if self.fuse >= FUSE_SECONDS:
                explode(self)
                return
        elif visible and distance < 1.65 and self.attack_remaining <= 0:
            gp.damage(3, 'zombie')
            self.attack_remaining = 1.2
        direction = Vec3(target.x - self.x, 0, target.z - self.z)
        if direction.length() > .75 and distance < 32:
            direction = direction.normalized()
            for axis in ('x', 'z'):
                nx = self.x + (direction.x * self.speed * dt if axis == 'x' else 0)
                nz = self.z + (direction.z * self.speed * dt if axis == 'z' else 0)
                # Local footing avoids teleporting from caves onto their roofs.
                ny = local_footing(nx, self.y, nz)
                if ny is not None and (ny <= self.y or sheep_can_stand_at(self.x, ny, self.z)):
                    self.x, self.y, self.z = nx, ny, nz
            self.rotation_y = math.degrees(math.atan2(direction.x, direction.z))
            self.walk_phase += dt * 12
            for i, leg in enumerate(self.legs):
                leg.rotation_x = math.sin(self.walk_phase) * (22 if i % 2 else -22)


def remove(enemy):
    if enemy in hostile_list:
        hostile_list.remove(enemy)
    enemy.enabled = False
    w.enqueue_destroy(enemy)


def clear():
    global _spawn_remaining, _attack_remaining
    for enemy in tuple(hostile_list):
        remove(enemy)
    _spawn_remaining, _attack_remaining = 3.0, 0.0


def explode(enemy):
    center = Vec3(enemy.x, enemy.y + 0.7, enemy.z)
    target = Vec3(pc.player.x, pc.player.y + 0.7, pc.player.z)
    distance = (target - center).length()
    if distance < EXPLOSION_RADIUS and line_clear(center, target):
        gp.damage(max(1, 12 * (1 - distance / EXPLOSION_RADIUS)), 'explosion')
    ExplosionEffect(center)
    remove(enemy)


def spawn():
    if not commands.rules['domobspawning'] or not gp.survival() or len(hostile_list) >= MAX_HOSTILES:
        return None
    for _ in range(24):
        angle = random.uniform(0, math.tau)
        distance = random.uniform(SPAWN_MIN_DISTANCE, SPAWN_MAX_DISTANCE)
        x, z = pc.player.x + math.cos(angle) * distance, pc.player.z + math.sin(angle) * distance
        if not w.world_contains(x, z, 0.6):
            continue
        from world import chunks
        if w.streaming_active and chunks.pos_to_chunk(x, z) not in w.generated_chunks:
            continue
        kind = random.choice(('zombie', 'exploder', 'bat')) if day_night.is_night() else 'bat'
        y = cave_roof_y(x, z)
        if kind == 'bat' and (not day_night.is_night() or random.random() < .65):
            floors = [float(y0) for y0 in range(max(3, math.floor(pc.player.y)-16), math.floor(pc.player.y)+13)
                      if y0 < cave_roof_y(x, z)-4
                      and block_is_solid(w.world.get((math.floor(x), y0-1, math.floor(z)), 0))
                      and sheep_can_stand_at(x, y0, z)]
            if not floors:
                continue
            y = random.choice(floors)
        if kind != 'bat':
            y = local_footing(x, y, z)
            if y is None:
                continue
        pos = (math.floor(x), math.floor(y), math.floor(z))
        if w.world.get(pos) in LIQUID_IDS or not sheep_can_stand_at(x, y, z):
            continue
        if not block_is_solid(w.world.get((pos[0], pos[1] - 1, pos[2]), 0)):
            continue
        enemy = HostileSheep(Vec3(x, y, z), kind)
        hostile_list.append(enemy)
        return enemy
    return None


def update(dt):
    global _spawn_remaining, _attack_remaining
    if not gp.survival() or not commands.rules['domobspawning']:
        if hostile_list:
            clear()
        return
    _attack_remaining = max(0.0, _attack_remaining - max(0, dt))
    _spawn_remaining -= max(0, dt)
    if _spawn_remaining <= 0:
        _spawn_remaining = SPAWN_INTERVAL
        spawn()
    for enemy in tuple(hostile_list):
        daylight_despawn = not day_night.is_night() and (enemy.kind != 'bat' or cave_roof_y(enemy.x, enemy.z) < enemy.y+4)
        if daylight_despawn or math.dist((enemy.x, enemy.y, enemy.z), (pc.player.x, pc.player.y, pc.player.z)) > 60:
            remove(enemy)
        else:
            enemy.update_hostile(dt)


def attack(enemy):
    global _attack_remaining
    if enemy not in hostile_list or _attack_remaining > 0:
        return False
    start = Vec3(pc.player.x, pc.player.y + 1.2, pc.player.z)
    end = Vec3(enemy.x, enemy.y + 0.7, enemy.z)
    if (end - start).length() > 4.5 or not line_clear(start, end):
        return False
    _attack_remaining = 0.35
    tool = w.selected_block
    tier = PICKAXE_TIERS.get(tool, 0) if gp.available(tool) else 0
    if tier:
        item_state.wear(tool)
    damage(enemy, 2 + tier * .75)
    return True


def damage(enemy, amount):
    if enemy not in hostile_list:
        return
    enemy.health -= max(0., amount)
    if amount > 0:
        from systems import sounds
        sounds.play('mob/death' if enemy.health <= 0 else 'mob/hit', position=(enemy.x, enemy.y, enemy.z), external=True)
    if enemy.health <= 0:
        from entities.sheep import spawn_doner
        spawn_doner(Vec3(enemy.x, enemy.y, enemy.z),
                    ITEM_ROTTEN_DONER_ID if enemy.kind == 'zombie' else
                    (ITEM_EXPLOSIVE_DONER_ID if enemy.kind == 'exploder' else ITEM_DONER_ID))
        remove(enemy)


def try_attack():
    hit = raycast(pc.camera.world_position, pc.camera.forward, distance=4.5,
                  ignore=(pc.player, w.ground_plane, pc.highlight))
    if not hit.hit:
        return False
    block_hit = pc.ray_hit_blocks()
    if block_hit.hit and block_hit.distance < hit.distance-.02:
        return False
    owner = getattr(hit.entity, 'sheep_owner', hit.entity)
    if owner in hostile_list:
        attack(owner)
        return True
    return False


def snapshot():
    return [{'x': s.x, 'y': s.y, 'z': s.z, 'kind': s.kind, 'health': s.health, 'fuse': s.fuse}
            for s in hostile_list]


def restore(data):
    clear()
    if not gp.survival() or not commands.rules['domobspawning']:
        return
    for value in data[:MAX_HOSTILES] if isinstance(data, list) else []:
        try:
            x, y, z = (float(value[key]) for key in ('x', 'y', 'z'))
            health, fuse = float(value.get('health', 10)), float(value.get('fuse', 0))
            kind = value.get('kind', 'zombie')
            if not day_night.is_night() and (kind != 'bat' or cave_roof_y(x, z) < y+4):
                continue
            if (not all(math.isfinite(v) for v in (x, y, z, health, fuse)) or health <= 0
                    or not sheep_can_stand_at(x, y, z)):
                continue
            hostile_list.append(HostileSheep(Vec3(x, y, z), kind, health, fuse))
        except (KeyError, ValueError, TypeError):
            continue
