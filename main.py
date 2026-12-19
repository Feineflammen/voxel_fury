import os, sys, time, math
from pathlib import Path
from blocks.block_definitions import GAME_TITLE

if getattr(sys, 'frozen', False):
    # Keep writable worlds, settings, and the editable sound file with the EXE.
    os.chdir(Path(sys.executable).resolve().parent)

release_smoke = '--release-smoke' in sys.argv
if release_smoke:
    smoke_result = Path(sys.argv[sys.argv.index('--release-smoke')+1]).resolve()
    sys.stdout = sys.stderr = smoke_result.with_suffix('.log').open('w', encoding='utf-8', buffering=1)

if sys.platform == "win32":
    import ctypes
    ctypes.windll.user32.ShowWindow(ctypes.windll.kernel32.GetConsoleWindow(), 0)

from ursina import *

# =============================================================================
# App init
# =============================================================================
# Configure this before Ursina creates its F5/F6/F7 hot-reload handler.
icon_file = Path.cwd() / 'Icon.ico'
app = Ursina(title=GAME_TITLE, icon=str(icon_file) if icon_file.is_file() else 'textures/ursina.ico',
             development_mode=False, fullscreen=False, editor_ui_enabled=not release_smoke,
             window_type='offscreen' if release_smoke else 'onscreen')
if release_smoke:
    type(mouse).locked = property(lambda self: False, lambda self, value: None)
window.title = GAME_TITLE
window.exit_button.visible = True
window.fps_counter.enabled = True

sunlight = DirectionalLight(rotation=(45, -45, 0))
ambient_light = AmbientLight(color=color.rgba(255, 255, 255, 80))
sky = Sky()

# Now import game modules after Ursina is initialized
from blocks.block_definitions import *
import world.world as w
import systems.water as water
import world.chunks as chunks
import entities.sheep as sheep
import player.player_controller as pc
import world.save_load as sl
import ui.menu as menu
import ui.inventory as inv
from ui import render_settings, chat, flight_menu, damage_feedback, trading, chest, sound_debug, sign_editor
import systems.day_night as day_night
import systems.gameplay as gp
import world.dimensions as dimensions
from entities import hostiles
from systems import actions, chairs
from systems import ocean, boats, volcanoes, power, music, vehicles, airgear, city_traffic, drag_race
from systems import performance_debug, sounds, signs
from entities import aquatic, aliens, villagers

# Initialize objects that depend on Ursina app
w.init_engine_objects()
pc.init_player()
inv.init_inventory()
render_settings.load()
sounds.start()
day_night.init(sunlight, ambient_light, w.world_root, w.mob_root, w.ground_plane, sky)

# =============================================================================
# Main update / input
# =============================================================================
sprint_active = False
_prev_ctrl = False
_sheep_update_cursor = 0

MAX_SHEEP_UPDATES_PER_FRAME = 35
SHEEP_UPDATE_VIEW_DISTANCE = 32.0
SHEEP_ALWAYS_UPDATE_DISTANCE = 4.0
SHEEP_UPDATE_VIEW_DOT = math.cos(math.radians(70))

def player_is_moving():
    return held_keys['w'] or held_keys['a'] or held_keys['s'] or held_keys['d']

def sheep_should_update(s):
    dx = s.x - pc.player.x
    dz = s.z - pc.player.z
    dist_sq = dx * dx + dz * dz

    if dist_sq <= SHEEP_ALWAYS_UPDATE_DISTANCE * SHEEP_ALWAYS_UPDATE_DISTANCE:
        return True
    if dist_sq > SHEEP_UPDATE_VIEW_DISTANCE * SHEEP_UPDATE_VIEW_DISTANCE:
        return False

    forward = Vec3(camera.forward.x, 0, camera.forward.z)
    if forward.length() <= 0.01:
        return True
    to_sheep = Vec3(dx, 0, dz)
    if to_sheep.length() <= 0.01:
        return True

    forward = forward.normalized()
    to_sheep = to_sheep.normalized()
    return forward.x * to_sheep.x + forward.z * to_sheep.z >= SHEEP_UPDATE_VIEW_DOT

def update_sheep_entities(dt):
    global _sheep_update_cursor

    sheep_entities = list(sheep.sheep_list)
    count = len(sheep_entities)
    if count == 0:
        _sheep_update_cursor = 0
        return

    updated_ids = set()
    updates_done = 0

    for s in sheep_entities:
        if getattr(s, "propeller_active", False):
            s.update_sheep(dt)
            updated_ids.add(id(s))

    for s in sheep_entities:
        if id(s) in updated_ids:
            continue
        if sheep.player_standing_on_sheep(s):
            s.update_sheep(dt)
            updated_ids.add(id(s))
            updates_done += 1
            break

    index = _sheep_update_cursor % count
    checked = 0
    while checked < count and updates_done < MAX_SHEEP_UPDATES_PER_FRAME:
        s = sheep_entities[index]
        if id(s) not in updated_ids and sheep_should_update(s):
            s.update_sheep(dt)
            updates_done += 1

        index = (index + 1) % count
        checked += 1

    _sheep_update_cursor = index

