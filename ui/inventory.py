from ursina import *
from ursina.shaders import unlit_shader
from blocks.block_definitions import (BLOCK_IDS, BLOCK_RGB, BLOCK_DEFS, ITEM_DEFS, SELECTABLE_IDS,
    FLOWER_IDS, base_content, BASE_CONTENT, ITEM_CONDENSATE_BUCKET_ID, BED_IDS, CHAIR_IDS, TABLE_IDS,
    FOOD_IDS, TOOL_DURABILITY, SIGN_ID)
import math
import unicodedata
from systems import item_state
import world.world as w
import ui.menu as menu
import ui.localization as loc
import player.player_controller as pc
import systems.gameplay as gp
import systems.crafting as crafting


def _search_text(text):
    normalized = unicodedata.normalize('NFKD', text.casefold())
    return ''.join(char for char in normalized if not unicodedata.combining(char))


class CreativeInventory(Entity):
    def __init__(self):
        # We use camera.ui as parent so it stays on screen regardless of player movement
        super().__init__(parent=camera.ui, enabled=False, z=-1)
        
        # Main background panel
        self.background = Entity(
            parent=self, 
            model='quad', 
            scale=(1.5, 0.9),
            color=color.rgba32(39, 38, 47, 250), z=.1
        )
        from ui.materials import material
        self.background.texture = material('panel')
        
        # Title
        self.title = Text(
            loc.t("inventory_title"),
            parent=self, 
            y=0.35, 
            origin=(0,0), 
            scale=1.5,
            color=color.white
        )
        
        # Help text
        self.help_text = Text(
            loc.t("inventory_help"),
            parent=self, 
            y=-0.35, 
            origin=(0,0), 
            scale=0.8, 
            color=color.light_gray
        )

        self.category = 'all'
        self.tab = 'stock'
        self.selected_recipe = None
        self.search_terms = ()
        self.stock_button = Button(parent=self, text='', scale=(0.23, 0.045),
                                   position=(-0.14, 0.35), on_click=Func(self.set_tab, 'stock'))
        self.recipes_button = Button(parent=self, text='', scale=(0.23, 0.045),
                                     position=(0.14, 0.35), on_click=Func(self.set_tab, 'recipes'))
        self.search_field = menu.ScrollingInputField(parent=self, position=(0.48, 0.35), scale=(0.40, 0.045),
                                                     color=color.dark_gray, visible_characters=18, character_limit=64)
        self.search_field.text_field.text_entity.use_tags = False
        self.search_placeholder = Text(loc.t('inventory_search'), parent=self, position=(0.30, 0.35, -0.02),
                                       origin=(-0.5, 0), scale=0.8, color=color.light_gray)
        self.search_field.on_value_changed = self.update_search
        self.no_matches = Text(loc.t('inventory_no_matches'), parent=self, origin=(0, 0),
                               scale=0.9, color=color.light_gray, enabled=False)
        self.title.position = (-0.68, 0.405)
        self.title.origin = (-0.5, 0)
        self.title.scale = 1.1
        self.help_text.y = -0.4
        self.page = 0
        self.page_size = 24
        self.category_buttons = {}
        for i, category in enumerate(('all', 'blocks', 'items', 'shadow')):
            self.category_buttons[category] = Button(
                parent=self, text=loc.t('inventory_' + category),
                scale=(0.29, 0.045), position=(-0.48 + i * 0.32, 0.275), text_size=0.7,
                on_click=Func(self.set_category, category))
        self.previous_button = Button(parent=self, text='', scale=(0.08, 0.045),
                                      position=(-0.19, -0.265), color=color.dark_gray,
                                      on_click=Func(self.change_page, -1))
        self.next_button = Button(parent=self, text='', scale=(0.08, 0.045),
                                  position=(0.19, -0.265), color=color.dark_gray,
                                  on_click=Func(self.change_page, 1))
        for button, rotation in ((self.previous_button, 0), (self.next_button, 180)):
            arrow = Mesh(vertices=[(-0.16, 0, 0), (0.16, 0.25, 0), (0.16, -0.25, 0)],
                         triangles=[(0, 1, 2)])
            button.page_arrow = Entity(parent=button, model=arrow, rotation_z=rotation, z=-0.02,
                                       color=color.white, shader=unlit_shader, double_sided=True)
        self.page_label = Text(parent=self, y=-0.265, origin=(0, 0), scale=0.85)

        # Only the current page has active buttons and tooltips.
        self.grid_container = Entity(parent=self)
        self.grid_parent = Entity(parent=self.grid_container, y=0.15)
        
        self.slot_size = 0.12
        self.selected_outline = None

        self.recipe_container = Entity(parent=self, enabled=False)
        self.recipe_rows = []
        for index in range(6):
            row = Button(parent=self.recipe_container, text='', scale=(0.59, 0.058),
                         position=(-0.35, 0.20 - index * 0.069), text_size=0.8)
            self.recipe_rows.append(row)
        self.recipe_name = Text(parent=self.recipe_container, position=(0.04, 0.225),
                                origin=(-0.5, 0.5), scale=1.0)
        self.recipe_ingredients = Text(parent=self.recipe_container, position=(0.04, 0.16),
                                       origin=(-0.5, 0.5), scale=0.82, line_height=1.5)
        self.craft_button = Button(parent=self.recipe_container, text='', scale=(0.51, 0.055),
                                   position=(0.32, -0.20), on_click=self.craft_selected)
        self.craft_status = Text(parent=self.recipe_container, position=(0.04, -0.30),
                                 origin=(-0.5, 0), scale=0.8)
        
        self.create_grid()

    def create_grid(self):
        cols = 8
        slot_size = self.slot_size
        spacing = 0.02
        total_slot_size = slot_size + spacing
        
        start_x = -((cols - 1) * total_slot_size) / 2
        start_y = 0

        # Load all blocks and creative items dynamically (except air/0)
        valid_blocks = [bid for bid in SELECTABLE_IDS if bid != 0]
        
        self.slots = []
        for i, bid in enumerate(valid_blocks):
            row = (i % self.page_size) // cols
            col = i % cols
            
            x = start_x + col * total_slot_size
            y = start_y - row * total_slot_size

            # Get block texture if it exists
            tex = w.get_block_texture(bid) if bid in BLOCK_IDS else None
            # Use color if no texture
            item_def = ITEM_DEFS.get(bid, {})
            col_val = color.white if tex else color.rgb32(*(BLOCK_RGB.get(bid) or item_def.get('rgb', (128, 128, 128))))

            btn = Button(
                parent=self.grid_parent,
                position=(x, y),
                scale=(slot_size, slot_size),
                model='quad',
                color=color.rgba32(50, 50, 50, 255),
                highlight_color=color.rgba32(80, 120, 160, 255),
                pressed_color=color.rgba32(70, 160, 110, 255)
            )

            if bid in ITEM_DEFS or bid in BED_IDS or bid in CHAIR_IDS or bid in TABLE_IDS or base_content(bid) == SIGN_ID:
                btn.block_icon = pc.make_item_visual(btn, bid, scale=2.1, position=(0, 0.01, -0.01), inventory=True)
                btn.block_icon.is_custom_item_icon = True
            else:
                btn.block_icon = Entity(
                    parent=btn,
                    model='quad',
                    shader=unlit_shader,
                    texture=tex,
                    scale=(0.88, 0.88),
                    z=-0.01,
                    color=col_val
                )
            
            # Use bid in closure
            btn.on_click = Func(self.select_block, bid)
            btn.block_id = bid
            btn.quantity_label = Text(parent=btn, text='', position=(0.37, -0.36, -0.06),
                                      origin=(0.5, 0), scale=5.5, background=True)

            if base_content(bid) == 8:
                btn.block_icon.texture_scale = (1/3, 1)
                btn.block_icon.texture_offset = (1/3, 0)
            elif bid in FLOWER_IDS:
                uvs = w.plant_uv_rect(bid, inventory=True)
                btn.block_icon.texture_scale = (uvs[2] - uvs[0], uvs[3] - uvs[1])
                btn.block_icon.texture_offset = (uvs[0], uvs[1])
            
            # Tooltip with block name
            btn.tooltip = Tooltip(self.localized_slot_name(bid))
            
            self.slots.append(btn)

        self.refresh_page()

    def set_category(self, category):
        self.category = category
        self.page = 0
        self.refresh_page()

    def set_tab(self, tab):
        self.tab = tab
        self.page = 0
        self.craft_status.text = ''
        self.refresh_page()

    def change_page(self, direction):
        self.page = max(0, min(self.page_count - 1, self.page + direction))
        self.refresh_page()

    def matches_category(self, iid):
        if self.category == 'shadow':
            return iid in BASE_CONTENT or iid == ITEM_CONDENSATE_BUCKET_ID
        return self.category == 'all' or (self.category == 'items') == (iid in ITEM_DEFS)

    def update_search(self):
        text = self.search_field.text
        self.search_placeholder.enabled = not text
        terms = tuple(_search_text(text).split())
        if terms == self.search_terms:
            return
        self.search_terms = terms
        self.page = 0
        self.craft_status.text = ''
        if self.enabled:
            self.refresh_page()

    def matches_search(self, iid):
        if not self.search_terms:
            return True
        name = _search_text(loc.content_name(iid))
        return all(term in name for term in self.search_terms)

    def refresh_page(self):
        self.title.text = loc.t('mode.' + gp.game_mode)
        self.stock_button.text = loc.t('stock_tab')
        self.recipes_button.text = loc.t('recipes_tab')
        self.stock_button.color = color.azure if self.tab == 'stock' else color.dark_gray
        self.recipes_button.color = color.azure if self.tab == 'recipes' else color.dark_gray
        self.grid_container.enabled = self.tab == 'stock'
        self.recipe_container.enabled = self.tab == 'recipes'
        for button in self.slots:
            button.tooltip.enabled = False
        self.help_text.text = loc.t('survival_inventory_help' if gp.survival() else 'inventory_help')
        if self.tab == 'recipes':
            self.refresh_recipes()
            return
        finite = gp.finite_inventory()
        matching = [btn for btn in self.slots if self.matches_category(btn.block_id)
                    and (not finite or gp.quantity(btn.block_id) > 0) and self.matches_search(btn.block_id)]
        self.no_matches.enabled = bool(self.search_terms and not matching)
        self.page_count = max(1, (len(matching) + self.page_size - 1) // self.page_size)
        self.page = min(self.page, self.page_count - 1)
        visible = matching[self.page*self.page_size:(self.page+1)*self.page_size]
        for btn in self.slots:
            if btn.enabled and btn not in visible:
                btn.enabled = False
        for i, btn in enumerate(visible):
            btn.tooltip.text = self.localized_slot_name(btn.block_id)
            btn.quantity_label.text = '∞' if gp.infinite_resources() else str(gp.quantity(btn.block_id)) if gp.survival() else ''
            btn.quantity_label.enabled = gp.survival()
            btn.position = (-0.49 + (i % 8) * 0.14, -(i // 8) * 0.14, 0)
            btn.enabled = True
        self.page_label.text = f'{self.page + 1} / {self.page_count}'
        self.previous_button.disabled = self.page == 0
        self.next_button.disabled = self.page == self.page_count - 1
        for button in (self.previous_button, self.next_button):
            button.page_arrow.color = color.gray if button.disabled else color.white
        for category, button in self.category_buttons.items():
            button.color = color.azure if category == self.category else color.dark_gray
        self.update_selected_visuals()

    def refresh_recipes(self):
        outputs = [iid for iid in crafting.RECIPES if self.matches_category(iid) and self.matches_search(iid)]
        self.no_matches.enabled = bool(self.search_terms and not outputs)
        self.page_count = max(1, (len(outputs) + 5) // 6)
        self.page = min(self.page, self.page_count - 1)
        visible = outputs[self.page * 6:(self.page + 1) * 6]
        if self.selected_recipe not in visible:
            self.selected_recipe = visible[0] if visible else None
        for index, button in enumerate(self.recipe_rows):
            button.enabled = index < len(visible)
            if not button.enabled:
                continue
            iid = visible[index]
            button.recipe_id = iid
            entry = crafting.get_recipe(iid)
            button.text = f'{entry.count} x {loc.content_name(iid)}'
            button.color = (color.azure if iid == self.selected_recipe else
                            color.rgb32(50, 110, 77) if crafting.can_craft(iid) else color.dark_gray)
            button.on_click = Func(self.select_recipe, iid)
        self.page_label.text = f'{self.page + 1} / {self.page_count}'
        for button, disabled in ((self.previous_button, self.page == 0),
                                 (self.next_button, self.page == self.page_count - 1)):
            button.disabled = disabled
            button.page_arrow.color = color.gray if disabled else color.white
        for category, button in self.category_buttons.items():
            button.color = color.azure if category == self.category else color.dark_gray
        self.refresh_recipe_detail()

    def select_recipe(self, iid):
        self.selected_recipe = iid
        self.craft_status.text = ''
        self.refresh_recipes()

    def refresh_recipe_detail(self):
        entry = crafting.get_recipe(self.selected_recipe)
        self.craft_button.disabled = entry is None or not crafting.can_craft(entry.output)
        self.craft_button.text = loc.t('craft_action')
        self.craft_button.color = color.gray if self.craft_button.disabled else color.rgb32(48, 143, 93)
        if entry is None:
            self.recipe_name.text = self.recipe_ingredients.text = ''
            return
        self.recipe_name.text = f'{entry.count} x {loc.content_name(entry.output)}'
        lines = [loc.t('ingredients')]
        options = crafting.recipes_for(entry.output)
        for index, option in enumerate(options):
            if index:
                lines.append(loc.t('alternative_recipe'))
            if len(options) > 1:
                lines.append(f'{option.count} x {loc.content_name(option.output)}')
            for iid, count in option.ingredients:
                have = str(gp.quantity(iid)) if gp.finite_inventory() else loc.t('unlimited')
                lines.append(f'{loc.content_name(iid)}: {have} / {count}')
        self.recipe_ingredients.text = '\n'.join(lines)

    def craft_selected(self):
        entry = crafting.get_recipe(self.selected_recipe)
        if not crafting.craft(self.selected_recipe):
            from systems import sounds
            sounds.play('ui/error')
            self.craft_status.text = loc.t('missing_ingredients')
            return
        from systems import sounds
        sounds.play('craft/success')
        self.craft_status.text = loc.t('crafted', count=entry.count, name=loc.content_name(entry.output))
        pc.select_item(entry.output)
        self.refresh_recipes()

    def localized_slot_name(self, bid):
        name = loc.block_name(bid) if bid in BLOCK_DEFS else loc.item_name(bid) + '\n' + loc.t(f'item_use.{bid}')
        if bid in BED_IDS:
            name += '\n' + loc.t('bed_help')
        if bid in CHAIR_IDS:
            name += '\n' + loc.t('chair_help')
        from blocks.block_definitions import ELECTRIC_BLOCK_IDS
        if base_content(bid) == SIGN_ID:
            name += '\n' + loc.t('sign_help')
        if base_content(bid) in ELECTRIC_BLOCK_IDS:
            name += '\n' + loc.t('power_help.'+str(base_content(bid)))
        if gp.finite_inventory() and bid in TOOL_DURABILITY:
            uses = item_state.remaining_uses(bid)
            if uses is not None:
                name += '\n' + loc.t('tool_durability', remaining=uses, maximum=TOOL_DURABILITY[bid])
        if bid in FOOD_IDS:
            remaining = item_state.freshness(bid)
            if remaining is not None:
                name += '\n' + loc.t('food_freshness', minutes=math.ceil(remaining / 60))
        return name

    def refresh_language(self):
        self.title.text = loc.t("inventory_title")
        self.help_text.text = loc.t("inventory_help")
        self.search_placeholder.text = loc.t('inventory_search')
        self.no_matches.text = loc.t('inventory_no_matches')
        for category, button in self.category_buttons.items():
            button.text = loc.t('inventory_' + category)
        for btn in self.slots:
            if getattr(btn, 'tooltip', None) is not None:
                destroy(btn.tooltip)
            btn.tooltip = Tooltip(self.localized_slot_name(btn.block_id))
        self.refresh_page()

    def select_block(self, bid):
        if not gp.available(bid):
            return
        w.selected_block = bid
        from systems import sounds
        sounds.play('inventory/move')
        self.update_selected_visuals()
        # Update UI text if menu helper exists
        if hasattr(menu, 'update_sel_text'):
            menu.update_sel_text()
        toggle_inventory()

    def update_selected_visuals(self):
        for btn in self.slots:
            btn.color = color.rgba32(50, 50, 50, 255)
            if hasattr(btn, 'block_icon'):
                if not getattr(btn.block_icon, 'is_custom_item_icon', False):
                    item_def = ITEM_DEFS.get(btn.block_id, {})
                    btn.block_icon.color = color.white if btn.block_icon.texture else color.rgb32(*(BLOCK_RGB.get(btn.block_id) or item_def.get('rgb', (128, 128, 128))))
            btn.scale = (self.slot_size, self.slot_size)

        selected_btn = next((btn for btn in self.slots if btn.block_id == w.selected_block), None)
        if selected_btn:
            selected_btn.color = color.rgba32(75, 100, 130, 255)
            selected_btn.scale = (self.slot_size * 1.12, self.slot_size * 1.12)

        if self.selected_outline:
            destroy(self.selected_outline)
            self.selected_outline = None

        if selected_btn:
            self.selected_outline = Entity(
                parent=selected_btn,
                model='quad',
                scale=(1.12, 1.12),
                color=color.rgba32(80, 180, 255, 90),
                origin=(0, 0),
                z=0.01
            )

    def input(self, key):
        if not self.enabled:
            return
            
        if key == 'scroll up':
            self.change_page(-1)
        elif key == 'scroll down':
            self.change_page(1)

# Singleton instance
inventory_ui = None

def init_inventory():
    global inventory_ui
    inventory_ui = CreativeInventory()

def toggle_inventory():
    if w.current_mode != "game":
        return
        
    from systems import sounds
    inventory_ui.enabled = not inventory_ui.enabled
    sounds.play('inventory/open' if inventory_ui.enabled else 'inventory/close')
    
    if inventory_ui.enabled:
        inventory_ui.refresh_page()
        # Disable player movement/looking
        pc.player.enabled = False
        mouse.locked = False
        if pc.highlight:
            pc.highlight.visible = False
    else:
        inventory_ui.search_field.active = False
        if inventory_ui.search_field.text:
            inventory_ui.search_field.text = ''
        # Re-enable player movement/looking
        pc.player.enabled = True
        mouse.locked = True
    pc.update_hand_item()
