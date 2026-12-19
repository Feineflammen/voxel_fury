import heapq
from collections import deque

import world.world as w
from blocks.block_definitions import (
    BID_SUNFLOWER,
    DIRS,
    FLOWER_IDS,
    SUNFLOWER_STEM_ID,
    SUNFLOWER_TOP_ID,
    WATER_ID,
    WATER_MAX_SPREAD,
    block_is_solid,
    LIQUID_IDS, CONDENSATE_ID, base_content, related_content,
    LAVA_ID, WATERLOGGED_BLOCK_IDS, B,
)


# Source cells are permanent water placed by the player or generated with the
# terrain. Every other WATER_ID cell is derived flowing water and may be
# removed/recomputed when the surroundings change.
water_sources = set()

# A flower and water temporarily share one voxel. The flower stays in
# ``w.world`` so it can still be targeted/eaten, while this mapping makes the
# water render and propagate through the same voxel.
waterlogged_plants = {}
_liquid_overlays = {}

FLOW_STEP_SECONDS = 0.14
CONDENSATE_STEP_SECONDS = 0.07
CONDENSATE_MAX_SPREAD = 16
CONDENSATE_MAX_CLIMB = 4
FLOWER_BREAK_SECONDS = 5.0
MAX_FLOW_STEPS_PER_FRAME = 48
MAX_WATER_CHUNK_REBUILDS_PER_FRAME = 1
HORIZONTAL_DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))

# Reachability work is bounded separately from the visible, timed drain wave.
_MAX_LOCAL_REGION = 800
MAX_REFLOW_CELLS_PER_FRAME = 256

_flow_clock = 0.0
_flow_sequence = 0
_flow_queue = []
_waiting_chunks = {}
_scheduled_flow = {}
_flow_distance = {}
_condensate_rise = {}
_plant_deadlines = {}
_water_cells_by_chunk = {}
_dirty_water_chunks = set()
_pending_reflow = None
_drain_queue = []
_scheduled_drain = {}
_cooled_chunks = set()
LAVA_STEP_SECONDS = .65
LAVA_MAX_SPREAD = 3


# -----------------------------------------------------------------------------
# State helpers
# -----------------------------------------------------------------------------
def reset():
    """Forget all simulation state when switching/resetting worlds."""
    global _flow_clock, _flow_sequence, _pending_reflow
    water_sources.clear()
    waterlogged_plants.clear()
    _liquid_overlays.clear()
    _plant_deadlines.clear()
    _flow_distance.clear()
    _condensate_rise.clear()
    _scheduled_flow.clear()
    _flow_queue.clear()
    _waiting_chunks.clear()
    _water_cells_by_chunk.clear()
    _dirty_water_chunks.clear()
    _drain_queue.clear()
    _scheduled_drain.clear()
    _cooled_chunks.clear()
    _flow_clock = 0.0
    _flow_sequence = 0
    _pending_reflow = None


def is_water_at(pos):
    pos = tuple(map(int, pos))
    return liquid_at(pos) in LIQUID_IDS


def liquid_at(pos):
    pos = tuple(map(int, pos))
    bid = w.world.get(pos)
    if base_content(bid) in WATERLOGGED_BLOCK_IDS:
        return related_content(bid, WATER_ID)
    return bid if bid in LIQUID_IDS else _liquid_overlays.get(pos)


def _track_water_cell(pos):
    chunk = w.chunks.pos_to_chunk(pos[0], pos[2])
    _water_cells_by_chunk.setdefault(chunk, set()).add(pos)


def _untrack_water_cell(pos):
    chunk = w.chunks.pos_to_chunk(pos[0], pos[2])
    cells = _water_cells_by_chunk.get(chunk)
    if cells is None:
        return
    cells.discard(pos)
    if not cells:
        _water_cells_by_chunk.pop(chunk, None)


def water_positions_in_chunk(cx, cz):
    """Return the indexed real and flower-overlaid water cells in one chunk."""
    return _water_cells_by_chunk.get((int(cx), int(cz)), ())


