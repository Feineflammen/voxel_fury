"""Dimension-local chests with bounded stacks and preserved item condition."""
import copy
import math
from blocks.block_definitions import (B, SELECTABLE_IDS, FOOD_IDS, TOOL_DURABILITY,
    base_content, related_content, block_is_solid)

CAPACITY = 24
STACK_SIZE = 64
states = {}


def is_chest(bid):
    return base_content(bid) in (B('crate'), 663)


def can_access(pos):
    import world.world as w
    import player.player_controller as pc
    if w.current_mode != 'game' or pc.player is None or not is_chest(w.world.get(tuple(pos), 0)):
        return False
    p = pc.player
    return math.dist((p.x, p.y+.8, p.z), tuple(n+.5 for n in pos)) <= 6


def _fresh_stack(iid, count):
    from systems import item_state
    slot = dict(iid=iid, count=count)
    if iid in FOOD_IDS:
        slot['food'] = [dict(count=count, expires=item_state.play_seconds+item_state.FOOD_LIFETIME)]
    if iid in TOOL_DURABILITY:
        slot['uses'] = [TOOL_DURABILITY[iid]]*count
    return slot


def contents(pos):
    import world.world as w
    from systems import item_state
    pos = tuple(pos)
    if pos not in states:
        from world import villages
        supplies = () if pos in w.player_changes else villages.chest_contents(pos, w.current_seed)
        states[pos] = [_fresh_stack(iid, min(STACK_SIZE, count)) for iid, count in supplies]
    slots = states[pos]
    for slot in slots:
        if slot['iid'] in FOOD_IDS:
            slot['food'] = [batch for batch in slot.get('food', ()) if batch['expires'] > item_state.play_seconds]
            slot['count'] = sum(batch['count'] for batch in slot['food'])
    slots[:] = [slot for slot in slots if slot['count'] > 0]
    return slots


def open_chest(pos):
    import world.world as w
    from systems import gameplay as gp
    pos = tuple(pos)
    if not can_access(pos):
        return False
    if block_is_solid(w.world.get((pos[0], pos[1]+1, pos[2]), 0)):
        gp.message('chest_blocked')
        return False
    contents(pos)  # Initialize household supplies before journaling the open lid.
    bid = w.world[pos]
    w.set_block(*pos, related_content(bid, 663), rebuild=w.world_root is not None)
    return True


def close_chest(pos):
    import world.world as w
    pos = tuple(pos)
    bid = w.world.get(pos, w.player_changes.get(pos, 0))
    if base_content(bid) == 663:
        closed = related_content(bid, B('crate'))
        if pos in w.world:
            w.set_block(*pos, closed, rebuild=w.world_root is not None)
        elif pos in w.player_changes:
            w.player_changes[pos] = closed


def _portion(slot, count):
    """Take the oldest food/tools from a stack without refreshing condition."""
    result = dict(iid=slot['iid'], count=count)
    if 'food' in slot:
        result['food'] = []
        remaining = count
        for batch in slot['food']:
            used = min(remaining, batch['count'])
            if used:
                result['food'].append(dict(count=used, expires=batch['expires']))
                batch['count'] -= used
                remaining -= used
        slot['food'][:] = [batch for batch in slot['food'] if batch['count']]
    if 'uses' in slot:
        result['uses'] = slot['uses'][:count]
        del slot['uses'][:count]
    slot['count'] -= count
    return result


def _give(slot):
    from systems import gameplay as gp, item_state
    iid, count = slot['iid'], slot['count']
    if iid in FOOD_IDS:
        for batch in slot.get('food', ()):
            remaining = batch['expires']-item_state.play_seconds
            if remaining > 0:
                gp.add(iid, batch['count'], fresh_for=remaining)
    else:
        gp.add(iid, count)
    if iid in TOOL_DURABILITY and not gp.infinite_resources():
        item_state.tool_uses[iid][-count:] = slot['uses']


