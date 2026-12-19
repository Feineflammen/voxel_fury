"""Shapeless recipes for processed materials, building blocks, food and tools."""
from dataclasses import dataclass
from blocks.block_definitions import *
import systems.gameplay as gp


@dataclass(frozen=True)
class Recipe:
    output: int
    count: int
    ingredients: tuple


RECIPES = {}
ALTERNATIVE_RECIPES = {}


def recipe(output, count, *ingredients):
    if output not in NATURAL_BLOCK_IDS:
        entry = Recipe(output, count, ingredients)
        if output in RECIPES:
            ALTERNATIVE_RECIPES.setdefault(output, []).append(entry)
        else:
            RECIPES[output] = entry


# Natural materials are gathered by hand. Processing chains never require
# the item being produced, so a fresh survival world can reach every recipe.
recipe(ITEM_STICK_ID, 4, (B('wood'), 1))
recipe(ITEM_FIBER_ID, 3, (B('leaves'), 1))
recipe(ITEM_COAL_ID, 1, (B('coal_ore'), 1))
recipe(ITEM_COAL_ID, 2, (B('wood'), 2), (B('stone'), 1))
recipe(ITEM_IRON_ID, 1, (B('iron_ore'), 1), (ITEM_COAL_ID, 1))
recipe(ITEM_COPPER_ID, 1, (B('copper_ore'), 1), (ITEM_COAL_ID, 1))
recipe(ITEM_GOLD_ID, 1, (B('gold_ore'), 1), (ITEM_COAL_ID, 1))
recipe(ITEM_DIAMOND_ID, 1, (B('diamond_ore'), 1), (ITEM_COAL_ID, 2))
recipe(ITEM_EMERALD_ID, 1, (B('emerald_ore'), 1), (ITEM_COAL_ID, 1))
recipe(ITEM_CLAY_ID, 4, (B('dirt'), 1), (B('sand'), 1))
recipe(ITEM_SEEDS_ID, 4, (B('leaves'), 1), (B('loewenzahn'), 1))
recipe(ITEM_FLOUR_ID, 2, (ITEM_SEEDS_ID, 3))
recipe(ITEM_BREAD_ID, 2, (ITEM_FLOUR_ID, 2), (ITEM_COAL_ID, 1))
recipe(ITEM_MEAT_ID, 1, (ITEM_SEEDS_ID, 4), (ITEM_FIBER_ID, 2))
recipe(ITEM_LEATHER_ID, 1, (ITEM_MEAT_ID, 2), (ITEM_FIBER_ID, 1))
recipe(ITEM_PAPER_ID, 3, (ITEM_FIBER_ID, 3))
recipe(ITEM_RED_DYE_ID, 3, (B('rose'), 1))
recipe(ITEM_BLUE_DYE_ID, 3, (B('lavendel'), 1))
recipe(ITEM_YELLOW_DYE_ID, 3, (B('loewenzahn'), 1))
recipe(ITEM_ICE_SHARD_ID, 2, (B('sand'), 2), (ITEM_BLUE_DYE_ID, 1))
recipe(ITEM_CRYSTAL_ID, 1, (ITEM_DIAMOND_ID, 1), (ITEM_EMERALD_ID, 1), (ITEM_PAPER_ID, 2))

# Decorative colors, processed building blocks, and tools.
for name, dye in (('green', ITEM_BLUE_DYE_ID), ('blue', ITEM_BLUE_DYE_ID),
                  ('red', ITEM_RED_DYE_ID), ('yellow', ITEM_YELLOW_DYE_ID), ('purple', ITEM_RED_DYE_ID)):
    ingredients = [(B('stone'), 2), (dye, 1)]
    if name in ('green', 'purple'):
        ingredients.append((ITEM_YELLOW_DYE_ID if name == 'green' else ITEM_BLUE_DYE_ID, 1))
    recipe(B(name), 2, *ingredients)

recipe(B('glass'), 1, (B('sand'), 2), (ITEM_COAL_ID, 1))
recipe(DONER_SPIT_ID, 1, (ITEM_MEAT_ID, 10), (ITEM_IRON_ID, 2), (ITEM_STICK_ID, 2))

for name in ('cobblestone', 'granite', 'diorite', 'andesite', 'marble', 'gravel'):
    recipe(B(name), 2, (B('stone'), 2))
