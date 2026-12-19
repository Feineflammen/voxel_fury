import math
from ursina import *
from ursina.prefabs.input_field import InputField
import world.world as w
import world.chunks as chunks
import world.save_load as sl
from blocks.block_definitions import *
import entities.sheep as sheep
import player.player_controller as pc
import ui.localization as loc
import systems.gameplay as gp
import systems.day_night as day_night
from ui import render_settings


class ScrollingInputField(InputField):
    """Single-line InputField that keeps long text inside its visible area."""

    def __init__(self, visible_characters=18, **kwargs):
        super().__init__(**kwargs)
        self.visible_characters = visible_characters
        self._scroll_start = 0
        self._last_view_state = None
        self._base_text_render = self.text_field.render
        self._base_mouse_position = self.text_field.get_mouse_position
        self.text_field.render = self._render_visible_text
        self.text_field.get_mouse_position = self._get_scrolled_mouse_position
        self._render_visible_text()

    def _render_visible_text(self):
        self._base_text_render()

        text = self.text_field.text.replace('\n', '')
        cursor_x = int(self.text_field.cursor.x)
        max_start = max(0, len(text) - self.visible_characters)
        start = min(self._scroll_start, max_start)

        if cursor_x < start:
            start = cursor_x
        elif cursor_x > start + self.visible_characters:
            start = cursor_x - self.visible_characters

        self._scroll_start = max(0, min(start, max_start))
        end = self._scroll_start + self.visible_characters
        self.text_field.text_entity.text = text[self._scroll_start:end]
        self.text_field.cursor_parent.x = -self._scroll_start * self.text_field.character_width
        self._last_view_state = (text, cursor_x, self._scroll_start)

    def _get_scrolled_mouse_position(self):
        x, y = self._base_mouse_position()
        return min(len(self.text_field.text), x + self._scroll_start), y

    def update(self):
        state = (self.text_field.text, int(self.text_field.cursor.x), self._scroll_start)
        if state != self._last_view_state:
            self._render_visible_text()


game_ui_elements = []
sel_text = None
coordinate_text = None
status_text = None
mode_overlay = None
world_creation_mode = gp.CREATIVE
world_creation_cheats = True
world_mode_buttons = {}
world_cheats_button = None

menu_ui_elements = []
menu_selected_index = 0
rename_overlay = None
language_overlay = None
world_name_input = None
world_name_status = None
how_to_play_overlay = None
wardrobe_overlay = None
menu_title_text = GAME_TITLE

def create_game_ui():
    global sel_text, coordinate_text, status_text
    destroy_game_ui()

    e1 = Text(text="+", origin=(0,0), scale=1.5)
    game_ui_elements.append(e1)

    sel_text = Text(text="", origin=(-0.5,0), x=-0.86, y=0.41, scale=1.1, background=True)
    game_ui_elements.append(sel_text)

    coordinate_text = Text(text="", origin=(-0.5, 0), x=-0.86, y=0.36,
                           scale=0.9, background=True)
    game_ui_elements.append(coordinate_text)
    update_coordinates()
    status_text = Text(text='', origin=(-0.5, 0), x=-0.86, y=0.31, scale=0.8, background=True)
    game_ui_elements.append(status_text)
    update_status()

    si = Text(text=f"{loc.t('seed')}: {w.current_seed}", origin=(-0.5,0), x=-0.86, y=-0.46, scale=0.8, color=color.light_gray)
    si.hide_while_driving = True
    game_ui_elements.append(si)

    game_ui_elements.append(Text(text=loc.t('quick_controls'), origin=(0.5, 0),
                                 x=0.86, y=-0.46, scale=0.8, color=color.light_gray))
    game_ui_elements[-1].hide_while_driving = True
    game_ui_elements.append(Button(text=loc.t('settings')+' [F8]', scale=(.24, .045),
                                   position=(.72, .45), on_click=render_settings.open))

def destroy_game_ui():
    global sel_text, coordinate_text, status_text
    for e in game_ui_elements:
        try: destroy(e)
        except: pass
    game_ui_elements.clear()
    sel_text = None
    coordinate_text = None
    status_text = None


