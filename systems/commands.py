"""Explicit game commands; user text is never evaluated as Python."""
import math
import shlex

rules = {'daylightcycle': True, 'weathercycle': True, 'domobspawning': True}
cheats_enabled = True


def default_cheats(game_mode):
    from systems import gameplay as gp
    return game_mode in (gp.CREATIVE, gp.FREE_SURVIVAL)


def restore_cheats(enabled=True):
    """Older worlds keep their previously unrestricted command access."""
    global cheats_enabled
    cheats_enabled = enabled if isinstance(enabled, bool) else True


def restore_rules(data=None):
    data = data if isinstance(data, dict) else {}
    for key in rules:
        rules[key] = data.get(key, True) is not False


def set_rule(key, enabled):
    rules[key] = enabled
    if key == 'domobspawning' and not enabled:
        from entities import hostiles
        hostiles.clear()


def teleport_steps(player, x, y, z):
    from ui.localization import t
    from systems import airgear, boats, chairs, city_traffic, ocean, vehicles
    from world import chunks
    import world.world as w
    if w.streaming_active:
        cx, cz = chunks.pos_to_chunk(x, z)
        yield from chunks.prepare_arrival_data(cx, cz)
    if player.collides_at(x, y, z):
        return t('command_blocked')
    if w.streaming_active:
        yield from chunks.prepare_arrival_meshes(cx, cz)
    boats.riding = None
    vehicles.riding = None
    chairs.clear()
    city_traffic.detach()
    airgear.stop_gliding()
    player.position = (x, y, z)
    player.vertical_velocity = 0.
    player.fall_peak_y = y
    player.grounded = False
    player.air_time = 0.
    ocean.reset()
    return t('command_teleported', x=round(x, 1), y=round(y, 1), z=round(z, 1))


