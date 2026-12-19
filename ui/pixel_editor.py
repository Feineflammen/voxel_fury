"""Paint every face of a character skin with a live, articulated 3D preview."""
from PIL import Image
from ursina import Entity, Button, Text, Mesh, Func, camera, color, mouse, held_keys
from ursina.shaders import unlit_shader
from blocks.pixel_art import TILE_SIZE, pixel_texture
from player import pixel_skin
from player.avatar import CharacterAvatar
from ui import localization as loc


class PaintCanvas(Entity):
    def __init__(self, editor):
        super().__init__(parent=editor, model='quad', collider='box', x=-.17, z=-.2,
                         shader=unlit_shader, color=color.white)
        self.editor = editor
        self.last = None

    def coordinates(self):
        if not self.hovered or mouse.point is None:
            return None
        _, _, w, h = pixel_skin.rectangle(self.editor.part, self.editor.face)
        x = int((mouse.point.x+.5)*w)
        y = int((.5-mouse.point.y)*h)
        return (min(w-1, max(0, x)), min(h-1, max(0, y)))

    def input(self, key):
        if key in ('left mouse down', 'left mouse') and self.hovered:
            self.editor.doc.begin()
            self.last = None
            self.draw()
        elif key == 'left mouse up':
            self.editor.doc.finish()
            self.last = None
        elif key in ('right mouse down', 'right mouse') and self.hovered:
            point = self.coordinates()
            if point:
                self.editor.set_color(pixel_skin.read_pixel(self.editor.doc.data, self.editor.part, self.editor.face, *point))

    def draw(self):
        point = self.coordinates()
        if point is None:
            self.last = None
            return
        self.editor.doc.begin()
        before = self.editor.doc.data
        self.editor.doc.line(self.editor.part, self.editor.face, self.last or point, point, self.editor.rgb)
        self.last = point
        if self.editor.doc.data != before:
            self.editor.refresh_pixels()

    def update(self):
        if held_keys['left mouse'] and self.hovered:
            self.draw()


