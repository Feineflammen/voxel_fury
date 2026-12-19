"""Native-resolution sprites and sampling shared by the game's artwork."""
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw
from ursina import Texture

from blocks.block_definitions import B, SUNFLOWER_STEM_ID, base_content

TILE_SIZE = 16
_ORIGINAL_SPRITES = {'doner': 'döner.png', 'grass_rod': 'angel.png'}


def pixel_texture(image):
    return Texture(image, filtering=None)


_FLOWERS = ('loewenzahn', 'rose', 'lavendel', 'sonnenblume',
            'sonnenblume_staengel', 'sonnenblume_oben', 'sunflower_icon')
_FLOWER_COLUMNS = 4
_FLOWER_ROWS = 2
_FLOWER_INDEX = {B(name): index for index, name in enumerate(_FLOWERS[:-1])}


def flower_uv(bid, inventory=False):
    bid = base_content(bid)
    if bid not in _FLOWER_INDEX:
        return (0., 0., 1., 1.)
    index = len(_FLOWERS)-1 if inventory and bid == B('sonnenblume') else _FLOWER_INDEX[bid]
    row, col = divmod(index, _FLOWER_COLUMNS)
    return (col/_FLOWER_COLUMNS, 1-(row+1)/_FLOWER_ROWS,
            (col+1)/_FLOWER_COLUMNS, 1-row/_FLOWER_ROWS)


def _flower(draw, name):
    stem, leaf, edge = '#355b35', '#538747', '#79a954'
    if name in ('sonnenblume', 'sonnenblume_staengel'):
        draw.rectangle((7, 0, 8, 15), fill=stem)
        draw.line((7, 0, 7, 15), fill=leaf)
        if B(name) == SUNFLOWER_STEM_ID:
            draw.polygon(((8, 11), (11, 6), (14, 6), (12, 10)), fill=leaf)
            draw.line((8, 11, 12, 8), fill=edge)
        else:
            draw.polygon(((7, 12), (4, 8), (1, 7), (2, 11)), fill=leaf)
            draw.line((2, 8, 6, 11), fill=edge)
        return

    draw.line((7, 15, 7, 5), fill=stem, width=2)
    draw.line((7, 15, 7, 6), fill=leaf)
    if name == 'lavendel':
        draw.line((3, 5, 6, 14), fill=stem)
        draw.line((12, 6, 8, 14), fill=stem)
        for x, y in ((7, 1), (6, 3), (8, 5), (7, 7), (3, 5), (4, 8), (12, 6), (11, 9)):
            draw.rectangle((x, y, x+1, y+1), fill='#8a60bf')
            draw.point((x, y), fill='#cf9de4')
        return

    if name != 'sonnenblume_oben':
        draw.polygon(((7, 12), (3, 8), (1, 8), (3, 11)), fill=leaf)
        draw.polygon(((8, 11), (11, 8), (14, 8), (12, 11)), fill=leaf)
        draw.line((11, 9, 13, 8), fill=edge)
    if name == 'rose':
        draw.polygon(((3, 3), (5, 1), (9, 1), (12, 3), (11, 6), (8, 8), (5, 7)), fill='#89354b')
        draw.polygon(((4, 3), (6, 2), (10, 2), (11, 4), (8, 6), (5, 5)), fill='#d8515b')
        draw.line((5, 3, 8, 3, 9, 4), fill='#f38b84')
        return

    draw.polygon(((5, 0), (10, 0), (13, 3), (13, 6), (10, 9), (5, 9), (2, 6), (2, 3)), fill='#dc9438')
    draw.polygon(((5, 1), (10, 1), (12, 3), (11, 6), (9, 8), (5, 7), (3, 5), (3, 3)), fill='#f9cb52')
    draw.line((4, 3, 6, 2, 9, 2), fill='#ffe787')
    draw.rectangle((6, 3, 9, 6), fill='#845237' if name != 'loewenzahn' else '#efae3f')
    draw.point((7, 4), fill='#bd8143' if name != 'loewenzahn' else '#fff0a0')


