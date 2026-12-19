# =============================================================================
# Block Definition System & Settings
# =============================================================================
WORLDS_DIR = "worlds"
GAME_TITLE = "VOXEL FURY"
MAX_WORLDS = 5

RESPAWN_Y = 130
FALL_RESET_Y = -30
PLACE_DIST = 40
SHEEP_PICK_DIST = 30

WALK_SPEED = 5
SPRINT_SPEED = 9
SNEAK_SPEED = 2
SWIM_SPEED = 4
SWIM_UP_SPEED = 4
SWIM_SINK_SPEED = 0.55

WATER_MAX_SPREAD = 7
ITEM_GRASS_ROD_ID = 100

WORLD_HALF = 16384
WORLD_HEIGHT_RAISE = 30
TERRAIN_HEIGHT_INCREASE = 40 + WORLD_HEIGHT_RAISE
WORLD_MIN_Y = 0
WATER_LEVEL = 2 + TERRAIN_HEIGHT_INCREASE
TERRAIN_BASE = TERRAIN_HEIGHT_INCREASE
TERRAIN_AMP  = 8
DIRT_DEPTH   = 3

CHUNK_SIZE = 16
RENDER_DIST = 3

DIRS = ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1))

class BlockDef:
    __slots__ = ('id', 'name', 'solid', 'transparent', 'has_collider', 'rgb')
    def __init__(self, bid, name, solid=True, transparent=False, has_collider=True, rgb=(128,128,128)):
        self.id = bid
        self.name = name
        self.solid = solid
        self.transparent = transparent
        self.has_collider = has_collider
        self.rgb = rgb

BLOCK_DEFS = {}
BLOCK_BY_NAME = {}

def _reg(bid, name, **kw):
    bd = BlockDef(bid, name, **kw)
    BLOCK_DEFS[bid] = bd
    BLOCK_BY_NAME[name] = bd

_reg(1,  'green',   rgb=(90, 180, 120))
_reg(2,  'blue',    rgb=(120, 140, 210))
_reg(3,  'red',     rgb=(210, 140, 120))
_reg(4,  'yellow',  rgb=(180, 170, 90))
_reg(5,  'purple',  rgb=(170, 90, 190))
_reg(6,  'dirt',    rgb=(120, 90, 60))
_reg(7,  'wood',    rgb=(130, 95, 55))
_reg(8,  'grass',   rgb=(85, 170, 95))
_reg(9,  'stone',   rgb=(135, 135, 145))
_reg(10, 'glass',   transparent=True, rgb=(180, 220, 255))
_reg(11, 'water',   solid=False, transparent=True, has_collider=False, rgb=(30, 120, 220))
_reg(12, 'leaves',  transparent=True, has_collider=True, rgb=(50, 160, 50))
_reg(13, 'sand',    rgb=(210, 200, 140))
_reg(14, 'loewenzahn', solid=False, transparent=True, has_collider=True, rgb=(245, 210, 35))
_reg(15, 'rose', solid=False, transparent=True, has_collider=True, rgb=(210, 35, 35))
_reg(16, 'lavendel', solid=False, transparent=True, has_collider=True, rgb=(135, 80, 190))
_reg(17, 'sonnenblume', solid=False, transparent=True, has_collider=True, rgb=(245, 190, 30))
_reg(18, 'sonnenblume_oben', solid=False, transparent=True, has_collider=True, rgb=(245, 190, 30))
_reg(19, 'doener_drehspiess', solid=False, transparent=True, has_collider=True, rgb=(175, 90, 35))
_reg(20, 'sonnenblume_staengel', solid=False, transparent=True, has_collider=True, rgb=(90, 145, 45))

