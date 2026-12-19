"""Opaque 64×64 skin atlas, six independently paintable sides of every limb."""
import re
from blocks.pixel_art import TILE_SIZE

SIZE = 64
PARTS = ('head', 'body', 'right_arm', 'left_arm', 'right_leg', 'left_leg')
FACES = ('front', 'back', 'left', 'right', 'top', 'bottom')
_RENDER_COLUMNS = 8
_RENDER_SIZE = _RENDER_COLUMNS*TILE_SIZE
# Standard base-layer cube nets: origin, width, height, depth in pixels.
NETS = {'head': (0, 0, 8, 8, 8), 'body': (16, 16, 8, 12, 4),
        'right_arm': (40, 16, 4, 12, 4), 'left_arm': (32, 48, 4, 12, 4),
        'right_leg': (0, 16, 4, 12, 4), 'left_leg': (16, 48, 4, 12, 4)}


def valid(data):
    return isinstance(data, str) and len(data) == SIZE*SIZE*6 and re.fullmatch('[0-9a-fA-F]+', data) is not None


def rectangle(part, face):
    x, y, w, h, d = NETS[part]
    return {'front': (x+d, y+d, w, h), 'back': (x+2*d+w, y+d, w, h),
            'right': (x, y+d, d, h), 'left': (x+d+w, y+d, d, h),
            'top': (x+d, y, w, d), 'bottom': (x+d+w, y, w, d)}[face]


def read_pixel(data, part, face, x, y):
    ox, oy, w, h = rectangle(part, face)
    if not (0 <= x < w and 0 <= y < h):
        raise ValueError('Pixel outside face')
    offset = ((oy+y)*SIZE+ox+x)*6
    return tuple(bytes.fromhex(data[offset:offset+6]))


def paint(data, part, face, x, y, rgb):
    ox, oy, w, h = rectangle(part, face)
    if not valid(data) or not (0 <= x < w and 0 <= y < h):
        raise ValueError('Invalid skin/pixel')
    if len(rgb) != 3 or any(type(n) is not int or not 0 <= n <= 255 for n in rgb):
        raise ValueError('Invalid RGB')
    offset = ((oy+y)*SIZE+ox+x)*6
    return data[:offset]+bytes(rgb).hex()+data[offset+6:]