def sprite_image(name):
    if name in _ORIGINAL_SPRITES:
        path = Path(__file__).resolve().parents[1] / _ORIGINAL_SPRITES[name]
        with Image.open(path) as original:
            return original.convert('RGBA')
    if name == 'doner_bed_icon':
        return sprite_image('doner').resize((TILE_SIZE, TILE_SIZE), Image.Resampling.NEAREST)

    image = Image.new('RGBA', (TILE_SIZE, TILE_SIZE))
    draw = ImageDraw.Draw(image)
    if name in _FLOWERS:
        _flower(draw, name)
    elif name.startswith('sheep_'):
        wool, shadow, bright = '#ded8c4', '#b6afa4', '#f9f1d8'
        draw.rectangle((0, 0, 15, 15), fill=wool)
        if name == 'sheep_leg':
            draw.rectangle((0, 4, 15, 15), fill='#817666')
            draw.rectangle((0, 11, 15, 15), fill='#514c48')
            draw.line((3, 5, 3, 10), fill='#a3967f', width=2)
            draw.line((0, 11, 15, 11), fill='#666057')
        else:
            for y in range(0, 16, 4):
                for x in range(-2+(y//4 % 2)*2, 16, 4):
                    draw.line((x, y+2, x+2, y+2, x+2, y+1), fill=shadow)
                    draw.line((x, y, x+1, y), fill=bright)
            if name == 'sheep_head':
                draw.line((4, 3, 5, 2, 10, 2, 11, 3), fill=bright)
                draw.line((4, 12, 6, 13, 9, 13, 11, 12), fill=shadow)
            if name == 'sheep_face':
                draw.rectangle((2, 4, 13, 14), fill='#a88c72')
                draw.rectangle((3, 4, 12, 11), fill='#c1a68b')
                draw.rectangle((4, 11, 11, 14), fill='#d4b8a1')
                for x in (4, 10):
                    draw.rectangle((x, 6, x+1, 8), fill='#332b32')
                    draw.point((x, 6), fill='#f9f1d8')
                draw.rectangle((7, 11, 8, 12), fill='#765250')
    elif name == 'doner_spit':
        draw.line((7, 0, 7, 15), fill='#d5bac0', width=2)
        draw.polygon(((3, 2), (12, 2), (13, 5), (11, 11), (9, 13), (6, 13), (4, 10), (2, 5)), fill='#703b32')
        for y in (3, 5, 7, 9, 11):
            indent = max(0, (y-7)//2)
            draw.line((4+indent, y, 11-indent, y), fill='#cb744b')
            draw.point((5+indent, y), fill='#efaa62')
        draw.line((5, 15, 10, 15), fill='#68616a')
    elif name == 'explosion':
        draw.polygon(((7, 0), (9, 4), (13, 2), (12, 6), (15, 8), (12, 10), (13, 14),
                      (9, 12), (7, 15), (5, 12), (1, 14), (3, 9), (0, 7), (4, 6), (2, 2), (6, 4)), fill='#d34b35')
        draw.polygon(((7, 2), (9, 6), (12, 5), (11, 8), (13, 10), (9, 10), (7, 13),
                      (6, 10), (3, 10), (5, 7), (4, 4)), fill='#f49344')
        draw.polygon(((7, 5), (9, 7), (11, 8), (8, 10), (5, 9), (6, 7)), fill='#ffe39b')
    else:
        raise ValueError(f'Unknown pixel sprite: {name}')
    return image


@lru_cache(maxsize=12)
def sprite_texture(name):
    return pixel_texture(sprite_image(name))


def make_flower_atlas():
    atlas = Image.new('RGBA', (_FLOWER_COLUMNS*TILE_SIZE, _FLOWER_ROWS*TILE_SIZE))
    for index, name in enumerate(_FLOWERS):
        row, col = divmod(index, _FLOWER_COLUMNS)
        atlas.paste(sprite_image(name), (col*TILE_SIZE, row*TILE_SIZE))
    return pixel_texture(atlas)