def forget_water_at(pos):
    """Discard simulation metadata when a game edit replaces a water voxel."""
    pos = tuple(map(int, pos))
    if _waiting_chunks and (pos[0] % 16 in (0, 15) or pos[2] % 16 in (0, 15)):
        for dx, dz in HORIZONTAL_DIRS:
            key = w.chunks.pos_to_chunk(pos[0]+dx, pos[2]+dz)
            waiting = _waiting_chunks.get(key)
            if waiting is not None:
                waiting.discard(pos)
                if not waiting:
                    _waiting_chunks.pop(key, None)
    water_sources.discard(pos)
    waterlogged_plants.pop(pos, None)
    _liquid_overlays.pop(pos, None)
    _plant_deadlines.pop(pos, None)
    _flow_distance.pop(pos, None)
    _condensate_rise.pop(pos, None)
    _scheduled_drain.pop(pos, None)
    _cancel_scheduled(pos)
    _untrack_water_cell(pos)


def refill_removed_flow(pos):
    """Refill one removed derived-water cell without resetting its flow."""
    pos = tuple(map(int, pos))
    x, y, z = pos
    for dx, dy, dz in DIRS:
        neighbour = (x + dx, y + dy, z + dz)
        if liquid_at(neighbour) == CONDENSATE_ID:
            distance = 0 if neighbour in water_sources else _flow_distance.get(neighbour)
            if distance is not None and _can_propagate(neighbour, distance):
                _schedule_flow(neighbour, distance)

    # Water can enter from above regardless of horizontal spread distance.
    above = (x, y + 1, z)
    if is_water_at(above):
        above_distance = 0 if above in water_sources else _flow_distance.get(above)
        if above_distance is not None:
            _schedule_flow(above, above_distance)

    # Sideways refill follows the same floor/range rules as normal spreading.
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        neighbour = (x + dx, y, z + dz)
        if not is_water_at(neighbour):
            continue
        distance = 0 if neighbour in water_sources else _flow_distance.get(neighbour)
        if distance is None or distance >= WATER_MAX_SPREAD:
            continue
        if _has_floor(neighbour):
            _schedule_flow(neighbour, distance)


def _is_washable_plant(bid):
    return bid in FLOWER_IDS or base_content(bid) in (SUNFLOWER_STEM_ID, SUNFLOWER_TOP_ID)


def _affected_chunks_for_positions(positions):
    affected = set()
    chunk_size = w.chunks.CHUNK_SIZE
    for x, _y, z in positions:
        cx, cz = w.chunks.pos_to_chunk(x, z)
        affected.add((cx, cz))
        if x % chunk_size == 0:
            affected.add((cx - 1, cz))
        if x % chunk_size == chunk_size - 1:
            affected.add((cx + 1, cz))
        if z % chunk_size == 0:
            affected.add((cx, cz - 1))
        if z % chunk_size == chunk_size - 1:
            affected.add((cx, cz + 1))
    return affected


def _rebuild_chunks(chunk_set):
    _dirty_water_chunks.update(chunk_set)


def request_visual_update(positions):
    _rebuild_chunks(_affected_chunks_for_positions(positions))


def _process_water_chunk_rebuilds(skip_chunks=()):
    rebuilt = 0
    for cx, cz in tuple(_dirty_water_chunks):
        if (cx, cz) in skip_chunks:
            continue
        _dirty_water_chunks.discard((cx, cz))
        if (cx, cz) not in w.chunk_entities and (cx, cz) not in w.chunks.loaded_chunks:
            continue
        w.rebuild_water_chunk(cx, cz)
        rebuilt += 1
        if rebuilt >= MAX_WATER_CHUNK_REBUILDS_PER_FRAME:
            break


def _schedule_flow(pos, distance, delay=None):
    """Schedule one cell to propagate, retaining only its best route."""
    global _flow_sequence
    pos = tuple(map(int, pos))
    distance = int(distance)
    if delay is None:
        liquid = liquid_at(pos)
        delay = LAVA_STEP_SECONDS if liquid == LAVA_ID else CONDENSATE_STEP_SECONDS if liquid == CONDENSATE_ID else FLOW_STEP_SECONDS
    due = _flow_clock + max(0.0, float(delay))

    previous = _scheduled_flow.get(pos)
    if previous is not None:
        previous_due, previous_distance = previous
        if previous_distance <= distance and previous_due <= due:
            return

    _flow_sequence += 1
    _scheduled_flow[pos] = (due, distance)
    heapq.heappush(_flow_queue, (due, _flow_sequence, pos, distance))


