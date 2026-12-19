import os, json, random, math, copy
from ursina import Vec3
import world.world as w
import world.chunks as chunks
from blocks.block_definitions import *
import entities.sheep as sheep
import systems.day_night as day_night
import player.player_controller as pc
import systems.gameplay as gp
import world.dimensions as dimensions
from systems import item_state, weather, power, commands, airgear, storage, signs
from entities import hostiles, aliens, villagers

os.makedirs(WORLDS_DIR, exist_ok=True)

SAVE_VERSION = 58


def _upgrade_terrain_height(data):
    """Move old terrain-relative edits and entities with the raised surface."""
    version = data.get('version', 44)
    if version >= 54:
        return data
    data = copy.deepcopy(data)
    offset = TERRAIN_HEIGHT_INCREASE if version < 49 else WORLD_HEIGHT_RAISE

    def raise_state(state):
        for key in ('changes', 'blocks', 'sheep', 'doner_spits', 'hostiles'):
            for entry in state.get(key, []):
                if 'y' in entry:
                    entry['y'] += offset
        for key in ('boats',):
            for entry in state.get(key, []):
                if entry.get('pos') is not None:
                    entry['pos'][1] += offset
        pos = state.get('player', {}).get('pos')
        if pos is not None:
            pos[1] += offset

    raise_state(data)
    for state in data.get('dimensions', {}).values():
        if isinstance(state, dict):
            raise_state(state)
    return data


def list_worlds():
    files = [f[:-5] for f in os.listdir(WORLDS_DIR) if f.endswith(".json")]
    files.sort()
    return files


def world_path(name):
    return os.path.join(WORLDS_DIR, f"{name}.json")


def create_world(name, game_mode=gp.CREATIVE, cheats_enabled=None):
    from world import cities
    if len(list_worlds()) >= MAX_WORLDS:
        return False
    p = world_path(name)
    if os.path.exists(p):
        return False
    seed = random.randint(0, 2**31 - 1)
    game_mode = game_mode if game_mode in gp.MODES else gp.CREATIVE
    if cheats_enabled is None:
        cheats_enabled = commands.default_cheats(game_mode)
    data = {
        "version": SAVE_VERSION,
        "terrain_generation": cities.GENERATION,
        "name": name,
        "seed": seed,
        "selected_block": 1,
        "game_mode": game_mode,
        "cheats_enabled": bool(cheats_enabled),
        "inventory": {},
        "time_of_day": day_night.DEFAULT_TIME_OF_DAY,
        "player": {"pos": None, "rot": [0, 0, 0]},
        "changes": [],
        "sheep": [],
    }
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return True


def world_display_name(name, data=None):
    """Return the saved display name while supporting older world files."""
    if data is None:
        data = _read_world_file(name)
    if not data:
        return name
    display_name = str(data.get("name", "")).strip()
    return display_name or name