recipe(B('bricks'), 4, (ITEM_CLAY_ID, 4), (ITEM_COAL_ID, 1))
recipe(B('stone_bricks'), 4, (B('stone'), 4))
recipe(B('mossy_stone'), 2, (B('stone'), 2), (ITEM_FIBER_ID, 1))
recipe(B('obsidian'), 1, (B('stone'), 4), (ITEM_COAL_ID, 3))
recipe(B('sandstone'), 1, (B('sand'), 4))
recipe(B('red_sand'), 4, (B('sand'), 4), (ITEM_RED_DYE_ID, 1))
recipe(B('clay'), 1, (ITEM_CLAY_ID, 4))
recipe(B('snow'), 2, (ITEM_ICE_SHARD_ID, 2))
recipe(B('ice'), 1, (ITEM_ICE_SHARD_ID, 4))
for name in ('oak_planks', 'spruce_planks', 'birch_planks', 'dark_planks'):
    recipe(B(name), 4, (B('wood'), 1))
recipe(B('birch_log'), 2, (B('wood'), 2), (ITEM_PAPER_ID, 1))
for name, material in (('coal_block', ITEM_COAL_ID), ('iron_block', ITEM_IRON_ID),
                        ('copper_block', ITEM_COPPER_ID), ('gold_block', ITEM_GOLD_ID),
                        ('diamond_block', ITEM_DIAMOND_ID), ('emerald_block', ITEM_EMERALD_ID)):
    recipe(B(name), 1, (material, 9))
recipe(B('bookshelf'), 1, (B('oak_planks'), 6), (ITEM_PAPER_ID, 6), (ITEM_LEATHER_ID, 1))
recipe(B('crate'), 1, (B('oak_planks'), 8))
recipe(CHAIR_ID, 1, (B('oak_planks'), 3), (ITEM_STICK_ID, 2))
recipe(TABLE_ID, 1, (B('oak_planks'), 4), (ITEM_STICK_ID, 4))
recipe(B('checker'), 2, (B('white_concrete'), 1), (B('black_concrete'), 1))
for name, dyes in (
    ('white_concrete', ()), ('black_concrete', (ITEM_COAL_ID,)),
    ('orange_concrete', (ITEM_RED_DYE_ID, ITEM_YELLOW_DYE_ID)),
    ('cyan_concrete', (ITEM_BLUE_DYE_ID, ITEM_YELLOW_DYE_ID)),
    ('pink_concrete', (ITEM_RED_DYE_ID,)),
):
    recipe(B(name), 4, (B('sand'), 2), (B('gravel'), 2), *((dye, 1) for dye in dyes))
recipe(ITEM_GRASS_ROD_ID, 1, (ITEM_STICK_ID, 3), (ITEM_FIBER_ID, 2))
recipe(ITEM_BUCKET_ID, 1, (ITEM_IRON_ID, 3))
recipe(ITEM_WATER_BUCKET_ID, 1, (ITEM_BUCKET_ID, 1), (ITEM_ICE_SHARD_ID, 2))
recipe(ITEM_PARACHUTE_ID, 1, (ITEM_FIBER_ID, 18), (ITEM_LEATHER_ID, 4), (ITEM_IRON_ID, 2))
recipe(ITEM_SKYDIVE_SUIT_ID, 1, (ITEM_FIBER_ID, 12), (ITEM_LEATHER_ID, 8), (ITEM_IRON_ID, 2))
recipe(ITEM_SPACE_SUIT_ID, 1, (ITEM_FIBER_ID, 16), (ITEM_LEATHER_ID, 8), (ITEM_IRON_ID, 12), (ITEM_CIRCUIT_ID, 2))
recipe(ITEM_DONER_ID, 1, (ITEM_BREAD_ID, 1), (ITEM_MEAT_ID, 1), (B('leaves'), 1))
for _iid, _material in zip(PICKAXE_IDS, (B('wood'), B('stone'), ITEM_COPPER_ID,
                                        ITEM_IRON_ID, ITEM_GOLD_ID, ITEM_DIAMOND_ID, ITEM_EMERALD_ID)):
    recipe(_iid, 1, (ITEM_STICK_ID, 2), (_material, 3))
recipe(ITEM_TREE_WAND_ID, 1, (ITEM_STICK_ID, 2), (ITEM_EMERALD_ID, 2), (ITEM_SEEDS_ID, 4))
recipe(DONER_BED_ID, 1, (ITEM_BREAD_ID, 4), (ITEM_MEAT_ID, 2), (ITEM_FIBER_ID, 6))