# Append-only IDs keep existing worlds compatible. Styles also drive the pixel textures.
NEW_BLOCK_STYLES = {}
for _bid, (_name, _rgb, _style) in enumerate((
    ('cobblestone', (112, 117, 123), 'cobble'),
    ('bricks', (168, 73, 53), 'bricks'),
    ('stone_bricks', (123, 128, 135), 'bricks'),
    ('mossy_stone', (89, 118, 76), 'cobble'),
    ('granite', (157, 106, 90), 'speckle'),
    ('diorite', (205, 203, 195), 'speckle'),
    ('andesite', (110, 114, 117), 'speckle'),
    ('obsidian', (36, 23, 55), 'cobble'),
    ('marble', (225, 226, 220), 'marble'),
    ('sandstone', (213, 190, 132), 'bricks'),
    ('red_sand', (188, 100, 49), 'speckle'),
    ('gravel', (133, 126, 122), 'speckle'),
    ('clay', (148, 158, 177), 'plain'),
    ('snow', (239, 247, 250), 'plain'),
    ('ice', (137, 205, 236), 'ice'),
    ('oak_planks', (177, 135, 77), 'planks'),
    ('spruce_planks', (110, 77, 44), 'planks'),
    ('birch_planks', (219, 201, 148), 'planks'),
    ('dark_planks', (67, 44, 32), 'planks'),
    ('birch_log', (218, 215, 201), 'birch'),
    ('coal_ore', (45, 43, 42), 'ore'),
    ('iron_ore', (201, 161, 133), 'ore'),
    ('copper_ore', (202, 115, 65), 'ore'),
    ('gold_ore', (247, 204, 54), 'ore'),
    ('diamond_ore', (64, 226, 225), 'ore'),
    ('emerald_ore', (54, 210, 113), 'ore'),
    ('coal_block', (37, 38, 40), 'metal'),
    ('iron_block', (210, 218, 221), 'metal'),
    ('copper_block', (192, 105, 64), 'metal'),
    ('gold_block', (241, 193, 44), 'metal'),
    ('diamond_block', (55, 213, 219), 'metal'),
    ('emerald_block', (35, 184, 95), 'metal'),
    ('bookshelf', (143, 102, 58), 'bookshelf'),
    ('crate', (158, 111, 56), 'crate'),
    ('checker', (225, 225, 226), 'checker'),
    ('white_concrete', (224, 226, 226), 'plain'),
    ('black_concrete', (37, 39, 46), 'plain'),
    ('orange_concrete', (230, 117, 35), 'plain'),
    ('cyan_concrete', (32, 158, 174), 'plain'),
    ('pink_concrete', (228, 136, 174), 'plain'),
), start=21):
    _reg(_bid, _name, rgb=_rgb, transparent=_style == 'ice')
    NEW_BLOCK_STYLES[_bid] = _style

ITEM_WATER_BUCKET_ID = 101
ITEM_BUCKET_ID = 102
ITEM_SHEEP_EGG_ID = 103
ITEM_DONER_ID = 104
ITEM_PICKAXE_ID = 105
ITEM_TREE_WAND_ID = 106
ITEM_STICK_ID = 107
ITEM_FIBER_ID = 108
ITEM_COAL_ID = 109
ITEM_IRON_ID = 110
ITEM_COPPER_ID = 111
ITEM_GOLD_ID = 112
ITEM_DIAMOND_ID = 113
ITEM_EMERALD_ID = 114
ITEM_CLAY_ID = 115
ITEM_FLOUR_ID = 116
ITEM_BREAD_ID = 117
ITEM_MEAT_ID = 118
ITEM_LEATHER_ID = 119
ITEM_PAPER_ID = 120
ITEM_RED_DYE_ID = 121
ITEM_BLUE_DYE_ID = 122
ITEM_YELLOW_DYE_ID = 123
ITEM_ICE_SHARD_ID = 124
ITEM_SEEDS_ID = 125
ITEM_CRYSTAL_ID = 126

MATERIAL_ITEMS = {
    107: ('stick', (154, 105, 59), 'stick'),
    108: ('fiber', (143, 180, 83), 'fiber'),
    109: ('coal', (47, 48, 56), 'gem'),
    110: ('iron_ingot', (203, 215, 223), 'ingot'),
    111: ('copper_ingot', (206, 123, 77), 'ingot'),
    112: ('gold_ingot', (250, 203, 64), 'ingot'),
    113: ('diamond', (67, 228, 233), 'gem'),
    114: ('emerald', (63, 212, 126), 'gem'),
    115: ('clay_ball', (161, 166, 187), 'round'),
    116: ('flour', (238, 224, 173), 'sack'),
    117: ('flatbread', (220, 164, 86), 'bread'),
    118: ('raw_meat', (189, 79, 76), 'round'),
    119: ('leather', (158, 96, 57), 'sheet'),
    120: ('paper', (242, 236, 217), 'sheet'),
    121: ('red_dye', (220, 68, 79), 'round'),
    122: ('blue_dye', (72, 134, 226), 'round'),
    123: ('yellow_dye', (244, 205, 65), 'round'),
    124: ('ice_shard', (159, 222, 243), 'gem'),
    125: ('seeds', (157, 184, 76), 'seeds'),
    126: ('meme_crystal', (193, 116, 240), 'gem'),
}

def purple_rgb(rgb):
    brightness = sum(rgb) / 3
    return (int(45 + brightness * 0.56), int(15 + brightness * 0.24),
            int(75 + brightness * 0.65))


# Separate IDs make dimensional resources real inventory materials.
PURPLE_BLOCKS = {}
for _index, (_base, _definition) in enumerate(tuple(BLOCK_DEFS.items()), 200):
    PURPLE_BLOCKS[_base] = _index
    _reg(_index, 'purple_' + _definition.name, solid=_definition.solid,
         transparent=_definition.transparent, has_collider=_definition.has_collider,
         rgb=purple_rgb(_definition.rgb))
