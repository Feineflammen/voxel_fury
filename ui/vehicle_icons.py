"""Vehicle item icons for held items and inventory slots."""
from functools import lru_cache

from PIL import Image, ImageDraw

from blocks.pixel_art import TILE_SIZE, pixel_texture

PAINT = {'car': '#d65448', 'truck': '#5185b4', 'bus': '#e5b748',
         'tractor': '#579d60', 'rover': '#c9d6dd', 'tank': '#68804c',
         'excavator': '#eab63d', 'bulldozer': '#dd9d33',
         'airplane': '#e4e9ef', 'helicopter': '#55a698', 'rocket': '#e7e7ec', 'rockcrawler': '#dca337',
         'jet': '#889db3', 'dragster': '#ee762f', 'supercar': '#3ab5ae'}


@lru_cache(maxsize=16)
def vehicle_pixels(kind):
    image = Image.new('RGBA', (TILE_SIZE, TILE_SIZE))
    draw = ImageDraw.Draw(image)
    paint, edge, glass = PAINT[kind], '#272a36', '#83cfe0'

    def hull(points):
        draw.polygon(points, fill=paint, outline=edge)

    def wheel(x, y, radius=2):
        draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=edge)
        draw.point((x, y), fill='#a4a1ad')

    if kind == 'rocket':
        hull(((7, 0), (10, 4), (10, 10), (13, 13), (9, 12), (7, 14), (5, 12), (2, 13), (5, 9), (5, 4)))
        draw.polygon(((7, 1), (9, 4), (6, 4)), fill='#d85152')
        draw.rectangle((7, 5, 8, 7), fill=glass)
        draw.line((6, 10, 9, 10), fill='#d85152')
        draw.point((7, 15), fill='#ffbe59')
    elif kind == 'jet':
        hull(((7, 0), (9, 4), (9, 6), (14, 11), (10, 10), (11, 14), (8, 13), (4, 14),
              (5, 10), (1, 11), (6, 6), (6, 4)))
        draw.line((7, 3, 7, 7), fill=glass, width=2)
        draw.line((7, 12, 7, 15), fill='#ef8c45')
        draw.point((7, 14), fill='#a6eafa')
    elif kind == 'airplane':
        hull(((7, 1), (9, 2), (9, 6), (15, 9), (15, 11), (9, 9), (9, 12),
              (11, 14), (7, 13), (4, 14), (6, 12), (6, 9), (0, 11), (0, 9), (6, 6), (6, 2)))
        draw.line((7, 3, 8, 3), fill=glass)
        draw.point(((2, 9), (13, 9)), fill='#da6456')
        draw.line((7, 6, 7, 11), fill='#aeb5c2')
    elif kind == 'helicopter':
        hull(((2, 7), (4, 6), (10, 6), (11, 8), (14, 7), (15, 8), (10, 10), (8, 11), (3, 11), (1, 9)))
        draw.line((7, 5, 7, 6), fill=edge)
        draw.line((1, 4, 12, 4), fill='#afbcc9')
        draw.line((14, 5, 14, 9), fill='#afbcc9')
        draw.rectangle((3, 7, 5, 8), fill=glass)
        draw.line((3, 12, 3, 13, 10, 13), fill='#a3a6b0')
        draw.point((8, 12), fill='#a3a6b0')
    elif kind in ('tank', 'bulldozer', 'excavator'):
        draw.rounded_rectangle((1, 10, 12, 14), radius=2, fill=edge)
        for x in (3, 6, 9):
            draw.point((x, 12), fill='#a4a1ad')
        draw.rectangle((2, 8, 11, 10), fill=paint, outline=edge)
        if kind == 'tank':
            hull(((4, 8), (5, 5), (9, 5), (10, 8)))
            draw.line((9, 6, 14, 6), fill=paint, width=2)
            draw.point((14, 6), fill='#a4ab79')
        else:
            hull(((3, 8), (3, 4), (8, 4), (9, 8)))
            draw.rectangle((4, 5, 6, 6), fill=glass)
            if kind == 'excavator':
                draw.line((8, 8, 10, 3, 13, 5, 13, 9), fill=edge, width=3)
                draw.line((8, 8, 10, 3, 13, 5, 13, 9), fill=paint)
                draw.rectangle((12, 8, 15, 10), fill='#ac773b', outline=edge)
            else:
                draw.line((10, 10, 13, 11), fill=paint, width=2)
                draw.line((14, 7, 14, 13, 12, 13), fill='#b7bec4', width=2)
    else:
        if kind == 'bus':
            hull(((1, 4), (13, 4), (14, 6), (14, 11), (1, 11)))
            for x in (2, 5, 8, 11):
                draw.rectangle((x, 5, x+1, 7 if x < 11 else 9), fill=glass)
        elif kind == 'truck':
            draw.rectangle((0, 4, 8, 10), fill='#989cac', outline=edge)
            draw.line((1, 5, 7, 5), fill='#c9d0d5')
            hull(((8, 11), (8, 6), (12, 6), (14, 8), (14, 11)))
            draw.line((10, 7, 12, 7), fill=glass)
        elif kind == 'tractor':
            hull(((1, 11), (2, 4), (7, 4), (8, 8), (12, 8), (14, 10), (14, 11)))
            draw.rectangle((4, 5, 6, 7), fill=glass)
            draw.line((11, 6, 11, 8), fill=edge)
        elif kind == 'rover':
            hull(((1, 10), (3, 8), (5, 8), (7, 5), (10, 5), (12, 8), (14, 9), (14, 11), (1, 11)))
            draw.line((8, 5, 10, 2, 13, 2), fill='#9daab9')
            draw.line((7, 7, 10, 7), fill=glass)
        elif kind == 'rockcrawler':
            hull(((1, 10), (4, 8), (5, 3), (10, 3), (11, 8), (14, 8), (15, 11), (1, 11)))
            draw.polygon(((6, 4), (9, 4), (10, 7), (5, 7)), fill=glass)
        elif kind == 'dragster':
            hull(((1, 10), (4, 7), (7, 7), (9, 9), (15, 9), (15, 11), (1, 11)))
            draw.line((1, 5, 5, 5), fill=paint, width=2)
            draw.line((3, 6, 3, 9), fill=edge)
            draw.line((6, 8, 7, 8), fill=glass)
        else:
            roof = 5 if kind == 'car' else 6
            hull(((1, 9), (4, 8), (6, roof), (10, roof), (12, 8), (14, 9), (14, 11), (1, 11)))
            draw.line((6, roof+1, 10, roof+1), fill=glass)
            draw.line((5, 9, 10, 9), fill='#f4bf92' if kind == 'car' else '#94e4d7')
        draw.point((13, 10), fill='#ffeb99')
        wheel(4, 12, 3 if kind in ('tractor', 'rockcrawler', 'dragster') else 2)
        wheel(12, 12, 1 if kind == 'dragster' else 2)
    return image


@lru_cache(maxsize=32)
def vehicle_texture(kind, *, inventory=False):
    if inventory:
        from ui.vehicle_inventory_icons import inventory_vehicle_pixels
        return pixel_texture(inventory_vehicle_pixels(kind))
    return pixel_texture(vehicle_pixels(kind))