# Every forest can supply the early survival chain without finding oak first.
for _log, _planks in (('spruce_log', 'spruce_planks'), ('birch_log', 'birch_planks'),
                       ('dark_log', 'dark_planks'), ('cherry_log', 'oak_planks')):
    recipe(ITEM_STICK_ID, 4, (B(_log), 1))
    recipe(ITEM_COAL_ID, 2, (B(_log), 2), (B('stone'), 1))
    recipe(ITEM_WOOD_PICKAXE_ID, 1, (ITEM_STICK_ID, 2), (B(_log), 3))
    recipe(B(_planks), 4, (B(_log), 1))
for _leaves in ('spruce_leaves', 'birch_leaves', 'cherry_leaves', 'dark_leaves'):
    recipe(ITEM_FIBER_ID, 3, (B(_leaves), 1))
    recipe(ITEM_SEEDS_ID, 4, (B(_leaves), 1), (B('loewenzahn'), 1))
    recipe(ITEM_DONER_ID, 1, (ITEM_BREAD_ID, 1), (ITEM_MEAT_ID, 1), (B(_leaves), 1))

recipe(ITEM_SULFUR_ID, 3, (B('sulfur_ore'), 1))
recipe(ITEM_PEARL_ID, 2, (B('pearl_cluster'), 1))
recipe(ITEM_DRIED_KELP_ID, 3, (B('kelp'), 3), (ITEM_COAL_ID, 1))
recipe(ITEM_DIVING_HELMET_ID, 1, (ITEM_COPPER_ID, 12), (B('glass'), 4), (ITEM_LEATHER_ID, 3), (ITEM_PEARL_ID, 2))
recipe(ITEM_BOAT_ID, 1, (B('oak_planks'), 5), (ITEM_STICK_ID, 2))
recipe(SIGN_ID, 3, (B('oak_planks'), 6), (ITEM_STICK_ID, 1))
recipe(ITEM_SUBMARINE_ID, 1, (ITEM_ENGINE_ID, 1), (ITEM_IRON_ID, 18),
       (ITEM_CIRCUIT_ID, 2), (B('glass'), 6))
for _wood in ('spruce_planks', 'birch_planks', 'dark_planks'):
    recipe(ITEM_BOAT_ID, 1, (B(_wood), 5), (ITEM_STICK_ID, 2))
recipe(B('oak_door'), 2, (B('oak_planks'), 6), (ITEM_IRON_ID, 1))
recipe(B('oak_trapdoor'), 2, (B('oak_planks'), 4), (ITEM_IRON_ID, 1))
recipe(B('oak_gate'), 1, (B('oak_planks'), 2), (ITEM_STICK_ID, 4))
recipe(B('oak_fence'), 3, (B('oak_planks'), 4), (ITEM_STICK_ID, 2))
recipe(B('oak_slab'), 6, (B('oak_planks'), 3))
recipe(B('stone_stairs'), 4, (B('stone'), 6))
recipe(B('ladder'), 3, (ITEM_STICK_ID, 7))
recipe(B('lantern'), 1, (ITEM_IRON_ID, 3), (ITEM_COAL_ID, 2), (B('glass'), 1))
recipe(B('sea_lantern'), 1, (ITEM_PEARL_ID, 4), (B('glass'), 4), (B('golden_coral'), 2))
recipe(ITEM_RIFT_SHARD_ID, 1, (ITEM_DIAMOND_ID, 12), (ITEM_EMERALD_ID, 8),
       (ITEM_GOLD_ID, 16), (ITEM_CRYSTAL_ID, 8), (ITEM_PEARL_ID, 8), (ITEM_SULFUR_ID, 12),
       (B('ancient_relic'), 2), (B('obsidian'), 8))

