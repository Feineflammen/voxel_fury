"""Shared, cached pixel materials for vehicles and interface panels."""
from functools import lru_cache
from PIL import Image
from blocks.pixel_art import TILE_SIZE, pixel_texture


@lru_cache(maxsize=8)
def material(style):
    image = Image.new('RGB', (TILE_SIZE, TILE_SIZE))
    for y in range(TILE_SIZE):
        for x in range(TILE_SIZE):
            grain = ((x*17+y*31) % 5)-2
            edge = min(x, y, 15-x, 15-y)
            if style == 'metal':
                value = (167, 224)[edge] if edge < 2 else 247 if y % 5 == 2 else 233+grain
                if x in (2, 13) and y in (2, 13):
                    value = 122
            elif style == 'glass':
                value = 139 if edge == 0 else 244 if x+y in (6, 7, 15) else 190+grain
            elif style == 'rubber':
                tread = (y+abs(7-x)//2) % 4
                value = (165, 205, 241, 227)[tread] + grain
            elif style == 'fabric':
                weave = (x+y//2) % 4
                value = (218, 237, 250, 240)[weave] + grain
            elif style == 'crust':
                crumb = (x//2*13+y//2*19) % 11
                value = 211 if crumb < 2 else 248 if crumb > 8 else 231+grain
            else:
                value = (156, 250, 212)[edge] if edge < 3 else 231+grain
            image.putpixel((x, y), (value, value, value))
    return pixel_texture(image)


def skin(root):
    from ursina import Button, color
    for entity in root.children:
        if isinstance(entity, Button) and entity.text:
            entity.texture = material('panel')
            entity.color = color.rgb32(67, 66, 79)
            entity.highlight_color = color.rgb32(108, 107, 121)
            entity.text_entity.z = -.1
        skin(entity)
