"""Loaded voxel power networks, persistent batteries and rechargeable equipment."""
import math
from blocks.block_definitions import (ELECTRIC_BLOCK_IDS, DIRS, base_content,
    ITEM_FLASHLIGHT_ID, ITEM_POWER_CELL_ID, ITEM_COAL_ID)

BATTERY_CAPACITY = 1200.
CELL_CAPACITY = 300.
FLASHLIGHT_WATTS = .5
SOLAR_WATTS = 8.
GENERATOR_WATTS = 12.
COAL_SECONDS = 120.
nodes = {}
states = {}
powered = {}
networks = []
cell_charges = []
vehicle_charge = {}
_motor_entities = {}
_dirty = True


def clear_world():
    global _dirty
    nodes.clear()
    states.clear()
    powered.clear()
    networks.clear()
    vehicle_charge.clear()
    import world.world as w
    for entity in _motor_entities.values():
        w.enqueue_destroy(entity)
    _motor_entities.clear()
    _dirty = True


def reset_portable():
    from systems import lighting
    cell_charges.clear()
    lighting.flashlight_on = False


def sync(pos, bid, unload=False):
    global _dirty
    pos = tuple(pos)
    base = base_content(bid)
    if unload:
        if nodes.pop(pos, None) is not None:
            _dirty = True
        powered.pop(pos, None)
        return
    if base not in ELECTRIC_BLOCK_IDS:
        if nodes.pop(pos, None) is not None:
            _dirty = True
        states.pop(pos, None)
        powered.pop(pos, None)
        return
    if nodes.get(pos) != bid:
        old = states.get(pos)
        if old is not None and old.get('id') != bid:
            states.pop(pos)
        nodes[pos] = bid
        _dirty = True
    if base in (651, 653, 654):
        states.setdefault(pos, dict(id=bid, energy=0., fuel=0., enabled=True))


def _build_networks():
    global _dirty
    networks.clear()
    remaining = {pos for pos, bid in nodes.items()
                 if base_content(bid) != 654 or states[pos]['enabled']}
    while remaining:
        stack = [min(remaining)]
        remaining.remove(stack[0])
        component = []
        while stack:
            pos = stack.pop()
            component.append(pos)
            for dx, dy, dz in DIRS:
                neighbour = (pos[0]+dx, pos[1]+dy, pos[2]+dz)
                if neighbour in remaining:
                    remaining.remove(neighbour)
                    stack.append(neighbour)
        networks.append(dict(cells=tuple(sorted(component)), generated=0., demand=0., stored=0.))
    _dirty = False


def solar_output(pos):
    import world.world as w
    from world import dimensions
    from systems import day_night, weather
    if dimensions.is_shadow() or day_night.is_night():
        return 0.
    # Include glass, leaves and player-built roofs; the panel itself is allowed.
    if w.solid_column_tops.get((pos[0], pos[2]), pos[1]) + 1 > pos[1]+1.05:
        return 0.
    daylight = day_night.daylight_at(day_night.get_time_of_day())
    return SOLAR_WATTS*daylight*(1-weather.cloud_cover*.75)*(1-day_night.eclipse_strength()*.94)


def prepare_cells():
    from systems import gameplay as gp
    count = gp.quantity(ITEM_POWER_CELL_ID)
    if len(cell_charges) > count:
        del cell_charges[count:]
    cell_charges.extend([0.] * max(0, count-len(cell_charges)))


def portable_energy():
    from systems import gameplay as gp
    if not gp.finite_inventory():
        return CELL_CAPACITY
    prepare_cells()
    return sum(cell_charges)


def flashlight_ready():
    from systems import gameplay as gp
    return gp.available(ITEM_FLASHLIGHT_ID) and portable_energy() > 0


def _take_portable(amount):
    for i in range(len(cell_charges)):
        take = min(amount, cell_charges[i])
        cell_charges[i] -= take
        amount -= take
        if amount <= 0:
            break


def _charge_portable(amount):
    for i in range(len(cell_charges)):
        take = min(amount, CELL_CAPACITY-cell_charges[i])
        cell_charges[i] += take
        amount -= take
        if amount <= 0:
            break