def update_status():
    if status_text is None:
        return
    from systems import vehicles, boats, ocean
    driving = vehicles.riding is not None
    for element in game_ui_elements:
        if getattr(element, 'hide_while_driving', False):
            element.enabled = not driving
    text = loc.t('mode.' + gp.game_mode)
    text += ' | ' + loc.t('phase_night' if day_night.is_night() else 'phase_day')
    from systems import weather
    from world import dimensions
    if not dimensions.is_shadow():
        text += ' | ' + loc.t('weather.' + weather.kind)
        if day_night.eclipse_strength() > .05:
            text += ' | ' + loc.t('solar_eclipse')
    if gp.survival():
        text += ' | ' + loc.t('survival_status', health=math.ceil(gp.health), hunger=math.ceil(gp.hunger))
    if gp.cold_exposure > 0.05:
        text += ' | ' + loc.t('condensate_cold', percent=round(gp.cold_exposure * 100))
    if gp.purple_doner_remaining > 0:
        text += '\n' + loc.t('purple_doner_protection', seconds=math.ceil(gp.purple_doner_remaining))
    for effect, remaining in gp.alien_effects.items():
        if remaining > 0:
            text += '\n'+loc.t('effect_'+effect)+f' ({math.ceil(remaining)} s)'
    from systems import power, lighting
    if gp.finite_inventory() and (gp.quantity(ITEM_FLASHLIGHT_ID) > 0 or gp.quantity(ITEM_POWER_CELL_ID) > 0):
        text += '\n' + loc.t('portable_charge', energy=math.ceil(power.portable_energy()),
                             maximum=round(len(power.cell_charges)*power.CELL_CAPACITY),
                             state=loc.t('flashlight_on' if lighting.flashlight_on else 'flashlight_off'))
    elif lighting.flashlight_on or w.selected_block == ITEM_FLASHLIGHT_ID:
        text += '\n' + loc.t('flashlight_on' if lighting.flashlight_on else 'flashlight_off')
    from systems import item_state
    from blocks.block_definitions import TOOL_DURABILITY, FOOD_IDS
    selected = w.selected_block
    if gp.finite_inventory() and selected in TOOL_DURABILITY:
        uses = item_state.remaining_uses(selected)
        if uses is not None:
            text += '\n' + loc.t('tool_durability', remaining=uses, maximum=TOOL_DURABILITY[selected])
    if selected in FOOD_IDS:
        remaining = item_state.freshness(selected)
        if remaining is not None:
            text += '\n' + loc.t('food_freshness', minutes=math.ceil(remaining / 60))
    if (gp.notice and not (driving and gp.notice[0] in ('vehicle_controls', 'aircraft_controls', 'vehicle_boarded', 'vehicle_placed'))
            and not (boats.is_submarine(boats.riding) and gp.notice[0] == 'submarine_controls')):
        key, values = gp.notice
        values = dict(values)
        if 'name_id' in values:
            values['name'] = loc.content_name(values.pop('name_id'))
        text += '\n' + loc.t(key, **values)
    if boats.is_submarine(boats.riding):
        text += '\n' + loc.t('submarine_depth', depth=round(ocean.depth))
        text += '\n' + loc.t('submarine_controls')
    if status_text.text != text:
        status_text.text = text
    update_sel_text()

def update_coordinates():
    if coordinate_text is None or pc.player is None:
        return
    x, y, z = (math.floor(value) for value in pc.player.position)
    from world import dimensions
    text = f"X: {x}   Y: {y}   Z: {z}  |  " + loc.t('dimension.' + dimensions.active)
    if not dimensions.is_shadow():
        from world.terrain import profile
        text += ' | ' + loc.t('biome.' + profile(x, z, w.current_seed)[0])
    if coordinate_text.text != text:
        coordinate_text.text = text

def update_sel_text():
    global sel_text
    if sel_text is None: return
    bd = BLOCK_DEFS.get(w.selected_block)
    item_def = ITEM_DEFS.get(w.selected_block)
    if bd:
        text = loc.t("block_label", name=loc.block_name(w.selected_block), id=w.selected_block)
        if gp.survival():
            text += ' (∞)' if gp.infinite_resources() else f' ({gp.quantity(w.selected_block)})'
    elif item_def:
        name = loc.item_name(w.selected_block)
        if gp.survival() or w.selected_block in DONER_ITEM_IDS:
            name += f" ({gp.quantity(w.selected_block)})" if gp.finite_inventory() else ' (∞)'
        text = loc.t("item_label", name=name)
    else:
        text = loc.t("selection_label", id=w.selected_block)
    if sel_text.text != text:
        sel_text.text = text