PURPLE_ITEMS = {}
for _index, (_base, (_name, _rgb, _style)) in enumerate(tuple(MATERIAL_ITEMS.items()), 400):
    PURPLE_ITEMS[_base] = _index
    MATERIAL_ITEMS[_index] = ('purple_' + _name, purple_rgb(_rgb), _style)
ITEM_PURPLE_DONER_ID = 128
DONER_ITEM_IDS = (ITEM_DONER_ID, ITEM_PURPLE_DONER_ID)
PURPLE_ITEMS[ITEM_DONER_ID] = ITEM_PURPLE_DONER_ID
# New content uses explicit IDs so existing dimensional IDs stay stable.
ITEM_WOOD_PICKAXE_ID = 129
ITEM_STONE_PICKAXE_ID = 130
ITEM_COPPER_PICKAXE_ID = 131
ITEM_IRON_PICKAXE_ID = 132
ITEM_GOLD_PICKAXE_ID = 133
ITEM_EMERALD_PICKAXE_ID = 134
ITEM_ROTTEN_DONER_ID = 135
ITEM_EXPLOSIVE_DONER_ID = 136
SPECIAL_DONER_IDS = (ITEM_ROTTEN_DONER_ID, ITEM_EXPLOSIVE_DONER_ID)
DONER_ITEM_IDS += SPECIAL_DONER_IDS
PICKAXE_MATERIALS = ('wood', 'stone', 'copper', 'iron', 'gold', 'diamond', 'emerald')
PICKAXE_IDS = (129, 130, 131, 132, 133, ITEM_PICKAXE_ID, 134)
PICKAXE_COLORS = ((153, 105, 59), (130, 135, 145), (206, 123, 77),
                  (203, 215, 223), (250, 203, 64), (67, 228, 233), (63, 212, 126))
for _index, _iid in enumerate(PICKAXE_IDS, 430):
    PURPLE_ITEMS[_iid] = _index
DONER_BED_ID, DONER_BED_HEAD_ID = 61, 62
_reg(DONER_BED_ID, 'doner_bed', solid=False, transparent=True, rgb=(220, 164, 86))
_reg(DONER_BED_HEAD_ID, 'doner_bed_head', solid=False, transparent=True, rgb=(220, 164, 86))
for _base, _variant in ((61, 260), (62, 261)):
    PURPLE_BLOCKS[_base] = _variant
    _reg(_variant, 'purple_' + BLOCK_DEFS[_base].name, solid=False, transparent=True,
         rgb=purple_rgb(BLOCK_DEFS[_base].rgb))
# Explicit IDs preserve every previously saved block and dimensional material.
for _bid, _name, _rgb, _style in (
    (63, 'spruce_log', (91, 65, 42), 'planks'),
    (64, 'dark_log', (64, 45, 34), 'planks'),
    (65, 'cherry_log', (119, 69, 64), 'birch'),
    (66, 'spruce_leaves', (39, 99, 70), 'speckle'),
    (67, 'birch_leaves', (120, 173, 69), 'speckle'),
    (68, 'cherry_leaves', (239, 155, 191), 'speckle'),
    (69, 'doner_soil', (191, 145, 72), 'speckle'),
    (70, 'doner_rock', (151, 78, 43), 'marble'),
    (71, 'cactus', (65, 133, 65), 'planks'),
    (80, 'dark_leaves', (43, 101, 46), 'speckle'),
):
    _reg(_bid, _name, rgb=_rgb)
    NEW_BLOCK_STYLES[_bid] = _style
SNOW_LAYER_IDS = tuple(range(72, 80))
for _layers, _bid in enumerate(SNOW_LAYER_IDS, 1):
    _reg(_bid, 'snow_layer_' + str(_layers), transparent=True, rgb=(239, 247, 250))
    NEW_BLOCK_STYLES[_bid] = 'plain'
for _base in (*range(63, 80), 80):
    _variant = 500 + _base
    PURPLE_BLOCKS[_base] = _variant
    _bd = BLOCK_DEFS[_base]
    _reg(_variant, 'purple_' + _bd.name, solid=_bd.solid,
         transparent=_bd.transparent, rgb=purple_rgb(_bd.rgb))
