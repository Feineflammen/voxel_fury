"""Switchable camera and a lightweight, collider-free block character."""
import math

from ursina import Entity, Vec3, camera, held_keys
from player.avatar import CharacterAvatar

import world.world as w
from blocks.block_definitions import block_is_solid
import systems.gameplay as gp


def camera_clearance(origin, direction, desired=4.5, radius=0.18):
    """Sweep the camera volume against voxels, including chunks not yet meshed."""
    offsets = (Vec3(0, 0, 0), Vec3(radius, 0, 0), Vec3(-radius, 0, 0),
               Vec3(0, radius, 0), Vec3(0, -radius, 0),
               Vec3(0, 0, radius), Vec3(0, 0, -radius))
    steps = math.ceil(desired / 0.08)
    for step in range(steps + 1):
        distance = min(step * 0.08, desired)
        center = origin + direction * distance
        for offset in offsets:
            p = center + offset
            pos = tuple(math.floor(v) for v in p)
            if (block_is_solid(w.world.get(pos, 0))
                    or (p.y < -0.5 and w.ground_platform_contains(p.x, p.z))):
                return max(0.0, distance - 0.12)
    return desired


class PlayerView(Entity):
    def __init__(self, player):
        super().__init__()
        self.player = player
        self.mode = 0
        self.walk_phase = 0.0
        self.last_position = Vec3(player.position)
        self.held_id = None
        self.held_visual = None
        self.pose = Entity(parent=player, y=.9)
        self.avatar = CharacterAvatar(parent=self.pose, y=-.9, enabled=False)
        self.head = self.avatar.head
        self.arms, self.legs = self.avatar.arms, self.avatar.legs

    def cycle(self):
        self.mode = (self.mode + 1) % 3
        self.update()

    def update(self):
        import player.player_controller as pc
        from systems import boats, chairs, facing
        if w.current_mode != 'game':
            self.avatar.enabled = False
            return
        if not self.player.enabled:
            return

        from systems import vehicles
        if vehicles.riding is not None:
            v = vehicles.riding
            self.avatar.enabled = False
            camera.parent = self.player.camera_pivot
            pitch = self.player.camera_pivot.rotation_x
            tilt = max(-89., min(89., pitch+12.))-pitch if v.kind == 'tank' else 12.
            camera.rotation = (tilt, 0, 0)
            camera.position = (0, 4, -max(9, vehicles.SPECS[v.kind][2]*3))
            return

        camera.parent = self.player.camera_pivot
        if boats.is_submarine(boats.riding):
            self.avatar.enabled = False
            camera.rotation = (12, 0, 0)
            distance = camera_clearance(self.player.camera_pivot.world_position,
                                        -self.player.camera_pivot.forward, desired=5)
            camera.position = (0, 0, -distance)
            return
        from systems import airgear
        camera.rotation = (0, 180 if self.mode == 2 else 0, airgear.bank)
        distance = 0.0
        if self.mode:
            sign = 1 if self.mode == 2 else -1
            direction = self.player.camera_pivot.forward * sign
            distance = camera_clearance(self.player.camera_pivot.world_position, direction)
            camera.position = (0, 0, sign * distance)
        else:
            camera.position = (0, 0, 0)
        self.avatar.enabled = bool(self.mode and distance > 0.85)
        self.head.rotation_x = self.player.camera_pivot.rotation_x
        chair_seat = chairs.seat
        seated = chair_seat is not None or boats.riding is not None
        self.pose.rotation = (0, 0, 0)
        self.avatar.set_equipment('space' if airgear.space_protected() else 'wingsuit' if airgear.suit else None)
        if chair_seat is not None:
            self.avatar.y = -.9 - .61
            self.avatar.rotation_y = 90 * facing.get(chair_seat) - self.player.rotation_y
        elif boats.riding is not None:
            self.avatar.y = -.9 - .82
            self.avatar.rotation_y = boats.riding.rotation_y - self.player.rotation_y
        else:
            self.avatar.y = -.9 - (.23 if held_keys['left shift'] or held_keys['right shift'] else 0)
            self.avatar.rotation_y = 0
        look_y = (-self.avatar.rotation_y + 180) % 360 - 180
        self.head.rotation_y = max(-70, min(70, look_y)) if chair_seat is not None else 0

        moved = self.player.position - self.last_position
        self.walk_phase += math.sqrt(moved.x ** 2 + moved.z ** 2) * 8
        self.last_position = Vec3(self.player.position)
        angle = math.sin(self.walk_phase) * 30 if moved.x ** 2 + moved.z ** 2 > 0.00001 else 0
        for i in range(2):
            self.legs[i].rotation_x = -90 if seated else (angle if i == 0 else -angle)
            self.arms[i].rotation_x = -55 if seated else (-angle if i == 0 else angle)
            self.arms[i].rotation_z = 0
        from systems import airgear
        if airgear.gliding and not seated:
            self.pose.rotation = (max(-10, min(160, 90+self.player.camera_pivot.rotation_x)), 0, airgear.bank)
            self.head.rotation_x = -25
            self.avatar.y = -.9
            for i, arm in enumerate(self.arms):
                arm.rotation_z = 65 if i == 0 else -65
                arm.rotation_x = 0
                self.legs[i].rotation_x = 0
                self.legs[i].rotation_z = -12 if i == 0 else 12
        elif airgear.deployed:
            for arm in self.arms:
                arm.rotation_x = -150
        if not airgear.gliding:
            for leg in self.legs:
                leg.rotation_z = 0

        if self.held_id != w.selected_block:
            from ursina import destroy
            from blocks.block_definitions import ITEM_DEFS
            if self.held_visual:
                destroy(self.held_visual)
            self.held_visual = None
            if w.selected_block in ITEM_DEFS:
                self.held_visual = pc.make_item_visual(
                    self.arms[1], w.selected_block, position=(0, -0.5, 0.18), scale=1.0)
            self.held_id = w.selected_block
        if self.held_visual:
            self.held_visual.enabled = gp.available(w.selected_block) and not airgear.gliding
            if self.held_visual.enabled:
                self.arms[1].rotation_x = -55 if seated else -25
        pc.update_hand_item()