def template(skin):
    pixels = bytearray(bytes((35, 39, 49))*SIZE*SIZE)
    for part in PARTS:
        field = 'skin' if part == 'head' else 'shirt' if part == 'body' or 'arm' in part else 'pants'
        for face in FACES:
            ox, oy, w, h = rectangle(part, face)
            for y in range(h):
                for x in range(w):
                    rgb = skin[field]
                    if part == 'head':
                        if face in ('top', 'back') or face in ('left', 'right') and y < 3 or face == 'front' and y < 2:
                            rgb = skin['hair']
                        elif face == 'front' and y == 4 and x in (2, 5):
                            rgb = skin['eyes']
                        elif face == 'front' and y == 6 and x in (3, 4):
                            rgb = (115, 63, 50)
                    elif 'arm' in part and face not in ('top',) and y >= h-4:
                        rgb = skin['skin']
                    elif 'leg' in part and (face == 'bottom' or y >= h-2):
                        rgb = skin['shoes']
                    side = face in ('back', 'left', 'right', 'bottom')
                    offset_light = 1.04 if y == 0 else .92 if y == h-1 else 1.0
                    if field in ('shirt', 'pants') and y in (h//3, 2*h//3):
                        offset_light *= 1.06 if (x+y) % 4 < 2 else .98
                    shade = offset_light * (.91 if side else 1.)
                    offset = ((oy+y)*SIZE+ox+x)*3
                    pixels[offset:offset+3] = bytes(min(255, round(c*shade)) for c in rgb)
    return pixels.hex()


class SkinDraft:
    """Undo a whole brush stroke, including drag interpolation, as one action."""
    def __init__(self, data):
        if not valid(data):
            raise ValueError('Invalid skin')
        self.data = data.lower()
        self.undo_stack, self.redo_stack = [], []
        self._start = None

    def begin(self):
        if self._start is None:
            self._start = self.data

    def finish(self):
        if self._start is not None and self._start != self.data:
            self.undo_stack.append(self._start)
            self.undo_stack[:] = self.undo_stack[-60:]
            self.redo_stack.clear()
        self._start = None

    def undo(self):
        self.finish()
        if self.undo_stack:
            self.redo_stack.append(self.data)
            self.data = self.undo_stack.pop()

    def redo(self):
        self.finish()
        if self.redo_stack:
            self.undo_stack.append(self.data)
            self.data = self.redo_stack.pop()

    def line(self, part, face, start, end, rgb):
        dx, dy = end[0]-start[0], end[1]-start[1]
        count = max(abs(dx), abs(dy), 1)
        for i in range(count+1):
            self.data = paint(self.data, part, face, round(start[0]+dx*i/count), round(start[1]+dy*i/count), rgb)

    def fill(self, part, face, rgb):
        self.begin()
        _, _, w, h = rectangle(part, face)
        for y in range(h):
            for x in range(w):
                self.data = paint(self.data, part, face, x, y, rgb)
        self.finish()


def _render_rectangle(part, face):
    index = PARTS.index(part)*len(FACES) + FACES.index(face)
    row, col = divmod(index, _RENDER_COLUMNS)
    _, _, w, h = rectangle(part, face)
    return col*TILE_SIZE+(TILE_SIZE-w)//2, row*TILE_SIZE+(TILE_SIZE-h)//2, w, h


def texture(data):
    from PIL import Image
    from blocks.pixel_art import pixel_texture
    source = Image.frombytes('RGB', (SIZE, SIZE), bytes.fromhex(data))
    atlas = Image.new('RGB', (_RENDER_SIZE, _RENDER_SIZE))
    # Keep painted pixels verbatim while positioning each face in a 16-pixel slot.
    for part in PARTS:
        for face in FACES:
            x, y, w, h = rectangle(part, face)
            u, v, _, _ = _render_rectangle(part, face)
            atlas.paste(source.crop((x, y, x+w, y+h)), (u, v))
    return pixel_texture(atlas)


def cube_mesh(part):
    from ursina import Mesh
    # Each face's lower-left, lower-right, upper-right, upper-left corners.
    corners = {
        'front': ((-.5, -.5, .5), (.5, -.5, .5), (.5, .5, .5), (-.5, .5, .5)),
        'back': ((.5, -.5, -.5), (-.5, -.5, -.5), (-.5, .5, -.5), (.5, .5, -.5)),
        'left': ((.5, -.5, .5), (.5, -.5, -.5), (.5, .5, -.5), (.5, .5, .5)),
        'right': ((-.5, -.5, -.5), (-.5, -.5, .5), (-.5, .5, .5), (-.5, .5, -.5)),
        'top': ((-.5, .5, .5), (.5, .5, .5), (.5, .5, -.5), (-.5, .5, -.5)),
        'bottom': ((-.5, -.5, -.5), (.5, -.5, -.5), (.5, -.5, .5), (-.5, -.5, .5)),
    }
    vertices, triangles, uvs = [], [], []
    for face in FACES:
        x, y, w, h = _render_rectangle(part, face)
        i = len(vertices)
        vertices.extend(corners[face])
        triangles.extend(((i, i+1, i+2), (i, i+2, i+3)))
        u0, v0, u1, v1 = x/_RENDER_SIZE, 1-(y+h)/_RENDER_SIZE, (x+w)/_RENDER_SIZE, 1-y/_RENDER_SIZE
        uvs.extend(((u0, v0), (u1, v0), (u1, v1), (u0, v1)))
    return Mesh(vertices=vertices, triangles=triangles, uvs=uvs, static=True)
