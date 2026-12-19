"""Per-item durability and food batches measured only in active play seconds."""
import math
from blocks.block_definitions import FOOD_IDS, TOOL_DURABILITY

FOOD_LIFETIME = 3600.0
play_seconds = 0.0
food_batches = {}
tool_uses = {}


def reset():
    global play_seconds
    play_seconds = 0.0
    food_batches.clear()
    tool_uses.clear()


def prepare(iid):
    """Initialize legacy inventory and reconcile externally restored quantities."""
    import systems.gameplay as gp
    if iid in FOOD_IDS:
        batches = food_batches.setdefault(iid, [])
        missing = gp.quantity(iid) - sum(batch['count'] for batch in batches)
        if missing > 0:
            record_add(iid, missing)
        elif missing < 0:
            record_consume(iid, -missing)
    if iid in TOOL_DURABILITY:
        uses = tool_uses.setdefault(iid, [])
        missing = gp.quantity(iid) - len(uses)
        if missing > 0:
            uses.extend([TOOL_DURABILITY[iid]] * missing)
        elif missing < 0:
            del uses[: -missing]


def record_add(iid, count, fresh_for=None):
    if iid in FOOD_IDS:
        lifetime = FOOD_LIFETIME if fresh_for is None else max(0.0, min(FOOD_LIFETIME, fresh_for))
        batches = food_batches.setdefault(iid, [])
        expiry = play_seconds + lifetime
        if batches and abs(batches[-1]['expires'] - expiry) < 0.001:
            batches[-1]['count'] += count
        else:
            batches.append({'expires': expiry, 'count': count})
            batches.sort(key=lambda batch: batch['expires'])
    if iid in TOOL_DURABILITY:
        tool_uses.setdefault(iid, []).extend([TOOL_DURABILITY[iid]] * count)


def record_consume(iid, count):
    if iid in FOOD_IDS:
        batches = food_batches.setdefault(iid, [])
        remaining = count
        while remaining > 0 and batches:
            used = min(remaining, batches[0]['count'])
            batches[0]['count'] -= used
            remaining -= used
            if batches[0]['count'] == 0:
                batches.pop(0)
    if iid in TOOL_DURABILITY:
        del tool_uses.setdefault(iid, [])[:count]


def advance(dt):
    global play_seconds
    import systems.gameplay as gp
    if gp.infinite_resources():
        return
    for iid in FOOD_IDS:
        prepare(iid)
    play_seconds += max(0.0, dt)
    for iid in FOOD_IDS:
        batches = food_batches.get(iid, [])
        spoiled = sum(batch['count'] for batch in batches if batch['expires'] <= play_seconds)
        if not spoiled:
            continue
        # Spoiling removes real stacks even in creative, where ordinary
        # ingredient consumption is otherwise unlimited.
        if gp.survival() or iid in gp.DONER_ITEM_IDS:
            gp.consume(iid, spoiled)
        else:
            gp.inventory[iid] = max(0, gp.quantity(iid) - spoiled)
            if not gp.inventory[iid]:
                gp.inventory.pop(iid)
            record_consume(iid, spoiled)
        gp.message('food_spoiled', count=spoiled, name_id=iid)


def freshness(iid):
    prepare(iid)
    batches = food_batches.get(iid, [])
    return max(0.0, batches[0]['expires'] - play_seconds) if batches else None


def remaining_uses(iid):
    prepare(iid)
    uses = tool_uses.get(iid, [])
    return uses[0] if uses else None


def wear(iid, amount=1):
    import systems.gameplay as gp
    if iid not in TOOL_DURABILITY or not gp.finite_inventory():
        return
    prepare(iid)
    uses = tool_uses.get(iid, [])
    if not uses:
        return
    uses[0] -= max(0, amount)
    if uses[0] <= 0:
        gp.consume(iid)
        gp.message('tool_broken', name_id=iid)


def swap_bucket(source, target):
    """Preserve wear while exchanging an empty and a filled bucket."""
    import systems.gameplay as gp
    uses = remaining_uses(source)
    gp.consume(source)
    gp.add(target)
    if gp.finite_inventory() and uses is not None:
        tool_uses[target][-1] = uses
        # The newly filled/emptied bucket may follow other buckets in a stack.
        tool_uses[target][-1] -= 1
        if tool_uses[target][-1] <= 0:
            tool_uses[target].pop()
            gp.inventory[target] -= 1
            if not gp.inventory[target]:
                gp.inventory.pop(target)
            gp.message('tool_broken', name_id=target)


def snapshot():
    import copy
    for iid in FOOD_IDS | TOOL_DURABILITY.keys():
        prepare(iid)
    return {'play_seconds': play_seconds, 'food_batches': copy.deepcopy(food_batches),
            'tool_uses': copy.deepcopy(tool_uses)}


def restore(data=None):
    global play_seconds
    reset()
    data = data if isinstance(data, dict) else {}
    try:
        value = float(data.get('play_seconds', 0))
        play_seconds = max(0.0, value) if math.isfinite(value) else 0.0
    except (TypeError, ValueError):
        pass
    for iid in FOOD_IDS:
        batches = data.get('food_batches', {}).get(str(iid), data.get('food_batches', {}).get(iid, []))
        for batch in batches if isinstance(batches, list) else []:
            try:
                expiry, count = float(batch['expires']), int(batch['count'])
                if math.isfinite(expiry) and count > 0:
                    food_batches.setdefault(iid, []).append({'expires': min(expiry, play_seconds + FOOD_LIFETIME), 'count': count})
            except (KeyError, TypeError, ValueError):
                continue
        food_batches.get(iid, []).sort(key=lambda batch: batch['expires'])
    for iid, maximum in TOOL_DURABILITY.items():
        values = data.get('tool_uses', {}).get(str(iid), data.get('tool_uses', {}).get(iid, []))
        if isinstance(values, list):
            tool_uses[iid] = [max(1, min(maximum, int(value))) for value in values
                              if isinstance(value, (int, float)) and math.isfinite(value)]
    for iid in FOOD_IDS | TOOL_DURABILITY.keys():
        prepare(iid)
    advance(0)
