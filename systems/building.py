"""Persistent block-ID states for doors, trapdoors, gates and salvage caches."""
from blocks.block_definitions import *
from systems import sounds


def door_cells(pos, bid):
    x, y, z = pos
    base = base_content(bid)
    bottom = (x, y-(base >= 634), z)
    return bottom, (x, bottom[1]+1, z)


def place(pos, bid):
    import world.world as w
    import player.player_controller as pc
    from systems import facing, gameplay as gp
    base = base_content(bid)
    if base not in (630, 638, 640, 617):
        return False
    pos = tuple(map(int, pos))
    if not gp.available(bid) or w.world.get(pos, 0):
        return True
    x, y, z = pos
    if not w.world_contains(x, z):
        return True
    if base != 617 and not block_is_solid(w.world.get((x, y-1, z), 0)):
        return True
    side = int((pc.player.rotation_y+45)//90) % 2
    placed = related_content(bid, 631 if side else 630) if base == 630 else bid
    cells = [(pos, placed)]
    if base == 630:
        cells.append(((x, y+1, z), related_content(bid, base_content(placed)+4)))
    if any(w.world.get(p, 0) or pc.block_would_intersect_player(*p, b) for p, b in cells):
        return True
    if base == 638:
        facing.turns[pos] = facing.placement(pc.player.rotation_y)
    for p, b in cells:
        w.set_block(*p, b, _update_plants=False)
    gp.consume(bid)
    sounds.block('place', bid, pos)
    return True


def interact(pos):
    import world.world as w
    import player.player_controller as pc
    from systems import gameplay as gp
    pos = tuple(map(int, pos))
    bid = w.world.get(pos, 0)
    base = base_content(bid)
    if base in (B('crate'), 663):
        from systems import storage
        if storage.open_chest(pos):
            from ui import chest
            chest.open(pos)
        return True
    if base == 642:
        # Removing the cache and granting its seeded contents is a single
        # journaled interaction, so reloading/streaming cannot refill it.
        from world.terrain import hash2
        roll = hash2(pos[0], pos[2], w.current_seed+987)
        w.set_block(*pos, 0)
        gp.add(ITEM_IRON_ID, 2+int(roll*5))
        gp.add(ITEM_GOLD_ID, 1+int(roll*3))
        gp.add(ITEM_PEARL_ID, 1+int(roll*2))
        gp.add(ITEM_CRYSTAL_ID, 1)
        gp.message('cache_opened')
        return True
    if base in DOOR_IDS:
        bottom, top = door_cells(pos, bid)
        lower = w.world.get(bottom, 0)
        if base_content(lower) not in range(630, 634) or base_content(w.world.get(top, 0)) != base_content(lower)+4:
            return True
        new = related_content(lower, 630+((base_content(lower)-630) ^ 2))
        replacements = ((bottom, new), (top, related_content(new, base_content(new)+4)))
    elif base in (638, 639, 640, 641):
        new = related_content(bid, {638: 639, 639: 638, 640: 641, 641: 640}[base])
        replacements = ((pos, new),)
    else:
        return False
    if any(pc.block_would_intersect_player(*p, b) for p, b in replacements):
        return True
    for p, b in replacements:
        w.set_block(*p, b, _update_plants=False)
    sounds.play('door/open' if base_content(new) in (632, 633, 639, 641) else 'door/close', position=pos, external=True)
    return True


def canonical_drop(bid):
    base = base_content(bid)
    if base in DOOR_IDS:
        return related_content(bid, 630)
    if base in CHAIR_TURNS:
        return related_content(bid, CHAIR_ID)
    return related_content(bid, {639: 638, 641: 640, 613: 612, 663: B('crate')}.get(base, base))
