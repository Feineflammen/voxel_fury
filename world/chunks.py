import math
from collections import deque
from time import perf_counter
import world.world as w
from blocks.block_definitions import CHUNK_SIZE, WORLD_HALF, RENDER_DIST
from systems import performance_debug

loaded_chunks = set()
_last_player_chunk = None
render_distance = RENDER_DIST
_chunk_build_queue = deque()
_active_build = None
_data_unload_queue = deque()
_pending_data_unloads = set()
_active_data_unload = None
BUILD_BUDGET_SECONDS = .004
STRIP_BUILD_BUDGET_SECONDS = .008
_airborne_streaming = False
_fast_travel = False
_last_motion = None
_strip_mesh_keys = set()
_strip_contact_columns = range(0)
FAST_TRAVEL_SPEED = 48.
# The swept hull of a jet is wider than that of the ground vehicles.
CONTACT_MARGIN = 6.
_MESH_NEIGHBOURS = ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))

def pos_to_chunk(x, z):
    return (int(math.floor(x / CHUNK_SIZE)), int(math.floor(z / CHUNK_SIZE)))

def get_chunks_in_range(cx, cz, dist):
    result = []
    for dx in range(-dist, dist + 1):
        for dz in range(-dist, dist + 1):
            if chunk_in_world(cx + dx, cz + dz):
                result.append((cx + dx, cz + dz))
    return result


def chunk_in_world(cx, cz):
    return (cx * CHUNK_SIZE < WORLD_HALF and (cx + 1) * CHUNK_SIZE > -WORLD_HALF
            and cz * CHUNK_SIZE < WORLD_HALF and (cz + 1) * CHUNK_SIZE > -WORLD_HALF)


def build_chunk(cx, cz):
    if not chunk_in_world(cx, cz) or (cx, cz) in loaded_chunks:
        return
    loaded_chunks.add((cx, cz))
    _chunk_build_queue.append((cx, cz))

def build_chunk_immediate(cx, cz):
    if not chunk_in_world(cx, cz) or (cx, cz) in loaded_chunks:
        return
    loaded_chunks.add((cx, cz))
    _prepare_data(cx, cz)
    w.rebuild_chunk(cx, cz)

def _build_steps(cx, cz):
    if w.streaming_active:
        needs_neighbours = not (_airborne_streaming or _fast_travel or (cx, cz) in _strip_mesh_keys)
        neighbours = _MESH_NEIGHBOURS if needs_neighbours else ((0, 0),)
        for dx, dz in neighbours:
            yield from w.ensure_chunk_data_steps(cx+dx, cz+dz)
    return (yield from w.rebuild_chunk_steps(cx, cz))


def process_block_build(limit=1):
    """Yield within chunks as well: a tall mountain must not block a frame."""
    global _active_build
    # Give imminent road chunks more budget to avoid generating them synchronously at contact.
    next_key = _chunk_build_queue[0] if _chunk_build_queue else None
    if _active_build is not None:
        next_key = _active_build[0]
    crosses_seam = (next_key in _strip_mesh_keys and len(_strip_contact_columns) > 1
                    and next_key[0] in _strip_contact_columns)
    budget = STRIP_BUILD_BUDGET_SECONDS if crosses_seam else BUILD_BUDGET_SECONDS
    deadline = perf_counter()+budget
    _process_data_unload(deadline)
    completed = 0
    while perf_counter() < deadline and completed < limit:
        if _active_build is None:
            if not _chunk_build_queue:
                return
            key = _chunk_build_queue.popleft()
            if key not in loaded_chunks:
                continue
            _active_build = (key, _build_steps(*key))
        key, work = _active_build
        try:
            if performance_debug.recording_frame():
                phase = getattr(getattr(work, 'gi_yieldfrom', None), 'gi_code', None)
                if phase is None:
                    name = 'Chunk build setup'
                elif phase.co_name == 'rebuild_chunk_steps':
                    name = 'Chunk geometry and mesh creation'
                else:
                    name = 'Terrain generation and block data'
                performance_debug.measure(name, next, work)
            else:
                next(work)
        except StopIteration as finished:
            _active_build = None
            if finished.value is False and key in loaded_chunks:
                _chunk_build_queue.appendleft(key)
            completed += 1


def _cancel_build(key=None):
    global _active_build
    if _active_build is not None and (key is None or _active_build[0] == key):
        _active_build[1].close()
        _active_build = None

def unload_chunk(cx, cz):
    _cancel_build((cx, cz))
    if (cx, cz) not in loaded_chunks:
        return
    if (cx, cz) in w.chunk_entities:
        for e in w.chunk_entities[(cx, cz)]:
            w.enqueue_destroy(e)
        del w.chunk_entities[(cx, cz)]
    loaded_chunks.discard((cx, cz))