def rename_world(name, new_display_name):
    """Persist a new display name without changing the world's slot filename."""
    display_name = str(new_display_name).strip()
    if not display_name or len(display_name) > 24:
        return False

    data = _read_world_file(name)
    if data is None:
        return False
    data["name"] = display_name
    with open(world_path(name), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return True


def delete_world(name):
    p = world_path(name)
    if os.path.exists(p):
        os.remove(p)


def _read_world_file(name):
    p = world_path(name)
    if not os.path.exists(p):
        return None
    with open(p, "r", encoding="utf-8") as f:
        return json.load(f)


def _serialize_sheep():
    out = []
    for s in sheep.sheep_list:
        try:
            out.append({
                "x": float(s.x),
                "y": float(s.y),
                "z": float(s.z),
                "ry": float(s.rotation_y),
                "dx": float(s.dir.x),
                "dz": float(s.dir.z),
                "propeller": bool(getattr(s, "has_propeller", False)),
                "propeller_active": bool(getattr(s, "propeller_active", False)),
                "propeller_elapsed": float(getattr(s, "propeller_elapsed", 0.0)),
                "flowers_eaten": int(getattr(s, "flowers_eaten", 0)),
                "natural": bool(getattr(s, "natural", False)),
            })
        except Exception:
            continue
    return out


def dimension_snapshot(player_ref):
    from systems import boats
    from systems import vehicles
    from systems import chairs, facing
    position = chairs.exit_position(player_ref, chairs.seat) if chairs.seat is not None else None
    return {
        'boats': boats.snapshot(),
        'vehicles': vehicles.snapshot(),
        'riding_vehicle': vehicles.vehicles.index(vehicles.riding) if vehicles.riding in vehicles.vehicles else None,
        'power': power.snapshot_world(),
        'chests': storage.snapshot(),
        'block_facings': facing.snapshot(),
        'signs': signs.snapshot(),
        'changes': [{'x': x, 'y': y, 'z': z, 'id': bid}
                    for (x, y, z), bid in w.player_changes.items()],
        'doner_spits': [{'x': x, 'y': y, 'z': z, 'remaining': remaining}
                        for (x, y, z), remaining in w.doner_spit_remaining.items()
                        if base_content(w.world.get((x, y, z), w.player_changes.get((x, y, z)))) == DONER_SPIT_ID],
        'sheep': _serialize_sheep(),
        'hostiles': hostiles.snapshot(),
        'aliens': aliens.snapshot(),
        'villagers': villagers.snapshot(),
        'time_of_day': day_night.get_time_of_day(),
        'day_index': day_night.day_index,
        'weather': weather.snapshot(),
        'player': {'pos': list(position or (player_ref.x, player_ref.y, player_ref.z)),
                   'rot': [player_ref.rotation_x, player_ref.rotation_y, player_ref.rotation_z]},
    }


def save_world_to(name, player_ref):
    existing_data = _read_world_file(name)
    data = {
        "version": SAVE_VERSION,
        "terrain_generation": w.terrain_generation,
        "name": world_display_name(name, existing_data),
        "seed": w.current_seed,
        "selected_block": w.selected_block,
        "game_mode": gp.game_mode,
        "cheats_enabled": commands.cheats_enabled,
        "inventory": gp.inventory,
        "health": gp.health,
        "hunger": gp.hunger,
        "doners_carried": pc.doners_carried,
        "item_state": item_state.snapshot(),
        "power_inventory": power.snapshot_inventory(),
        "airgear": airgear.snapshot(),
        "alien_effects": dict(gp.alien_effects),
        "rules": dict(commands.rules),
        **dimension_snapshot(player_ref),
        "dimension": dimensions.active,
    }
    data['dimensions'] = dimensions.serialized({key: data[key] for key in
        ('changes', 'block_facings', 'signs', 'doner_spits', 'sheep', 'hostiles', 'aliens', 'villagers', 'boats', 'vehicles', 'riding_vehicle', 'power', 'chests', 'time_of_day', 'day_index', 'weather', 'player')})
    with open(world_path(name), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def save_world(player_ref):
    if w.current_world_name:
        save_world_to(w.current_world_name, player_ref)


def load_world(player_ref):
    if w.current_world_name:
        return load_world_from(w.current_world_name, player_ref)
    return False


def _restore_sheep(sheep_data):
    # Make sure we don't accumulate duplicates from a previous load.
    sheep.clear_sheep()
    for sd in sheep_data or []:
        try:
            x = float(sd["x"]); y = float(sd["y"]); z = float(sd["z"])
        except Exception:
            continue
        nx, nz = w.clamp_to_world(x, z, 0.55)
        if (nx, nz) != (x, z):
            y = max(y, w.solid_ground_y(nx, nz))
        x, z = nx, nz
        propeller = bool(sd.get("propeller", False))
        propeller_elapsed = float(sd.get("propeller_elapsed", 0.0)) if propeller else 0.0
        s = sheep.Sheep(Vec3(x, y, z), propeller=propeller, propeller_elapsed=propeller_elapsed,
                        flowers_eaten=int(sd.get("flowers_eaten", 0)))
        s.propeller_active = bool(sd.get("propeller_active", propeller))
        s.natural = sd.get('natural', False) is True
        try:
            s.rotation_y = float(sd.get("ry", 0.0))
        except Exception:
            pass
        try:
            dx = float(sd.get("dx", 1.0)); dz = float(sd.get("dz", 0.0))
            d = Vec3(dx, 0, dz)
            if d.length() > 0.01:
                s.dir = d.normalized()
        except Exception:
            pass
        sheep.sheep_list.append(s)


def load_world_from(name, player_ref):
    data = _read_world_file(name)
    if data is None:
        return False
    data = _upgrade_terrain_height(data)
    dimensions.reset(data)
    commands.restore_rules(data.get('rules'))
    commands.restore_cheats(data.get('cheats_enabled', True))

    chunks.unload_all_chunks()
    w.clear_world_data()
    sheep.clear_sheep()
    sheep.clear_pickups()

    version = data.get("version", 44)
    is_legacy = version < 46
    w.current_seed = data.get("seed", random.randint(0, 2**31 - 1))
    w.terrain_generation = data.get('terrain_generation', 1)
    weather.reset(w.current_seed, data.get('weather'))
    day_night.restore_day(data.get('day_index', 0))
    day_night.set_time_of_day(data.get("time_of_day", day_night.DEFAULT_TIME_OF_DAY))

    sb = int(data.get("selected_block", 1))
    w.selected_block = sb if sb in SELECTABLE_IDS else 1
    pc.doners_carried = max(0, int(data.get("doners_carried", 0)))
    gp.reset(data.get('game_mode', gp.CREATIVE), data.get('inventory', {}),
             data.get('health', 20), data.get('hunger', 20))
    item_state.restore(data.get('item_state'))
    power.restore_inventory(data.get('power_inventory'))
    from systems import airgear
    airgear.restore(data.get('airgear'))
    effects = data.get('alien_effects', {})
    if isinstance(effects, dict):
        for key in gp.alien_effects:
            try:
                value = float(effects.get(key, 0))
                gp.alien_effects[key] = max(0., min(45., value)) if math.isfinite(value) else 0.
            except (TypeError, ValueError):
                pass
    pc.doner_meal_ages.clear()
    pc.doners_eaten = 0
    pc.doner_boost_remaining = pc.doner_flight_remaining = 0.0

    restore_dimension_terrain(data, is_legacy)

    p_data = data.get("player", {})
    pos = p_data.get("pos", None)
    rot = p_data.get("rot", [0, 0, 0])
    if pos:
        player_ref.position = Vec3(pos[0], pos[1], pos[2])
        player_ref.rotation = Vec3(rot[0], rot[1], rot[2])
    else:
        sx, sy, sz = w.find_safe_spawn(w.current_seed)
        player_ref.position = Vec3(sx, sy, sz)
        player_ref.rotation = Vec3(0, 0, 0)

    player_ref.x, player_ref.z = w.clamp_to_world(player_ref.x, player_ref.z, player_ref.footprint_radius + player_ref.collision_skin)
    # Older saves can stand on the former empty platform, now filled by terrain.
    if player_ref.collides_at(player_ref.x, player_ref.y, player_ref.z):
        radius = player_ref.footprint_radius
        floor_y = max(w.solid_ground_y(x, z)
                      for x in range(math.floor(player_ref.x - radius), math.floor(player_ref.x + radius) + 1)
                      for z in range(math.floor(player_ref.z - radius), math.floor(player_ref.z + radius) + 1))
        player_ref.y = max(player_ref.y, floor_y + 1.0)

    player_ref.fall_peak_y = player_ref.y
    player_ref.vertical_velocity = 0.0
    player_ref.grounded = False
    player_ref.air_time = 0
    chunks._last_player_chunk = None
    cx, cz = chunks.pos_to_chunk(player_ref.x, player_ref.z)
    for ck in chunks.get_chunks_in_range(cx, cz, 1):
        chunks.build_chunk_immediate(*ck)
    chunks.update_chunks(player_ref.x, player_ref.z)

    _restore_sheep(data.get("sheep", []))
    hostiles.restore(data.get('hostiles', []))
    aliens.restore(data.get('aliens', []))
    villagers.restore(data.get('villagers', []))
    from systems import boats
    boats.restore(data.get('boats', []), restore_rider=True)
    from systems import vehicles
    vehicles.restore(data.get('vehicles', []))
    rider = data.get('riding_vehicle')
    if isinstance(rider, int) and not isinstance(rider, bool) and 0 <= rider < len(vehicles.vehicles):
        vehicles.riding = vehicles.vehicles[rider]
    dimensions.build_portals()
    day_night.apply()
    return True


def restore_dimension_terrain(data, is_legacy=False):
    if is_legacy:
        block_key = "blocks" if "blocks" in data else "changes"
        for b in data.get(block_key, []):
            try:
                x = int(b["x"]); y = int(b["y"]); z = int(b["z"]); bid = int(b["id"])
                if bid in BLOCK_IDS:
                    w.player_changes[(x, y, z)] = bid
            except Exception:
                pass
    else:
        for c in data.get("changes", []):
            try:
                x = int(c["x"]); y = int(c["y"]); z = int(c["z"]); bid = int(c["id"])
                w.player_changes[(x, y, z)] = bid
            except Exception:
                pass

    pos = data.get('player', {}).get('pos')
    center = (pos[0], pos[2]) if pos else (0, 0)
    center = w.clamp_to_world(*center, margin=1)
    w.generate_terrain_data(w.current_seed, center, block_facings=data.get('block_facings'))
    power.restore_world(data.get('power'))
    storage.restore(data.get('chests'))
    signs.restore(data.get('signs'))
    for spit in data.get("doner_spits", []):
        try:
            pos = (int(spit["x"]), int(spit["y"]), int(spit["z"]))
            remaining = int(spit["remaining"])
        except (KeyError, TypeError, ValueError):
            continue
        if base_content(w.world.get(pos, w.player_changes.get(pos))) == DONER_SPIT_ID and 0 < remaining < DONER_SPIT_CAPACITY:
            w.doner_spit_remaining[pos] = remaining