def _cancel_scheduled(pos):
    # Heap entries are discarded lazily when popped.
    _scheduled_flow.pop(pos, None)


def _target_can_accept(pos, distance):
    if w.streaming_active and w.chunks.pos_to_chunk(pos[0], pos[2]) not in w.generated_chunks:
        return False
    if not w.world_contains(pos[0], pos[2]):
        return False
    bid = w.world.get(pos, 0)
    if bid == 0 or _is_washable_plant(bid):
        return True
    if bid not in LIQUID_IDS or pos in water_sources:
        return False
    previous = _flow_distance.get(pos)
    return previous is None or distance < previous


def _has_floor(pos):
    x, y, z = pos
    if y == 0 and w.ground_platform_contains(x + 0.5, z + 0.5):
        return True
    below = (x, y - 1, z)
    bid = w.world.get(below, 0)
    # Submerged water also spreads sideways under pressure. Requiring a solid
    # floor left permanent air pockets in mined ocean walls and seabeds.
    return block_is_solid(bid) or (pos in water_sources and liquid_at(pos) == WATER_ID
                                   and liquid_at((x, y + 1, z)) == WATER_ID)


def _route_is_open(pos):
    if w.streaming_active and w.chunks.pos_to_chunk(pos[0], pos[2]) not in w.generated_chunks:
        return False
    if not w.world_contains(pos[0], pos[2]):
        return False
    bid = w.world.get(pos, 0)
    return bid == 0 or _is_washable_plant(bid) or (
        bid in LIQUID_IDS and pos not in water_sources
    )


def _horizontal_targets(pos, distance):
    """Choose all shortest supported routes to a drop within the flow range.

    Search walks face-adjacent, unobstructed cells at the current height. Every
    intermediate cell needs a solid floor; an unsupported cell ends the route
    at its drop. Existing derived water remains traversable so filling one
    route does not hide it from the other equally short routes.
    """
    remaining = WATER_MAX_SPREAD - distance
    if remaining <= 0 or not _has_floor(pos):
        return ()
    x, y, z = pos
    targets = tuple(
        (x + dx, y, z + dz) for dx, dz in HORIZONTAL_DIRS
        if _route_is_open((x + dx, y, z + dz))
    )
    queue = deque((target, target, 1) for target in targets)
    visited = {(target, target) for target in targets}
    nearest = remaining + 1
    selected = set()

    while queue:
        cell, first_step, steps = queue.popleft()
        if steps > remaining or steps > nearest:
            continue
        cx, cy, cz = cell
        below = (cx, cy - 1, cz)
        if cy > 0 and (_route_is_open(below) or is_water_at(below)):
            nearest = steps
            selected.add(first_step)
            continue
        if steps == remaining or not _has_floor(cell):
            continue
        for dx, dz in HORIZONTAL_DIRS:
            neighbour = (cx + dx, cy, cz + dz)
            state = (neighbour, first_step)
            if neighbour == pos or state in visited or not _route_is_open(neighbour):
                continue
            visited.add(state)
            queue.append((neighbour, first_step, steps + 1))

    # Without an accessible drop, water spreads over the available flat floor.
    return tuple(target for target in targets if target in selected) if selected else targets


def _can_propagate(pos, distance):
    if liquid_at(pos) == LAVA_ID:
        x, y, z = pos
        if any(liquid_at((x+dx, y+dy, z+dz)) == WATER_ID for dx, dy, dz in DIRS):
            return True
        if distance >= LAVA_MAX_SPREAD:
            return False
    if liquid_at(pos) == CONDENSATE_ID:
        return any(_target_can_accept(target, next_distance)
                   for target, next_distance, _rise in _condensate_targets(pos, distance))
    x, y, z = pos
    if y > 0 and _target_can_accept((x, y - 1, z), 0):
        return True
    if distance >= WATER_MAX_SPREAD or not _has_floor(pos):
        return False
    next_distance = distance + 1
    return any(
        _target_can_accept((x + dx, y, z + dz), next_distance)
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))
    )