def create_menu_ui():
    global menu_selected_index
    destroy_menu_ui()
    from systems import menu_background
    menu_background.show()
    menu_selected_index = 0
    worlds = sl.list_worlds()

    title = Text(text=menu_title_text, origin=(0,0), scale=3, y=0.38, color=color.white)
    menu_ui_elements.append(title)
    subtitle = Text(text=loc.t("world_selection"), origin=(0,0), scale=1.2, y=0.30, color=color.light_gray)
    menu_ui_elements.append(subtitle)

    if worlds:
        for i, w_name in enumerate(worlds):
            wdata = sl._read_world_file(w_name)
            seed_str = f"  ({loc.t('seed')}: {wdata['seed']})" if wdata and "seed" in wdata else ""
            display_name = sl.world_display_name(w_name, wdata)
            mode_name = loc.t('mode.' + (wdata or {}).get('game_mode', gp.CREATIVE))
            btn = Button(text=f"{display_name} | {mode_name}{seed_str}", scale=(0.9,0.05), text_size=0.75,
                        position=(0, 0.15 - i*0.065),
                        color=color.azure if i==0 else color.dark_gray,
                        highlight_color=color.azure)
            btn.world_index = i
            btn.on_click = lambda idx=i: select_world(idx)
            menu_ui_elements.append(btn)
    else:
        nw = Text(text=loc.t("no_worlds"), origin=(0,0), scale=1, y=0.12, color=color.gray)
        menu_ui_elements.append(nw)

    rename_btn = Button(
        text=loc.t("rename"),
        scale=(0.25, 0.05),
        position=(0, -0.175),
        color=color.orange.tint(-0.2),
        enabled=bool(worlds),
    )
    rename_btn.on_click = open_rename_overlay
    menu_ui_elements.append(rename_btn)

    btn_y = -0.27
    play_btn = Button(text=loc.t("play"), scale=(0.25,0.055), position=(-0.3,btn_y), color=color.green.tint(-0.2))
    play_btn.on_click = on_play; menu_ui_elements.append(play_btn)
    new_btn = Button(text=loc.t("new_world"), scale=(0.25,0.055), position=(0,btn_y), color=color.cyan.tint(-0.3))
    new_btn.on_click = on_new_world; menu_ui_elements.append(new_btn)
    del_btn = Button(text=loc.t("delete_world"), scale=(0.25,0.055), position=(0.3,btn_y), color=color.red.tint(-0.3))
    del_btn.on_click = on_delete_world; menu_ui_elements.append(del_btn)
    quit_btn = Button(text=loc.t("quit"), scale=(0.25,0.055), position=(-0.3,btn_y-0.07), color=color.gray)
    quit_btn.on_click = application.quit; menu_ui_elements.append(quit_btn)
    wardrobe_btn = Button(text=loc.t('settings'), scale=(0.27, 0.055), position=(0, btn_y-0.07),
                          text_size=0.85, color=color.rgb32(156, 75, 45), on_click=render_settings.open)
    menu_ui_elements.append(wardrobe_btn)
    help_btn = Button(text=loc.t("how_to_play"), scale=(0.27,0.055), position=(0.3,btn_y-0.07), color=color.gray)
    help_btn.on_click = open_how_to_play_overlay; menu_ui_elements.append(help_btn)
    info = Text(text=loc.t("world_count", count=len(worlds), maximum=MAX_WORLDS), origin=(0,0), scale=0.8, y=-0.47, color=color.light_gray)
    menu_ui_elements.append(info)
    menu_ui_elements.append(Button(text=loc.t('background_random'), scale=(.30, .04),
        position=(-.62, -.44), text_size=.7, on_click=lambda: menu_background.show(refresh=True)))
    menu_ui_elements.append(Button(text=loc.t('background_planet'), scale=(.30, .04),
        position=(.62, -.44), text_size=.7, on_click=menu_background.cycle_body))
    from ui.materials import material
    for element in menu_ui_elements:
        if isinstance(element, Button):
            element.texture = material('panel')

def destroy_menu_ui():
    close_mode_overlay()
    close_wardrobe()
    close_rename_overlay()
    close_language_overlay()
    close_how_to_play_overlay()
    for e in menu_ui_elements:
        try: destroy(e)
        except: pass
    menu_ui_elements.clear()

