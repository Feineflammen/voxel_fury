"""World-specific game rules and finite inventory, without engine dependencies."""
from blocks.block_definitions import ITEM_DONER_ID, DONER_ITEM_IDS, SELECTABLE_IDS
from systems import sounds

CREATIVE = 'creative'
SURVIVAL = 'survival'
FREE_SURVIVAL = 'free_survival'
MODES = (CREATIVE, SURVIVAL, FREE_SURVIVAL)
game_mode = CREATIVE
creative_flight = False
inventory = {}
health = 20.0
hunger = 20.0
cold_exposure = 0.0
PURPLE_DONER_DURATION = 30.0
PURPLE_DONER_DAMAGE_MULTIPLIER = .5
SAFE_FALL_DISTANCE = 3.0
FROST_DAMAGE_PER_SECOND = 2.0
CACTUS_DAMAGE_PER_SECOND = 2.0  # Two health points are one heart.
purple_doner_remaining = 0.0
notice = None
notice_remaining = 0.0
alien_effects = {'rust': 0., 'frost': 0., 'crystal': 0.}
damage_flash = 0.


def message(key, **values):
    global notice, notice_remaining
    notice, notice_remaining = (key, values), 4.0
    sounds.message(key)


def grant_purple_doner():
    """Refresh protection and general damage resistance; warm the player up."""
    global purple_doner_remaining, cold_exposure
    purple_doner_remaining = PURPLE_DONER_DURATION
    cold_exposure = 0.0


def damage(amount, source):
    global health, damage_flash
    if not survival() or (purple_doner_remaining > 0 and source in ('fall', 'frost')):
        return
    if purple_doner_remaining > 0:
        amount *= PURPLE_DONER_DAMAGE_MULTIPLIER
    if alien_effects['frost'] > 0 and source in ('frost', 'frost_goat'):
        return
    if alien_effects['rust'] > 0:
        amount *= .5
    if alien_effects['crystal'] > 0 and source == 'fall':
        amount *= .25
    if min(health, max(0., amount)) > 0:
        damage_flash = .28
        if health - amount > 0:
            effect = {'frost': 'player/frost', 'drowning': 'player/air', 'starvation': 'player/hunger',
                      'jellyfish': 'mob/sting', 'electric_eel': 'mob/zap', 'eel': 'mob/bite',
                      'zombie': 'mob/zombie'}.get(source, 'player/heavy_hit' if amount >= 5 else 'player/hit')
            sounds.play(effect, cooldown=.7)
    health = max(0.0, health - max(0.0, amount))


def fall_damage(distance):
    damage(max(0.0, distance - SAFE_FALL_DISTANCE), 'fall')


def update_cold(dt, in_condensate):
    """Condensate chills the player, then deals frost damage at full exposure."""
    global cold_exposure
    dt = max(0.0, dt)
    from systems import power
    if power.heater_nearby():
        cold_exposure = max(0., cold_exposure-dt)
        return
    if purple_doner_remaining > 0 or alien_effects['frost'] > 0:
        cold_exposure = 0.0
        return
    previous = cold_exposure
    change = dt * (0.3 if in_condensate else -0.5)
    cold_exposure = max(0.0, min(1.0, cold_exposure + change))
    if in_condensate:
        frozen_time = max(0.0, dt - (1.0 - previous) / 0.3)
        damage(frozen_time * FROST_DAMAGE_PER_SECOND, 'frost')


def survival():
    return game_mode in (SURVIVAL, FREE_SURVIVAL)


def infinite_resources():
    return game_mode == FREE_SURVIVAL


def finite_inventory():
    return game_mode == SURVIVAL


def quantity(iid):
    if iid == ITEM_DONER_ID:
        import player.player_controller as pc
        return pc.doners_carried
    return inventory.get(iid, 0)


def available(iid, count=1):
    if iid not in SELECTABLE_IDS or count < 0:
        return False
    return not finite_inventory() or quantity(iid) >= count


