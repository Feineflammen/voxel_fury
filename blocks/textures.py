"""Small deterministic pixel textures generated in memory, without asset downloads."""
import random
import math
from functools import lru_cache

from PIL import Image, ImageOps
from blocks.block_definitions import (BLOCK_RGB, BLOCK_DEFS, CHAIR_ID, CHAIR_TURNS, NEW_BLOCK_STYLES,
                                      purple_rgb, base_content, SNOW_LAYER_IDS)
from blocks.pixel_art import TILE_SIZE, pixel_texture

_NATURAL_STYLES = {
    'grass': 'grass', 'dirt': 'soil', 'stone': 'rock', 'sand': 'sand', 'red_sand': 'sand',
    'wood': 'bark', 'spruce_log': 'bark', 'dark_log': 'bark', 'cherry_log': 'bark',
    'birch_log': 'birch', 'leaves': 'foliage', 'spruce_leaves': 'foliage',
    'birch_leaves': 'foliage', 'cherry_leaves': 'blossoms', 'dark_leaves': 'foliage',
    'cactus': 'cactus', 'snow': 'snow', 'doner_soil': 'bread', 'doner_rock': 'meat',
    'sandstone': 'sandstone', 'water': 'water', 'glass': 'glass',
    'chair': 'joinery', 'table': 'joinery',
    'gravel': 'gravel', 'lantern': 'lamp', 'sea_lantern': 'lamp',
}
_PALETTES = {'grass': (102, 147, 65), 'dirt': (119, 85, 59), 'stone': (130, 134, 132),
             'sand': (219, 202, 151), 'leaves': (63, 116, 51), 'wood': (116, 86, 55),
             'spruce_leaves': (46, 88, 66), 'birch_leaves': (105, 143, 59),
             'cherry_leaves': (221, 151, 176), 'dark_leaves': (48, 88, 45)}


def _hash(x, y, seed):
    n = (x*374761393 + y*668265263 + seed*1274126177) & 0x7fffffff
    n = ((n ^ (n >> 13))*1103515245) & 0x7fffffff
    return ((n ^ (n >> 16)) & 0x7fffffff) / 0x7fffffff


def _cloud(x, y, seed, cell=4):
    """Tileable broad clusters instead of unrelated high-contrast pixels."""
    gx, gy = x//cell, y//cell
    fx, fy = (x % cell)/cell, (y % cell)/cell
    fx, fy = fx*fx*(3-2*fx), fy*fy*(3-2*fy)
    count = TILE_SIZE//cell
    a, b = _hash(gx % count, gy % count, seed), _hash((gx+1) % count, gy % count, seed)
    c, d = _hash(gx % count, (gy+1) % count, seed), _hash((gx+1) % count, (gy+1) % count, seed)
    return a*(1-fx)*(1-fy) + b*fx*(1-fy) + c*(1-fx)*fy + d*fx*fy


def _stones(x, y, seed, cell):
    """Find the nearest pebbles with the same pattern across tile edges."""
    gx, gy = x//cell, y//cell
    count = TILE_SIZE//cell
    centres = []
    for cy in range(gy-1, gy+2):
        for cx in range(gx-1, gx+2):
            key = cx % count, cy % count
            dx = x-(cx+.22+.56*_hash(*key, seed))*cell
            dy = y-(cy+.22+.56*_hash(*key, seed+19))*cell
            centres.append((dx*dx+dy*dy, key, dx, dy))
    centres.sort()
    distance, key, dx, dy = centres[0]
    return centres[1][0]-distance, _hash(*key, seed+44)-.5, dx+dy


def _tone(rgb, shade):
    """Quantised, slightly warmer highlights and cool material shadows."""
    step = round(shade / 4) * 4
    offsets = (step*1.12, step, step*.8)
    return tuple(max(0, min(255, round(channel+offset))) for channel, offset in zip(rgb, offsets))