def select_world(idx):
    global menu_selected_index
    menu_selected_index = idx
    for e in menu_ui_elements:
        if hasattr(e, 'world_index'):
            e.color = color.azure if e.world_index == idx else color.dark_gray


def open_rename_overlay():
    global rename_overlay, world_name_input, world_name_status

    worlds = sl.list_worlds()
    if not worlds or menu_selected_index >= len(worlds):
        return

    close_rename_overlay()
    close_language_overlay()
    close_how_to_play_overlay()
    close_wardrobe()

    rename_overlay = Entity(parent=camera.ui, z=-0.5)

    backdrop = Button(
        parent=rename_overlay,
        model='quad',
        scale=(2, 1),
        z=0.4,
        color=color.rgba(0, 0, 0, 165),
        highlight_color=color.rgba(0, 0, 0, 165),
        pressed_color=color.rgba(0, 0, 0, 165),
    )
    backdrop.on_click = close_rename_overlay

    Entity(
        parent=rename_overlay,
        model='quad',
        scale=(0.88, 0.28),
        z=0.1,
        color=color.rgb(38, 42, 48),
    )
    Text(
        parent=rename_overlay,
        text=loc.t("rename_title"),
        origin=(0, 0),
        scale=1.25,
        y=0.09,
    )

    current_name = sl.world_display_name(worlds[menu_selected_index])
    world_name_input = ScrollingInputField(
        parent=rename_overlay,
        default_value="",
        visible_characters=18,
        character_limit=24,
        max_lines=1,
        scale=(0.42, 0.055),
        position=(-0.13, 0.015),
        color=color.dark_gray,
        active=True,
    )
    world_name_input.text = current_name
    world_name_input.submit_on = ['enter']
    world_name_input.on_submit = on_rename_world

    save_btn = Button(
        parent=rename_overlay,
        text=loc.t("save_name"),
        scale=(0.25, 0.055),
        position=(0.27, 0.015),
        color=color.orange.tint(-0.2),
    )
    save_btn.on_click = on_rename_world

    world_name_status = Text(
        parent=rename_overlay,
        text="",
        origin=(0, 0),
        scale=0.75,
        y=-0.045,
        color=color.light_gray,
    )

    cancel_btn = Button(
        parent=rename_overlay,
        text=loc.t("cancel"),
        scale=(0.2, 0.045),
        position=(0, -0.1),
        color=color.gray,
    )
    cancel_btn.on_click = close_rename_overlay


def close_rename_overlay():
    global rename_overlay, world_name_input, world_name_status

    if world_name_input is not None:
        world_name_input.active = False
    if rename_overlay is not None:
        destroy(rename_overlay)
    rename_overlay = None
    world_name_input = None
    world_name_status = None


def open_language_overlay():
    global language_overlay

    close_rename_overlay()
    close_language_overlay()
    close_how_to_play_overlay()
    close_wardrobe()
    language_overlay = Entity(parent=camera.ui, z=-0.5)

    backdrop = Button(
        parent=language_overlay,
        model='quad',
        scale=(2, 1),
        z=0.4,
        color=color.rgba(0, 0, 0, 165),
        highlight_color=color.rgba(0, 0, 0, 165),
        pressed_color=color.rgba(0, 0, 0, 165),
    )
    backdrop.on_click = close_language_overlay

    Entity(
        parent=language_overlay,
        model='quad',
        scale=(0.58, 0.35),
        z=0.1,
        color=color.rgb(38, 42, 48),
    )
    Text(
        parent=language_overlay,
        text=loc.t("language_title"),
        origin=(0, 0),
        scale=1.25,
        y=0.125,
    )

    for index, (language_code, language_label) in enumerate(loc.sorted_language_choices()):
        language_btn = Button(
            parent=language_overlay,
            text=language_label,
            scale=(0.32, 0.052),
            position=(0, 0.06 - index * 0.065),
            color=color.azure if language_code == loc.current_language else color.dark_gray,
            highlight_color=color.azure,
        )
        language_btn.on_click = Func(select_language, language_code)

    cancel_btn = Button(
        parent=language_overlay,
        text=loc.t("cancel"),
        scale=(0.2, 0.045),
        position=(0, -0.14),
        color=color.gray,
    )
    cancel_btn.on_click = close_language_overlay


def close_language_overlay():
    global language_overlay
    if language_overlay is not None:
        destroy(language_overlay)
    language_overlay = None