def _touches_wall(pos):
    x, y, z = pos
    return any(block_is_solid(w.world.get((x + dx, y, z + dz), 0))
               for dx, dz in HORIZONTAL_DIRS)


def _condensate_targets(pos, distance, rise=None):
    """Bounded superfluid-inspired spreading and wall films, not a quantum solver."""
    if distance >= CONDENSATE_MAX_SPREAD:
        return ()
    if rise is None:
        rise = _condensate_rise.get(pos, 0)
    x, y, z = pos
    targets = []
    if y > 0:
        targets.append(((x, y - 1, z), distance + 1, rise))
    wall = _touches_wall(pos)
    if _has_floor(pos) or wall:
        targets.extend(((x + dx, y, z + dz), distance + 1, rise)
                       for dx, dz in HORIZONTAL_DIRS)
    above = (x, y + 1, z)
    if wall and rise < CONDENSATE_MAX_CLIMB and _touches_wall(above):
        targets.append((above, distance + 1, rise + 1))
    return tuple(targets)


def initialize_sources(sources):
    """
    Initialize a generated/loaded world's sources without filling the result in
    one frame. Only exposed boundary sources enter the timed propagation queue.
    """
    global _flow_clock, _flow_sequence, _pending_reflow
    waterlogged_plants.clear()
    _liquid_overlays.clear()
    _plant_deadlines.clear()
    _flow_distance.clear()
    _condensate_rise.clear()
    _scheduled_flow.clear()
    _flow_queue.clear()
    _water_cells_by_chunk.clear()
    _dirty_water_chunks.clear()
    _drain_queue.clear()
    _scheduled_drain.clear()
    _flow_clock = 0.0
    _flow_sequence = 0
    _pending_reflow = None

    valid_sources = {
        tuple(map(int, pos))
        for pos in sources
        if w.world.get(tuple(map(int, pos))) in LIQUID_IDS
    }
    water_sources.clear()
    water_sources.update(valid_sources)

    for pos in valid_sources:
        _flow_distance[pos] = 0
        _track_water_cell(pos)
    for pos in valid_sources:
        if _can_propagate(pos, 0):
            _schedule_flow(pos, 0)


# -----------------------------------------------------------------------------
# Timed propagation
# -----------------------------------------------------------------------------
def _waterlog_plant(pos, bid, distance, changed, liquid=WATER_ID):
    first_contact = pos not in waterlogged_plants
    waterlogged_plants[pos] = bid
    _liquid_overlays.setdefault(pos, liquid)
    _track_water_cell(pos)
    if first_contact:
        _plant_deadlines[pos] = _flow_clock + FLOWER_BREAK_SECONDS
        changed.add(pos)

    previous = _flow_distance.get(pos)
    if previous is None or distance < previous:
        _flow_distance[pos] = distance
        _schedule_flow(pos, distance)
        return True
    return first_contact


def _fill_target(pos, distance, changed, liquid=WATER_ID):
    """Add/improve flowing water at one target and queue its next step."""
    if not w.world_contains(pos[0], pos[2]):
        return False
    bid = w.world.get(pos, 0)
    if base_content(bid) in WATERLOGGED_BLOCK_IDS:
        return False  # Aquatic plants already contain permanent native water.

    if bid in LIQUID_IDS:
        if bid != liquid:
            return False
        if pos in water_sources:
            return False
        previous = _flow_distance.get(pos)
        if previous is not None and previous <= distance:
            return False
        _flow_distance[pos] = distance
        _scheduled_drain.pop(pos, None)
        _track_water_cell(pos)
        _schedule_flow(pos, distance)
        return True

    if _is_washable_plant(bid):
        _scheduled_drain.pop(pos, None)
        return _waterlog_plant(pos, bid, distance, changed, liquid)

    if bid != 0:
        return False

    w.world[pos] = liquid
    _flow_distance[pos] = distance
    _track_water_cell(pos)
    _schedule_flow(pos, distance)
    changed.add(pos)
    return True