def _near_player(pos, radius):
    import player.player_controller as pc
    p = pc.player
    return p is not None and math.dist((p.x, p.y+.5, p.z),
                                       (pos[0]+.5, pos[1]+.5, pos[2]+.5)) <= radius


def update(dt):
    """Conserve joules across generation, storage, loads and portable charging."""
    from systems import gameplay as gp, lighting
    dt = max(0., float(dt))
    prepare_cells()
    if lighting.flashlight_on:
        if not flashlight_ready():
            lighting.flashlight_on = False
            gp.message('flashlight_empty')
        else:
            if gp.finite_inventory():
                _take_portable(FLASHLIGHT_WATTS*dt)
            if portable_energy() <= 0:
                lighting.flashlight_on = False
                gp.message('flashlight_empty')
    if _dirty:
        _build_networks()
    powered.clear()
    vehicle_charge.clear()
    if dt <= 0:
        return
    for net in networks:
        generation = 0.
        batteries, consumers, chargers, vehicle_chargers = [], [], [], []
        for pos in net['cells']:
            bid = base_content(nodes[pos])
            if bid == 652:
                generation += solar_output(pos)*dt
            elif bid == 653:
                burned = min(dt, states[pos]['fuel'])
                states[pos]['fuel'] -= burned
                generation += burned*GENERATOR_WATTS
            elif bid == 651:
                batteries.append(pos)
            elif bid in (655, 657, 659, 660, 661, 662):
                consumers.append((pos, {655: 2., 657: 4., 659: 6., 660: 8., 661: 2., 662: 5.}[bid]))
            elif bid == 656:
                if _near_player(pos, 3.):
                    chargers.append(pos)
                from systems import vehicles
                vehicle_chargers.extend((pos, v) for v in vehicles.vehicles if v.kind == 'rover'
                                        and math.dist(pos, tuple(v.position)) < 4)
        stored = sum(states[pos]['energy'] for pos in batteries)
        available = generation+stored
        demand = sum(watts*dt for pos, watts in consumers)
        consumed = min(available, demand)
        ratio = consumed/demand if demand else 0.
        for pos, watts in consumers:
            powered[pos] = ratio
            if base_content(nodes[pos]) == 659:
                from systems import vehicles
                motor_energy = watts*ratio*dt*.8
                for v in vehicles.vehicles:
                    if v.kind == 'rover' and math.dist(pos, tuple(v.position)) < 3:
                        charge_v = min(motor_energy, max(0., v.capacity-v.fuel-vehicle_charge.get(id(v), 0.)))
                        vehicle_charge[id(v)] = vehicle_charge.get(id(v), 0.)+charge_v
                        motor_energy -= charge_v
        missing = len(cell_charges)*CELL_CAPACITY-sum(cell_charges)
        charge = min(max(0., available-consumed), missing, len(chargers)*6.*dt)
        _charge_portable(charge)
        for pos in chargers:
            powered[pos] = 1. if charge > 0 else 0.
        remainder = available-consumed-charge
        vehicle_energy = 0.
        for pos, v in vehicle_chargers:
            already = vehicle_charge.get(id(v), 0.)
            joules = min(remainder, max(0., v.capacity-v.fuel-already), 6.*dt)
            vehicle_charge[id(v)] = already+joules
            vehicle_energy += joules
            remainder -= joules
            powered[pos] = max(powered.get(pos, 0.), float(joules > 0))
        # Redistributing the remaining total also balances connected batteries.
        for pos in batteries:
            states[pos]['energy'] = min(BATTERY_CAPACITY, remainder)
            remainder -= states[pos]['energy']
        net.update(generated=generation/dt, demand=(demand+charge+vehicle_energy)/dt,
                   stored=sum(states[pos]['energy'] for pos in batteries))


def heater_nearby():
    return any(base_content(nodes.get(pos)) == 657 and value > .5 and _near_player(pos, 4.)
               for pos, value in powered.items())