def open_how_to_play_overlay():
    global how_to_play_overlay

    close_rename_overlay()
    close_language_overlay()
    close_how_to_play_overlay()
    close_wardrobe()
    how_to_play_overlay = Entity(parent=camera.ui, z=-0.5)

    backdrop = Button(
        parent=how_to_play_overlay,
        model='quad',
        scale=(2, 1),
        z=0.4,
        color=color.rgba(0, 0, 0, 165),
        highlight_color=color.rgba(0, 0, 0, 165),
        pressed_color=color.rgba(0, 0, 0, 165),
    )
    backdrop.on_click = close_how_to_play_overlay

    Button(
        parent=how_to_play_overlay,
        model='quad',
        text='',
        scale=(0.92, 0.76),
        z=0.1,
        color=color.dark_gray,
        highlight_color=color.dark_gray,
        pressed_color=color.dark_gray,
    )
    Text(
        parent=how_to_play_overlay,
        text=loc.t("how_to_play_title"),
        origin=(0, 0),
        scale=1.4,
        y=0.325,
        color=color.white,
    )
    Text(
        parent=how_to_play_overlay,
        text=loc.t("how_to_play_text"),
        origin=(0, 0),
        scale=0.78,
        line_height=1.18,
        y=0.02,
        color=color.white,
    )
    close_btn = Button(
        parent=how_to_play_overlay,
        text=loc.t("close"),
        scale=(0.2, 0.045),
        position=(0, -0.335),
        color=color.gray,
    )
    close_btn.on_click = close_how_to_play_overlay


def close_how_to_play_overlay():
    global how_to_play_overlay
    if how_to_play_overlay is not None:
        destroy(how_to_play_overlay)
    how_to_play_overlay = None


def open_wardrobe():
    global wardrobe_overlay
    if w.current_mode != 'menu':
        return
    close_rename_overlay()
    close_language_overlay()
    close_how_to_play_overlay()
    close_wardrobe()
    from ui.wardrobe import Wardrobe
    wardrobe_overlay = Wardrobe(on_close=close_wardrobe)


def close_wardrobe():
    global wardrobe_overlay
    overlay = wardrobe_overlay
    wardrobe_overlay = None
    if overlay is not None:
        destroy(overlay)


def select_language(language_code):
    loc.set_language(language_code)
    close_language_overlay()

    import ui.inventory as inventory
    if inventory.inventory_ui is not None:
        inventory.inventory_ui.refresh_language()

    create_menu_ui()


def handle_menu_escape():
    if mode_overlay is not None:
        close_mode_overlay()
        return True
    if wardrobe_overlay is not None:
        if wardrobe_overlay.pixel_editor is not None:
            wardrobe_overlay.close_pixel_editor()
        elif wardrobe_overlay.color_editor is not None:
            wardrobe_overlay.close_color_editor()
        else:
            close_wardrobe()
        return True
    if rename_overlay is not None:
        close_rename_overlay()
        return True
    if language_overlay is not None:
        close_language_overlay()
        return True
    if how_to_play_overlay is not None:
        close_how_to_play_overlay()
        return True
    return False


def on_rename_world():
    worlds = sl.list_worlds()
    if not worlds or menu_selected_index >= len(worlds) or world_name_input is None:
        return

    new_name = world_name_input.text_field.text.strip()
    if not new_name:
        if world_name_status is not None:
            world_name_status.text = loc.t("empty_name")
            world_name_status.color = color.red
        return

    if sl.rename_world(worlds[menu_selected_index], new_name):
        renamed_index = menu_selected_index
        create_menu_ui()
        select_world(renamed_index)
    elif world_name_status is not None:
        world_name_status.text = loc.t("save_name_failed")
        world_name_status.color = color.red

def on_play():
    worlds = sl.list_worlds()
    if not worlds or menu_selected_index >= len(worlds): return
    start_game(worlds[menu_selected_index])