# Ocean/building IDs are explicit and outside all legacy item/variant ranges.
CHAIR_ID = 665
SIGN_ID = 670
TABLE_ID = 666
CHAIRS_BY_TURN = (CHAIR_ID, 667, 668, 669)
CHAIR_TURNS = {bid: turn for turn, bid in enumerate(CHAIRS_BY_TURN)}
CHAIR_SEAT_HEIGHT = .5
EXPANSION_BLOCKS = (
    (600, 'lava', (255, 94, 12), 'lava'),
    (601, 'basalt', (52, 57, 66), 'cobble'),
    (602, 'pumice', (163, 153, 141), 'speckle'),
    (603, 'magma', (184, 63, 20), 'lava'),
    (604, 'sulfur_ore', (231, 205, 52), 'ore'),
    (605, 'pink_coral', (239, 99, 147), 'coral'),
    (606, 'blue_coral', (65, 153, 225), 'coral'),
    (607, 'golden_coral', (243, 193, 71), 'coral'),
    (608, 'kelp', (58, 123, 64), 'kelp'),
    (609, 'seagrass', (75, 157, 102), 'kelp'),
    (610, 'sea_lantern', (133, 236, 219), 'metal'),
    (611, 'hydrothermal_vent', (70, 66, 62), 'cobble'),
    (612, 'rift_core', (69, 38, 96), 'rift'),
    (613, 'awakened_rift_core', (193, 81, 255), 'rift'),
    (614, 'barnacle_stone', (95, 131, 124), 'cobble'),
    (615, 'pearl_cluster', (230, 222, 199), 'coral'),
    (617, 'ladder', (163, 119, 64), 'planks'),
    (618, 'oak_fence', (168, 124, 72), 'planks'),
    (619, 'oak_slab', (177, 135, 77), 'planks'),
    (620, 'stone_stairs', (123, 128, 135), 'bricks'),
    (621, 'lantern', (244, 190, 70), 'metal'),
    (630, 'oak_door', (164, 116, 62), 'door'),
    (631, 'oak_door_side', (164, 116, 62), 'door'),
    (632, 'oak_door_open', (164, 116, 62), 'door'),
    (633, 'oak_door_side_open', (164, 116, 62), 'door'),
    (634, 'oak_door_top', (164, 116, 62), 'door'),
    (635, 'oak_door_side_top', (164, 116, 62), 'door'),
    (636, 'oak_door_open_top', (164, 116, 62), 'door'),
    (637, 'oak_door_side_open_top', (164, 116, 62), 'door'),
    (638, 'oak_trapdoor', (164, 116, 62), 'crate'),
    (639, 'oak_trapdoor_open', (164, 116, 62), 'crate'),
    (640, 'oak_gate', (164, 116, 62), 'planks'),
    (641, 'oak_gate_open', (164, 116, 62), 'planks'),
    (642, 'treasure_cache', (165, 114, 41), 'crate'),
    (643, 'ancient_relic', (111, 79, 153), 'rift'),
    (650, 'cable', (170, 104, 49), 'cable'),
    (651, 'battery', (62, 88, 70), 'battery'),
    (652, 'solar_panel', (37, 63, 117), 'solar'),
    (653, 'coal_generator', (77, 80, 86), 'generator'),
    (654, 'power_switch', (160, 158, 143), 'switch'),
    (655, 'electric_lamp', (233, 240, 193), 'lamp'),
    (656, 'charging_station', (66, 138, 153), 'charger'),
    (657, 'electric_heater', (172, 89, 50), 'heater'),
    (658, 'energy_meter', (57, 134, 96), 'meter'),
    (659, 'electric_motor', (94, 130, 150), 'generator'),
    (660, 'fuel_refinery', (166, 113, 49), 'generator'),
    (661, 'fuel_pump', (181, 62, 52), 'charger'),
    (662, 'oxygen_generator', (120, 190, 210), 'charger'),
    (663, 'crate_open', (158, 111, 56), 'crate'),
    (664, 'race_light', (55, 62, 71), 'metal'),
    (CHAIR_ID, 'chair', (177, 135, 77), 'planks'),
    (TABLE_ID, 'table', (156, 111, 63), 'planks'),
    (SIGN_ID, 'oak_sign', (187, 142, 84), 'planks'),
    *((bid, f'chair_{90 * CHAIR_TURNS[bid]}', (177, 135, 77), 'planks') for bid in CHAIRS_BY_TURN[1:]),
)
RACE_LIGHT_ID = 664
AQUATIC_PLANT_IDS = (608, 609)
WATERLOGGED_BLOCK_IDS = (605, 606, 607, *AQUATIC_PLANT_IDS)
ELECTRIC_BLOCK_IDS = tuple(range(650, 663))
DOOR_IDS = tuple(range(630, 638))
SHAPED_BLOCK_IDS = (BLOCK_BY_NAME['crate'].id, 605, 606, 607, 615, 617, 618, 619, 620, 621,
                    *DOOR_IDS, 638, 639, 640, 641, 650, 652, 654, 663, RACE_LIGHT_ID,
                    *CHAIRS_BY_TURN, TABLE_ID, SIGN_ID)