def _propagate_cell(pos, distance, changed):
    if pos in _scheduled_drain:
        return
    if not is_water_at(pos):
        _flow_distance.pop(pos, None)
        return

    if pos in water_sources:
        distance = 0
        _flow_distance[pos] = 0
    elif _flow_distance.get(pos) != distance:
        return

    # An unloaded neighbour is unknown terrain, not an open hole in a garden
    # wall. Resume this source only after its neighbouring data is published.
    if w.streaming_active:
        waiting = False
        for dx, dz in HORIZONTAL_DIRS:
            key = w.chunks.pos_to_chunk(pos[0]+dx, pos[2]+dz)
            if key not in w.generated_chunks and w.chunks.chunk_in_world(*key):
                _waiting_chunks.setdefault(key, set()).add(pos)
                waiting = True
        if waiting:
            return

    x, y, z = pos
    _cool_contact(pos, changed)
    if not is_water_at(pos):
        return

    # Falling has priority and resets the horizontal range. A falling column
    # advances one block per flow tick, which makes downward movement visible
    # and bounds the work performed in any single frame.
    liquid = liquid_at(pos)
    if liquid == CONDENSATE_ID:
        for target, next_distance, rise in _condensate_targets(pos, distance):
            if _fill_target(target, next_distance, changed, liquid):
                _condensate_rise[target] = rise
        return
    if y > 0 and _fill_target((x, y - 1, z), 0, changed, liquid):
        return

    if distance >= (LAVA_MAX_SPREAD if liquid == LAVA_ID else WATER_MAX_SPREAD) or not _has_floor(pos):
        return

    next_distance = distance + 1
    for target in _horizontal_targets(pos, distance):
        _fill_target(target, next_distance, changed, liquid)


def chunk_ready(cx, cz):
    for pos in _waiting_chunks.pop((cx, cz), ()):
        if is_water_at(pos):
            _schedule_flow(pos, _flow_distance.get(pos, 0))


def _cool_contact(pos, changed):
    liquid = liquid_at(pos)
    if liquid not in (WATER_ID, LAVA_ID):
        return
    x, y, z = pos
    neighbours = [(x+dx, y+dy, z+dz) for dx, dy, dz in DIRS]
    lava_cells = [pos] if liquid == LAVA_ID and any(liquid_at(p) == WATER_ID for p in neighbours) else (
        [p for p in neighbours if liquid_at(p) == LAVA_ID] if liquid == WATER_ID else [])
    for cell in lava_cells:
        from systems import sounds
        if w.current_mode == 'game':
            sounds.play('ambient/steam', position=cell, external=True, cooldown=.6)
        hardened = B('obsidian') if cell in water_sources else B('basalt')
        forget_water_at(cell)
        w.world[cell] = hardened
        w.update_chunk_block_index(cell, hardened)
        w.update_solid_column_top(cell[0], cell[2])
        if w.current_mode == 'game':
            w.player_changes[cell] = hardened
        _cooled_chunks.update(_affected_chunks_for_positions({cell}))
        changed.add(cell)


def _rebuild_cooled():
    if _cooled_chunks:
        key = _cooled_chunks.pop()
        if key in w.chunk_entities:
            w.rebuild_chunk(*key)


def _remove_waterlogged_overlay(pos):
    waterlogged_plants.pop(pos, None)
    _liquid_overlays.pop(pos, None)
    _plant_deadlines.pop(pos, None)
    _flow_distance.pop(pos, None)
    _condensate_rise.pop(pos, None)
    _cancel_scheduled(pos)
    _untrack_water_cell(pos)


