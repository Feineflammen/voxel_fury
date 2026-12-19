"""Pixel equipment icons shared by the inventory and held items."""
from functools import lru_cache
from PIL import Image, ImageDraw
from blocks.block_definitions import ITEM_PARACHUTE_ID, ITEM_SPACE_SUIT_ID
from blocks.pixel_art import TILE_SIZE, pixel_texture


@lru_cache(maxsize=3)
def equipment_texture(iid):
    image = Image.new('RGBA', (TILE_SIZE, TILE_SIZE))
    d = ImageDraw.Draw(image)
    edge = '#2c3748'
    if iid == ITEM_PARACHUTE_ID:
        d.polygon(((0, 7), (2, 4), (5, 2), (10, 2), (13, 4), (15, 7)), fill='#e9aa45', outline=edge)
        d.line((3, 5, 5, 3, 9, 3, 11, 5), fill='#ffe3a0')
        d.line((5, 4, 4, 7), fill='#fcf1d7')
        d.line((9, 4, 10, 7), fill='#fcf1d7')
        for x in (1, 5, 10, 14):
            d.line((x, 8, 7, 12), fill='#c4b8aa')
        d.rectangle((6, 12, 9, 15), fill='#b97c42', outline=edge)
    elif iid == ITEM_SPACE_SUIT_ID:
        suit = '#e3eaf0'
        d.polygon(((5, 4), (10, 4), (13, 7), (13, 11), (11, 11), (11, 15), (8, 15), (7, 12),
                   (6, 15), (3, 15), (3, 11), (1, 11), (1, 7)), fill=suit, outline=edge)
        d.rounded_rectangle((4, 0, 11, 6), radius=2, fill=suit, outline=edge)
        d.rectangle((5, 2, 10, 4), fill='#3c657e')
        d.line((6, 2, 8, 2), fill='#a4e4ef')
        d.rectangle((6, 8, 9, 9), fill='#5091a1')
        d.point(((4, 12), (10, 12)), fill='#e48a58')
    else:
        d.polygon(((5, 1), (10, 1), (10, 5), (15, 11), (10, 9), (10, 15), (7, 12), (5, 15),
                   (5, 9), (0, 11), (5, 5)), fill='#398ebd', outline=edge)
        d.line((6, 5, 2, 9), fill='#72bad8')
        d.line((9, 5, 13, 9), fill='#72bad8')
        d.rectangle((6, 2, 9, 4), fill='#9ddde1')
        d.line((7, 6, 7, 10), fill='#f0bd62')
    return pixel_texture(image)
