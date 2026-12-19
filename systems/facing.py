"""Quarter turns for furniture placed by players or generated in buildings."""
import math
from blocks.block_definitions import B, BED_IDS, CHAIR_IDS, CHAIR_TURNS, SIGN_ID, base_content

turns = {}
DIRECTIONS = ((0, 1), (1, 0), (0, -1), (-1, 0))


def family(bid):
    if bid in BED_IDS:
        return 'bed'
    if bid in CHAIR_IDS:
        return 'chair'
    base = base_content(bid)
    if base in (B('crate'), 663):
        return 'chest'
    if base in (638, 639):
        return 'trapdoor'
    if base == SIGN_ID:
        return 'sign'
    return None


def get(pos, bid=None):
    if pos is not None:
        pos = tuple(pos)
        turn = turns.get(pos)
        if turn is not None:
            return turn
        if bid is None:
            import world.world as w
            bid = w.world.get(pos, 0)
    return CHAIR_TURNS.get(base_content(bid), 0)


def placement(yaw, reverse=False):
    return (math.floor((float(yaw)+45)/90)+(2 if reverse else 0)) % 4


def point(x, z, turn):
    """Rotate local coordinates around the center of the placement cell."""
    for _ in range(turn % 4):
        x, z = z, 1-x
    return x, z


def boxes(values, pos, bid=None):
    turn = get(pos, bid)
    result = []
    for x0, y0, z0, x1, y1, z1 in values:
        corners = [point(x, z, turn) for x in (x0, x1) for z in (z0, z1)]
        result.append((min(p[0] for p in corners), y0, min(p[1] for p in corners),
                       max(p[0] for p in corners), y1, max(p[1] for p in corners)))
    return tuple(result)


def snapshot():
    import world.world as w
    return [dict(pos=list(pos), turns=turn) for pos, turn in turns.items()
            if family(w.world.get(pos, w.player_changes.get(pos, 0)))]


def restore(data):
    import world.world as w
    turns.clear()
    for entry in data if isinstance(data, list) else ():
        try:
            pos = tuple(int(n) for n in entry['pos'])
            turn = int(entry['turns'])
            if (len(pos) == 3 and w.world_contains(pos[0], pos[2]) and -32 <= pos[1] <= 50000
                    and 0 <= turn < 4 and family(w.player_changes.get(pos, 0))):
                turns[pos] = turn
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