def add(iid, count=1, fresh_for=None):
    if iid not in SELECTABLE_IDS or count <= 0:
        return
    if infinite_resources():
        return  # Virtual stock never changes the real inventory kept for Survival.
    from systems import item_state
    item_state.prepare(iid)
    if iid == ITEM_DONER_ID:
        import player.player_controller as pc
        pc.doners_carried += count
    else:
        inventory[iid] = quantity(iid) + count
    item_state.record_add(iid, count, fresh_for)


def consume(iid, count=1):
    if count <= 0 or not available(iid, count):
        return False
    if not finite_inventory():
        return True
    from systems import item_state
    item_state.prepare(iid)
    if iid == ITEM_DONER_ID:
        import player.player_controller as pc
        pc.doners_carried -= count
        item_state.record_consume(iid, count)
    elif survival() or iid in DONER_ITEM_IDS:
        remaining = quantity(iid) - count
        if remaining:
            inventory[iid] = remaining
        else:
            inventory.pop(iid, None)
        item_state.record_consume(iid, count)
    return True


def eat(amount):
    global hunger, health
    hunger = min(20.0, hunger + amount)
    if health < 20.0:
        sounds.play('player/heal', .5)
    health = min(20.0, health + 2)


def update(dt, in_condensate=False, touching_cactus=False):
    """Advance effects and survival; return true when death requires a respawn."""
    global hunger, health, purple_doner_remaining, cold_exposure, notice_remaining, notice
    dt = max(0.0, dt)
    for effect in alien_effects:
        alien_effects[effect] = max(0., alien_effects[effect]-dt)
    notice_remaining = max(0.0, notice_remaining - dt)
    if notice_remaining == 0:
        notice = None
    from systems import item_state
    item_state.advance(dt)
    protected_time = min(dt, purple_doner_remaining)
    if protected_time > 0:
        cold_exposure = 0.0
    purple_doner_remaining = max(0.0, purple_doner_remaining - dt)
    update_cold(dt - protected_time, in_condensate)
    if not survival():
        return False
    if touching_cactus:
        damage(dt * CACTUS_DAMAGE_PER_SECOND, 'cactus')
    hunger = max(0.0, hunger - dt / 30)
    if hunger <= 0:
        damage(dt / 5, 'starvation')
    if health <= 0:
        sounds.reset()
        sounds.play('player/death')
        health = hunger = 20.0
        cold_exposure = purple_doner_remaining = 0.0
        for effect in alien_effects:
            alien_effects[effect] = 0.
        from systems import airgear
        airgear.reset()
        return True
    return False


def reset(mode=CREATIVE, items=None, saved_health=20, saved_hunger=20):
    global game_mode, health, hunger, creative_flight, cold_exposure, purple_doner_remaining
    global notice, notice_remaining
    global damage_flash
    damage_flash = 0.
    for effect in alien_effects:
        alien_effects[effect] = 0.
    from systems import airgear
    airgear.reset()
    from systems import item_state
    from systems import actions
    from systems import power
    power.reset_portable()
    actions.cancel()
    item_state.reset()
    notice, notice_remaining = None, 0.0
    game_mode = mode if mode in MODES else CREATIVE
    creative_flight = False
    cold_exposure = 0.0
    purple_doner_remaining = 0.0
    inventory.clear()
    for key, value in (items or {}).items():
        try:
            iid, count = int(key), int(value)
        except (ValueError, TypeError):
            continue
        if iid in SELECTABLE_IDS and iid != ITEM_DONER_ID and count > 0:
            inventory[iid] = count
    health = max(0.0, min(20.0, float(saved_health)))
    hunger = max(0.0, min(20.0, float(saved_hunger)))


def block_drop(bid):
    # Internal sunflower sections must not duplicate the whole flower.
    from blocks.block_definitions import LIQUID_IDS, INTERNAL_BLOCK_IDS
    from systems.building import canonical_drop
    canonical = canonical_drop(bid)
    if canonical != bid:
        return canonical
    return None if bid in (0,) + LIQUID_IDS + INTERNAL_BLOCK_IDS else bid