def _sunflower_pair(pos, bid):
    x, y, z = pos
    flower = related_content(bid, BID_SUNFLOWER)
    stem = related_content(bid, SUNFLOWER_STEM_ID)
    top = related_content(bid, SUNFLOWER_TOP_ID)
    if bid == flower:
        if w.world.get((x, y + 1, z)) == stem:
            group = [pos, (x, y + 1, z)]
            if w.world.get((x, y + 2, z)) == top:
                group.append((x, y + 2, z))
            return tuple(group)
        if w.world.get((x, y + 1, z)) == top:
            return (pos, (x, y + 1, z))
    if bid == stem and w.world.get((x, y - 1, z)) == flower:
        group = [(x, y - 1, z), pos]
        if w.world.get((x, y + 1, z)) == top:
            group.append((x, y + 1, z))
        return tuple(group)
    if bid == top:
        if w.world.get((x, y - 1, z)) == stem:
            group = [(x, y - 1, z), pos]
            if w.world.get((x, y - 2, z)) == flower:
                group.insert(0, (x, y - 2, z))
            return tuple(group)
        if w.world.get((x, y - 1, z)) == flower:
            return ((x, y - 1, z), pos)
    return (pos,)


def _destroy_due_plants(changed, plant_changed):
    due = [
        pos
        for pos, deadline in tuple(_plant_deadlines.items())
        if deadline <= _flow_clock
    ]
    handled = set()

    for pos in due:
        if pos in handled:
            continue
        expected_bid = waterlogged_plants.get(pos)
        if expected_bid is None:
            _plant_deadlines.pop(pos, None)
            continue

        # If another game action replaced the flower, never overwrite that
        # newer block with water.
        if w.world.get(pos) != expected_bid:
            _remove_waterlogged_overlay(pos)
            changed.add(pos)
            continue

        group = _sunflower_pair(pos, expected_bid)
        handled.update(group)
        for plant_pos in group:
            current_bid = w.world.get(plant_pos, 0)
            has_water = plant_pos in waterlogged_plants
            liquid = liquid_at(plant_pos)

            waterlogged_plants.pop(plant_pos, None)
            _liquid_overlays.pop(plant_pos, None)
            _plant_deadlines.pop(plant_pos, None)

            if _is_washable_plant(current_bid):
                w.world.pop(plant_pos, None)
                w.update_chunk_block_index(plant_pos, 0)
                plant_changed.add(plant_pos)
                if w.current_mode == "game":
                    # Persist the destroyed plant, not the temporary flowing
                    # water that happens to occupy its voxel now.
                    w.player_changes[plant_pos] = 0

            if has_water:
                w.world[plant_pos] = liquid
            else:
                _flow_distance.pop(plant_pos, None)
                _cancel_scheduled(plant_pos)
                _untrack_water_cell(plant_pos)
            changed.add(plant_pos)


def update(dt):
    """Advance water flow and five-second flower washout timers."""
    global _flow_clock
    try:
        frame_dt = max(0.0, float(dt))
    except (TypeError, ValueError):
        return

    _flow_clock += frame_dt
    for entities in w.chunk_entities.values():
        for entity in entities:
            if getattr(entity, '_mimecraft_condensate_layer', False) or getattr(entity, '_mimecraft_glowing', False):
                entity.set_shader_input('phase', _flow_clock)
    changed = set()
    _rebuild_cooled()
    plant_changed = set()
    steps = 0

    # Briefly pause while reachability is computed. Draining afterwards runs
    # alongside normal flow; orphan cells cannot propagate.
    if _pending_reflow is not None:
        _advance_reflow(MAX_REFLOW_CELLS_PER_FRAME, changed)
        if _pending_reflow is not None:
            if changed:
                _rebuild_chunks(_affected_chunks_for_positions(changed))
            _process_water_chunk_rebuilds()
            return

    _advance_drain(changed)
    while _flow_queue and steps < MAX_FLOW_STEPS_PER_FRAME:
        due, _sequence, pos, distance = _flow_queue[0]
        if due > _flow_clock:
            break
        heapq.heappop(_flow_queue)
        steps += 1

        if _scheduled_flow.get(pos) != (due, distance):
            continue
        del _scheduled_flow[pos]
        _propagate_cell(pos, distance, changed)

    _destroy_due_plants(changed, plant_changed)
    if changed:
        _rebuild_chunks(_affected_chunks_for_positions(changed))
    plant_chunks = set()
    if plant_changed:
        plant_chunks = {
            w.chunks.pos_to_chunk(pos[0], pos[2])
            for pos in plant_changed
        }
        for cx, cz in plant_chunks:
            if (cx, cz) in w.chunk_entities:
                w.rebuild_plant_chunk(cx, cz)
    _process_water_chunk_rebuilds(skip_chunks=plant_chunks)