for _bid, _name, _rgb, _style in EXPANSION_BLOCKS:
    _reg(_bid, _name, rgb=_rgb, solid=_bid not in (600, 608, 609, 617, 641),
         transparent=_bid in SHAPED_BLOCK_IDS or _bid in (600, 608, 609),
         has_collider=_bid != 600)
    NEW_BLOCK_STYLES[_bid] = _style
    # Lava remains lava in either dimension; all other native blocks get variants.
    if _bid != 600:
        _variant = 1000 + _bid
        PURPLE_BLOCKS[_bid] = _variant
        _bd = BLOCK_DEFS[_bid]
        _reg(_variant, 'purple_' + _name, solid=_bd.solid, transparent=_bd.transparent,
             has_collider=_bd.has_collider, rgb=purple_rgb(_rgb))

ITEM_BOAT_ID, ITEM_RIFT_SHARD_ID = 140, 141
ITEM_SUBMARINE_ID = 177
ITEM_SULFUR_ID, ITEM_PEARL_ID, ITEM_LAVA_BUCKET_ID = 142, 143, 144
ITEM_FISH_ID, ITEM_DRIED_KELP_ID, ITEM_DIVING_HELMET_ID = 145, 146, 147
ITEM_FLASHLIGHT_ID, ITEM_POWER_CELL_ID = 148, 149
ITEM_COPPER_WIRE_ID, ITEM_CIRCUIT_ID = 150, 151
VEHICLE_ITEM_IDS = {name: iid for iid, name in enumerate(
    ('car', 'truck', 'excavator', 'airplane', 'tank', 'helicopter', 'rover',
     'rocket', 'tractor', 'bus', 'bulldozer', 'rockcrawler'), 156)}
VEHICLE_ITEM_IDS.update(jet=174, dragster=175, supercar=176)
ITEM_ENGINE_ID, ITEM_FUEL_ID, ITEM_ROCKET_FUEL_ID, ITEM_WHEEL_ID = 152, 153, 154, 155
ITEM_PARACHUTE_ID, ITEM_SKYDIVE_SUIT_ID = 168, 169
ITEM_SPACE_SUIT_ID = 173
ITEM_RUST_DONER_ID, ITEM_FROST_DONER_ID, ITEM_CRYSTAL_DONER_ID = 170, 171, 172
ALIEN_DONER_IDS = (ITEM_RUST_DONER_ID, ITEM_FROST_DONER_ID, ITEM_CRYSTAL_DONER_ID)
DONER_ITEM_IDS += ALIEN_DONER_IDS
SPECIAL_DONER_IDS += ALIEN_DONER_IDS
EXPANSION_ITEMS = {
    140: ('boat', (166, 113, 57), 'sheet'),
    141: ('rift_shard', (204, 103, 255), 'gem'),
    142: ('sulfur', (234, 208, 60), 'round'),
    143: ('pearl', (242, 233, 216), 'round'),
    144: ('lava_bucket', (255, 108, 26), 'sack'),
    145: ('raw_fish', (113, 180, 207), 'sheet'),
    146: ('dried_kelp', (61, 115, 59), 'sheet'),
    147: ('diving_helmet', (198, 136, 68), 'round'),
    148: ('flashlight', (222, 202, 85), 'sheet'),
    149: ('power_cell', (79, 190, 113), 'sheet'),
    150: ('copper_wire', (207, 132, 64), 'sheet'),
    151: ('circuit', (70, 162, 112), 'sheet'),
    152: ('engine', (117, 132, 145), 'sheet'),
    153: ('fuel_canister', (191, 116, 38), 'sack'),
    154: ('rocket_propellant', (207, 215, 225), 'sack'),
    155: ('wheel', (48, 51, 59), 'round'),
    168: ('parachute', (242, 125, 49), 'equipment'),
    169: ('skydive_suit', (58, 145, 207), 'equipment'),
    170: ('rust_doner', (201, 108, 48), 'food'),
    171: ('frost_doner', (120, 224, 249), 'food'),
    172: ('crystal_doner', (186, 133, 247), 'food'),
    173: ('space_suit', (225, 232, 241), 'equipment'),
    ITEM_SUBMARINE_ID: ('submarine', (212, 171, 53), 'sheet'),
}
EXPANSION_ITEMS.update({iid: (name, (137, 166, 181), 'sheet') for name, iid in VEHICLE_ITEM_IDS.items()})
# Keep usable equipment out of MATERIAL_ITEMS (material items have no right click).
MATERIAL_ITEMS.update({iid: value for iid, value in EXPANSION_ITEMS.items() if iid not in (140, 141, 144, 148, 168, 169, 173, ITEM_SUBMARINE_ID, *ALIEN_DONER_IDS, *VEHICLE_ITEM_IDS.values())})
for _iid in (ITEM_SULFUR_ID, ITEM_PEARL_ID, ITEM_COPPER_WIRE_ID, ITEM_CIRCUIT_ID, 152, 153, 154, 155):
    _name, _rgb, _style = MATERIAL_ITEMS[_iid]
    PURPLE_ITEMS[_iid] = 2000+_iid
    MATERIAL_ITEMS[2000+_iid] = ('purple_'+_name, purple_rgb(_rgb), _style)