def update():
    if performance_debug.active:
        paused = (w.current_mode != 'game' or pc.player is None or not pc.player.enabled
                  or chat.is_open() or inv.inventory_ui.enabled or actions.sleeping()
                  or any(overlay is not None for overlay in (render_settings.overlay, flight_menu.overlay,
                                                              trading.overlay, chest.overlay, sign_editor.overlay)))
        if paused:
            performance_debug.begin_frame()
        else:
            performance_debug.begin_frame(tuple(pc.player.position),
                                          len(chunks._chunk_build_queue)+(chunks._active_build is not None))
    _update_game()


@performance_debug.stage('Other game logic')
def _update_game():
    global sprint_active, _prev_ctrl
    measure = performance_debug.measure
    damage_feedback.update(time.dt)
    airgear.update_visuals()

    w.world_border.enabled = w.current_mode == "game"
    measure('Music', music.update, time.dt)
    measure('Sound effects', sounds.update, time.dt, active=(w.current_mode == 'game' and pc.player is not None
            and pc.player.enabled and not inv.inventory_ui.enabled and not actions.sleeping() and not chat.is_open()
            and all(overlay is None for overlay in (render_settings.overlay, flight_menu.overlay, trading.overlay, chest.overlay, sign_editor.overlay))))
    sound_debug.update(w.current_mode == 'game' and not chat.is_open())
    measure('Time and weather', day_night.update, time.dt, active=w.current_mode == "game" and not inv.inventory_ui.enabled and not actions.sleeping() and render_settings.overlay is None and flight_menu.overlay is None and trading.overlay is None and chest.overlay is None and sign_editor.overlay is None and not chat.is_open())
    if render_settings.overlay is not None or flight_menu.overlay is not None or trading.overlay is not None or chest.overlay is not None or sign_editor.overlay is not None:
        w.process_destroy()
        return

    if w.current_mode == "menu":
        ocean.reset()
        from systems import menu_background
        menu_background.update(time.dt)
        w.process_destroy()
        return

    measure('Entity disposal', w.process_destroy)
    measure('HUD coordinates', menu.update_coordinates)
    if chat.is_open():
        chat.update()
        return
    if inv.inventory_ui.enabled:
        pc.highlight.visible = False
        return

    was_sleeping = actions.sleeping()
    measure('Player actions', actions.update, time.dt)
    if was_sleeping:
        menu.update_status()
        return
    if not actions.busy():
        if held_keys['left mouse']:
            pc.try_remove()
        elif chairs.seat is None and held_keys['right mouse'] and w.selected_block in PICKAXE_TIERS:
            pc.use_item(w.selected_block)

    if measure('Portals', dimensions.update, time.dt, pc.player):
        menu.update_sel_text()
        return
    measure('Water and lava simulation', water.update, time.dt)
    measure('Power and motors', power.update, time.dt)
    measure('Power and motors', power.render_motors, time.dt)
    measure('Boats', boats.update, time.dt)
    measure('Player vehicles', vehicles.update, time.dt)
    measure('Quarter-mile races', drag_race.update, time.dt)
    measure('City traffic', city_traffic.update, time.dt)
    measure('Ocean and immersion', ocean.update, time.dt)
    measure('Volcanoes', volcanoes.update, time.dt)
    measure('Aquatic creatures', aquatic.update, time.dt)
    flight_velocity = (vehicles.riding.velocity if vehicles.riding is not None else airgear._velocity
                       if airgear.gliding else getattr(pc.player, 'direction', Vec3(0))*pc.player.speed
                       +Vec3(0, pc.player.vertical_velocity, 0))
    from world import far_terrain
    measure('Chunk selection and streaming queues', chunks.update_chunks,
            pc.player.x, pc.player.z, py=pc.player.y, velocity=flight_velocity)
    measure('Chunk streaming and scheduling', chunks.process_block_build)
    signs.update()
    measure('Distant terrain', far_terrain.update, pc.player.x, pc.player.z, flight_velocity.length(),
            velocity=flight_velocity)
    pc.update_doner_effects(time.dt)
    measure('Hostile creatures', hostiles.update, time.dt)
    measure('Aliens', aliens.update, time.dt)
    measure('Villagers', villagers.update, time.dt)
    measure('Sheep', sheep.update_natural_spawning, time.dt)
    if gp.update(time.dt, pc.player_in_condensate(), pc.player_touching_cactus()):
        actions.cancel()
        chairs.clear()
        boats.riding = None
        vehicles.riding = None
        city_traffic.detach()
        ocean.reset()
        sx, sy, sz = w.find_safe_spawn(w.current_seed)
        pc.player.position = Vec3(sx, sy, sz)
        pc.player.vertical_velocity = 0
        pc.player.fall_peak_y = pc.player.y
        pc.player.grounded = False
        pc.player.air_time = 0
        pc.player.void_bounce_index = len(pc.player.void_bounce_heights)
        pc.player.condensate_velocity = Vec3(0, 0, 0)
        pc.doner_meal_ages.clear()
        pc.doners_eaten = 0
        pc.doner_boost_remaining = pc.doner_flight_remaining = 0.0
    measure('HUD status', menu.update_status)

    ctrl_now = held_keys['left control'] or held_keys['right control']
    if ctrl_now and not _prev_ctrl: sprint_active = True
    _prev_ctrl = ctrl_now

    if not player_is_moving(): sprint_active = False

    is_sneak = held_keys['left shift'] or held_keys['right shift']
    swimming = pc.player_in_water()

    if chairs.seat is not None or boats.riding is not None or vehicles.riding is not None or city_traffic.riding is not None:
        pc.player.gravity = 0
        pc.player.speed = 0
    elif pc.doner_flight_active() or (not gp.survival() and gp.creative_flight):
        pc.player.gravity = 0
        pc.player.speed = WALK_SPEED * 3
        flight_y = held_keys['space'] - (held_keys['left shift'] or held_keys['right shift'])
        if flight_y:
            pc.player.move_y_with_collision(float(flight_y) * pc.player.speed * time.dt)
    elif swimming:
        # Water has its own bounded vertical movement. Keeping regular gravity
        # active accumulated a growing fall velocity that soon overpowered the
        # small upward movement from holding space.
        pc.player.gravity = 0
        pc.player.vertical_velocity = 0.0
        pc.player.speed = SWIM_SPEED if sprint_active else WALK_SPEED * 0.5
        if held_keys['space']:
            swim_y = SWIM_UP_SPEED if sprint_active else SWIM_UP_SPEED * 0.75
        elif is_sneak:
            swim_y = -SWIM_UP_SPEED
        else:
            swim_y = -SWIM_SINK_SPEED
        pc.player.move_y_with_collision(swim_y * time.dt)
    else:
        from world import planets
        pc.player.gravity = planets.physics()[0]/9.81
        if pc.doner_speed_active(): pc.player.speed = WALK_SPEED * 3
        elif is_sneak: pc.player.speed = SNEAK_SPEED
        elif sprint_active: pc.player.speed = SPRINT_SPEED
        else: pc.player.speed = WALK_SPEED

    pc.player.speed *= 1.0 - 0.4 * gp.cold_exposure
    target_camera_y = (chairs.EYE_HEIGHT if chairs.seat is not None else
                       .85 if boats.riding is not None else 1.15 if city_traffic.riding is not None else
                       pc.standing_camera_y - pc.sneak_camera_drop if is_sneak else pc.standing_camera_y)
    pc.player.camera_pivot.y = lerp(pc.player.camera_pivot.y, target_camera_y, min(time.dt * 12, 1))
    pc.update_hand_item()

    # Highlight position is owned by player_controller.Targeter — don't fight it here.

    if pc.player.y < FALL_RESET_Y:
        chairs.clear()
        boats.riding = None
        city_traffic.detach()
        pc.player.position = Vec3(pc.spawn_xz.x, RESPAWN_Y, pc.spawn_xz.y)
        pc.player.fall_peak_y = pc.player.y
        pc.player.start_void_bounce()
        pc.player.vertical_velocity = 0.0
        pc.player.grounded = False
        pc.player.air_time = 0

    measure('Sheep', update_sheep_entities, time.dt)

