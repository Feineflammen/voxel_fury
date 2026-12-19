"""Menu dressing room with a shared 3D avatar and a cancellable draft."""
from ursina import BoxCollider, Button, Entity, Func, Slider, Text, camera, color, destroy
from player import appearance
from player.avatar import CharacterAvatar
import ui.localization as loc

PALETTE = ((238, 235, 222), (45, 51, 65), (133, 88, 61), (232, 119, 57),
           (220, 72, 91), (207, 114, 168), (127, 81, 180), (64, 119, 198),
           (56, 154, 111), (224, 183, 63))
SKIN_PALETTE = ((250, 221, 194), (232, 190, 152), (211, 163, 119), (190, 133, 92),
                (163, 110, 73), (131, 84, 55), (104, 66, 46), (76, 48, 36),
                (130, 181, 139), (158, 142, 202))
ACCENT = color.rgb32(232, 119, 57)
PANEL = color.rgb32(28, 32, 42)
MUTED = color.rgb32(165, 176, 192)


class ColorSlider(Slider):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # camera.ui scales x/y by 20 and z by 1. Keep the slider's world scale
        # uniform so Panda3D can reliably pick its small colliders in the popup.
        self.world_scale_z = self.world_scale_x
        # Give the track and handle a generous mouse target.
        self.bg.collider = BoxCollider(self.bg, center=(0.25, 0, 0), size=(0.55, 0.045, 0.1))
        self.knob.collider = BoxCollider(self.knob, size=(0.035, 0.05, 0.1))

    def _update_text(self):
        # Ursina schedules this callback; the dialog may have closed meanwhile.
        if not self.is_empty() and not self.knob.is_empty():
            super()._update_text()