PURPLE_CONTENT = {**PURPLE_BLOCKS, **PURPLE_ITEMS}
BASE_CONTENT = {variant: base for base, variant in PURPLE_CONTENT.items()}


def base_content(bid):
    return BASE_CONTENT.get(bid, bid)


def purple_content(bid):
    return PURPLE_CONTENT.get(bid, bid)


def related_content(bid, original):
    return purple_content(original) if bid in BASE_CONTENT else original


CONDENSATE_ID = PURPLE_BLOCKS[11]
LAVA_ID = 600
LIQUID_IDS = (11, CONDENSATE_ID, LAVA_ID)
ITEM_CONDENSATE_BUCKET_ID = 127
BLOCK_IDS = tuple(BLOCK_DEFS.keys())
BLOCK_RGB = {bid: bd.rgb for bid, bd in BLOCK_DEFS.items()}
ITEM_DEFS = {
    ITEM_GRASS_ROD_ID: {
        'name': 'angel mit gras',
        'rgb': (80, 170, 80),
    },
    ITEM_WATER_BUCKET_ID: {'name': 'water_bucket', 'rgb': (55, 151, 230)},
    ITEM_BUCKET_ID: {'name': 'bucket', 'rgb': (180, 190, 200)},
    ITEM_SHEEP_EGG_ID: {'name': 'sheep_egg', 'rgb': (238, 233, 214)},
    ITEM_DONER_ID: {'name': 'doner', 'rgb': (211, 154, 78)},
    ITEM_PICKAXE_ID: {'name': 'pickaxe', 'rgb': (67, 220, 219)},
    ITEM_TREE_WAND_ID: {'name': 'tree_wand', 'rgb': (79, 175, 74)},
    ITEM_CONDENSATE_BUCKET_ID: {'name': 'condensate_bucket', 'rgb': (167, 75, 239)},
    ITEM_PURPLE_DONER_ID: {'name': 'purple_doner', 'rgb': (171, 73, 227)},
    ITEM_ROTTEN_DONER_ID: {'name': 'rotten_doner', 'rgb': (102, 132, 58)},
    ITEM_EXPLOSIVE_DONER_ID: {'name': 'explosive_doner', 'rgb': (225, 66, 37)},
}
ITEM_DEFS.update({iid: {'name': name, 'rgb': rgb} for iid, (name, rgb, style) in MATERIAL_ITEMS.items()})
ITEM_DEFS.update({iid: {'name': name, 'rgb': rgb} for iid, (name, rgb, style) in EXPANSION_ITEMS.items()})
for _index, (_iid, _material, _rgb) in enumerate(zip(PICKAXE_IDS, PICKAXE_MATERIALS, PICKAXE_COLORS), 1):
    ITEM_DEFS[_iid] = {'name': _material + '_pickaxe', 'rgb': _rgb}
    ITEM_DEFS[purple_content(_iid)] = {'name': 'purple_' + _material + '_pickaxe', 'rgb': purple_rgb(_rgb)}
PICKAXE_TIERS = {iid: rank for rank, iid in enumerate(PICKAXE_IDS, 1)}
PICKAXE_TIERS.update({purple_content(iid): rank + 7 for iid, rank in tuple(PICKAXE_TIERS.items())})
TOOL_DURABILITY = {iid: (48, 96, 160, 240, 340, 500, 750)[(rank - 1) % 7] *
                   (3 if rank > 7 else 1) for iid, rank in PICKAXE_TIERS.items()}
TOOL_DURABILITY.update({ITEM_TREE_WAND_ID: 64, ITEM_GRASS_ROD_ID: 128,
                        ITEM_BUCKET_ID: 128, ITEM_WATER_BUCKET_ID: 128, ITEM_CONDENSATE_BUCKET_ID: 128})
TOOL_DURABILITY[ITEM_LAVA_BUCKET_ID] = 128
FOOD_IDS = frozenset((ITEM_DONER_ID, ITEM_PURPLE_DONER_ID, *SPECIAL_DONER_IDS, ITEM_BREAD_ID, ITEM_MEAT_ID,
                      purple_content(ITEM_BREAD_ID), purple_content(ITEM_MEAT_ID), ITEM_FISH_ID, ITEM_DRIED_KELP_ID))