class PixelEditor(Entity):
    def __init__(self, draft, on_apply, on_close, **kwargs):
        super().__init__(parent=camera.ui, z=-12, **kwargs)
        self.draft = dict(draft)
        self.doc = pixel_skin.SkinDraft(draft.get('pixel_skin') or pixel_skin.template(draft))
        self.on_apply, self.on_close = on_apply, on_close
        self.part, self.face = 'head', 'front'
        self.rgb = (232, 119, 57)
        Button(parent=self, scale=(4, 2), z=.4, color=color.rgba32(6, 10, 18, 245))
        Entity(parent=self, model='quad', scale=(1.52, .94), z=.3, color=color.rgb32(30, 35, 46))
        Text(parent=self, text=loc.t('pixel_editor'), position=(-.69, .415), origin=(-.5, 0), scale=1.3)
        Text(parent=self, text=loc.t('pixel_hint'), position=(-.69, .36), origin=(-.5, 0), scale=.65)
        self.part_buttons, self.face_buttons = {}, {}
        for i, part in enumerate(pixel_skin.PARTS):
            self.part_buttons[part] = Button(parent=self, text=loc.t('skin_part.'+part),
                position=(-.60, .245-i*.068), scale=(.23, .05), text_size=.7, on_click=Func(self.select, part, None))
        for i, face in enumerate(pixel_skin.FACES):
            self.face_buttons[face] = Button(parent=self, text=loc.t('skin_face.'+face),
                position=(-.34+(i%3)*.16, .285-(i//3)*.052), scale=(.15, .042), text_size=.65,
                on_click=Func(self.select, None, face))
        self.canvas = PaintCanvas(self)
        self.grid = Entity(parent=self.canvas, z=-.015, shader=unlit_shader, color=color.rgba32(12, 15, 24, 130))
        self.size_label = Text(parent=self, origin=(0, 0), position=(-.18, -.30), scale=.65)
        Text(parent=self, text=loc.t('pixel_palette'), origin=(-.5, 0), position=(.18, .29), scale=.85)
        palette = ((255,255,255), (25,28,36), (110,115,126), (220,72,91), (232,119,57),
                   (224,183,63), (56,154,111), (64,119,198), (127,81,180), (207,114,168),
                   (250,221,194), (211,163,119), (131,84,55), (76,48,36), (67,44,32))
        for i, rgb in enumerate(palette):
            Button(parent=self, position=(.21+(i%5)*.087, .22-(i//5)*.055), scale=(.073, .043),
                   color=color.rgb32(*rgb), on_click=Func(self.set_color, rgb))
        from ui.wardrobe import ColorSlider
        self.sliders = []
        for i, channel in enumerate(('R', 'G', 'B')):
            slider = ColorSlider(parent=self, min=0, max=255, step=1, dynamic=True,
                                 default=self.rgb[i], text=channel, position=(.24, .015-i*.055), scale=.55)
            self.sliders.append(slider)
            slider.on_value_changed = self.read_color
        self.color_label = Text(parent=self, origin=(0, 0), position=(.46, -.15), scale=.75)
        root = Entity(parent=self, position=(.46, -.365, -3), scale=(.105, .105, 2.1))
        self.preview = CharacterAvatar(parent=root, skin=dict(self.draft, pixel_skin=self.doc.data), rotation_y=150)
        Button(parent=self, text=loc.t('turn_left'), position=(.24, -.25), scale=(.10, .04), text_size=.65,
               on_click=lambda: self.rotate(-35))
        Button(parent=self, text=loc.t('turn_right'), position=(.67, -.25), scale=(.10, .04), text_size=.65,
               on_click=lambda: self.rotate(35))
        self.undo_button = Button(parent=self, text=loc.t('pixel_undo'), position=(-.60, -.23),
                                 scale=(.23, .045), text_size=.72, on_click=self.undo)
        self.redo_button = Button(parent=self, text=loc.t('pixel_redo'), position=(-.60, -.285),
                                 scale=(.23, .045), text_size=.72, on_click=self.redo)
        Button(parent=self, text=loc.t('pixel_fill'), position=(-.18, -.35), scale=(.35, .045),
               text_size=.75, on_click=self.fill)
        Button(parent=self, text=loc.t('pixel_template'), position=(-.60, -.35), scale=(.23, .045),
               text_size=.7, on_click=self.reset_template)
        Button(parent=self, text=loc.t('cancel'), position=(-.19, -.415), scale=(.25, .05), on_click=self.on_close)
        Button(parent=self, text=loc.t('pixel_apply'), position=(.18, -.415), scale=(.42, .05), on_click=self.apply)
        self.select('head', 'front')
        self.read_color()

    def set_color(self, rgb):
        for slider, value in zip(self.sliders, rgb):
            slider.value = value
        self.read_color()

    def read_color(self):
        self.rgb = tuple(int(slider.value) for slider in self.sliders)
        if hasattr(self, 'color_label'):
            self.color_label.text = '#'+bytes(self.rgb).hex().upper()
            self.color_label.color = color.rgb32(*self.rgb)

    def select(self, part=None, face=None):
        self.doc.finish()
        self.canvas.last = None
        self.part, self.face = part or self.part, face or self.face
        _, _, w, h = pixel_skin.rectangle(self.part, self.face)
        self.canvas.scale = (w*.04, h*.04)
        self.canvas.y = -.045
        vertices = []
        for i in range(w+1):
            vertices.extend(((i/w-.5, -.5, 0), (i/w-.5, .5, 0)))
        for i in range(h+1):
            vertices.extend(((-.5, i/h-.5, 0), (.5, i/h-.5, 0)))
        self.grid.model = Mesh(vertices=vertices, triangles=[(i, i+1) for i in range(0, len(vertices), 2)],
                               mode='line', thickness=1)
        self.size_label.text = f'{w} × {h}  |  '+loc.t('skin_part.'+self.part)+' · '+loc.t('skin_face.'+self.face)
        for name, button in self.part_buttons.items():
            button.color = color.azure if name == self.part else color.dark_gray
        for name, button in self.face_buttons.items():
            button.color = color.azure if name == self.face else color.dark_gray
        self.refresh_pixels()

    def refresh_pixels(self):
        x, y, w, h = pixel_skin.rectangle(self.part, self.face)
        size = pixel_skin.SIZE
        source = Image.frombytes('RGB', (size, size), bytes.fromhex(self.doc.data))
        tile = Image.new('RGB', (TILE_SIZE, TILE_SIZE))
        tile.paste(source.crop((x, y, x+w, y+h)), (0, 0))
        self.canvas.texture = pixel_texture(tile)
        self.canvas.texture_scale = (w/TILE_SIZE, h/TILE_SIZE)
        self.canvas.texture_offset = (0, 1-h/TILE_SIZE)
        self.preview.apply_appearance(dict(self.draft, pixel_skin=self.doc.data))
        self.undo_button.disabled = not self.doc.undo_stack and self.doc._start is None
        self.redo_button.disabled = not self.doc.redo_stack

    def rotate(self, angle):
        self.preview.rotation_y += angle

    def fill(self):
        self.doc.fill(self.part, self.face, self.rgb)
        self.refresh_pixels()

    def undo(self):
        self.doc.undo()
        self.canvas.last = None
        self.refresh_pixels()

    def redo(self):
        self.doc.redo()
        self.canvas.last = None
        self.refresh_pixels()

    def reset_template(self):
        self.doc.begin()
        self.doc.data = pixel_skin.template(self.draft)
        self.doc.finish()
        self.refresh_pixels()

    def input(self, key):
        if held_keys['control'] or held_keys['left control'] or held_keys['right control']:
            if key == 'z':
                self.undo()
            elif key == 'y':
                self.redo()

    def apply(self):
        self.doc.finish()
        self.on_apply(self.doc.data)
        self.on_close()

    def on_destroy(self):
        for slider in self.sliders:
            if slider.knob.dragging:
                slider.knob.stop_dragging()