class Wardrobe(Entity):
    def __init__(self, on_close):
        super().__init__(parent=camera.ui, z=-2)
        self.on_close = on_close
        self.draft = dict(appearance.current_appearance)
        self.swatches = {}
        self.custom_buttons = {}
        self.option_buttons = {}
        self.color_editor = None
        self.pixel_editor = None
        Button(parent=self, model='quad', scale=(4, 2), z=1,
               color=color.rgba32(5, 8, 15, 220), highlight_color=color.rgba32(5, 8, 15, 220),
               on_click=self.on_close)
        self.panel = Button(parent=self, model='quad', scale=(1.44, 0.89), z=0.3,
                            color=PANEL, highlight_color=PANEL, pressed_color=PANEL)
        from ui.materials import material
        self.panel.texture = material('panel')
        Text(parent=self, text=loc.t('wardrobe'), position=(-0.65, 0.375, -0.1),
             origin=(-0.5, 0), scale=1.5)
        Text(parent=self, text=loc.t('wardrobe_hint'), position=(-0.65, 0.325, -0.1),
             origin=(-0.5, 0), scale=0.75, color=MUTED)
        Button(parent=self, text='X', position=(0.655, 0.38), scale=(0.06, 0.045),
               color=color.rgb32(55, 61, 75), on_click=self.on_close)

        Entity(parent=self, model='quad', position=(-0.41, 0.015, 0.15), scale=(0.45, 0.54),
               color=color.rgb32(39, 45, 58))
        Text(parent=self, text=loc.t('wardrobe_preview'), position=(-0.41, 0.265, -0.1),
             origin=(0, 0), scale=0.8, color=MUTED)
        # camera.ui scales x/y by 20, while z keeps world units.
        preview_root = Entity(parent=self, position=(-0.41, -0.23, -4), scale=(0.24, 0.24, 4.8))
        self.preview = CharacterAvatar(parent=preview_root, skin=self.draft, rotation_y=160)
        for x, step, label in ((-0.52, -35, 'turn_left'), (-0.30, 35, 'turn_right')):
            Button(parent=self, text=loc.t(label), position=(x, -0.29), scale=(0.17, 0.04),
                   text_size=0.75, color=color.rgb32(55, 61, 75), on_click=Func(self.rotate, step))
        Button(parent=self, text=loc.t('pixel_editor'), position=(-.41, -.335), scale=(.36, .035),
               text_size=.65, on_click=self.open_pixel_editor)

        for index, field in enumerate(appearance.COLOR_FIELDS):
            y = 0.235 - index * 0.063
            Text(parent=self, text=loc.t('appearance_' + field), position=(-0.12, y, -0.1),
                 origin=(-0.5, 0), scale=0.75, color=MUTED)
            palette = SKIN_PALETTE if field == 'skin' else PALETTE
            for i, rgb in enumerate(palette):
                button = Button(parent=self, model='quad', position=(0.13 + i * 0.045, y),
                                scale=(0.033, 0.033), color=color.rgb32(*rgb),
                                highlight_color=color.rgb32(*rgb).tint(0.15),
                                on_click=Func(self.choose, field, rgb))
                button.selection = Entity(parent=button, model='quad', z=0.01,
                                          scale=1.22, color=ACCENT, enabled=False)
                self.swatches[(field, rgb)] = button
            self.custom_buttons[field] = Button(
                parent=self, text='+', position=(0.62, y), scale=(0.044, 0.035),
                text_size=0.85, on_click=Func(self.open_color_editor, field))

        self._options('eye_shape', appearance.EYE_SHAPES, -0.205, 'appearance_eye_shape')
        self._options('hair_style', appearance.HAIR_STYLES, -0.285, 'appearance_hair_style')
        self.status = Text(parent=self, text='', position=(-0.12, -0.335, -0.1),
                           origin=(-0.5, 0), scale=0.7, color=color.salmon)
        Button(parent=self, text=loc.t('appearance_reset'), position=(-0.41, -0.39),
               scale=(0.31, 0.05), text_size=0.85, color=color.rgb32(55, 61, 75),
               on_click=self.reset)
        Button(parent=self, text=loc.t('cancel'), position=(0.10, -0.39),
               scale=(0.20, 0.05), text_size=0.85, color=color.rgb32(55, 61, 75),
               on_click=self.on_close)
        self.save_button = Button(parent=self, text=loc.t('appearance_save'), position=(0.45, -0.39),
                                  scale=(0.32, 0.05), text_size=0.85, color=ACCENT,
                                  on_click=self.save)
        self.refresh()

    def _options(self, field, choices, y, label):
        Text(parent=self, text=loc.t(label), position=(-0.12, y + 0.035, -0.1),
             origin=(-0.5, 0), scale=0.7, color=MUTED)
        width = 0.76 / len(choices)
        for i, value in enumerate(choices):
            self.option_buttons[(field, value)] = Button(
                parent=self, text=loc.t('appearance_' + value),
                position=(-0.12 + width / 2 + i * width, y), scale=(width - 0.015, 0.035),
                text_size=0.70, on_click=Func(self.choose, field, value))

    def choose(self, field, value):
        self.draft[field] = value
        self.preview.apply_appearance(self.draft)
        self.status.text = ''
        self.refresh()

    def refresh(self):
        for (field, rgb), button in self.swatches.items():
            button.selection.enabled = self.draft[field] == rgb
        for field, button in self.custom_buttons.items():
            rgb = self.draft[field]
            button.color = color.rgb32(*rgb)
            button.highlight_color = button.color.tint(0.12)
            button.text_color = color.black if sum(rgb) > 450 else color.white
        for (field, value), button in self.option_buttons.items():
            button.color = ACCENT if self.draft[field] == value else color.rgb32(55, 61, 75)
            button.highlight_color = button.color.tint(0.12)

    def rotate(self, degrees):
        self.preview.rotation_y += degrees

    def reset(self):
        self.draft = dict(appearance.DEFAULT_APPEARANCE)
        self.preview.apply_appearance(self.draft)
        self.status.text = ''
        self.refresh()

    def open_color_editor(self, field):
        self.close_color_editor()
        self.color_editor = Entity(parent=self, z=-20)
        Button(parent=self.color_editor, model='quad', scale=(4, 2), z=1,
               color=color.rgba32(0, 0, 0, 180), highlight_color=color.rgba32(0, 0, 0, 180),
               on_click=self.close_color_editor)
        Button(parent=self.color_editor, model='quad', scale=(0.76, 0.47), z=0.2,
               color=PANEL, highlight_color=PANEL, pressed_color=PANEL)
        Text(parent=self.color_editor, text=loc.t('custom_color', part=loc.t('appearance_' + field)),
             y=0.18, origin=(0, 0), scale=1.0)
        self.channel_sliders = []
        for index, label in enumerate(('channel_red', 'channel_green', 'channel_blue')):
            slider = ColorSlider(parent=self.color_editor, min=0, max=255,
                                 default=self.draft[field][index], step=1, dynamic=True,
                                 text=loc.t(label), position=(-0.20, 0.09 - index * 0.075), scale=0.85)
            self.channel_sliders.append(slider)
        self.hex_label = Text(parent=self.color_editor, x=-0.17, y=-0.17, origin=(0, 0), scale=0.85)

        def update_rgb():
            rgb = tuple(int(slider.value) for slider in self.channel_sliders)
            self.choose(field, rgb)
            self.hex_label.text = '#' + ''.join(f'{channel:02X}' for channel in rgb)
        for slider in self.channel_sliders:
            slider.on_value_changed = update_rgb
        update_rgb()
        Button(parent=self.color_editor, text=loc.t('close'), position=(0.15, -0.17),
               scale=(0.22, 0.045), color=ACCENT, on_click=self.close_color_editor)

    def close_color_editor(self):
        if self.color_editor is not None:
            for slider in self.channel_sliders:
                if slider.knob.dragging:
                    slider.knob.stop_dragging()
            destroy(self.color_editor)
        self.color_editor = None

    def on_destroy(self):
        self.close_color_editor()
        self.close_pixel_editor()

    def open_pixel_editor(self):
        self.close_color_editor()
        if self.pixel_editor is None:
            from ui.pixel_editor import PixelEditor
            self.pixel_editor = PixelEditor(self.draft, self.apply_pixels, self.close_pixel_editor)

    def apply_pixels(self, data):
        self.draft['pixel_skin'] = data
        self.preview.apply_appearance(self.draft)
        self.status.text = loc.t('pixel_applied')

    def close_pixel_editor(self):
        if self.pixel_editor is not None:
            destroy(self.pixel_editor)
        self.pixel_editor = None

    def save(self):
        if not appearance.save_appearance(self.draft):
            self.status.text = loc.t('appearance_save_failed')
            return
        import player.player_controller as pc
        if pc.view_rig is not None:
            pc.view_rig.avatar.apply_appearance(appearance.current_appearance)
        self.on_close()