@lru_cache(maxsize=512)
def _pixels(bid, face='side'):
    name = BLOCK_DEFS[bid].name
    rgb = _PALETTES.get(name, BLOCK_RGB[bid])
    style = _NATURAL_STYLES.get(name, NEW_BLOCK_STYLES.get(bid, 'plain'))
    if style == 'grass' and face == 'bottom':
        return _pixels(6)
    if bid in SNOW_LAYER_IDS:
        style, rgb = 'snow', (236, 244, 247)
    pixel_seed = 630 if style == 'door' else bid
    rng = random.Random(bid)
    ore_seeds = [(rng.randrange(2, 14), rng.randrange(2, 14)) for _ in range(6)]
    rows = []
    for y in range(TILE_SIZE):
        row = []
        for x in range(TILE_SIZE):
            grain = _hash(x, y, pixel_seed)-.5
            cloud = _cloud(x, y, pixel_seed)-.5
            patch = _hash(x//2, y//2, pixel_seed+117)-.5
            base, shade = rgb, cloud*24 + patch*9 + grain*4
            if style == 'grass':
                if face == 'side' and y > 2+int(_hash(x//2, 0, bid)*5):
                    base = _pixels(6)[y][x]
                    shade = -14 if y == 3+int(_hash(x//2, 0, bid)*5) else 0
                else:
                    tuft = _hash(x//4, y//4, 381)
                    if tuft > .42 and (x % 4, y % 4) in ((1, 1), (2, 1), (2, 2)):
                        base = (124, 160, 69)
                    elif tuft < .35 and (x % 4, y % 4) in ((1, 2), (1, 3)):
                        base = (71, 122, 54)
                    shade += 7 if face == 'side' and y == 0 else 0
            elif style in ('rock', 'speckle', 'soil', 'sandstone'):
                shade = cloud*30 + patch*10 + grain*5
                if style == 'soil':
                    if _hash(x//3, y//3, 34) > .8 and (x+y) % 3 != 0:
                        base = (150, 112, 73)
                    elif _hash(x//2, y//2, 173) < .14:
                        base = (99, 73, 52)
                if style == 'rock' and (x+2*y+int(_cloud(x, y, 56, 8)*6)) % 16 == 0:
                    shade -= 13
                if style == 'sandstone':
                    layer = (y+int(_cloud(x, y, 17)*3)) % 8
                    shade += -17 if layer == 0 else 12 if layer in (1, 2) else 0
            elif style == 'sand':
                ripple = (y+int(_cloud(x, y, 91, 8)*5)) % 8
                shade = (10 if ripple == 1 else -10 if ripple == 0 else 0) + cloud*12 + grain*5
            elif style == 'snow':
                if cloud < -.08:
                    base = (218, 234, 243)
                shade = cloud*12 + (9 if grain > .44 else 0)
            elif style in ('bark', 'birch'):
                if face in ('top', 'bottom'):
                    base = (178, 145, 98) if style == 'bark' else (212, 192, 147)
                    radius = math.hypot(x-7.5, y-7.5)
                    ring = int(radius+_cloud(x, y, 81)*1.6) % 3
                    shade = (-27, 8, 1)[ring] + patch*6
                    if radius > 7.2:
                        base, shade = rgb, -12
                elif style == 'birch':
                    shade = -85 if y % 6 in (1, 2) and (x+(y//6)*7) % 16 < 5 else grain*6 + cloud*17
                else:
                    line = (x + int(_cloud(x, y, bid, 8)*4)) % 4
                    shade = (-24, 16, 5, -6)[line] + cloud*22 + patch*8
            elif style in ('foliage', 'blossoms'):
                local_y = y % 4
                local_x = (x+2*(y//4)) % 4
                shade = cloud*31 + patch*20
                if (local_x, local_y) in ((1, 0), (1, 1), (2, 1)):
                    shade += 17
                elif local_y == 3 or local_x == 3:
                    shade -= 16
                if style == 'blossoms' and _hash(x//3, y//3, bid) > .7:
                    base = (242, 208, 216)
            elif style == 'cactus':
                if face in ('top', 'bottom'):
                    radius = max(abs(x-7.5), abs(y-7.5))
                    base = (112, 154, 65) if radius < 5 else (57, 109, 51)
                    shade = cloud*14 + grain*5
                else:
                    base = (72, 123, 58)
                    shade = (12, 5, -5, -14, -5)[x % 5] + grain*6
                    if x % 5 == 2 and y % 6 in (1, 2):
                        base, shade = (213, 211, 158), -12 if y % 6 == 2 else 0
            elif style == 'bread':
                base = (193, 155, 91)
                shade = cloud*24 + grain*7
                if _hash(x//2, y//2, 211) > .88:
                    shade += 24 if x % 2 == 0 else -18
            elif style == 'meat':
                base = (141, 83, 51)
                shade = cloud*24 + grain*7
                if (y + int(_cloud(x, y, 15)*3)) % 7 == 0:
                    base = (180, 130, 81)
                elif _hash(x//2, y//2, 18) > .87:
                    shade -= 24
            elif style == 'ore':
                base = _PALETTES['stone']
                shade = cloud*25 + patch*8
                for a, b in ore_seeds:
                    dx, dy = x-a, y-b
                    if abs(dx)+abs(dy) <= 2 and dx <= 1:
                        base, shade = rgb, 29 if dx+dy < 0 else 5 if dx+dy == 0 else -23
                        break
            elif style == 'bricks':
                brick_x = (x+4*(y//4 % 2)) % TILE_SIZE
                shade = (_hash(brick_x//8, y//4, bid)-.5)*23 + grain*6
                if y % 4 == 0 or brick_x % 8 == 0:
                    base, shade = (91, 88, 82), grain*6
                else:
                    shade += 13 if y % 4 == 1 else -8 if brick_x % 8 == 7 else 0
            elif style in ('cobble', 'gravel'):
                gap, variation, light = _stones(x, y, bid, 8 if style == 'cobble' else 4)
                shade = variation*38 + grain*6
                shade += -27 if gap < 4 else max(-12, min(15, -light*3))
            elif style in ('planks', 'joinery'):
                if style == 'joinery' and face != 'side':
                    rim = min(x, y, 15-x, 15-y)
                    shade += (-28, 16, -12)[rim] if rim < 3 else 0
                    seam = x in (6, 11) and rim > 2
                else:
                    seam = y % 4 == 0 or (x+7*(y//4)) % 16 == 0
                shade += -22 if seam else 7 if y % 4 == 1 else 0
                grain_x = (x+2*(y//4)) % 16
                if y % 4 in (1, 3) and grain_x in (3, 4, 5, 10, 11, 12):
                    shade += 10 if y % 4 == 1 else -10
            elif style in ('marble', 'ice'):
                vein = (x+y+int(_cloud(x, y, 33)*5)) % 16
                shade += (-22, -11, 18)[vein] if vein < 3 else 0
            elif style == 'metal':
                shade += -25 if x in (0, 15) or y in (0, 15) else 22 if x == 1 or y == 1 else 0
                shade += 14 if (x+y) % 16 in (6, 7) else -7 if (x+y) % 16 == 8 else 0
            elif style == 'bookshelf':
                if y % 8 not in (0, 7):
                    base = ((164, 64, 53), (52, 101, 126), (79, 119, 64), (196, 151, 68))[(x//2+y//8) % 4]
                    shade += 18 if y % 8 in (2, 5) else -20 if x % 2 else 0
            elif style == 'crate':
                frame = x in (1, 2, 13, 14) or y in (1, 2, 13, 14)
                shade += 22 if frame or abs(x-y) == 1 else -19 if y % 4 == 0 or abs(x-y) == 2 else -7
                if x in (2, 13) and y in (2, 13):
                    base, shade = (85, 78, 70), 8
            elif style == 'checker':
                base = rgb if (x//4+y//4) % 2 else (42, 45, 53)
            elif style == 'glass':
                base = (164, 207, 220)
                shade = 26 if (x+y) % 16 in (5, 6) else -17 if x == 15 or y == 15 else 3
            elif style == 'water':
                base = (45, 114, 163)
                ripple = (y+int(_cloud(x, y, 61, 8)*5)) % 8
                shade = cloud*20 + (19 if ripple == 1 and x % 8 < 6 else -10 if ripple == 0 else 0)
            elif style == 'lava':
                gap, variation, light = _stones(x, y, 418, 8)
                base = (255, 198, 70) if gap < 5 else (247, 108, 25) if gap < 14 else (153, 43, 26)
                shade = variation*31 + grain*9 - light*2
            elif style == 'coral':
                shade = -48 if (x % 4, y % 4) in ((1, 1), (2, 2)) else cloud*25+grain*10
            elif style == 'kelp':
                shade = 20 if x % 4 == 1 else -14 + cloud*22
            elif style == 'rift':
                base = (206, 112, 255) if (x+y*2) % 11 < 2 else rgb
                shade = cloud*25
            elif style == 'door':
                # One design across both halves and all rotations. Thin edges
                # use plain end grain, instead of a compressed second handle.
                upper = bid >= 634
                shade = cloud*12 + grain*4 + (4 if x % 4 else -8)
                if face in ('top', 'bottom'):
                    shade += -8 if x % 5 == 0 else 0
                else:
                    rail = x in (0, 1, 14, 15) or (upper and y < 2) or (not upper and y > 13)
                    if rail:
                        shade += 15
                    elif x in (3, 12) or y in (3, 12):
                        shade -= 25
                    else:
                        shade -= 6
                    if not upper and 11 <= x <= 12 and 4 <= y <= 5:
                        base, shade = (218, 173, 64), 0
            elif style == 'solar':
                base = (151, 166, 181) if x in (0, 15) or y in (0, 15) else (27, 52, 108)
                shade = 28 if x % 4 == 0 or y % 4 == 0 else cloud*15+grain*3
                if face != 'top':
                    base, shade = (87, 99, 109), grain*6
            elif style == 'cable':
                base, shade = (65, 69, 74), grain*4
                if x in (1, 2, 13, 14):
                    base = (181, 115, 55)
            elif style == 'battery':
                base = (47, 67, 54) if x not in (0, 15) else (110, 120, 113)
                if 5 <= x <= 10 and 4 <= y <= 11:
                    base = (72, 177, 94)
                if (7 <= x <= 8 and 6 <= y <= 9) or (6 <= x <= 9 and 7 <= y <= 8):
                    base = (220, 229, 195)
            elif style in ('generator', 'heater'):
                base = (48, 52, 59) if x in (0, 15) or y in (0, 15) else rgb
                if 3 <= x <= 12 and 5 <= y <= 12:
                    base = (28, 30, 34) if y % 3 else (211, 103, 41)
            elif style == 'switch':
                base, shade = (159, 161, 153), grain*3
                if face in ('top', 'bottom'):
                    if (x in (2, 13) and y in (2, 13)):
                        base = (65, 69, 72)
                    elif 6 <= x <= 9 and 4 <= y <= 11:
                        base = (48, 51, 55)
                else:
                    base = (93, 98, 101)
                    if x in (0, 15) or y in (0, 15):
                        shade -= 12
            elif style in ('charger', 'meter'):
                if 3 <= x <= 12 and 3 <= y <= 10:
                    base = (15, 33, 32)
                    if y in (5, 8) and 5 <= x <= 10:
                        base = (91, 222, 135)
                if x in (0, 15) or y in (0, 15):
                    shade -= 22
            elif style == 'lamp':
                frame = x in (0, 1, 14, 15) or y in (0, 1, 14, 15)
                base = (75, 79, 91) if frame else rgb
                shade = (18 if x == 1 or y == 1 else -12) if frame else 28-4*max(abs(x-7), abs(y-7))
            row.append(_tone(base, shade))
        rows.append(tuple(row))
    return tuple(rows)


def face_image(bid, face='side'):
    if bid in CHAIR_TURNS:
        bid = CHAIR_ID
    image = Image.new('RGBA', (TILE_SIZE, TILE_SIZE))
    name = BLOCK_DEFS[bid].name
    pixels = []
    for y, row in enumerate(_pixels(bid, face)):
        for x, rgb in enumerate(row):
            alpha = 255
            if name == 'glass':
                alpha = 170 if x in (0, 15) or y in (0, 15) else 50 if (x+y) % 15 < 2 else 18
            elif name == 'water':
                alpha = 180
            elif name in ('kelp', 'seagrass'):
                alpha = 255 if abs(x-7.5-math.sin(y*.6)*2) < (3 if name == 'kelp' else 1.5+y*.12) else 0
            pixels.append((*rgb, alpha))
    image.putdata(pixels)
    return image


def make_grass_atlas():
    image = Image.new('RGBA', (3*TILE_SIZE, TILE_SIZE))
    for index, face in enumerate(('top', 'side', 'bottom')):
        image.paste(face_image(8, face), (index*TILE_SIZE, 0))
    return pixel_texture(image)


def make_world_atlas():
    """One padded material atlas; independent face UVs keep bark ends correct."""
    from blocks.block_definitions import PLANT_IDS, LIQUID_IDS, BED_IDS, BASE_CONTENT
    from PIL import ImageOps
    images, slots, layouts = [], {}, {}
    for bid, definition in BLOCK_DEFS.items():
        if bid in PLANT_IDS or bid in LIQUID_IDS or bid in BED_IDS:
            continue
        rectangles = []
        for face in ('top', 'bottom', 'side'):
            image = face_image(base_content(bid), face)
            if bid in BASE_CONTENT:
                tinted = ImageOps.colorize(ImageOps.grayscale(image), purple_rgb((0, 0, 0)), purple_rgb((255, 255, 255))).convert('RGBA')
                tinted.putalpha(image.getchannel('A'))
                image = tinted
            key = image.tobytes()
            if key not in slots:
                slots[key] = len(images)
                images.append(image)
            rectangles.append(slots[key])
        layouts[bid] = rectangles
    size = 512
    columns = size//18
    assert len(images) <= columns*columns
    atlas = Image.new('RGBA', (size, size))
    rects = []
    for index, tile in enumerate(images):
        x, y = (index % columns)*18, (index//columns)*18
        atlas.paste(tile.resize((18, 18), Image.Resampling.NEAREST), (x, y))
        atlas.paste(tile, (x+1, y+1))
        rects.append(((x+1)/size, 1-(y+17)/size, (x+17)/size, 1-(y+1)/size))
    return pixel_texture(atlas), {bid: tuple(rects[slot] for slot in layout) for bid, layout in layouts.items()}


def make_block_texture(bid):
    return pixel_texture(face_image(bid))


def make_purple_texture(texture):
    """Retain atlas layout, pixel details and alpha for every native block."""
    source = (texture._cached_image or Image.open(texture.path)).convert('RGBA')
    image = ImageOps.colorize(ImageOps.grayscale(source), purple_rgb((0, 0, 0)),
                             purple_rgb((255, 255, 255))).convert('RGBA')
    image.putalpha(source.getchannel('A'))
    return pixel_texture(image)