# -----------------------------------------------------------------------------
# Local cleanup/reflow after block edits
# -----------------------------------------------------------------------------
def _advance_reflow(budget, changed):
    """Find surviving supply without clearing the existing stream."""
    global _pending_reflow
    job = _pending_reflow

    while job is not None:
        if not job['queue']:
            if job['phase'] == 'scan':
                job['phase'] = 'supply'
                job['queue'] = deque((pos, 0, liquid_at(pos), 0) for pos in job['sources'])
                continue
            if job['phase'] == 'supply':
                job['phase'] = 'schedule'
                job['queue'] = deque(job['region'].items())
                job['drain_start'] = _flow_clock
                continue
            _pending_reflow = None
            return

        if budget <= 0:
            return
        budget -= 1
        if job['phase'] == 'schedule':
            pos, depth = job['queue'].popleft()
            if not is_water_at(pos):
                continue
            if pos in job['supply']:
                _scheduled_drain.pop(pos, None)
                _flow_distance[pos] = job['supply'][pos]
                if liquid_at(pos) == CONDENSATE_ID:
                    _condensate_rise[pos] = job['rises'].get(pos, 0)
                if _can_propagate(pos, _flow_distance[pos]):
                    _schedule_flow(pos, _flow_distance[pos])
            elif pos not in water_sources:
                _cancel_scheduled(pos)
                _flow_distance.pop(pos, None)
                # A dry front advances one voxel per ordinary flow tick.
                step = CONDENSATE_STEP_SECONDS if liquid_at(pos) == CONDENSATE_ID else FLOW_STEP_SECONDS
                due = job['drain_start'] + max(1, depth) * step
                due = min(due, _scheduled_drain.get(pos, due))
                _scheduled_drain[pos] = due
                heapq.heappush(_drain_queue, (due, pos))
            continue
        if job['phase'] == 'scan':
            depth, pos = heapq.heappop(job['queue'])
            if pos in job['region']:
                continue
            if not is_water_at(pos):
                continue
            job['region'][pos] = depth
            if pos in water_sources:
                job['sources'].add(pos)
                # Permanent sources supply this component independently. Do
                # not scan through them into an entire generated ocean.
                continue
            for dx, dy, dz in DIRS:
                neighbour = (pos[0] + dx, pos[1] + dy, pos[2] + dz)
                if neighbour not in job['region'] and is_water_at(neighbour):
                    heapq.heappush(job['queue'], (depth + 1, neighbour))
            continue

        pos, distance, liquid, rise = job['queue'].popleft()
        if not w.world_contains(pos[0], pos[2]):
            continue
        bid = w.world.get(pos, 0)
        if bid != 0 and bid not in LIQUID_IDS and not _is_washable_plant(bid) and base_content(bid) not in WATERLOGGED_BLOCK_IDS:
            continue
        existing_liquid = liquid_at(pos)
        if existing_liquid is not None and existing_liquid != liquid:
            continue
        if pos in water_sources:
            distance = 0
        previous = job['supply'].get(pos)
        if previous is not None and previous <= distance:
            continue
        job['supply'][pos] = distance
        job['rises'][pos] = rise
        x, y, z = pos
        if liquid == CONDENSATE_ID:
            for target, next_distance, next_rise in _condensate_targets(pos, distance, rise):
                job['queue'].append((target, next_distance, liquid, next_rise))
            continue
        below = (x, y - 1, z)
        if y > 0 and (_route_is_open(below) or is_water_at(below)):
            job['queue'].append((below, 0, liquid, 0))
        elif distance < (LAVA_MAX_SPREAD if liquid == LAVA_ID else WATER_MAX_SPREAD) and _has_floor(pos):
            for target in _horizontal_targets(pos, distance):
                job['queue'].append((target, distance + 1, liquid, 0))