# Electrical progression: copper -> wire/circuits -> generation and storage.
recipe(ITEM_COPPER_WIRE_ID, 6, (ITEM_COPPER_ID, 2))
recipe(ITEM_CIRCUIT_ID, 2, (ITEM_COPPER_WIRE_ID, 3), (ITEM_IRON_ID, 1), (B('sand'), 1))
recipe(ITEM_FLASHLIGHT_ID, 1, (ITEM_IRON_ID, 2), (B('glass'), 1), (ITEM_CIRCUIT_ID, 1))
recipe(ITEM_POWER_CELL_ID, 1, (ITEM_COPPER_ID, 2), (ITEM_IRON_ID, 1), (ITEM_SULFUR_ID, 2))
recipe(B('cable'), 6, (ITEM_COPPER_WIRE_ID, 3), (ITEM_FIBER_ID, 2))
recipe(B('battery'), 1, (ITEM_COPPER_ID, 4), (ITEM_IRON_ID, 4), (ITEM_SULFUR_ID, 4), (ITEM_CIRCUIT_ID, 1))
recipe(B('solar_panel'), 1, (B('glass'), 4), (ITEM_COPPER_WIRE_ID, 4), (ITEM_CIRCUIT_ID, 2), (ITEM_IRON_ID, 2))
recipe(B('coal_generator'), 1, (B('stone'), 6), (ITEM_IRON_ID, 4), (ITEM_COPPER_WIRE_ID, 4), (ITEM_CIRCUIT_ID, 1))
recipe(B('power_switch'), 1, (B('stone'), 1), (ITEM_COPPER_WIRE_ID, 1), (ITEM_STICK_ID, 1))
recipe(B('electric_lamp'), 2, (B('glass'), 2), (ITEM_COPPER_WIRE_ID, 2), (ITEM_CIRCUIT_ID, 1))
recipe(B('charging_station'), 1, (ITEM_IRON_ID, 3), (ITEM_COPPER_WIRE_ID, 4), (ITEM_CIRCUIT_ID, 2))
recipe(B('electric_heater'), 1, (ITEM_IRON_ID, 4), (ITEM_COPPER_WIRE_ID, 6), (ITEM_CIRCUIT_ID, 1))
recipe(B('energy_meter'), 1, (B('glass'), 1), (ITEM_IRON_ID, 2), (ITEM_CIRCUIT_ID, 2))
recipe(RACE_LIGHT_ID, 1, (B('glass'), 3), (ITEM_IRON_ID, 3), (ITEM_CIRCUIT_ID, 1))

# Every purple recipe follows the original processing chain using native
recipe(ITEM_ENGINE_ID, 1, (ITEM_IRON_ID, 5), (ITEM_COPPER_WIRE_ID, 3), (ITEM_CIRCUIT_ID, 1))
recipe(ITEM_WHEEL_ID, 2, (ITEM_IRON_ID, 1), (ITEM_COAL_ID, 2), (ITEM_FIBER_ID, 2))
recipe(ITEM_FUEL_ID, 1, (ITEM_COAL_ID, 1), (ITEM_SULFUR_ID, 1))
recipe(ITEM_ROCKET_FUEL_ID, 1, (ITEM_FUEL_ID, 2), (ITEM_SULFUR_ID, 2))
for _name, _iid in VEHICLE_ITEM_IDS.items():
    _heavy = _name in ('truck', 'tank', 'bulldozer', 'excavator', 'bus')
    _performance = _name in ('rocket', 'jet', 'dragster', 'supercar')
    recipe(_iid, 1, (ITEM_ENGINE_ID, 2 if _heavy or _performance else 1),
           (ITEM_IRON_ID, 18 if _heavy else 24 if _performance else 10),
           (ITEM_CIRCUIT_ID, 4 if _performance or _name == 'rover' else 2),
           (ITEM_WHEEL_ID, 6 if _heavy else 4), (B('glass'), 4))
for _name in ('electric_motor', 'fuel_refinery', 'fuel_pump', 'oxygen_generator'):
    recipe(B(_name), 1, (ITEM_ENGINE_ID, 1), (ITEM_IRON_ID, 4), (ITEM_CIRCUIT_ID, 2), (ITEM_COPPER_WIRE_ID, 4))

# Every purple recipe follows the original processing chain using native
# resources. Overworld dyes or stone alone cannot produce dimensional blocks.
for _base, _variant in PURPLE_CONTENT.items():
    if _base in RECIPES:
        for _entry in (RECIPES[_base], *ALTERNATIVE_RECIPES.get(_base, ())):
            recipe(_variant, _entry.count, *((purple_content(iid), count)
                                            for iid, count in _entry.ingredients))
recipe(ITEM_CONDENSATE_BUCKET_ID, 1, (ITEM_BUCKET_ID, 1),
       (purple_content(ITEM_ICE_SHARD_ID), 2))


def recipes_for(output):
    entry = RECIPES.get(output)
    return (entry, *ALTERNATIVE_RECIPES.get(output, ())) if entry else ()


def get_recipe(output):
    """Prefer the first affordable recipe; show the primary one if none is ready."""
    options = recipes_for(output)
    return next((entry for entry in options
                 if all(gp.available(iid, count) for iid, count in entry.ingredients)),
                options[0] if options else None)


def can_craft(output):
    entry = get_recipe(output)
    return entry is not None and all(gp.available(iid, count) for iid, count in entry.ingredients)


def craft(output):
    entry = get_recipe(output)
    if entry is None or not can_craft(output):
        return False
    for iid, count in entry.ingredients:
        gp.consume(iid, count)
    gp.add(entry.output, entry.count)
    return True
