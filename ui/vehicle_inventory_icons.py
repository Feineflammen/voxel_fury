"""Original 48-pixel vehicle art shown in the inventory."""
from PIL import Image, ImageDraw

PAINT = {'car': '#d64b42', 'truck': '#427bb7', 'bus': '#e4b73f',
         'tractor': '#499d54', 'rover': '#c9d6dd', 'tank': '#637b48',
         'excavator': '#e8ae32', 'bulldozer': '#d99a25',
         'airplane': '#e3e8ef', 'helicopter': '#53a49c', 'rocket': '#e7e7ec', 'rockcrawler': '#dca337',
         'jet': '#8498b0', 'dragster': '#e76725', 'supercar': '#3ab5ae'}


def inventory_vehicle_pixels(kind):
    image = Image.new('RGBA', (48, 48))
    d = ImageDraw.Draw(image)
    paint, edge, glass = PAINT[kind], '#20232e', '#71cced'
    def box(rect, fill):
        d.rectangle(rect, fill=fill, outline=edge, width=2)
    def wheel(x, y, size=8):
        box((x, y, x+size, y+size), '#272b36')
        d.rectangle((x+3, y+3, x+size-2, y+size-2), fill='#9a9ea9')
    if kind == 'dragster':
        box((5, 28, 44, 32), paint)
        box((8, 21, 21, 28), '#6b7382')
        box((20, 23, 28, 29), glass)
        box((4, 17, 15, 20), paint)
        d.line((10, 20, 10, 26), fill=edge, width=2)
        wheel(9, 28, 12)
        wheel(36, 31, 7)
    elif kind == 'supercar':
        d.polygon([(3, 30), (8, 25), (16, 23), (23, 17), (31, 17),
                   (38, 24), (45, 28), (45, 35), (4, 35)], fill=paint, outline=edge, width=2)
        d.polygon([(18, 24), (24, 19), (30, 19), (35, 24)], fill=glass)
        wheel(9, 30, 9)
        wheel(32, 30, 9)
    elif kind == 'rockcrawler':
        box((7, 25, 41, 31), paint)
        d.line((12, 25, 15, 10, 29, 10, 34, 25), fill=edge, width=3)
        box((17, 13, 27, 22), glass)
        box((29, 22, 39, 27), paint)
        wheel(3, 28, 13)
        wheel(31, 28, 13)
        d.rectangle((8, 32, 12, 36), fill=paint)
        d.rectangle((36, 32, 40, 36), fill=paint)
    elif kind == 'rocket':
        d.polygon([(24, 3), (31, 13), (31, 33), (37, 40), (28, 39),
                   (24, 45), (20, 39), (11, 40), (17, 33), (17, 13)], fill=edge)
        d.rectangle((19, 13, 29, 34), fill=paint)
        d.polygon([(24, 6), (29, 12), (19, 12)], fill='#dc554d')
        box((21, 16, 27, 23), glass)
        d.rectangle((19, 29, 29, 32), fill='#d34d47')
        d.polygon([(22, 36), (26, 36), (24, 43)], fill='#ffbd51')
    elif kind == 'jet':
        d.polygon([(24, 2), (28, 15), (44, 35), (29, 30), (30, 38),
                   (35, 43), (25, 40), (13, 43), (18, 36), (19, 30),
                   (4, 35), (20, 15)], fill=paint, outline=edge, width=2)
        box((22, 12, 26, 22), glass)
        d.polygon([(21, 40), (27, 40), (24, 47)], fill='#ff983a', outline=edge)
        d.line((24, 41, 24, 45), fill='#9ddeff', width=2)
    elif kind == 'airplane':
        d.polygon([(23, 3), (27, 9), (27, 20), (44, 28), (44, 33),
                   (27, 28), (27, 37), (34, 41), (34, 45), (24, 42),
                   (14, 45), (14, 41), (21, 37), (21, 28), (4, 33),
                   (4, 28), (21, 20), (21, 9)], fill=paint, outline=edge, width=2)
        box((22, 12, 26, 21), glass)
        d.rectangle((7, 28, 13, 30), fill='#d64b42')
        d.rectangle((35, 28, 41, 30), fill='#d64b42')
    elif kind == 'helicopter':
        box((8, 19, 32, 33), paint)
        box((10, 20, 20, 28), glass)
        box((31, 23, 43, 27), paint)
        d.line((41, 18, 41, 32), fill=edge, width=3)
        d.line((20, 12, 20, 19), fill=edge, width=3)
        box((3, 10, 38, 13), '#b8c0cd')
        d.line((12, 34, 12, 38, 33, 38), fill='#b8c0cd', width=3)
    elif kind in ('excavator', 'bulldozer', 'tank'):
        box((5, 30, 36, 40), '#30343e')
        for x in (9, 17, 25, 32):
            d.rectangle((x, 33, x+2, 37), fill='#9d9ba0')
        box((8, 23, 33, 30), paint)
        if kind == 'tank':
            box((15, 15, 29, 24), paint)
            box((27, 17, 45, 20), '#82976c')
        else:
            box((10, 12, 24, 24), paint)
            box((13, 15, 21, 21), glass)
            if kind == 'excavator':
                d.line((27, 23, 33, 9, 40, 20, 40, 30), fill=edge, width=6)
                d.line((27, 23, 33, 9, 40, 20, 40, 30), fill=paint, width=3)
                box((36, 28, 45, 33), '#ad7e25')
            else:
                box((38, 25, 44, 39), '#b7bac4')
                d.line((30, 31, 38, 33), fill=paint, width=3)
    else:
        if kind == 'bus':
            box((4, 12, 44, 34), paint)
            for x in (7, 15, 23, 31):
                box((x, 15, x+6, 23), glass)
            box((38, 15, 42, 31), glass)
        elif kind == 'truck':
            box((3, 14, 27, 32), '#868a9c')
            box((28, 20, 43, 33), paint)
            box((31, 21, 40, 27), glass)
        elif kind == 'tractor':
            box((10, 11, 24, 31), paint)
            box((13, 14, 21, 23), glass)
            box((25, 25, 41, 33), paint)
            box((33, 17, 36, 25), '#4b4f59')
        elif kind == 'rover':
            box((8, 24, 40, 33), paint)
            box((15, 15, 33, 25), glass)
            d.line((29, 15, 32, 7, 38, 7), fill='#8997a8', width=2)
            box((5, 18, 12, 23), '#4a79ae')
        else:
            box((5, 25, 43, 34), paint)
            d.polygon([(12, 25), (17, 15), (31, 15), (37, 25)], fill=paint, outline=edge, width=2)
            box((18, 18, 29, 24), glass)
        wheel(9, 31, 10 if kind == 'tractor' else 8)
        wheel(32, 32, 7)
        d.rectangle((40, 27, 43, 29), fill='#ffed9c')
    return image