def deposit(pos, iid, count=1):
    from systems import gameplay as gp, item_state
    if not can_access(pos) or iid not in SELECTABLE_IDS or not isinstance(count, int) or count <= 0:
        return 0
    slots = contents(pos)
    target = next((slot for slot in slots if slot['iid'] == iid and slot['count'] < STACK_SIZE), None)
    if target is None and len(slots) >= CAPACITY:
        return 0
    count = min(count, STACK_SIZE-(target['count'] if target else 0))
    if gp.finite_inventory():
        count = min(count, gp.quantity(iid))
    if count <= 0 or not gp.available(iid, count):
        return 0
    stack = _fresh_stack(iid, count)
    if gp.finite_inventory():
        item_state.prepare(iid)
        source = dict(iid=iid, count=gp.quantity(iid))
        if iid in FOOD_IDS:
            source['food'] = copy.deepcopy(item_state.food_batches[iid])
        if iid in TOOL_DURABILITY:
            source['uses'] = list(item_state.tool_uses[iid])
        stack = _portion(source, count)
    if not gp.consume(iid, count):
        return 0
    if target is None:
        slots.append(stack)
    else:
        target['count'] += count
        for key in ('food', 'uses'):
            if key in stack:
                target.setdefault(key, []).extend(stack[key])
        target.get('food', []).sort(key=lambda batch: batch['expires'])
    return count


def withdraw(pos, index, count=1):
    if not can_access(pos) or not isinstance(index, int) or not isinstance(count, int) or count <= 0:
        return 0
    slots = contents(pos)
    if not 0 <= index < len(slots):
        return 0
    count = min(count, slots[index]['count'])
    _give(_portion(slots[index], count))
    if slots[index]['count'] == 0:
        slots.pop(index)
    return count


def block_changed(pos, old_bid, new_bid):
    if is_chest(new_bid):
        return
    from ui import chest
    if chest.position == pos:
        chest.close(close_lid=False)
    for slot in states.pop(pos, ()):
        _give(slot)


def snapshot():
    return [dict(pos=list(pos), slots=copy.deepcopy(contents(pos))) for pos in tuple(states)]


def restore(data):
    import world.world as w
    from systems import item_state
    states.clear()
    for entry in data if isinstance(data, list) else ():
        try:
            pos = tuple(int(n) for n in entry['pos'])
            if len(pos) != 3 or not w.world_contains(pos[0], pos[2]) or not -32 <= pos[1] <= 50000:
                continue
            if pos in w.player_changes and not is_chest(w.player_changes[pos]):
                continue
            slots = []
            for raw in entry.get('slots', ())[:CAPACITY]:
                iid, count = int(raw['iid']), int(raw['count'])
                if iid not in SELECTABLE_IDS or not 0 < count <= STACK_SIZE:
                    continue
                slot = _fresh_stack(iid, count)
                if iid in FOOD_IDS:
                    food, remaining = [], count
                    for batch in raw.get('food', ()):
                        expiry, amount = float(batch['expires']), min(remaining, int(batch['count']))
                        if math.isfinite(expiry) and expiry > item_state.play_seconds and amount > 0:
                            food.append(dict(expires=min(expiry, item_state.play_seconds+item_state.FOOD_LIFETIME), count=amount))
                            remaining -= amount
                    slot['food'], slot['count'] = sorted(food, key=lambda b: b['expires']), count-remaining
                if iid in TOOL_DURABILITY:
                    slot['uses'] = [max(1, min(TOOL_DURABILITY[iid], int(n))) for n in raw.get('uses', ())[:count]]
                    slot['uses'].extend([TOOL_DURABILITY[iid]]*(count-len(slot['uses'])))
                if slot['count']:
                    slots.append(slot)
            states[pos] = slots
            close_chest(pos)
        except (KeyError, TypeError, ValueError, OverflowError):
            continue


def reset():
    from ui import chest
    chest.close(resume=False)
    states.clear()