def unload_all_chunks():
    global _airborne_streaming, _fast_travel, _last_motion, _last_player_chunk, _active_data_unload, _strip_contact_columns
    _airborne_streaming = _fast_travel = False
    _last_motion = _last_player_chunk = None
    _strip_mesh_keys.clear()
    _strip_contact_columns = range(0)
    _cancel_build()
    for ents in list(w.chunk_entities.values()):
        for e in ents:
            w.enqueue_destroy(e)
    w.chunk_entities.clear()
    loaded_chunks.clear()
    _chunk_build_queue.clear()
    _data_unload_queue.clear()
    _pending_data_unloads.clear()
    _active_data_unload = None


@performance_debug.stage('Chunk data retirement')
def _process_data_unload(deadline=None):
    """Retirement shares the build budget; large chunks yield during deletion."""
    global _active_data_unload
    if deadline is None:
        deadline = perf_counter()+BUILD_BUDGET_SECONDS
    # Reserve most of the common budget for forward generation.
    deadline = min(deadline, perf_counter()+BUILD_BUDGET_SECONDS*.25)
    if _active_data_unload is None and _data_unload_queue:
        key = _data_unload_queue.popleft()
        _pending_data_unloads.discard(key)
        if key not in w.generated_chunks or key in loaded_chunks:
            return
        if _last_player_chunk is not None and max(abs(key[i]-_last_player_chunk[i]) for i in (0, 1)) <= render_distance+2:
            return
        _active_data_unload = w.retire_chunk_data(*key)
    while _active_data_unload is not None and perf_counter() < deadline:
        try:
            next(_active_data_unload)
        except StopIteration:
            _active_data_unload = None

def _prepare_data(cx, cz):
    if w.streaming_active:
        for dx, dz in _MESH_NEIGHBOURS:
            w.ensure_chunk_data(cx+dx, cz+dz)


def _ensure_contact_data(key):
    # Finish a partially built road chunk instead of regenerating its voxels
    # if the player reaches it before the end of the budgeted build.
    global _active_build
    if _active_build is not None and _active_build[0] == key and key in _strip_mesh_keys:
        work = _active_build[1]
        while key not in w.generated_chunks:
            try:
                next(work)
            except StopIteration as finished:
                _active_build = None
                if finished.value is False and key in loaded_chunks:
                    _chunk_build_queue.appendleft(key)
                break
    if key not in w.generated_chunks:
        w.ensure_chunk_data(*key)


def prepare_arrival_data(cx, cz):
    global _last_player_chunk
    # Also force the next streaming update to retire the destination if the
    # teleport is cancelled while voxel data or meshes are being prepared.
    _last_player_chunk = None
    for key in get_chunks_in_range(cx, cz, 1):
        yield from w.ensure_chunk_data_steps(*key)


def prepare_arrival_meshes(cx, cz):
    keys = get_chunks_in_range(cx, cz, 1)
    keys.sort(key=lambda key: (key[0]-cx)**2+(key[1]-cz)**2)
    for x, z in keys:
        key = x, z
        if key not in w.chunk_entities:
            for dx, dz in _MESH_NEIGHBOURS:
                yield from w.ensure_chunk_data_steps(x+dx, z+dz)
            while (yield from w.rebuild_chunk_steps(x, z)) is False:
                yield
        # A nearby teleport can finish a job the streaming queue already knew
        # about. Only register it as complete once the mesh exists.
        _cancel_build(key)
        if key in _chunk_build_queue:
            _chunk_build_queue.remove(key)
        loaded_chunks.add(key)


def set_render_distance(value):
    global render_distance, _last_player_chunk
    try:
        render_distance = max(2, min(10, int(value)))
    except (TypeError, ValueError, OverflowError):
        render_distance = RENDER_DIST
    _last_player_chunk = None
    return render_distance