def input(key):
    if key == 'left mouse down' and isinstance(mouse.hovered_entity, Button) and not mouse.hovered_entity.disabled:
        sounds.play('ui/click', .4)
    elif key == 'escape':
        sounds.play('ui/back', .5)
    if sign_editor.overlay is not None:
        sign_editor.input(key)
        return
    if chest.overlay is not None:
        if key in ('escape', 'e', 'right mouse down'):
            chest.close()
        return
    if trading.overlay is not None:
        if key == 'escape':
            trading.close()
        return
    if flight_menu.overlay is not None:
        if key in ('escape', 'tab'):
            flight_menu.close()
        return
    if chat.is_open():
        chat.input(key)
        return
    if render_settings.overlay is not None:
        if key in ('escape', 'f8'):
            if render_settings.wardrobe is not None:
                if render_settings.wardrobe.pixel_editor is not None:
                    render_settings.wardrobe.close_pixel_editor()
                elif render_settings.wardrobe.color_editor is not None:
                    render_settings.wardrobe.close_color_editor()
                else:
                    render_settings.close_wardrobe()
            else:
                render_settings.close()
        return
    if w.current_mode == "menu":
        if key == "escape" and not menu.handle_menu_escape():
            application.quit()
        return

    if key == "escape":
        actions.cancel()
        if inv.inventory_ui.enabled:
            inv.toggle_inventory()
            return
        menu.return_to_menu()
        return

    if actions.sleeping():
        return

    if key == 'f8' and not inv.inventory_ui.enabled:
        actions.cancel()
        render_settings.open()
        return

    if key in ('left mouse up', 'right mouse up'):
        actions.release(key.removesuffix(' up'))

    if inv.inventory_ui.enabled and inv.inventory_ui.search_field.active:
        return

    if (key == "e" and vehicles.riding is None) or (key == 'i' and vehicles.riding is not None):
        actions.cancel()
        inv.toggle_inventory()
        return

    if inv.inventory_ui.enabled:
        return

    if vehicles.input(key):
        return
    if boats.input(key):
        return
    if key in ('left shift', 'right shift', 'space') and chairs.stand(pc.player):
        return
    if key == 'p':
        if chairs.seat is None:
            airgear.toggle_parachute()
        return

    if key in ('t', '/'):
        chat.open_chat('/' if key == '/' else '')
        return

    if key in ('left shift', 'right shift') and city_traffic.request_exit():
        return

    if key == 'f' and not gp.survival():
        gp.creative_flight = not gp.creative_flight

    if key == 'v':
        from systems import lighting
        lighting.toggle()

    if key in tuple(str(i) for i in range(1, 10)):
        w.selected_block = int(key); menu.update_sel_text()
    elif key == "f5":
        pc.view_rig.cycle()
    elif key == "0":
        w.selected_block = B('glass'); menu.update_sel_text()
    elif key == "-":
        w.selected_block = WATER_ID; menu.update_sel_text()
    elif key == "=":
        w.selected_block = B('leaves'); menu.update_sel_text()
    elif key == "\\":
        w.selected_block = B('sand'); menu.update_sel_text()
    elif key == "g":
        w.selected_block = ITEM_GRASS_ROD_ID; menu.update_sel_text()

    if key == "left mouse down": pc.try_remove()
    if key == "right mouse down": pc.try_place()
    if key == "l" and not gp.survival(): sheep.spawn_sheep_near_player()
    if key == "k":
        if aliens.try_attack():
            return
        if held_keys["i"] and not gp.survival(): sheep.clear_sheep()
        else:
            s = sheep.get_looked_at_sheep()
            if s is not None:
                if getattr(s, 'is_hostile', False):
                    hostiles.attack(s)
                    return
                sheep.remove_sheep(s, drop_doner=True)
                if gp.survival():
                    gp.add(ITEM_MEAT_ID, 2)
                    gp.add(ITEM_LEATHER_ID)

    if key == "f6":
        sl.save_world(pc.player); print(f"Saved {w.current_world_name}")
    if key == "f7":
        ok = sl.load_world(pc.player)
        print("Loaded." if ok else "No save.")
        menu.update_sel_text()
    if key == "r" and not gp.survival():
        chunks.unload_all_chunks()
        w.clear_world_data()
        w.player_changes.clear()
        w.doner_spit_remaining.clear()
        water.reset()
        sheep.clear_sheep()
        w.generate_terrain_data(w.current_seed, (pc.player.x, pc.player.z))
        chunks._last_player_chunk = None
        cx, cz = chunks.pos_to_chunk(pc.player.x, pc.player.z)
        for ck in chunks.get_chunks_in_range(cx, cz, 1):
            chunks.build_chunk_immediate(*ck)
        chunks.update_chunks(pc.player.x, pc.player.z)
        print("Reset world.")

# =============================================================================
# Start in Menu
# =============================================================================
# Migrate old save
_old_save = "world_unlimited.json"
if os.path.exists(_old_save) and not os.path.exists(sl.world_path("world_unlimited")):
    import shutil
    shutil.copy2(_old_save, sl.world_path("world_unlimited"))

menu.create_menu_ui()
if release_smoke:
    from release.smoke import run
    run(app, smoke_result)
else:
    app.run()