def execute(line, *, suggest=None, start_teleport=None):
    from ui.localization import t
    from systems import gameplay as gp, weather, day_night, power
    from blocks.block_definitions import SELECTABLE_IDS, BLOCK_DEFS, ITEM_DEFS
    import world.world as w
    import player.player_controller as pc
    try:
        if not isinstance(line, str) or len(line) > 512:
            raise ValueError
        if not line.startswith('/'):
            return t('chat_local', text=line[:200].replace('<', '').replace('>', ''))
        args = shlex.split(line[1:])
        if not args:
            return t('command_help')
        command, args = args[0].lower(), args[1:]
        aliases = {'wetter': 'weather', 'zeit': 'time', 'spielmodus': 'gamemode',
                   'teleport': 'tp', 'hilfe': 'help'}
        command = aliases.get(command, command)
        if command == 'help':
            return t('command_help')
        if command == 'debug':
            from systems import performance_debug
            return performance_debug.command(args)
        if command == 'debug_g':
            from ui import sound_debug
            return sound_debug.command(args)
        if not cheats_enabled and command != 'save':
            return t('command_cheats_disabled')
        if command == 'weather':
            if not args or args == ['query']:
                return t('command_weather', value=t('weather.'+weather.kind))
            if len(args) not in (1, 2) or args[0] not in weather.KINDS:
                return '/weather clear|cloudy|rain|storm|fog [1..240]'
            seconds = int(args[1]) if len(args) == 2 else 180
            if not 1 <= seconds <= 240:
                raise ValueError
            weather.set_weather(args[0], seconds, instant=True)
            day_night.apply()
            return t('command_weather', value=t('weather.'+weather.kind))
        if command == 'time':
            if not args or args == ['query']:
                return t('command_time', ticks=round(day_night.get_time_of_day()*24000))
            if len(args) == 2 and args[0] == 'set':
                value = args[1].lower()
                names = {'day': .12, 'noon': .25, 'night': .65, 'midnight': .75,
                         'tag': .12, 'nacht': .65}
                if value in names:
                    phase = names[value]
                elif ':' in value:
                    hour, minute = (int(v) for v in value.split(':'))
                    if not (0 <= hour <= 23 and 0 <= minute <= 59):
                        raise ValueError
                    phase = ((hour+minute/60)/24-.25) % 1
                else:
                    ticks = int(value)
                    if not 0 <= ticks < 24000:
                        raise ValueError
                    phase = ticks/24000
                day_night.set_time_of_day(phase)
                return t('command_time', ticks=round(phase*24000))
            return '/time set day|noon|night|midnight|18:30|0..23999'
        if command == 'gamemode':
            if not args:
                return t('mode.'+gp.game_mode)
            modes = {'0': gp.SURVIVAL, 'survival': gp.SURVIVAL, 'überleben': gp.SURVIVAL,
                     '1': gp.CREATIVE, 'creative': gp.CREATIVE, 'kreativ': gp.CREATIVE,
                     '2': gp.FREE_SURVIVAL, 'free_survival': gp.FREE_SURVIVAL,
                     'frei': gp.FREE_SURVIVAL, 'freies_überleben': gp.FREE_SURVIVAL}
            if len(args) != 1 or args[0].lower() not in modes:
                return '/gamemode survival|creative|free_survival (0|1|2)'
            from systems import actions
            actions.cancel()
            gp.game_mode = modes[args[0].lower()]
            gp.creative_flight = False
            return t('mode.'+gp.game_mode)
        if command == 'gamerule':
            args = [arg.lower() for arg in args]
            if len(args) == 1 and args[0] in rules:
                return f'{args[0]} = {str(rules[args[0]]).lower()}'
            if len(args) != 2 or args[0] not in rules or args[1] not in ('true', 'false'):
                return '/gamerule daylightcycle|weathercycle|doMobSpawning true|false'
            set_rule(args[0], args[1] == 'true')
            return f'{args[0]} = {args[1]}'
        if command == 'give':
            if len(args) not in (1, 2):
                return '/give block_name|item_name|ID [1..999]'
            name = args[0].lower()
            names = {bd.name: bid for bid, bd in BLOCK_DEFS.items()}
            names.update({item['name']: iid for iid, item in ITEM_DEFS.items()})
            iid = int(name) if name.isdecimal() else names.get(name)
            count = int(args[1]) if len(args) == 2 else 1
            if iid not in SELECTABLE_IDS or not 1 <= count <= 999:
                raise ValueError
            gp.add(iid, count)
            from ui.localization import content_name
            return t('command_given', count=count, name=content_name(iid))
        if command in ('tp', 'spawn'):
            if pc.player is None:
                raise ValueError
            if command == 'spawn' and not args:
                pos = w.find_safe_spawn(w.current_seed)
            elif command == 'tp' and len(args) == 3:
                pos = []
                for token, current in zip(args, pc.player.position):
                    value = current+float(token[1:] or 0) if token.startswith('~') else float(token)
                    if not math.isfinite(value):
                        raise ValueError
                    pos.append(value)
            else:
                return '/tp x y z  |  /tp ~ ~10 ~  |  /spawn'
            x, y, z = pos
            if not w.world_contains(x, z, 1) or not -20 <= y <= 512:
                raise ValueError
            work = teleport_steps(pc.player, x, y, z)
            if w.streaming_active and start_teleport is not None:
                start_teleport(work)
                return t('command_loading_terrain')
            try:
                while True:
                    next(work)
            except StopIteration as finished:
                return finished.value
        if command == 'heal' and not args:
            gp.health = gp.hunger = 20.
            gp.cold_exposure = 0.
            return t('command_healed')
        if command == 'seed' and not args:
            return f'Seed: {w.current_seed}'
        if command == 'locate':
            from world import locate
            usage = t('locate_usage', structures=', '.join(locate.STRUCTURES),
                      biomes=', '.join(locate.BIOMES))
            if not args or args == ['help']:
                return usage
            tokens = [arg.lower() for arg in args]
            if len(tokens) == 1:
                kind = {'dorf': 'village', 'stadt': 'city'}.get(tokens[0], tokens[0])
                category = 'structure' if kind in locate.STRUCTURES else 'biome'
            elif len(tokens) == 2 and tokens[0] in ('structure', 'biome'):
                category, kind = tokens
                kind = {'dorf': 'village', 'stadt': 'city'}.get(kind, kind)
            else:
                return usage
            targets = locate.STRUCTURES if category == 'structure' else locate.BIOMES
            if kind not in targets:
                return usage
            if pc.player is None:
                raise ValueError
            if not all(math.isfinite(v) for v in (pc.player.x, pc.player.z)):
                raise ValueError
            search = locate.find_structure if category == 'structure' else locate.find_biome
            pos = search(kind, pc.player.x, pc.player.z, w.current_seed)
            label = t('biome.'+kind) if category == 'biome' else t('locate.'+kind)
            if pos is None:
                return t('locate_not_found', name=label, radius=locate.SEARCH_RADIUS)
            x, y, z = pos
            distance = round(math.hypot(x-pc.player.x, z-pc.player.z))
            if suggest is not None:
                suggest(f'/tp {x} {y} {z}')
            return t('locate_found', name=label, x=x, y=y, z=z, distance=distance)
        if command == 'save' and not args:
            from world import save_load
            if w.current_world_name and pc.player is not None:
                save_load.save_world(pc.player)
                return t('command_saved')
            return t('command_no_world')
        if command == 'power' and not args:
            return t('power_status', watts=round(sum(n['generated'] for n in power.networks), 1),
                     demand=round(sum(n['demand'] for n in power.networks), 1),
                     energy=round(sum(n['stored'] for n in power.networks)), portable=round(power.portable_energy()))
        return t('command_unknown', command=command)
    except (ValueError, TypeError, OverflowError):
        return t('command_invalid')