def update_chunks(px, pz, *, py=None, velocity=None):
    global _last_player_chunk, _airborne_streaming, _fast_travel, _last_motion, _strip_contact_columns
    speed = math.hypot(velocity.x, velocity.z) if velocity is not None else 0.
    dx, dz = (velocity.x/speed, velocity.z/speed) if speed else (0., 0.)
    strip = None
    airborne = False
    if py is not None and w.streaming_active:
        from world import dragstrips, terrain
        if abs(dx) <= .6:
            candidate = dragstrips.in_player_cell(px, pz, w.current_seed)
            if (candidate is not None and abs(px-candidate.x-.5) <= dragstrips.PAVED_HALF_WIDTH+.5
                    and -dragstrips.APPROACH <= pz-candidate.z <= dragstrips.FINISH+dragstrips.RUNOFF
                    and abs(py-candidate.y-1) <= 5):
                strip = candidate
        if strip is None:
            ground = max(terrain.profile(math.floor(px+ox), math.floor(pz+oz), w.current_seed)[1]
                         for ox, oz in ((0, 0), (-16, -16), (16, -16), (-16, 16), (16, 16)))
            airborne = py > ground+24
    cx, cz = pos_to_chunk(px, pz)
    fast = w.streaming_active and speed >= FAST_TRAVEL_SPEED
    moved = (cx, cz) != _last_player_chunk or airborne != _airborne_streaming
    contact_columns = range(0)
    if w.streaming_active and not airborne:
        if (fast or strip is not None) and _last_player_chunk is not None and not _airborne_streaming:
            # Keep the contact area ready even between chunk crossings. Land
            # farther ahead is prepared by the budgeted build queue.
            low_x, low_z = pos_to_chunk(px-CONTACT_MARGIN, pz-CONTACT_MARGIN)
            high_x, high_z = pos_to_chunk(px+CONTACT_MARGIN, pz+CONTACT_MARGIN)
            for x in range(low_x, high_x+1):
                for z in range(low_z, high_z+1):
                    if (x, z) not in w.generated_chunks and chunk_in_world(x, z):
                        _ensure_contact_data((x, z))
        elif moved or _fast_travel or _strip_mesh_keys:
            for ck in get_chunks_in_range(cx, cz, 1):
                w.ensure_chunk_data(*ck)
        if strip is not None:
            contact_columns = range(math.floor((px-CONTACT_MARGIN)/CHUNK_SIZE),
                                    math.floor((px+CONTACT_MARGIN)/CHUNK_SIZE)+1)
    # Reconsider direction changes within a chunk, without sorting on every
    # frame for small steering noise. These bins affect priority only.
    motion = (round(math.atan2(velocity.z, velocity.x)*8/math.pi), int(min(speed, 320)//16)) if speed else (0, 0)
    motion += (strip, contact_columns)
    if not moved and fast == _fast_travel and motion == _last_motion:
        return
    _last_motion = motion
    _airborne_streaming = airborne
    _fast_travel = fast
    _last_player_chunk = (cx, cz)
    needed = set(get_chunks_in_range(cx, cz, render_distance))
    if fast:
        # A narrow corridor buys processing time with only a few extra chunks.
        # At low render distances a jet can cross the entire normal view in
        # the time it takes to generate several neighbouring chunks.
        lead = min(render_distance+2, max(2., speed*.45/CHUNK_SIZE))
        for step in range(1, math.ceil(lead*2)+1):
            key = (cx+math.floor(.5+dx*step/2), cz+math.floor(.5+dz*step/2))
            if chunk_in_world(*key):
                needed.add(key)
        if _active_build is not None:
            key = _active_build[0]
            ox, oz = key[0]-cx, key[1]-cz
            # A turn can move the corridor sideways before its current mesh
            # finishes. Keep that job while it is still ahead and in range.
            if max(abs(ox), abs(oz)) <= render_distance+2 and dx*ox+dz*oz > 0:
                needed.add(key)
    else:
        lead = min(render_distance if airborne else render_distance-1, speed/32.)
    _strip_mesh_keys.clear()
    _strip_contact_columns = contact_columns
    if strip is not None:
        # Prepare both lanes while the car is at the lights. Include the next
        # contact row beyond each end so the transition to normal terrain is ready.
        left, first = pos_to_chunk(strip.x-dragstrips.PAVED_HALF_WIDTH, strip.z-dragstrips.APPROACH)
        right, last = pos_to_chunk(strip.x+dragstrips.PAVED_HALF_WIDTH, strip.z+dragstrips.FINISH+dragstrips.RUNOFF)
        left, right = min(left, contact_columns.start), max(right, contact_columns.stop-1)
        direction = -1 if dz < 0 else 1
        rows = range(cz, cz+6*direction, direction)
        _strip_mesh_keys.update((x, z) for z in rows for x in range(left, right+1)
                                if (first <= z <= last or (x in contact_columns and first-1 <= z <= last+1))
                                and chunk_in_world(x, z))
        needed.update(_strip_mesh_keys)
    for ck in tuple(loaded_chunks - needed):
        unload_chunk(*ck)
    if w.streaming_active:
        for ck in tuple(w.generated_chunks):
            if ck not in needed and max(abs(ck[0]-cx), abs(ck[1]-cz)) > render_distance+2:
                if ck not in _pending_data_unloads:
                    _pending_data_unloads.add(ck)
                    _data_unload_queue.append(ck)
    pending = set(_chunk_build_queue) & needed
    _chunk_build_queue.clear()
    prioritize_nearby = not fast and (not airborne or lead <= 1)
    ahead_x = cx+dx*lead
    ahead_z = cz+dz*lead
    strip_ahead_z = cz
    if strip is not None and fast:
        # When both chunks of a row are needed, finish them sooner. A single
        # column can keep the normal fast-travel lead.
        strip_lead = 1 if len(contact_columns) > 1 else lead
        strip_ahead_z += math.copysign(strip_lead, dz)
    def priority(ck):
        if ck in _strip_mesh_keys:
            return (ck[0] not in contact_columns, abs(ck[1]-strip_ahead_z), abs(ck[0]-cx), ck)
        outside_nearby = prioritize_nearby and max(abs(ck[0]-cx), abs(ck[1]-cz)) > 1
        return (2+outside_nearby, (ck[0]-ahead_x)**2+(ck[1]-ahead_z)**2, (ck[0]-cx)**2+(ck[1]-cz)**2, ck)
    for ck in sorted(needed, key=priority):
        if ck in pending:
            _chunk_build_queue.append(ck)
        elif ck not in loaded_chunks:
            build_chunk(*ck)