def on_new_world():
    global mode_overlay, world_cheats_button
    if len(sl.list_worlds()) >= MAX_WORLDS:
        return
    close_mode_overlay()
    close_rename_overlay()
    close_language_overlay()
    close_how_to_play_overlay()
    close_wardrobe()
    mode_overlay = Entity(parent=camera.ui, z=-0.7)
    Button(parent=mode_overlay, scale=(2, 1), color=color.rgba32(0, 0, 0, 190), z=0.2,
           on_click=close_mode_overlay)
    Entity(parent=mode_overlay, model='quad', scale=(1.1, 0.64), z=0.1, color=color.rgb32(34, 39, 48))
    Text(parent=mode_overlay, text=loc.t('choose_mode'), origin=(0, 0), y=0.25, scale=1.3)
    for index, mode in enumerate(gp.MODES):
        x = -.35+index*.35
        world_mode_buttons[mode] = Button(parent=mode_overlay, text=loc.t('mode.' + mode),
               scale=(0.33, 0.075), text_size=.8, position=(x, 0.145),
               on_click=Func(select_creation_mode, mode))
        Text(parent=mode_overlay, text=loc.t('mode_help.' + mode), origin=(0, 0),
             position=(x, 0.035), scale=0.58)
    world_cheats_button = Button(parent=mode_overlay, scale=(.44, .06), y=-.08,
                                 on_click=toggle_creation_cheats)
    Text(parent=mode_overlay, text=loc.t('cheats_creation_hint'), origin=(0, 0), y=-.145, scale=.65)
    Button(parent=mode_overlay, text=loc.t('create_world'), scale=(0.28, 0.055), position=(-.16, -.245),
           color=color.azure, on_click=confirm_new_world)
    Button(parent=mode_overlay, text=loc.t('cancel'), scale=(0.25, 0.055), position=(.16, -.245),
           on_click=close_mode_overlay)
    select_creation_mode(gp.CREATIVE)


def select_creation_mode(mode):
    global world_creation_mode, world_creation_cheats
    from systems import commands
    if mode not in gp.MODES:
        return
    world_creation_mode = mode
    world_creation_cheats = commands.default_cheats(mode)
    refresh_creation_options()


def toggle_creation_cheats():
    global world_creation_cheats
    world_creation_cheats = not world_creation_cheats
    refresh_creation_options()


def refresh_creation_options():
    for mode, button in world_mode_buttons.items():
        button.color = color.azure if mode == world_creation_mode else color.rgb32(62, 74, 91)
    if world_cheats_button is not None:
        world_cheats_button.text = loc.t('cheats_on' if world_creation_cheats else 'cheats_off')
        world_cheats_button.color = color.rgb32(62, 144, 91) if world_creation_cheats else color.dark_gray


def confirm_new_world():
    create_new_world(world_creation_mode, cheats_enabled=world_creation_cheats)


def close_mode_overlay():
    global mode_overlay, world_cheats_button
    if mode_overlay is not None:
        destroy(mode_overlay)
        mode_overlay = None
    world_cheats_button = None
    world_mode_buttons.clear()


def create_new_world(game_mode, cheats_enabled=None):
    worlds = sl.list_worlds()
    if len(worlds) >= MAX_WORLDS: return
    for i in range(1, MAX_WORLDS+2):
        name = f"world{i}"
        if name not in worlds:
            if sl.create_world(name, game_mode=game_mode, cheats_enabled=cheats_enabled):
                sl.rename_world(name, loc.t("default_world_name", number=i))
            break
    create_menu_ui()

def on_delete_world():
    worlds = sl.list_worlds()
    if not worlds or menu_selected_index >= len(worlds): return
    sl.delete_world(worlds[menu_selected_index])
    create_menu_ui()

def start_game(world_name):
    from systems import menu_background
    menu_background.hide()
    w.current_mode = "game"
    w.current_world_name = world_name
    chunks._last_player_chunk = None

    destroy_menu_ui()

    if not sl.load_world_from(world_name, pc.player):
        w.current_mode = "menu"
        w.current_world_name = None
        create_menu_ui()
        return

    pc.player.enabled = True
    pc.view_rig.update()
    mouse.locked = True
    create_game_ui()
    update_sel_text()

def return_to_menu():
    if w.current_world_name:
        sl.save_world_to(w.current_world_name, pc.player)

    w.current_mode = "menu"
    from world import dimensions
    dimensions.reset()
    chunks._last_player_chunk = None

    pc.player.enabled = False
    pc.update_hand_item()
    mouse.locked = False
    destroy_game_ui()

    chunks.unload_all_chunks()
    w.clear_world_data()
    sheep.clear_sheep()
    sheep.clear_pickups()

    w.current_world_name = None
    create_menu_ui()