def _advance_drain(changed):
    steps = 0
    while _drain_queue and steps < MAX_FLOW_STEPS_PER_FRAME:
        due, pos = _drain_queue[0]
        if due > _flow_clock:
            break
        heapq.heappop(_drain_queue)
        steps += 1
        if _scheduled_drain.get(pos) != due:
            continue
        del _scheduled_drain[pos]
        if pos in water_sources:
            continue
        if is_water_at(pos):
            # Leave a flooded flower intact when its water recedes in time.
            if pos in waterlogged_plants:
                _remove_waterlogged_overlay(pos)
            else:
                w.world.pop(pos, None)
                forget_water_at(pos)
            changed.add(pos)


def update_water_around(cx, cy, cz):
    """
    Recompute supply, then drain unsupported water at the normal flow speed.
    """
    global _pending_reflow
    center = (int(cx), int(cy), int(cz))
    seeds = []
    if is_water_at(center):
        seeds.append(center)
    for dx, dy, dz in DIRS:
        neighbour = (center[0] + dx, center[1] + dy, center[2] + dz)
        if is_water_at(neighbour):
            seeds.append(neighbour)

    # A changed floor or wall can alter the preferred route of water several
    # blocks away, even when the edit does not directly touch existing water.
    nearby_seeds = []
    for dx in range(-WATER_MAX_SPREAD, WATER_MAX_SPREAD + 1):
        reach = WATER_MAX_SPREAD - abs(dx)
        for dz in range(-reach, reach + 1):
            for y in (center[1], center[1] + 1):
                neighbour = (center[0] + dx, y, center[2] + dz)
                if is_water_at(neighbour):
                    nearby_seeds.append(neighbour)
    # Start the recession at the edit and follow connected water around bends.
    # A remote floor edit still needs to discover the nearby stream.
    if not seeds:
        seeds = nearby_seeds

    # Another edit can split a region while its cleanup is still running.
    # Keep every discovered component, including cells not yet scanned.
    if _pending_reflow is not None:
        seeds.extend(_pending_reflow['region'])
        if _pending_reflow['phase'] == 'scan':
            seeds.extend(pos for _depth, pos in _pending_reflow['queue'])
        _pending_reflow = None
    seeds.extend(_scheduled_drain)

    if not seeds:
        _cancel_scheduled(center)
        _flow_distance.pop(center, None)
        _untrack_water_cell(center)
        if center in waterlogged_plants:
            waterlogged_plants.pop(center, None)
            _liquid_overlays.pop(center, None)
            _plant_deadlines.pop(center, None)
        _rebuild_chunks(_affected_chunks_for_positions({center}))
        return

    seeds = set(seeds)
    _pending_reflow = {
        'phase': 'scan',
        'queue': [(abs(pos[0] - center[0]) + abs(pos[1] - center[1]) + abs(pos[2] - center[2]), pos)
                  for pos in seeds],
        'region': {},
        'sources': set(),
        'supply': {},
        'rises': {},
    }
    heapq.heapify(_pending_reflow['queue'])
    changed = {center}
    _advance_reflow(_MAX_LOCAL_REGION, changed)
    _rebuild_chunks(_affected_chunks_for_positions(changed))


# -----------------------------------------------------------------------------
# Convenience wrappers
# -----------------------------------------------------------------------------
def add_water_source(x, y, z, liquid=WATER_ID):
    pos = (int(x), int(y), int(z))
    if not w.world_contains(pos[0], pos[2]):
        return
    water_sources.add(pos)
    _condensate_rise.pop(pos, None)
    _scheduled_drain.pop(pos, None)
    waterlogged_plants.pop(pos, None)
    _liquid_overlays.pop(pos, None)
    _plant_deadlines.pop(pos, None)
    w.world[pos] = liquid
    _flow_distance[pos] = 0
    _track_water_cell(pos)
    _schedule_flow(pos, 0)


def remove_water_source(x, y, z):
    pos = (int(x), int(y), int(z))
    forget_water_at(pos)
    if w.world.get(pos) in LIQUID_IDS:
        w.world.pop(pos, None)
    update_water_around(*pos)