BED_IDS = (DONER_BED_ID, DONER_BED_HEAD_ID, purple_content(DONER_BED_ID), purple_content(DONER_BED_HEAD_ID))
CHAIR_IDS = (*CHAIRS_BY_TURN, *(purple_content(bid) for bid in CHAIRS_BY_TURN))
TABLE_IDS = (TABLE_ID, purple_content(TABLE_ID))
ITEM_IDS = tuple(ITEM_DEFS.keys())
BID_DANDELION, BID_ROSE, BID_LAVENDER, BID_SUNFLOWER = (14, 15, 16, 17)
FLOWER_IDS = (14, 15, 16, 17) + tuple(PURPLE_BLOCKS[bid] for bid in (14, 15, 16, 17))
SUNFLOWER_TOP_ID = 18
DONER_SPIT_ID = 19
DONER_SPIT_CAPACITY = 10
SUNFLOWER_STEM_ID = 20
SUNFLOWER_IDS = (BID_SUNFLOWER, SUNFLOWER_STEM_ID, SUNFLOWER_TOP_ID)
PLANT_IDS = FLOWER_IDS + (SUNFLOWER_STEM_ID, SUNFLOWER_TOP_ID, DONER_SPIT_ID) + tuple(
    PURPLE_BLOCKS[bid] for bid in (SUNFLOWER_STEM_ID, SUNFLOWER_TOP_ID, DONER_SPIT_ID))
PLANT_IDS += AQUATIC_PLANT_IDS + tuple(purple_content(bid) for bid in AQUATIC_PLANT_IDS)
INTERNAL_BLOCK_IDS = (SUNFLOWER_STEM_ID, SUNFLOWER_TOP_ID,
                      PURPLE_BLOCKS[SUNFLOWER_STEM_ID], PURPLE_BLOCKS[SUNFLOWER_TOP_ID],
                      DONER_BED_HEAD_ID, purple_content(DONER_BED_HEAD_ID))
_BUILDING_INTERNAL = (*range(631, 638), 639, 641, 613, 663, *CHAIRS_BY_TURN[1:])
INTERNAL_BLOCK_IDS += _BUILDING_INTERNAL + tuple(purple_content(bid) for bid in _BUILDING_INTERNAL)
SELECTABLE_IDS = tuple(bid for bid in BLOCK_IDS if bid not in INTERNAL_BLOCK_IDS) + ITEM_IDS

def B(name):
    return BLOCK_BY_NAME[name].id

def block_is_solid(bid):
    bd = BLOCK_DEFS.get(bid)
    return bd.solid if bd else False


def block_height(bid):
    """Snow stacks in eighths of a voxel, including its physical collision."""
    base = base_content(bid)
    if base == 652:
        return .25
    if base in (619,):
        return .5
    if base == 638:
        return .1875
    return (base - 71) / 8 if base in SNOW_LAYER_IDS else 1.0


