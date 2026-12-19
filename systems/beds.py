"""Two-cell doner sleeping bags with persistent voxel placement."""
import math
from systems import facing
from blocks.block_definitions import (BED_IDS, DONER_BED_ID, DONER_BED_HEAD_ID,
    base_content, related_content, purple_rgb, BASE_CONTENT, block_is_solid)

entities = {}


def origin(pos, bid):
    x, y, z = map(int, pos)
    dx, dz = facing.DIRECTIONS[facing.get(pos)]
    return (x-dx, y, z-dz) if base_content(bid) == DONER_BED_HEAD_ID else (x, y, z)


def cells(pos, bid):
    x, y, z = origin(pos, bid)
    dx, dz = facing.DIRECTIONS[facing.get((x, y, z))]
    return ((x, y, z), (x+dx, y, z+dz))


def clear():
    import world.world as w
    for entity in entities.values():
        w.enqueue_destroy(entity)
    entities.clear()


def make_visual(parent, bid, position=(0, 0, 0), scale=1, collider=True, turns=0):
    from ursina import Entity, color
    from ursina.shaders import unlit_shader
    from blocks.world_shader import world_shader
    from ui.materials import material
    root = Entity(parent=parent, position=position, scale=scale)
    tint = purple_rgb if bid in BASE_CONTENT else lambda rgb: rgb

    def part(pos, size, rgb, surface='crust'):
        x, z = facing.point(pos[0], pos[2], turns)
        pos = (x, pos[1], z)
        if turns % 2:
            size = (size[2], size[1], size[0])
        return Entity(parent=root, model='cube', position=pos, scale=size,
                      color=color.rgb32(*tint(rgb)), texture=material(surface),
                      shader=world_shader if collider else unlit_shader,
                      collider='box' if collider else None)

    # The bread wraps around a recessed filling, leaving an open sleeping slot.
    part((0.5, 0.10, 1.0), (0.92, 0.20, 1.92), (211, 152, 73))
    for side in (0.13, 0.87):
        part((side, 0.30, 1.0), (0.18, 0.36, 1.88), (232, 181, 103))
    part((0.5, 0.29, 0.18), (0.72, 0.32, 0.28), (222, 166, 86))
    part((0.5, 0.22, 1.0), (0.60, 0.07, 1.40), (143, 72, 42))
    part((0.5, 0.28, 0.65), (0.61, 0.08, 0.80), (83, 153, 56))
    part((0.5, 0.43, 0.57), (0.64, 0.12, 0.72), (232, 181, 103), 'fabric')
    part((0.5, 0.34, 1.62), (0.56, 0.18, 0.38), (247, 235, 200), 'fabric')
    for x, z in ((0.15, 0.4), (0.84, 0.7), (0.15, 1.1), (0.84, 1.5)):
        part((x, 0.49, z), (0.065, 0.02, 0.045), (250, 224, 169))
    for x, z in ((0.38, 0.45), (0.62, 0.67), (0.46, 0.8)):
        part((x, 0.50, z), (0.055, 0.02, 0.04), (250, 224, 169))
    return root


def sync(pos, old_bid=0, new_bid=0):
    import world.world as w
    for base in {origin(pos, bid) for bid in (old_bid, new_bid) if bid in BED_IDS}:
        previous = entities.pop(base, None)
        if previous is not None:
            w.enqueue_destroy(previous)
        bid = w.world.get(base)
        head = cells(base, bid)[1]
        if (base_content(bid) == DONER_BED_ID and
                w.world.get(head) == related_content(bid, DONER_BED_HEAD_ID) and w.world_root is not None):
            entities[base] = make_visual(w.world_root, bid, base, turns=facing.get(base))


def restore():
    import world.world as w
    clear()
    for pos, bid in w.world.items():
        if base_content(bid) == DONER_BED_ID:
            sync(pos, new_bid=bid)


def place(pos, bid, turns=0):
    import world.world as w
    import systems.gameplay as gp
    import player.player_controller as pc
    if not gp.available(bid):
        return False
    x, y, z = map(int, pos)
    dx, dz = facing.DIRECTIONS[turns % 4]
    positions = ((x, y, z), (x+dx, y, z+dz))
    for x, y, z in positions:
        if (not w.world_contains(x, z) or w.world.get((x, y, z), 0) or
                not block_is_solid(w.world.get((x, y - 1, z), 0))):
            gp.message('bed_needs_space')
            return False
        if (x < pc.player.x + pc.player.footprint_radius and x + 1 > pc.player.x - pc.player.footprint_radius
                and z < pc.player.z + pc.player.footprint_radius and z + 1 > pc.player.z - pc.player.footprint_radius
                and y < pc.player.y + pc.player.height and y + 0.5 > pc.player.y):
            return False
    for cell in positions:
        facing.turns[cell] = turns % 4
    w.set_block(*positions[0], bid)
    w.set_block(*positions[1], related_content(bid, DONER_BED_HEAD_ID))
    gp.consume(bid)
    return True


def remove(pos):
    import world.world as w
    import systems.gameplay as gp
    bid = w.world.get(tuple(pos), 0)
    if bid not in BED_IDS:
        return False
    base = origin(pos, bid)
    item = w.world.get(base, related_content(bid, DONER_BED_ID))
    w.set_block(*pos, 0)
    if gp.survival():
        gp.add(item)
    return True


def sleep(pos):
    import world.world as w
    import systems.gameplay as gp
    import systems.day_night as day_night
    import player.player_controller as pc
    bid = w.world.get(tuple(pos), 0)
    if bid not in BED_IDS:
        return False
    base = origin(pos, bid)
    x, z = facing.point(.5, 1., facing.get(base))
    if math.dist((pc.player.x, pc.player.y, pc.player.z), (base[0]+x, base[1], base[2]+z)) > 5:
        gp.message('bed_too_far')
        return False
    for x, y, z in cells(pos, bid):
        if any(block_is_solid(w.world.get((x, y + dy, z), 0)) for dy in (1, 2)):
            gp.message('bed_needs_space')
            return False
    if not day_night.is_night():
        gp.message('sleep_only_night')
        return False
    from systems import actions
    return actions.start_sleep(base)
