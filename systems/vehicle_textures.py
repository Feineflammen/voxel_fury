"""Nearest-sampled 16-pixel materials for vehicles in the world."""
from functools import lru_cache

from PIL import Image, ImageDraw

from blocks.pixel_art import TILE_SIZE, pixel_texture


_HULLS = {
    'car': 'coachwork', 'truck': 'cargo', 'bus': 'transit', 'tractor': 'work',
    'excavator': 'work', 'bulldozer': 'work', 'tank': 'armor', 'rover': 'space',
    'airplane': 'airframe', 'jet': 'airframe', 'helicopter': 'utility',
    'rocket': 'thermal', 'rockcrawler': 'buggy', 'dragster': 'racing', 'supercar': 'sport',
}


def _panels(draw, style):
    draw.rectangle((0, 0, 15, 15), fill='#c9c7c9')
    draw.rectangle((1, 1, 14, 14), fill='#eeeae8')
    draw.line((2, 2, 13, 2), fill='#ffffff')
    draw.line((2, 13, 13, 13), fill='#aeaeb4')
    if style == 'coachwork':
        draw.rectangle((2, 10, 13, 12), fill='#a0a2aa')
        draw.line((2, 10, 13, 10), fill='#f1f0eb')
        draw.line((1, 7, 14, 7), fill='#d4d1d1')
        draw.line((3, 5, 6, 5), fill='#fff8e9')
    elif style == 'cargo':
        for x in (3, 6, 9, 12):
            draw.line((x, 3, x, 12), fill='#a4a6ad')
            draw.line((x+1, 4, x+1, 12), fill='#fffdf8')
    elif style == 'transit':
        draw.rectangle((1, 8, 14, 11), fill='#9a9da6')
        draw.line((1, 8, 14, 8), fill='#f9f6ec')
        draw.line((1, 11, 14, 11), fill='#656a75')
    elif style == 'sport':
        for x in (5, 10):
            draw.rectangle((x, 1, x+1, 14), fill='#868c97')
        draw.line((7, 2, 7, 12), fill='#fffdf7')
    elif style == 'racing':
        for y in range(2, 14, 3):
            for x in (3+y%2*3, 9+y%2*3):
                draw.rectangle((x, y, x+2, y+2), fill='#84828b')
    elif style in ('work', 'utility', 'buggy'):
        draw.rectangle((2, 8, 13, 12), fill='#97999d')
        for x in (3, 6, 9, 12):
            draw.line((x, 8, x-1, 11), fill='#d9d7d1' if style == 'work' else '#655f62')
        if style == 'buggy':
            draw.line((3, 5, 7, 5, 10, 3), fill='#9c8274', width=2)
        elif style == 'utility':
            draw.line((2, 4, 13, 4), fill='#b4b6bb')
    elif style == 'armor':
        draw.polygon(((2, 2), (9, 2), (8, 6), (4, 8), (2, 6)), fill='#aeb0a4')
        draw.polygon(((10, 6), (13, 5), (13, 12), (8, 12), (7, 9)), fill='#b9b8a4')
        draw.line((1, 8, 7, 8, 10, 12, 14, 12), fill='#888a80')
    elif style in ('airframe', 'wing'):
        draw.line((4, 1, 4, 14), fill='#969ca5')
        draw.line((5, 1, 5, 14), fill='#fffdf6')
        draw.line((5, 7, 14, 7), fill='#b1b8c0')
        if style == 'wing':
            draw.rectangle((11, 2, 13, 12), fill='#8e96a1')
    elif style in ('space', 'thermal'):
        for y in (5, 10):
            draw.line((1, y, 14, y), fill='#a8aeb7')
            x = 5 if y == 5 else 10
            draw.line((x, y, x, y+4), fill='#9da4ae')
            draw.line((2, y+1, 13, y+1), fill='#fffdf5')
        if style == 'thermal':
            draw.line((1, 14, 14, 14), fill='#737b89')
    draw.point(((2, 3), (13, 3), (2, 12), (13, 12)), fill='#73767f')


def _components(draw, style):
    if style in ('tire', 'tracks', 'offroad'):
        draw.rectangle((0, 0, 15, 15), fill='#a4a1ac')
        for y in range(-4, 16, 4):
            points = ((0, y), (15, y)) if style == 'tracks' else ((0, y), (7, y+3), (15, y))
            draw.line(points, fill='#474753', width=2)
            draw.line(tuple((x, row+1) for x, row in points), fill='#c2bdc7')
        if style == 'tracks':
            draw.point(tuple((x, y) for x in (2, 13) for y in (2, 6, 10, 14)), fill='#dbd5d5')
        elif style == 'offroad':
            draw.line((7, 0, 7, 15), fill='#77737f')
    elif style == 'wood':
        draw.rectangle((0, 0, 15, 15), fill='#eee3d7')
        for y in (0, 4, 8, 12):
            draw.line((0, y, 15, y), fill='#9c8b87')
            draw.line((0, y+1, 15, y+1), fill='#fff5e3')
            draw.line(((y+3)%16, y, (y+3)%16, y+3), fill='#b7a39a')
            draw.line((8, y+2, 12, y+2), fill='#d4c3b8')
    elif style == 'glass':
        draw.rectangle((0, 0, 15, 15), fill='#596b7d')
        draw.rectangle((1, 1, 14, 14), fill='#a4bdcb')
        draw.polygon(((2, 2), (11, 2), (2, 11)), fill='#e6f4f3')
        draw.line((5, 12, 12, 5), fill='#c6dee5')
        draw.line((2, 13, 13, 13), fill='#7b91a4')
    elif style == 'lens':
        draw.rectangle((0, 0, 15, 15), fill='#aaa6a7')
        draw.rectangle((1, 1, 14, 14), fill='#e6e1d8')
        for x in (3, 6, 9, 12):
            draw.line((x, 3, x, 12), fill='#fffdf3')
    elif style == 'solar':
        draw.rectangle((0, 0, 15, 15), fill='#929dad')
        draw.rectangle((1, 1, 14, 14), fill='#40506b')
        for index in (4, 8, 12):
            draw.line((index, 1, index, 14), fill='#8d9cb2')
            draw.line((1, index, 14, index), fill='#8d9cb2')
    else:
        draw.rectangle((0, 0, 15, 15), fill='#8a8b94' if style == 'trim' else '#b6b9c3')
        draw.rectangle((1, 1, 14, 14), fill='#c3c4cc' if style == 'trim' else '#edeef0')
        draw.line((2, 2, 13, 2), fill='#f7f5ef')
        if style == 'hub':
            draw.ellipse((2, 2, 13, 13), outline='#8d909e', width=2)
            draw.rectangle((6, 6, 9, 9), fill='#a3a6b0')
        else:
            for y in (5, 8, 11):
                draw.line((3, y, 12, y), fill='#747783' if style == 'trim' else '#b8bbc4')


@lru_cache(maxsize=32)
def vehicle_material(style):
    image = Image.new('RGB', (TILE_SIZE, TILE_SIZE))
    draw = ImageDraw.Draw(image)
    if style in _HULLS.values() or style == 'wing':
        _panels(draw, style)
    else:
        _components(draw, style)
    return pixel_texture(image)


def hull_texture(kind):
    return vehicle_material(_HULLS[kind])