def interact(pos, placing=False):
    global _dirty
    from systems import gameplay as gp
    pos = tuple(map(int, pos))
    bid = base_content(nodes.get(pos))
    if bid not in ELECTRIC_BLOCK_IDS:
        return False
    # Status-only devices must let block placement reach the adjacent cell.
    if placing and bid not in (653, 654, 660, 661):
        return False
    if bid == 660:
        from blocks.block_definitions import ITEM_FUEL_ID, ITEM_ROCKET_FUEL_ID, ITEM_SULFUR_ID
        import world.world as w
        output = ITEM_ROCKET_FUEL_ID if w.selected_block == ITEM_ROCKET_FUEL_ID else ITEM_FUEL_ID
        if powered.get(pos, 0.) > .5 and gp.available(ITEM_COAL_ID) and gp.available(ITEM_SULFUR_ID):
            gp.consume(ITEM_COAL_ID)
            gp.consume(ITEM_SULFUR_ID)
            gp.add(output, 4)
            gp.message('refinery_ready')
        else:
            gp.message('refinery_needs_power')
    elif bid == 661:
        from systems import vehicles
        nearby = next((v for v in vehicles.vehicles if math.dist(pos, tuple(v.position)) < 5), None)
        if powered.get(pos, 0.) > .5 and nearby is not None:
            vehicles.refuel(nearby)
        else:
            gp.message('pump_needs_vehicle')
    elif bid == 654:
        states[pos]['enabled'] = not states[pos]['enabled']
        _dirty = True
        import world.world as w
        w.rebuild_chunk(*w.chunks.pos_to_chunk(pos[0], pos[2]))
        gp.message('power_switch_on' if states[pos]['enabled'] else 'power_switch_off')
    elif bid == 653:
        if (gp.infinite_resources() or gp.quantity(ITEM_COAL_ID) > 0) and states[pos]['fuel'] <= COAL_SECONDS*7:
            gp.consume(ITEM_COAL_ID)
            states[pos]['fuel'] += COAL_SECONDS
            gp.message('generator_fuel', seconds=round(states[pos]['fuel']))
        else:
            gp.message('generator_needs_coal')
    else:
        net = next((n for n in networks if pos in n['cells']), None)
        gp.message('power_status', watts=round(net['generated'], 1) if net else 0,
                   demand=round(net['demand'], 1) if net else 0,
                   energy=round(net['stored']) if net else 0,
                   portable=round(portable_energy()))
    return True


def render_motors(dt):
    import world.world as w
    from ursina import Entity, color
    from blocks.world_shader import world_shader
    for pos in tuple(_motor_entities):
        if base_content(nodes.get(pos)) != 659:
            w.enqueue_destroy(_motor_entities.pop(pos))
    if w.world_root is None:
        return
    for pos, bid in nodes.items():
        if base_content(bid) != 659:
            continue
        if pos not in _motor_entities:
            _motor_entities[pos] = Entity(parent=w.world_root, model='cube',
                position=(pos[0]+.5, pos[1]+1.1, pos[2]+.5), scale=(.65, .2, .2),
                color=color.rgb32(194, 199, 203), shader=world_shader)
        _motor_entities[pos].rotation_y += 720*powered.get(pos, 0.)*dt


def snapshot_world():
    return [dict(pos=list(pos), **value) for pos, value in sorted(states.items())]


def restore_world(data):
    import world.world as w
    for value in data if isinstance(data, list) else []:
        try:
            pos = tuple(int(v) for v in value['pos'])
            bid = int(value['id'])
            if len(pos) != 3 or w.world.get(pos, w.player_changes.get(pos)) != bid:
                continue
            if base_content(bid) not in (651, 653, 654):
                continue
            energy, fuel = float(value.get('energy', 0)), float(value.get('fuel', 0))
            if not math.isfinite(energy) or not math.isfinite(fuel):
                continue
            states[pos] = dict(id=bid, energy=max(0., min(BATTERY_CAPACITY, energy)),
                               fuel=max(0., min(COAL_SECONDS*8, fuel)), enabled=value.get('enabled', True) is True)
        except (TypeError, ValueError, KeyError):
            continue
    global _dirty
    _dirty = True


def snapshot_inventory():
    prepare_cells()
    return list(cell_charges)


def restore_inventory(data):
    reset_portable()
    if isinstance(data, list):
        cell_charges.extend(max(0., min(CELL_CAPACITY, float(v))) for v in data
                            if isinstance(v, (int, float)) and math.isfinite(v))
    prepare_cells()