def block_boxes(bid, position=None, lookup=None):
    """Local visual, picking and physical bounds share a single shape definition."""
    base = base_content(bid)
    if base == RACE_LIGHT_ID:
        return ((.14, 0, .14, .86, .12, .86), (.43, .12, .43, .57, .51, .57),
                (.24, .45, .24, .76, 1., .76))
    if base == B('crate'):
        from systems import facing
        return facing.boxes(((.04, 0, .04, .96, .88, .96), (.42, .48, 0, .58, .70, .08)), position)
    if base == 663:
        from systems import facing
        return facing.boxes(((.04, 0, .04, .96, .12, .96),
                (.04, .12, .04, .16, .62, .96), (.84, .12, .04, .96, .62, .96),
                (.16, .12, .04, .84, .62, .16), (.16, .12, .84, .84, .62, .96),
                (.04, .62, .84, .96, 1., .96)), position)
    if base in CHAIR_TURNS:
        from systems import facing
        return facing.boxes(((.14, .39, .13, .86, CHAIR_SEAT_HEIGHT, .88),
                (.17, 0, .15, .28, .98, .24), (.72, 0, .15, .83, .98, .24),
                (.17, 0, .74, .28, .39, .85), (.72, 0, .74, .83, .39, .85),
                (.28, .66, .16, .72, .75, .23), (.28, .86, .16, .72, .98, .23)), position, bid)
    if base == TABLE_ID:
        return ((.03, .86, .03, .97, 1, .97),
                *((x, 0, z, x+.13, .86, z+.13) for x in (.12, .75) for z in (.12, .75)))
    if base == SIGN_ID:
        from systems import facing
        return facing.boxes(((.06, .48, .43, .94, .98, .57),
                             (.44, 0, .45, .56, .48, .55)), position)
    if base == 650:
        boxes = [(.375, .375, .375, .625, .625, .625)]
        if position is not None and lookup is not None:
            x, y, z = position
            for dx, dy, dz in DIRS:
                if base_content(lookup((x+dx, y+dy, z+dz), 0)) in ELECTRIC_BLOCK_IDS:
                    boxes.append((0 if dx < 0 else .4, 0 if dy < 0 else .4, 0 if dz < 0 else .4,
                                  1 if dx > 0 else .6, 1 if dy > 0 else .6, 1 if dz > 0 else .6))
        return tuple(boxes)
    if base == 652:
        return ((0, 0, 0, 1, .25, 1),)
    if base == 654:
        enabled = True
        if position is not None:
            from systems import power
            enabled = power.states.get(tuple(position), {}).get('enabled', True)
        boxes = [(.15, 0, .15, .85, .15, .85)]
        for i in range(3):
            z = .30+i*.10 if enabled else .56-i*.10
            boxes.append((.43, .15+i*.10, z, .57, .27+i*.10, z+.16))
        return tuple(boxes)
    if base in DOOR_IDS:
        side = (base - 630) % 4 in (1, 2)
        return ((0, 0, 0, .1875, 1, 1),) if side else ((0, 0, 0, 1, 1, .1875),)
    if base == 617:
        return ((.12, 0, .04, .22, 1, .14), (.78, 0, .04, .88, 1, .14),
                *((.18, y, .02, .82, y+.08, .16) for y in (.1, .34, .58, .82)))
    if base == 639:
        from systems import facing
        return facing.boxes(((0, 0, 0, 1, 1, .125),), position, bid)
    if base == 641:
        return ((0, 0, 0, .125, 1, .1875), (.875, 0, 0, 1, 1, .1875))
    if base == 618 and position is not None and lookup is not None:
        x, y, z = position
        boxes = [(.375, 0, .375, .625, 1, .625)]
        for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            neighbour = lookup((x+dx, y, z+dz), 0)
            if not block_is_solid(neighbour) and base_content(neighbour) != 641:
                continue
            for rail_y in (.35, .75):
                if dx:
                    boxes.append((0 if dx < 0 else .5, rail_y, .4375,
                                  .5 if dx < 0 else 1, rail_y+.15, .5625))
                else:
                    boxes.append((.4375, rail_y, 0 if dz < 0 else .5,
                                  .5625, rail_y+.15, .5 if dz < 0 else 1))
        return tuple(boxes)
    if base in (618, 640):
        return ((.375, 0, .375, .625, 1, .625), (0, .35, .4375, 1, .5, .5625),
                (0, .75, .4375, 1, .9, .5625))
    if base == 620:
        return ((0, 0, 0, 1, .5, 1), (0, .5, .5, 1, 1, 1))
    if base == 605:
        return ((.4, 0, .4, .6, .95, .6), (.12, .35, .4, .88, .52, .6),
                (.12, .35, .4, .27, .78, .6), (.73, .35, .4, .88, .85, .6))
    if base == 606:
        return ((.42, 0, .42, .58, .6, .58), (.1, .4, .35, .9, .85, .65),
                (.35, .4, .1, .65, .85, .9))
    if base == 607:
        return ((.4, 0, .4, .6, .5, .6), (.08, .45, .08, .92, .65, .92))
    if base in (615, 621):
        return ((.22, 0, .22, .78, .75, .78),)
    return ((0, 0, 0, 1, block_height(bid), 1),)


def block_occludes_sky(bid):
    return block_is_solid(bid) and base_content(bid) not in (10, 12, 66, 67, 68, 80)

def block_is_transparent(bid):
    bd = BLOCK_DEFS.get(bid)
    return bd.transparent if bd else False

WATER_ID = B('water')

# Terrain, trees, flowers and underground veins are gathered, never crafted.
NATURAL_BLOCK_IDS = frozenset(
    B(name) for name in (
        'grass', 'dirt', 'stone', 'sand', 'water', 'wood', 'leaves',
        'loewenzahn', 'rose', 'lavendel', 'sonnenblume',
        'sonnenblume_staengel', 'sonnenblume_oben',
        'coal_ore', 'iron_ore', 'copper_ore', 'gold_ore', 'diamond_ore', 'emerald_ore',
        'spruce_log', 'dark_log', 'cherry_log', 'birch_log', 'spruce_leaves',
        'birch_leaves', 'cherry_leaves', 'dark_leaves', 'doner_soil', 'doner_rock', 'cactus',
        *(f'snow_layer_{layers}' for layers in range(1, 9)),
    )
)
NATURAL_BLOCK_IDS |= frozenset(purple_content(bid) for bid in NATURAL_BLOCK_IDS)
NATURAL_BLOCK_IDS |= frozenset(bid for base in (*range(600, 610), 611, 612, 614, 615, 642, 643)
                                 for bid in (base, purple_content(base)))
GATHERED_ITEM_IDS = frozenset((ITEM_FISH_ID, ITEM_LAVA_BUCKET_ID))
