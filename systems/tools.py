"""Mining requirements shared by hand mining, area mining and UI hints."""
from blocks.block_definitions import B, base_content, BASE_CONTENT, PICKAXE_TIERS


MINING_TIERS = {B(name): 1 for name in (
    'stone', 'cobblestone', 'stone_bricks', 'mossy_stone', 'granite', 'diorite',
    'andesite', 'marble', 'sandstone', 'bricks', 'coal_ore', 'coal_block',
    'green', 'blue', 'red', 'yellow', 'purple', 'checker',
    'white_concrete', 'black_concrete', 'orange_concrete', 'cyan_concrete', 'pink_concrete',
)}
MINING_TIERS.update({B(name): tier for name, tier in (
    ('copper_ore', 2), ('copper_block', 3), ('iron_ore', 3), ('iron_block', 4),
    ('gold_ore', 4), ('gold_block', 5), ('diamond_ore', 5), ('diamond_block', 6),
    ('emerald_ore', 6), ('emerald_block', 7), ('obsidian', 6),
)})
MINING_TIERS.update({B('basalt'): 3, B('magma'): 3, B('sulfur_ore'): 4,
                     B('ancient_relic'): 5, B('rift_core'): 6, B('awakened_rift_core'): 6})


def required_tier(bid):
    tier = MINING_TIERS.get(base_content(bid), 0)
    return tier + 7 if tier and bid in BASE_CONTENT else tier


def can_mine(bid, tool_id):
    import systems.gameplay as gp
    tier = required_tier(bid)
    return (not gp.survival() or tier == 0 or
            (PICKAXE_TIERS.get(tool_id, 0) >= tier and gp.available(tool_id)))


def mining_seconds(bid, tool_id):
    """Every upgrade reduces time; stronger rock starts with more resistance."""
    import systems.gameplay as gp
    hardness = 0.7 + required_tier(bid) * 0.38
    tier = PICKAXE_TIERS.get(tool_id, 0) if gp.available(tool_id) else 0
    return max(0.06, hardness / (1.0 + tier * .7))
