import json
import os


SETTINGS_PATH = "settings.json"
DEFAULT_LANGUAGE = "en"
SUPPORTED_LANGUAGES = ("en", "de", "es")

TRANSLATIONS = {
    "en": {
        "world_selection": "World Selection",
        "no_worlds": "No worlds available",
        "rename": "Change Name",
        "play": "Play",
        "new_world": "New World",
        "default_world_name": "World {number}",
        "delete_world": "Delete World",
        "quit": "Quit",
        "how_to_play": "How to Play",
        "how_to_play_title": "How to Play",
        "how_to_play_text": "WASD — Move\nSpace — Jump / swim up\nCTRL — Sprint\nSHIFT — Sneak / swim down\nLeft mouse — Remove block\nRight mouse — Place block\nE — Creative inventory\nL — Spawn sheep\nK — Remove targeted sheep\nI + K — Remove all sheep\nG — Select grass rod\n1–9, 0, -, =, \\ — Select blocks\nF6 — Save  |  F7 — Load\nR — Reset world\nESC — Menu",
        "world_count": "Worlds: {count}/{maximum}",
        "seed": "Seed",
        "rename_title": "Change World Name",
        "save_name": "Save Name",
        "cancel": "Cancel",
        "close": "Close",
        "empty_name": "The name cannot be empty.",
        "save_name_failed": "The name could not be saved.",
        "language_button": "Language: {language}",
        "language_title": "Select Language",
        "language.en": "English",
        "language.de": "German",
        "language.es": "Spanish",
        "hud_help": "WASD Move|Space Jump|CTRL Sprint|SHIFT Sneak|LMB Remove|RMB Place|L Sheep|K Delete|G Grass Rod|1-9,0,-,=,\\ Blocks|F6 Save|F7 Load|R Reset|ESC Menu",
        "block_label": "Block: {name} ({id})",
        "item_label": "Item: {name}",
        "selection_label": "Selection: {id}",
        "inventory_title": "Creative Inventory",
        "inventory_help": "Scroll to see more blocks",
        "item_fallback": "Item {id}",
        "block.1": "Green", "block.2": "Blue", "block.3": "Red",
        "block.4": "Yellow", "block.5": "Purple", "block.6": "Dirt",
        "block.7": "Wood", "block.8": "Grass", "block.9": "Stone",
        "block.10": "Glass", "block.11": "Water", "block.12": "Leaves",
        "block.13": "Sand", "block.14": "Dandelion", "block.15": "Rose",
        "block.16": "Lavender", "block.17": "Sunflower",
        "block.18": "Sunflower Top", "block.19": "Döner Spit",
        "block.20": "Sunflower Stem",
        "item.100": "Grass Rod",
    },
    "de": {
        "world_selection": "Weltenauswahl",
        "no_worlds": "Keine Welten vorhanden",
        "rename": "Name ändern",
        "play": "Spielen",
        "new_world": "Neue Welt",
        "default_world_name": "Welt {number}",
        "delete_world": "Welt löschen",
        "quit": "Beenden",
        "how_to_play": "Spielanleitung",
        "how_to_play_title": "Spielanleitung",
        "how_to_play_text": "WASD — Bewegen\nLeertaste — Springen / hochschwimmen\nSTRG — Sprinten\nSHIFT — Schleichen / abtauchen\nLinke Maustaste — Block abbauen\nRechte Maustaste — Block platzieren\nE — Kreativinventar\nL — Schaf erschaffen\nK — Anvisiertes Schaf entfernen\nI + K — Alle Schafe entfernen\nG — Gras-Angel auswählen\n1–9, 0, -, =, \\ — Blöcke auswählen\nF6 — Speichern  |  F7 — Laden\nR — Welt zurücksetzen\nESC — Menü",
        "world_count": "Welten: {count}/{maximum}",
        "seed": "Seed",
        "rename_title": "Weltnamen ändern",
        "save_name": "Name speichern",
        "cancel": "Abbrechen",
        "close": "Schließen",
        "empty_name": "Der Name darf nicht leer sein.",
        "save_name_failed": "Der Name konnte nicht gespeichert werden.",
        "language_button": "Sprache: {language}",
        "language_title": "Sprache auswählen",
        "language.en": "Englisch",
        "language.de": "Deutsch",
        "language.es": "Spanisch",
        "hud_help": "WASD Bewegen|Leertaste Springen|STRG Sprinten|SHIFT Schleichen|LMT Abbauen|RMT Platzieren|L Schaf|K Löschen|G Gras-Angel|1-9,0,-,=,\\ Blöcke|F6 Speichern|F7 Laden|R Zurücksetzen|ESC Menü",
        "block_label": "Block: {name} ({id})",
        "item_label": "Gegenstand: {name}",
        "selection_label": "Auswahl: {id}",
        "inventory_title": "Kreativinventar",
        "inventory_help": "Scrollen, um weitere Blöcke zu sehen",
        "item_fallback": "Gegenstand {id}",
        "block.1": "Grün", "block.2": "Blau", "block.3": "Rot",
        "block.4": "Gelb", "block.5": "Lila", "block.6": "Erde",
        "block.7": "Holz", "block.8": "Gras", "block.9": "Stein",
        "block.10": "Glas", "block.11": "Wasser", "block.12": "Blätter",
        "block.13": "Sand", "block.14": "Löwenzahn", "block.15": "Rose",
        "block.16": "Lavendel", "block.17": "Sonnenblume",
        "block.18": "Sonnenblumenoberteil", "block.19": "Döner-Drehspieß",
        "block.20": "Sonnenblumenstängel",
        "item.100": "Angel mit Gras",
    },
    "es": {
        "world_selection": "Selección de mundos",
        "no_worlds": "No hay mundos disponibles",
        "rename": "Cambiar nombre",
        "play": "Jugar",
        "new_world": "Nuevo mundo",
        "default_world_name": "Mundo {number}",
        "delete_world": "Eliminar mundo",
        "quit": "Salir",
        "how_to_play": "Cómo jugar",
        "how_to_play_title": "Cómo jugar",
        "how_to_play_text": "WASD — Moverse\nEspacio — Saltar / subir en el agua\nCTRL — Correr\nSHIFT — Agacharse / bajar en el agua\nClic izquierdo — Quitar bloque\nClic derecho — Colocar bloque\nE — Inventario creativo\nL — Crear oveja\nK — Eliminar oveja apuntada\nI + K — Eliminar todas las ovejas\nG — Seleccionar caña de hierba\n1–9, 0, -, =, \\ — Seleccionar bloques\nF6 — Guardar  |  F7 — Cargar\nR — Reiniciar mundo\nESC — Menú",
        "world_count": "Mundos: {count}/{maximum}",
        "seed": "Semilla",
        "rename_title": "Cambiar nombre del mundo",
        "save_name": "Guardar nombre",
        "cancel": "Cancelar",
        "close": "Cerrar",
        "empty_name": "El nombre no puede estar vacío.",
        "save_name_failed": "No se pudo guardar el nombre.",
        "language_button": "Idioma: {language}",
        "language_title": "Seleccionar idioma",
        "language.en": "Inglés",
        "language.de": "Alemán",
        "language.es": "Español",
        "hud_help": "WASD Mover|Espacio Saltar|CTRL Correr|SHIFT Agacharse|Clic izq. Quitar|Clic der. Colocar|L Oveja|K Eliminar|G Caña de hierba|1-9,0,-,=,\\ Bloques|F6 Guardar|F7 Cargar|R Reiniciar|ESC Menú",
        "block_label": "Bloque: {name} ({id})",
        "item_label": "Objeto: {name}",
        "selection_label": "Selección: {id}",
        "inventory_title": "Inventario creativo",
        "inventory_help": "Desplázate para ver más bloques",
        "item_fallback": "Objeto {id}",
        "block.1": "Verde", "block.2": "Azul", "block.3": "Rojo",
        "block.4": "Amarillo", "block.5": "Morado", "block.6": "Tierra",
        "block.7": "Madera", "block.8": "Césped", "block.9": "Piedra",
        "block.10": "Vidrio", "block.11": "Agua", "block.12": "Hojas",
        "block.13": "Arena", "block.14": "Diente de león", "block.15": "Rosa",
        "block.16": "Lavanda", "block.17": "Girasol",
        "block.18": "Parte superior del girasol", "block.19": "Asador de döner",
        "block.20": "Tallo de girasol",
        "item.100": "Caña con hierba",
    },
}


# New content keeps the same IDs and labels in every supported language.
_NEW_BLOCK_NAMES = {
    'en': ('Cobblestone', 'Bricks', 'Stone Bricks', 'Mossy Stone', 'Granite', 'Diorite',
           'Andesite', 'Obsidian', 'Marble', 'Sandstone', 'Red Sand', 'Gravel', 'Clay',
           'Snow', 'Ice', 'Oak Planks', 'Spruce Planks', 'Birch Planks', 'Dark Planks',
           'Birch Log', 'Coal Ore', 'Iron Ore', 'Copper Ore', 'Gold Ore', 'Diamond Ore',
           'Emerald Ore', 'Coal Block', 'Iron Block', 'Copper Block', 'Gold Block',
           'Diamond Block', 'Emerald Block', 'Bookshelf', 'Crate', 'Checkerboard',
           'White Concrete', 'Black Concrete', 'Orange Concrete', 'Cyan Concrete', 'Pink Concrete'),
    'de': ('Bruchstein', 'Ziegel', 'Steinziegel', 'Moosstein', 'Granit', 'Diorit',
           'Andesit', 'Obsidian', 'Marmor', 'Sandstein', 'Roter Sand', 'Kies', 'Ton',
           'Schnee', 'Eis', 'Eichenholzbretter', 'Fichtenholzbretter', 'Birkenholzbretter',
           'Dunkle Holzbretter', 'Birkenstamm', 'Kohleerz', 'Eisenerz', 'Kupfererz',
           'Golderz', 'Diamanterz', 'Smaragderz', 'Kohleblock', 'Eisenblock', 'Kupferblock',
           'Goldblock', 'Diamantblock', 'Smaragdblock', 'Bücherregal', 'Holzkiste',
           'Schachbrett', 'Weißer Beton', 'Schwarzer Beton', 'Oranger Beton', 'Türkiser Beton', 'Rosa Beton'),
    'es': ('Adoquín', 'Ladrillos', 'Ladrillos de piedra', 'Piedra musgosa', 'Granito',
           'Diorita', 'Andesita', 'Obsidiana', 'Mármol', 'Arenisca', 'Arena roja', 'Grava',
           'Arcilla', 'Nieve', 'Hielo', 'Tablones de roble', 'Tablones de abeto',
           'Tablones de abedul', 'Tablones oscuros', 'Tronco de abedul', 'Mineral de carbón',
           'Mineral de hierro', 'Mineral de cobre', 'Mineral de oro', 'Mineral de diamante',
           'Mineral de esmeralda', 'Bloque de carbón', 'Bloque de hierro', 'Bloque de cobre',
           'Bloque de oro', 'Bloque de diamante', 'Bloque de esmeralda', 'Librería', 'Caja',
           'Tablero de ajedrez', 'Hormigón blanco', 'Hormigón negro', 'Hormigón naranja',
           'Hormigón cian', 'Hormigón rosa'),
}
_CONTENT_LABELS = {
    'en': {
        'inventory_all': 'All', 'inventory_blocks': 'Blocks', 'inventory_items': 'Items',
        'inventory_help': 'Click to equip | Scroll or arrows: change page | Esc: close',
        'inventory_search': 'Search items…', 'inventory_no_matches': 'No matches',
        'quick_controls': 'E: Inventory   |   F5: Camera',
        'camera_help': 'F5 — First person / third person / front view',
        'item.101': 'Water Bucket', 'item.102': 'Empty Bucket', 'item.103': 'Sheep Spawn Egg',
        'item.104': 'Döner', 'item.105': 'Diamond Pickaxe', 'item.106': 'Tree Wand',
        'item_use.100': 'Hold to attract and steer sheep',
        'item_use.101': 'Right click: place water', 'item_use.102': 'Right click: collect water',
        'item_use.103': 'Right click: spawn a sheep', 'item_use.104': 'Right click: eat; eat 3 within 5 s to fly',
        'item_use.105': 'Right click: mine a 3x3 area', 'item_use.106': 'Right click on grass/dirt: grow a tree',
    },
    'de': {
        'inventory_all': 'Alles', 'inventory_blocks': 'Blöcke', 'inventory_items': 'Items',
        'inventory_help': 'Klicken: auswählen | Mausrad/Pfeile: Seite | Esc: schließen',
        'inventory_search': 'Suchen…', 'inventory_no_matches': 'Keine Treffer',
        'quick_controls': 'E: Inventar   |   F5: Kamera',
        'camera_help': 'F5 — Egoansicht / Third Person / Frontansicht',
        'item.101': 'Wassereimer', 'item.102': 'Leerer Eimer', 'item.103': 'Schaf-Spawn-Ei',
        'item.104': 'Döner', 'item.105': 'Diamantspitzhacke', 'item.106': 'Baumstab',
        'item_use.100': 'Halten: Schafe anlocken und steuern',
        'item_use.101': 'Rechtsklick: Wasser platzieren', 'item_use.102': 'Rechtsklick: Wasser aufnehmen',
        'item_use.103': 'Rechtsklick: Schaf erschaffen', 'item_use.104': 'Rechtsklick: essen; 3 in 5 s essen zum Fliegen',
        'item_use.105': 'Rechtsklick: 3x3 Fläche abbauen', 'item_use.106': 'Rechtsklick auf Gras/Erde: Baum pflanzen',
    },
    'es': {
        'inventory_all': 'Todo', 'inventory_blocks': 'Bloques', 'inventory_items': 'Objetos',
        'inventory_help': 'Clic: equipar | Rueda/flechas: página | Esc: cerrar',
        'inventory_search': 'Buscar…', 'inventory_no_matches': 'Sin resultados',
        'quick_controls': 'E: Inventario   |   F5: Cámara',
        'camera_help': 'F5 — Primera persona / tercera persona / vista frontal',
        'item.101': 'Cubo de agua', 'item.102': 'Cubo vacío', 'item.103': 'Huevo de oveja',
        'item.104': 'Döner', 'item.105': 'Pico de diamante', 'item.106': 'Vara de árboles',
        'item_use.100': 'Sostener: atraer y dirigir ovejas',
        'item_use.101': 'Clic derecho: colocar agua', 'item_use.102': 'Clic derecho: recoger agua',
        'item_use.103': 'Clic derecho: crear oveja', 'item_use.104': 'Clic derecho: comer; come 3 en 5 s para volar',
        'item_use.105': 'Clic derecho: minar un área de 3x3', 'item_use.106': 'Clic derecho en tierra/césped: plantar árbol',
    },
}
for _language, _names in _NEW_BLOCK_NAMES.items():
    TRANSLATIONS[_language].update({f'block.{bid}': name for bid, name in enumerate(_names, 21)})
    TRANSLATIONS[_language].update(_CONTENT_LABELS[_language])
    TRANSLATIONS[_language]['how_to_play_text'] = TRANSLATIONS[_language]['how_to_play_text'].replace(
        '\nF6', '\n' + _CONTENT_LABELS[_language]['camera_help'] + '\nF6')


_WARDROBE_LABELS = {
    'en': {
        'wardrobe': 'Dressing Room', 'wardrobe_preview': 'LIVE PREVIEW',
        'wardrobe_hint': 'Your character, your style. Pick colors or use + for a custom color.',
        'appearance_shirt': 'Shirt', 'appearance_pants': 'Pants', 'appearance_skin': 'Skin',
        'appearance_hair': 'Hair', 'appearance_shoes': 'Shoes', 'appearance_eyes': 'Eyes',
        'appearance_eye_shape': 'Eye shape', 'appearance_hair_style': 'Hairstyle',
        'appearance_square': 'Square', 'appearance_round': 'Round',
        'appearance_sleepy': 'Sleepy', 'appearance_angry': 'Angry',
        'appearance_short': 'Short', 'appearance_crest': 'Mohawk', 'appearance_bald': 'Bald',
        'appearance_reset': 'Reset look', 'appearance_save': 'Save look',
        'appearance_save_failed': 'Could not save. Your previous look is still active.',
        'turn_left': 'Turn left', 'turn_right': 'Turn right',
        'custom_color': 'Custom color: {part}', 'channel_red': 'Red',
        'channel_green': 'Green', 'channel_blue': 'Blue',
    },
    'de': {
        'wardrobe': 'Ankleidezimmer', 'wardrobe_preview': 'LIVE-VORSCHAU',
        'wardrobe_hint': 'Dein Charakter, dein Stil. Farben wählen oder mit + selbst mischen.',
        'appearance_shirt': 'Oberteil', 'appearance_pants': 'Hose', 'appearance_skin': 'Haut',
        'appearance_hair': 'Haare', 'appearance_shoes': 'Schuhe', 'appearance_eyes': 'Augen',
        'appearance_eye_shape': 'Augenform', 'appearance_hair_style': 'Frisur',
        'appearance_square': 'Eckig', 'appearance_round': 'Rund',
        'appearance_sleepy': 'Müde', 'appearance_angry': 'Wütend',
        'appearance_short': 'Kurz', 'appearance_crest': 'Irokese', 'appearance_bald': 'Kahl',
        'appearance_reset': 'Zurücksetzen', 'appearance_save': 'Look speichern',
        'appearance_save_failed': 'Speichern fehlgeschlagen. Dein bisheriger Look bleibt aktiv.',
        'turn_left': 'Nach links', 'turn_right': 'Nach rechts',
        'custom_color': 'Eigene Farbe: {part}', 'channel_red': 'Rot',
        'channel_green': 'Grün', 'channel_blue': 'Blau',
    },
    'es': {
        'wardrobe': 'Vestidor', 'wardrobe_preview': 'VISTA PREVIA',
        'wardrobe_hint': 'Tu personaje, tu estilo. Elige colores o usa + para crear uno.',
        'appearance_shirt': 'Camiseta', 'appearance_pants': 'Pantalón', 'appearance_skin': 'Piel',
        'appearance_hair': 'Pelo', 'appearance_shoes': 'Zapatos', 'appearance_eyes': 'Ojos',
        'appearance_eye_shape': 'Forma de ojos', 'appearance_hair_style': 'Peinado',
        'appearance_square': 'Cuadrados', 'appearance_round': 'Redondos',
        'appearance_sleepy': 'Cansados', 'appearance_angry': 'Enfadados',
        'appearance_short': 'Corto', 'appearance_crest': 'Cresta', 'appearance_bald': 'Calvo',
        'appearance_reset': 'Restablecer', 'appearance_save': 'Guardar estilo',
        'appearance_save_failed': 'No se pudo guardar. Tu estilo anterior sigue activo.',
        'turn_left': 'Izquierda', 'turn_right': 'Derecha',
        'custom_color': 'Color propio: {part}', 'channel_red': 'Rojo',
        'channel_green': 'Verde', 'channel_blue': 'Azul',
    },
}
for _language, _labels in _WARDROBE_LABELS.items():
    TRANSLATIONS[_language].update(_labels)


_MATERIAL_NAMES = {
    'en': ('Stick', 'Plant Fiber', 'Coal', 'Iron Ingot', 'Copper Ingot', 'Gold Ingot',
           'Diamond', 'Emerald', 'Clay Ball', 'Flour', 'Flatbread', 'Meme Meat', 'Leather',
           'Paper', 'Red Dye', 'Blue Dye', 'Yellow Dye', 'Ice Shard', 'Seeds', 'Meme Crystal'),
    'de': ('Stock', 'Pflanzenfaser', 'Kohle', 'Eisenbarren', 'Kupferbarren', 'Goldbarren',
           'Diamant', 'Smaragd', 'Tonklumpen', 'Mehl', 'Fladenbrot', 'Meme-Fleisch', 'Leder',
           'Papier', 'Roter Farbstoff', 'Blauer Farbstoff', 'Gelber Farbstoff', 'Eissplitter',
           'Samen', 'Meme-Kristall'),
    'es': ('Palo', 'Fibra vegetal', 'Carbón', 'Lingote de hierro', 'Lingote de cobre', 'Lingote de oro',
           'Diamante', 'Esmeralda', 'Bola de arcilla', 'Harina', 'Pan plano', 'Carne meme', 'Cuero',
           'Papel', 'Tinte rojo', 'Tinte azul', 'Tinte amarillo', 'Fragmento de hielo', 'Semillas', 'Cristal meme'),
}
_CRAFT_LABELS = {
    'en': {
        'mode.creative': 'Meme Creator', 'mode.survival': 'Döner Survival',
        'mode_help.creative': 'Unlimited building materials\nF: toggle flight',
        'mode_help.survival': 'Gather, craft and build\nFinite supplies, health and hunger',
        'choose_mode': 'Choose your game mode', 'stock_tab': 'Supplies', 'recipes_tab': 'Recipes',
        'craft_action': 'Craft', 'ingredients': 'Ingredients: owned / needed',
        'unlimited': 'Unlimited', 'missing_ingredients': 'Missing ingredients',
        'crafted': 'Crafted: {count} x {name}',
        'survival_inventory_help': 'Click to equip | Recipes: craft | Scroll: pages | Esc: close',
        'survival_status': 'Health {health}/20 | Food {hunger}/20',
        'material_help': 'Crafting material: see Recipes',
        'bread_help': 'Right click: eat and restore food',
    },
    'de': {
        'mode.creative': 'Meme-Schöpfer', 'mode.survival': 'Döner-Überleben',
        'mode_help.creative': 'Unbegrenzt bauen\nF: Fliegen ein/aus',
        'mode_help.survival': 'Sammeln, craften und bauen\nBegrenzter Vorrat, Leben und Hunger',
        'choose_mode': 'Wähle deinen Spielmodus', 'stock_tab': 'Vorrat', 'recipes_tab': 'Rezepte',
        'craft_action': 'Herstellen', 'ingredients': 'Zutaten: vorhanden / benötigt',
        'unlimited': 'Unbegrenzt', 'missing_ingredients': 'Zutaten fehlen',
        'crafted': 'Hergestellt: {count} x {name}',
        'survival_inventory_help': 'Klicken: auswählen | Rezepte: craften | Mausrad: Seiten | Esc: schließen',
        'survival_status': 'Leben {health}/20 | Sättigung {hunger}/20',
        'material_help': 'Crafting-Zutat: siehe Rezepte',
        'bread_help': 'Rechtsklick: essen und Sättigung auffüllen',
    },
    'es': {
        'mode.creative': 'Creador Meme', 'mode.survival': 'Supervivencia Döner',
        'mode_help.creative': 'Construcción ilimitada\nF: activar/desactivar vuelo',
        'mode_help.survival': 'Recoge, fabrica y construye\nRecursos limitados, vida y hambre',
        'choose_mode': 'Elige tu modo de juego', 'stock_tab': 'Recursos', 'recipes_tab': 'Recetas',
        'craft_action': 'Fabricar', 'ingredients': 'Ingredientes: tienes / necesitas',
        'unlimited': 'Ilimitado', 'missing_ingredients': 'Faltan ingredientes',
        'crafted': 'Fabricado: {count} x {name}',
        'survival_inventory_help': 'Clic: equipar | Recetas: fabricar | Rueda: páginas | Esc: cerrar',
        'survival_status': 'Vida {health}/20 | Comida {hunger}/20',
        'material_help': 'Material de fabricación: ver Recetas',
        'bread_help': 'Clic derecho: comer y recuperar comida',
    },
}
for _language, _names in _MATERIAL_NAMES.items():
    TRANSLATIONS[_language].update(_CRAFT_LABELS[_language])
    for _iid, _name in enumerate(_names, 107):
        TRANSLATIONS[_language][f'item.{_iid}'] = _name
        TRANSLATIONS[_language][f'item_use.{_iid}'] = _CRAFT_LABELS[_language][
            'bread_help' if _iid == 117 else 'material_help']
    TRANSLATIONS[_language]['how_to_play_text'] = TRANSLATIONS[_language]['how_to_play_text'].replace(
        next(line for line in TRANSLATIONS[_language]['how_to_play_text'].split('\n') if line.startswith('E ')),
        {'en': 'E — Supplies and crafting recipes', 'de': 'E — Vorrat und Crafting-Rezepte',
         'es': 'E — Recursos y recetas de fabricación'}[_language])
    TRANSLATIONS[_language]['how_to_play_text'] += '\n' + {
        'en': 'F — Flight in Meme Creator', 'de': 'F — Fliegen im Meme-Schöpfer-Modus',
        'es': 'F — Vuelo en Creador Meme'}[_language]


from blocks.block_definitions import PURPLE_BLOCKS, PURPLE_ITEMS, CONDENSATE_ID, ITEM_CONDENSATE_BUCKET_ID
from blocks.block_definitions import CHAIR_IDS, TABLE_IDS, PICKAXE_IDS, DONER_BED_ID, DONER_BED_HEAD_ID, ITEM_MEAT_ID

for _language, _materials, _pickaxe, _use, _bed, _food in (
    ('en', ('Wooden', 'Stone', 'Copper', 'Iron', 'Gold', 'Diamond', 'Emerald'), 'Pickaxe',
     'Left click: mine | Right click: mine (diamond and above: 3 x 3)', 'Doner Sleeping Bag', 'Right click: eat'),
    ('de', ('Holz', 'Stein', 'Kupfer', 'Eisen', 'Gold', 'Diamant', 'Smaragd'), 'Spitzhacke',
     'Linksklick: abbauen | Rechtsklick: abbauen (ab Diamant: 3 x 3)', 'Döner-Schlafsack', 'Rechtsklick: essen'),
    ('es', ('Madera', 'Piedra', 'Cobre', 'Hierro', 'Oro', 'Diamante', 'Esmeralda'), 'Pico',
     'Clic izquierdo: minar | Clic derecho: minar (desde diamante: 3 x 3)', 'Saco de dormir Döner', 'Clic derecho: comer'),
):
    for _iid, _material in zip(PICKAXE_IDS, _materials):
        TRANSLATIONS[_language][f'item.{_iid}'] = f'{_material}-{_pickaxe}' if _language == 'de' else f'{_material} {_pickaxe}'
        TRANSLATIONS[_language][f'item_use.{_iid}'] = _use
    TRANSLATIONS[_language][f'block.{DONER_BED_ID}'] = _bed
    TRANSLATIONS[_language][f'block.{DONER_BED_HEAD_ID}'] = _bed
    TRANSLATIONS[_language][f'item_use.{ITEM_MEAT_ID}'] = _food

for _language, _prefix, _world, _shadow, _fluid, _bucket, _hint in (
    ('en', 'Purple ', 'Overworld', 'Violet Rift', 'Bose-Einstein Condensate',
     'Condensate Bucket', 'One black 1 x 3 rift per world in the border: enter it to travel and return.'),
    ('de', 'Lila: ', 'Oberwelt', 'Violette Schattenwelt', 'Bose-Einstein-Kondensat',
     'Kondensat-Eimer', 'Ein schwarzer 1 x 3 Riss pro Welt an der Grenze: hineingehen zum Wechseln und Zurückkehren.'),
    ('es', 'Violeta: ', 'Mundo normal', 'Mundo de sombras violeta', 'Condensado de Bose-Einstein',
     'Cubo de condensado', 'Una grieta negra de 1 x 3 por mundo en el borde: entra para viajar y regresar.'),
):
    _labels = TRANSLATIONS[_language]
    _labels.update({'dimension.overworld': _world, 'dimension.shadow': _shadow,
                    'inventory_shadow': _shadow, f'block.{CONDENSATE_ID}': _fluid,
                    f'item.{ITEM_CONDENSATE_BUCKET_ID}': _bucket,
                    f'item_use.{ITEM_CONDENSATE_BUCKET_ID}': _labels['item_use.101']})
    for _base, _variant in PURPLE_BLOCKS.items():
        if _variant != CONDENSATE_ID:
            _labels[f'block.{_variant}'] = _prefix + _labels.get(f'block.{_base}', str(_base))
    for _base, _variant in PURPLE_ITEMS.items():
        if f'item.{_base}' not in _labels:
            continue
        _labels[f'item.{_variant}'] = _prefix + _labels[f'item.{_base}']
        _labels[f'item_use.{_variant}'] = _labels[f'item_use.{_base}']
    _labels['how_to_play_text'] += '\n' + _hint
    _labels['condensate_cold'] = {
        'en': 'Cold {percent}%', 'de': 'Kälte {percent}%', 'es': 'Frío {percent}%'}[_language]
    _labels[f'item_use.{ITEM_CONDENSATE_BUCKET_ID}'] = {
        'en': 'Right click: place condensate', 'de': 'Rechtsklick: Kondensat platzieren',
        'es': 'Clic derecho: colocar condensado'}[_language]
    _labels['item_use.102'] = {
        'en': 'Right click: collect water or condensate',
        'de': 'Rechtsklick: Wasser oder Kondensat aufnehmen',
        'es': 'Clic derecho: recoger agua o condensado'}[_language]


for _language, _protection, _use, _rules in (
    ('en', 'Frost/fall protection + 50% damage resistance: {seconds}s',
     'Right click: eat; 30s frost/fall protection + 50% less damage',
     'Survival: falls over 3 blocks hurt; full condensate cold causes frost damage.\nNatural blocks must be gathered; processed blocks can be crafted.'),
    ('de', 'Frost-/Fallschutz + 50% weniger Schaden: {seconds}s',
     'Rechtsklick: essen; 30s Frost-/Fallschutz + 50% weniger Schaden',
     'Überleben: Stürze über 3 Blöcke schaden; volle Kondensat-Kälte verursacht Frostschaden.\nNatürliche Blöcke sammeln; verarbeitete Blöcke craften.'),
    ('es', 'Protección frío/caídas + 50% menos daño: {seconds}s',
     'Clic derecho: comer; 30s de protección frío/caídas + 50% menos daño',
     'Supervivencia: caer más de 3 bloques daña; el frío máximo del condensado causa daño.\nRecoge los bloques naturales; fabrica los bloques procesados.'),
):
    TRANSLATIONS[_language]['purple_doner_protection'] = _protection
    TRANSLATIONS[_language]['alternative_recipe'] = {'en': 'Or:', 'de': 'Oder:', 'es': 'O:'}[_language]
    TRANSLATIONS[_language]['item_use.128'] = _use
    TRANSLATIONS[_language]['how_to_play_text'] += '\n' + _rules


_SURVIVAL_LABELS = {
    'en': {
        'phase_day': 'Day', 'phase_night': 'Night',
        'tool_durability': 'Durability: {remaining}/{maximum}',
        'food_freshness': 'Fresh for {minutes} min of play',
        'food_spoiled': '{count} x {name} spoiled', 'tool_broken': '{name} broke',
        'need_pickaxe': 'Requires {name} or better',
        'bed_help': 'Place on two solid blocks; right click at night to sleep',
        'bed_needs_space': 'The sleeping bag needs two free blocks and headroom',
        'bed_too_far': 'Move closer to the sleeping bag',
        'sleep_only_night': 'You can sleep at night', 'slept': 'Well rested. Good morning!',
        'survival_rules': 'Pickaxes: Wood > Stone > Copper > Iron > Gold > Diamond > Emerald > Purple tools.\nTools wear out when used. Food spoils after 60 minutes of active play; menus pause the clock.\nNight: zombie sheep bite; red sheep explode on the ground. Left click to fight.\nCraft a Doner Sleeping Bag, place it, then right click it at night to skip to morning.',
    },
    'de': {
        'phase_day': 'Tag', 'phase_night': 'Nacht',
        'tool_durability': 'Haltbarkeit: {remaining}/{maximum}',
        'food_freshness': 'Noch {minutes} Spielminuten frisch',
        'food_spoiled': '{count} x {name} verdorben', 'tool_broken': '{name} ist zerbrochen',
        'need_pickaxe': 'Benötigt {name} oder besser',
        'bed_help': 'Auf zwei feste Blöcke setzen; nachts rechtsklicken zum Schlafen',
        'bed_needs_space': 'Der Schlafsack braucht zwei freie Blöcke und Platz darüber',
        'bed_too_far': 'Geh näher an den Schlafsack',
        'sleep_only_night': 'Schlafen geht nachts', 'slept': 'Ausgeschlafen. Guten Morgen!',
        'survival_rules': 'Spitzhacken: Holz > Stein > Kupfer > Eisen > Gold > Diamant > Smaragd > Lila-Werkzeuge.\nWerkzeuge nutzen sich ab. Essen verdirbt nach 60 Minuten aktiver Spielzeit; Menüs pausieren die Zeit.\nNachts: Zombie-Schafe beißen; rote Schafe explodieren am Boden. Linksklick zum Kämpfen.\nDöner-Schlafsack craften, platzieren und nachts rechtsklicken: weiterschlafen bis zum Morgen.',
    },
    'es': {
        'phase_day': 'Día', 'phase_night': 'Noche',
        'tool_durability': 'Durabilidad: {remaining}/{maximum}',
        'food_freshness': 'Fresco durante {minutes} min de juego',
        'food_spoiled': '{count} x {name} caducó', 'tool_broken': '{name} se rompió',
        'need_pickaxe': 'Requiere {name} o mejor',
        'bed_help': 'Coloca sobre dos bloques sólidos; clic derecho por la noche para dormir',
        'bed_needs_space': 'El saco necesita dos bloques libres y espacio arriba',
        'bed_too_far': 'Acércate al saco de dormir',
        'sleep_only_night': 'Puedes dormir por la noche', 'slept': '¡Buenos días!',
        'survival_rules': 'Picos: Madera > Piedra > Cobre > Hierro > Oro > Diamante > Esmeralda > herramientas violetas.\nLas herramientas se desgastan. La comida caduca tras 60 minutos de juego activo; los menús pausan el reloj.\nDe noche las ovejas zombis atacan y las rojas explotan en el suelo. Clic izquierdo para luchar.\nFabrica un saco Döner y haz clic derecho por la noche para saltar hasta la mañana.',
    },
}
for _language, _labels in _SURVIVAL_LABELS.items():
    TRANSLATIONS[_language].update(_labels)
    TRANSLATIONS[_language]['how_to_play_text'] += '\n' + _labels['survival_rules']


from blocks.block_definitions import ITEM_ROTTEN_DONER_ID, ITEM_EXPLOSIVE_DONER_ID
for _language, _rotten, _explosive, _rotten_help, _explosive_help, _mining, _eating, _torch in (
    ('en', 'Rotten Doner', 'Explosive Doner', 'Eating costs 1 health', 'Eating kills you',
     'Mining…', 'Eating…', 'T — Flashlight on/off'),
    ('de', 'Verrotteter Döner', 'Explosiver Döner', 'Essen verursacht 1 Lebenspunkt Schaden', 'Essen tötet dich',
     'Abbauen…', 'Essen…', 'T — Taschenlampe an/aus'),
    ('es', 'Döner podrido', 'Döner explosivo', 'Comer quita 1 de vida', 'Comer te mata',
     'Minando…', 'Comiendo…', 'T — Encender/apagar linterna'),
):
    TRANSLATIONS[_language].update({
        f'item.{ITEM_ROTTEN_DONER_ID}': _rotten,
        f'item.{ITEM_EXPLOSIVE_DONER_ID}': _explosive,
        f'item_use.{ITEM_ROTTEN_DONER_ID}': _rotten_help,
        f'item_use.{ITEM_EXPLOSIVE_DONER_ID}': _explosive_help,
        'action_mine': _mining, 'action_eat': _eating,
    })
    TRANSLATIONS[_language]['how_to_play_text'] += '\n' + _torch
    TRANSLATIONS[_language]['hud_help'] += ' | ' + _torch

for _language, _hold, _light_on, _light_off in (
    ('en', 'Hold left mouse: mine | Hold right mouse: eat (doners are instant)', 'Flashlight on', 'Flashlight off'),
    ('de', 'Linke Maustaste halten: abbauen | Rechte Maustaste halten: essen (Döner sofort)', 'Taschenlampe an', 'Taschenlampe aus'),
    ('es', 'Mantener clic izquierdo: minar | Mantener clic derecho: comer (döner al instante)', 'Linterna encendida', 'Linterna apagada'),
):
    TRANSLATIONS[_language]['how_to_play_text'] += '\n' + _hold
    TRANSLATIONS[_language].update({'flashlight_on': _light_on, 'flashlight_off': _light_off})


for _language, _names, _hit, _hint in (
    ('en', ('Clear', 'Cloudy', 'Rain', 'Thunderstorm', 'Fog'), 'Struck by lightning: 8 damage',
     'Weather changes naturally. Solid roofs protect against rain and lightning.'),
    ('de', ('Klar', 'Bewölkt', 'Regen', 'Gewitter', 'Nebel'), 'Vom Blitz getroffen: 8 Schaden',
     'Das Wetter wechselt zufällig. Feste Dächer schützen vor Regen und Blitzen.'),
    ('es', ('Despejado', 'Nublado', 'Lluvia', 'Tormenta', 'Niebla'), 'Impacto de rayo: 8 de daño',
     'El tiempo cambia al azar. Los techos sólidos protegen de lluvia y rayos.'),
):
    for _kind, _name in zip(('clear', 'cloudy', 'rain', 'storm', 'fog'), _names):
        TRANSLATIONS[_language]['weather.' + _kind] = _name
    TRANSLATIONS[_language]['lightning_hit'] = _hit
    TRANSLATIONS[_language]['how_to_play_text'] += '\n' + _hint


for _language, _chairs, _tables, _labels in (
    ('de', ('Holzstuhl', 'Holzstuhl (lila)'), ('Holztisch', 'Holztisch (lila)'), dict(
        chair_help='Rechtsklick zum Hinsetzen',
        chair_controls='Umschalt, Leertaste oder Rechtsklick zum Aufstehen',
        chair_too_far='Geh näher an den Stuhl.',
        chair_needs_space='Um den Stuhl herum fehlt Platz zum Sitzen oder Aufstehen.')),
    ('en', ('Wooden chair', 'Wooden chair (purple)'), ('Wooden table', 'Wooden table (purple)'), dict(
        chair_help='Right click to sit',
        chair_controls='Shift, Space or right click to stand up',
        chair_too_far='Move closer to the chair.',
        chair_needs_space='Leave enough room around the chair to sit and stand up.')),
    ('es', ('Silla de madera', 'Silla de madera (morada)'), ('Mesa de madera', 'Mesa de madera (morada)'), dict(
        chair_help='Haz clic derecho para sentarte',
        chair_controls='Mayús, espacio o clic derecho para levantarte',
        chair_too_far='Acércate a la silla.',
        chair_needs_space='Deja espacio alrededor de la silla para sentarte y levantarte.')),
):
    for _bid in CHAIR_IDS:
        TRANSLATIONS[_language][f'block.{_bid}'] = _chairs[0 if _bid in PURPLE_BLOCKS else 1]
    for _bid, _name in zip(TABLE_IDS, _tables):
        TRANSLATIONS[_language][f'block.{_bid}'] = _name
    TRANSLATIONS[_language].update(_labels)
    TRANSLATIONS[_language]['how_to_play_text'] += '\n' + _labels['chair_help'] + ' | ' + _labels['chair_controls']


def content_name(iid):
    from blocks.block_definitions import BLOCK_DEFS
    return block_name(iid) if iid in BLOCK_DEFS else item_name(iid)


def _load_language():
    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as settings_file:
            language = json.load(settings_file).get("language", DEFAULT_LANGUAGE)
            if language in SUPPORTED_LANGUAGES:
                return language
    except (OSError, ValueError, AttributeError):
        pass
    return DEFAULT_LANGUAGE


current_language = _load_language()


def t(key, **values):
    text = TRANSLATIONS[current_language].get(key, TRANSLATIONS[DEFAULT_LANGUAGE].get(key, key))
    return text.format(**values) if values else text


def block_name(block_id):
    return t(f"block.{block_id}")


def item_name(item_id):
    key = f"item.{item_id}"
    translated = t(key)
    return translated if translated != key else t("item_fallback", id=item_id)


def language_name(language=None):
    return t(f"language.{language or current_language}")


def sorted_language_choices():
    return sorted(
        ((code, language_name(code)) for code in SUPPORTED_LANGUAGES),
        key=lambda choice: choice[1].casefold(),
    )


def set_language(language):
    global current_language
    if language not in SUPPORTED_LANGUAGES:
        return False
    current_language = language

    settings = {}
    try:
        if os.path.exists(SETTINGS_PATH):
            with open(SETTINGS_PATH, "r", encoding="utf-8") as settings_file:
                loaded = json.load(settings_file)
                if isinstance(loaded, dict):
                    settings = loaded
    except (OSError, ValueError):
        pass

    settings["language"] = language
    try:
        with open(SETTINGS_PATH, "w", encoding="utf-8") as settings_file:
            json.dump(settings, settings_file, ensure_ascii=False, indent=2)
    except OSError:
        return False
    return True


# Streaming-world settings and natural materials.
for _language, _distance, _value, _eclipse, _biomes, _blocks in (
    ('de', 'Renderdistanz (F8)', '{chunks} Chunks / {blocks} Blöcke Radius', 'Sonnenfinsternis',
     ('Grasland', 'Wald', 'Wüste', 'Schneegebirge', 'Dönerlandschaft', 'Tafelberge', 'Sumpf', 'Kirschhain', 'Taiga'),
     ('Fichtenstamm', 'Dunkler Stamm', 'Kirschstamm', 'Fichtennadeln', 'Birkenlaub', 'Kirschblüten', 'Dönerboden', 'Dönerfels', 'Kaktus', 'Dunkles Laub')),
    ('en', 'Render distance (F8)', '{chunks} chunks / {blocks} block radius', 'Solar eclipse',
     ('Grasslands', 'Forest', 'Desert', 'Snowy mountains', 'Doner lands', 'Badlands', 'Marsh', 'Cherry grove', 'Taiga'),
     ('Spruce log', 'Dark log', 'Cherry log', 'Spruce needles', 'Birch leaves', 'Cherry blossoms', 'Doner soil', 'Doner rock', 'Cactus', 'Dark leaves')),
    ('es', 'Distancia de renderizado (F8)', '{chunks} chunks / {blocks} bloques de radio', 'Eclipse solar',
     ('Pradera', 'Bosque', 'Desierto', 'Montañas nevadas', 'Tierras de doner', 'Mesetas', 'Pantano', 'Cerezal', 'Taiga'),
     ('Tronco de abeto', 'Tronco oscuro', 'Tronco de cerezo', 'Hojas de abeto', 'Hojas de abedul', 'Flores de cerezo', 'Suelo de doner', 'Roca de doner', 'Cactus', 'Hojas oscuras')),
):
    from world.terrain import BIOMES
    from blocks.block_definitions import SNOW_LAYER_IDS, purple_content
    _translations = TRANSLATIONS[_language]
    _translations.update(render_distance=_distance, render_distance_value=_value, solar_eclipse=_eclipse)
    for _key, _name in zip(BIOMES, _biomes):
        _translations['biome.'+_key] = _name
    for _bid, _name in zip((*range(63, 72), 80), _blocks):
        _translations[f'block.{_bid}'] = _name
        _translations[f'block.{purple_content(_bid)}'] = _name + (' (lila)' if _language == 'de' else ' (purple)')
    for _layers, _bid in enumerate(SNOW_LAYER_IDS, 1):
        _name = {'de': 'Schneeschicht', 'en': 'Snow layer', 'es': 'Capa de nieve'}[_language] + f' ({_layers}/8)'
        _translations[f'block.{_bid}'] = _name
        _translations[f'block.{purple_content(_bid)}'] = _name + (' (lila)' if _language == 'de' else ' (purple)')
    _translations['how_to_play_text'] += '\nF8 — ' + _distance


# Ocean exploration and usable building parts, including all saved state variants.
from blocks.block_definitions import EXPANSION_BLOCKS, EXPANSION_ITEMS
_OCEAN_NAMES = {
    'de': ('Lava', 'Basalt', 'Bimsstein', 'Magma', 'Schwefelerz', 'Rosa Koralle', 'Blaue Koralle',
           'Goldkoralle', 'Kelp', 'Seegras', 'Meereslaterne', 'Hydrothermalquelle', 'Risssockel',
           'Erwachter Risssockel', 'Seepockenstein', 'Perlmuscheln', 'Leiter', 'Eichenzaun',
           'Eichenstufe', 'Steintreppe', 'Laterne', 'Eichentür', 'Eichentür', 'Offene Eichentür',
           'Offene Eichentür', 'Tür oben', 'Tür oben', 'Offene Tür oben', 'Offene Tür oben',
           'Eichenfalltür', 'Offene Eichenfalltür', 'Zauntor', 'Offenes Zauntor', 'Schatzkiste', 'Antikes Relikt'),
    'es': ('Lava', 'Basalto', 'Piedra pómez', 'Magma', 'Mineral de azufre', 'Coral rosa', 'Coral azul',
           'Coral dorado', 'Alga kelp', 'Hierba marina', 'Linterna marina', 'Fuente hidrotermal',
           'Altar de grieta', 'Altar despierto', 'Piedra con percebes', 'Ostras de perlas', 'Escalera',
           'Valla de roble', 'Losa de roble', 'Escaleras de piedra', 'Linterna', 'Puerta de roble',
           'Puerta de roble', 'Puerta abierta', 'Puerta abierta', 'Puerta superior', 'Puerta superior',
           'Puerta superior abierta', 'Puerta superior abierta', 'Trampilla de roble', 'Trampilla abierta',
           'Portón', 'Portón abierto', 'Cofre del tesoro', 'Reliquia antigua'),
}
_OCEAN_ITEM_NAMES = {
    'en': ('Boat', 'Rift shard', 'Sulfur', 'Pearl', 'Lava bucket', 'Raw fish', 'Dried kelp', 'Diving helmet'),
    'de': ('Boot', 'Rissscherbe', 'Schwefel', 'Perle', 'Lavaeimer', 'Roher Fisch', 'Getrockneter Kelp', 'Taucherhelm'),
    'es': ('Barca', 'Fragmento de grieta', 'Azufre', 'Perla', 'Cubo de lava', 'Pescado crudo', 'Alga seca', 'Casco de buceo'),
}
_OCEAN_BIOME_NAMES = {
    'en': ('Coral reef', 'Kelp forest', 'Deep ocean', 'Submarine volcano', 'Volcanic peaks'),
    'de': ('Korallenriff', 'Kelpwald', 'Tiefsee', 'Unterwasservulkan', 'Vulkanberge'),
    'es': ('Arrecife de coral', 'Bosque de algas', 'Océano profundo', 'Volcán submarino', 'Cumbres volcánicas'),
}
_OCEAN_MESSAGES = {
    'en': ('Air: {seconds}s', 'Right click a boat to board. W/S paddle, A/D steer, Shift dismount.',
           'Place boats on open water.', 'Treasure salvaged: metals, pearls and a crystal.',
           'The rift is open. Walk through the purple arch; the return altar opens too.',
           'Use the shard on the original altar of a rare rift sanctum.', 'Repair the obsidian arch first.',
           'This rift is already open.', 'The volcano is erupting!', 'Submarine eruption: hot lava and rising plumes!',
           'The volcano rumbles…'),
    'de': ('Luft: {seconds}s', 'Rechtsklick aufs Boot: einsteigen. W/S rudern, A/D lenken, Shift aussteigen.',
           'Boote auf einer freien Wasserfläche platzieren.', 'Schatz geborgen: Metalle, Perlen und ein Kristall.',
           'Der Riss ist offen. Durch den lila Bogen gehen; der Rückweg ist ebenfalls offen.',
           'Die Scherbe gehört auf den ursprünglichen Sockel eines seltenen Rissheiligtums.',
           'Repariere zuerst den Obsidianbogen.', 'Dieser Riss ist bereits offen.', 'Der Vulkan bricht aus!',
           'Unterwasserausbruch: heiße Lava und aufsteigende Wolken!', 'Der Vulkan grollt…'),
    'es': ('Aire: {seconds}s', 'Clic en la barca: subir. W/S remar, A/D girar, Shift bajar.',
           'Coloca barcas en agua despejada.', 'Tesoro recuperado: metales, perlas y un cristal.',
           'La grieta está abierta. Cruza el arco violeta; el regreso también está abierto.',
           'Usa el fragmento en el altar original de un santuario raro.', 'Repara el arco de obsidiana primero.',
           'Esta grieta ya está abierta.', '¡El volcán está en erupción!', '¡Erupción submarina: lava y fumarolas!',
           'El volcán retumba…'),
}
for _language in SUPPORTED_LANGUAGES:
    _labels = TRANSLATIONS[_language]
    _names = _OCEAN_NAMES.get(_language, tuple(name.replace('_', ' ').title() for _, name, _, _ in EXPANSION_BLOCKS))
    for (_bid, _name, _rgb, _style), _translated in zip(EXPANSION_BLOCKS, _names):
        _labels[f'block.{_bid}'] = _translated
        _labels[f'block.{purple_content(_bid)}'] = _translated + (' (lila)' if _language == 'de' else ' (purple)') if _bid != 600 else _translated
    for _iid, _translated in zip(EXPANSION_ITEMS, _OCEAN_ITEM_NAMES[_language]):
        _labels[f'item.{_iid}'] = _translated
        _labels[f'item_use.{_iid}'] = {
            'en': 'Crafting material', 'de': 'Handwerksmaterial', 'es': 'Material de fabricación'}[_language]
        if purple_content(_iid) != _iid:
            _labels[f'item.{purple_content(_iid)}'] = _translated + (' (lila)' if _language == 'de' else ' (purple)')
            _labels[f'item_use.{purple_content(_iid)}'] = _labels[f'item_use.{_iid}']
    for _key, _translated in zip(('coral_reef', 'kelp_forest', 'deep_ocean', 'underwater_volcano', 'volcanic_peaks'), _OCEAN_BIOME_NAMES[_language]):
        _labels['biome.'+_key] = _translated
    for _key, _translated in zip(('air_supply', 'boat_controls', 'boat_needs_water', 'cache_opened', 'rift_opened',
                                  'rift_needs_sanctum', 'rift_arch_broken', 'rift_already_open', 'volcano_eruption',
                                  'submarine_eruption', 'volcano_rumbling'), _OCEAN_MESSAGES[_language]):
        _labels[_key] = _translated
    _uses = {
        'en': ('Right click water: launch; click boat: board; Shift: dismount; left click: recover',
               'Right click a rare rift altar: open a permanent portal', 'Right click: place lava',
               'Hold right click: eat', 'Keep in inventory: more than twice the diving air'),
        'de': ('Rechtsklick auf Wasser: aussetzen; Boot anklicken: einsteigen; Shift: aussteigen; Linksklick: einsammeln',
               'Rechtsklick auf seltenen Risssockel: dauerhaftes Portal öffnen', 'Rechtsklick: Lava platzieren',
               'Rechtsklick halten: essen', 'Im Inventar tragen: mehr als doppelte Tauchzeit'),
        'es': ('Clic en agua: colocar; clic en barca: subir; Shift: bajar; clic izquierdo: recuperar',
               'Clic en altar raro: abrir portal permanente', 'Clic derecho: colocar lava',
               'Mantener clic derecho: comer', 'Llevar en inventario: más del doble de aire'),
    }[_language]
    for _iid, _use in zip((140, 141, 144, 145, 146, 147), (_uses[0], _uses[1], _uses[2], _uses[3], _uses[3], _uses[4])):
        _labels[f'item_use.{_iid}'] = _use
    _labels['how_to_play_text'] += '\n' + _labels['boat_controls'] + '\n' + _labels['rift_needs_sanctum']

# Electricity and the local command chat.
_POWER_NAMES = {
    'en': ('Cable', 'Battery block', 'Solar panel', 'Coal generator', 'Power switch',
           'Electric lamp', 'Charging station', 'Electric heater', 'Energy meter'),
    'de': ('Kabel', 'Akkublock', 'Solarpanel', 'Kohlegenerator', 'Stromschalter',
           'Elektrische Lampe', 'Ladestation', 'Elektrische Heizung', 'Energiemessgerät'),
    'es': ('Cable', 'Batería', 'Panel solar', 'Generador de carbón', 'Interruptor',
           'Lámpara eléctrica', 'Cargador', 'Calefactor eléctrico', 'Medidor de energía'),
}
_POWER_HELP = {
    'en': ('Connects devices on all six faces.', 'Stores 1200 J; charges from connected generators.',
           '8 W in daylight and open sky; roofs stop generation.', 'Right click with coal in inventory: 120s of 12 W per coal.',
           'Right click: connect or disconnect the circuit.', 'Needs 2 W; illuminates nearby blocks.',
           'Stand within 3 blocks: charges carried power cells at 6 W.',
           'Needs 4 W; warms players within 4 blocks against condensate cold.', 'Right click: generation, demand and stored energy.'),
    'de': ('Verbindet Geräte über alle sechs Blockseiten.', 'Speichert 1200 J; lädt über angeschlossene Erzeuger.',
           '8 W bei Tageslicht und freiem Himmel; Dächer verhindern die Erzeugung.',
           'Rechtsklick mit Kohle im Inventar: 120s lang 12 W je Kohle.',
           'Rechtsklick: Stromkreis verbinden oder trennen.', 'Benötigt 2 W; beleuchtet umliegende Blöcke.',
           'Bis 3 Blöcke Abstand: lädt mitgeführte Energiezellen mit 6 W.',
           'Benötigt 4 W; schützt bis 4 Blöcke Abstand vor Kondensatkälte.',
           'Rechtsklick: Erzeugung, Verbrauch und gespeicherte Energie.'),
    'es': ('Conecta dispositivos por seis caras.', 'Almacena 1200 J de generadores conectados.',
           '8 W de día y a cielo abierto; los techos bloquean la generación.', 'Clic con carbón en inventario: 120s a 12 W por carbón.',
           'Clic: conectar o desconectar.', 'Necesita 2 W; ilumina bloques cercanos.',
           'A menos de 3 bloques: carga pilas a 6 W.', 'Necesita 4 W; protege del frío a menos de 4 bloques.',
           'Clic: generación, consumo y energía almacenada.'),
}
_ELECTRIC_LABELS = {
    'en': dict(chat_title='Chat & commands', chat_help='Enter: send | Up/Down: history | Esc: close | /help',
               chat_local='You: {text}', flashlight_missing='Craft a flashlight first.',
               flashlight_empty='No charged power cell. Charge one near a powered charging station.',
               portable_charge='Power cells: {energy}/{maximum} J | {state}', power_switch_on='Switch on', power_switch_off='Switch off',
               generator_fuel='Generator: {seconds}s of coal remaining', generator_needs_coal='Keep coal in your inventory and right click the generator.',
               power_status='Power: {watts} W generated / {demand} W used | Battery: {energy} J | Carried: {portable} J',
               command_help='/weather clear|rain|storm|fog [seconds]\n/time set day|noon|night|18:30\n/gamemode creative|survival\n/give name [count] | /tp x y z | /tp ~ ~10 ~\n/heal | /spawn | /seed | /save | /power\n/gamerule daylightcycle|weathercycle true|false',
               command_unknown='Unknown command /{command}. Use /help.', command_invalid='Invalid value. Use /help for syntax.',
               command_weather='Weather: {value}', command_time='Time: {ticks} / 24000', command_given='Added {count} x {name}',
               command_teleported='Teleported to {x}, {y}, {z}', command_blocked='Destination is inside a solid block.',
               command_loading_terrain='Loading destination terrain …', command_teleport_cancelled='Teleport cancelled.',
               command_healed='Health, hunger and warmth restored.', command_saved='World saved.', command_no_world='No active world.'),
    'de': dict(chat_title='Chat & Befehle', chat_help='Enter: senden | Hoch/Runter: Verlauf | Esc: schließen | /help',
               chat_local='Du: {text}', flashlight_missing='Crafte zuerst eine Taschenlampe.',
               flashlight_empty='Keine geladene Energiezelle. An einer versorgten Ladestation aufladen.',
               portable_charge='Energiezellen: {energy}/{maximum} J | {state}', power_switch_on='Schalter an', power_switch_off='Schalter aus',
               generator_fuel='Generator: Kohle für weitere {seconds}s', generator_needs_coal='Kohle im Inventar tragen und den Generator rechts anklicken.',
               power_status='Strom: {watts} W erzeugt / {demand} W verbraucht | Akku: {energy} J | Mitgeführt: {portable} J',
               command_help='/weather clear|rain|storm|fog [Sekunden]\n/time set day|noon|night|18:30\n/gamemode creative|survival\n/give Name [Anzahl] | /tp x y z | /tp ~ ~10 ~\n/heal | /spawn | /seed | /save | /power\n/gamerule daylightcycle|weathercycle true|false',
               command_unknown='Unbekannter Befehl /{command}. Nutze /help.', command_invalid='Ungültiger Wert. Die Schreibweise steht unter /help.',
               command_weather='Wetter: {value}', command_time='Uhrzeit: {ticks} / 24000', command_given='{count} x {name} erhalten',
               command_teleported='Teleportiert nach {x}, {y}, {z}', command_blocked='Das Ziel liegt in einem festen Block.',
               command_loading_terrain='Zielgelände wird geladen …', command_teleport_cancelled='Teleport abgebrochen.',
               command_healed='Leben, Hunger und Wärme wiederhergestellt.', command_saved='Welt gespeichert.', command_no_world='Keine aktive Welt.'),
    'es': dict(chat_title='Chat y comandos', chat_help='Enter: enviar | Arriba/Abajo: historial | Esc: cerrar | /help',
               chat_local='Tú: {text}', flashlight_missing='Primero fabrica una linterna.',
               flashlight_empty='No hay pila cargada. Usa un cargador con electricidad.',
               portable_charge='Pilas: {energy}/{maximum} J | {state}', power_switch_on='Interruptor encendido', power_switch_off='Interruptor apagado',
               generator_fuel='Generador: {seconds}s de carbón', generator_needs_coal='Lleva carbón y haz clic en el generador.',
               power_status='Energía: {watts} W generados / {demand} W usados | Batería: {energy} J | Pilas: {portable} J',
               command_help='/weather clear|rain|storm|fog [segundos]\n/time set day|noon|night|18:30\n/gamemode creative|survival\n/give nombre [cantidad] | /tp x y z | /tp ~ ~10 ~\n/heal | /spawn | /seed | /save | /power\n/gamerule daylightcycle|weathercycle true|false',
               command_unknown='Comando /{command} desconocido. Usa /help.', command_invalid='Valor inválido. Usa /help.',
               command_weather='Clima: {value}', command_time='Hora: {ticks} / 24000', command_given='Recibido {count} x {name}',
               command_teleported='Teletransportado a {x}, {y}, {z}', command_blocked='Destino dentro de un bloque sólido.',
               command_loading_terrain='Cargando el terreno del destino …', command_teleport_cancelled='Teletransporte cancelado.',
               command_healed='Salud, hambre y calor restaurados.', command_saved='Mundo guardado.', command_no_world='No hay mundo activo.'),
}
for _language in SUPPORTED_LANGUAGES:
    _labels = TRANSLATIONS[_language]
    _labels.update(_ELECTRIC_LABELS[_language])
    for _bid, _name, _help in zip(range(650, 659), _POWER_NAMES[_language], _POWER_HELP[_language]):
        _labels[f'block.{_bid}'] = _name
        _labels[f'block.{purple_content(_bid)}'] = _name + (' (lila)' if _language == 'de' else ' (purple)')
        _labels[f'power_help.{_bid}'] = _help
    for _iid, _name in zip(range(148, 152), {
        'en': ('Flashlight', 'Rechargeable power cell', 'Copper wire', 'Circuit board'),
        'de': ('Taschenlampe', 'Aufladbare Energiezelle', 'Kupferdraht', 'Platine'),
        'es': ('Linterna', 'Pila recargable', 'Alambre de cobre', 'Circuito'),
    }[_language]):
        _labels[f'item.{_iid}'] = _name
        _labels[f'item_use.{_iid}'] = {
            'en': 'Crafting material', 'de': 'Handwerksmaterial', 'es': 'Material de fabricación'}[_language]
        if purple_content(_iid) != _iid:
            _labels[f'item.{purple_content(_iid)}'] = _name + (' (lila)' if _language == 'de' else ' (purple)')
            _labels[f'item_use.{purple_content(_iid)}'] = _labels[f'item_use.{_iid}']
    _labels['item_use.148'] = {'en': 'V or right click: toggle. Survival requires a charged power cell.',
                              'de': 'V oder Rechtsklick: an/aus. Im Überleben: geladene Energiezelle nötig.',
                              'es': 'V o clic derecho: encender/apagar. Supervivencia requiere una pila cargada.'}[_language]
    _labels['item_use.149'] = {'en': '300 J. Recharges near a powered charging station; powers the flashlight.',
                              'de': '300 J. Lädt an einer versorgten Ladestation; betreibt die Taschenlampe.',
                              'es': '300 J. Recarga en un cargador con energía; alimenta la linterna.'}[_language]
    for _key in ('hud_help', 'how_to_play_text'):
        _labels[_key] = _labels[_key].replace('T —', 'V —')
    _labels['quick_controls'] += ' | T: Chat | V: ' + _labels['item.148']
    _labels['how_to_play_text'] += '\nT / /: Chat | Enter: /help | V: ' + _labels['item.148']

_VEHICLE_NAMES = {
    'de': ('Auto', 'Laster', 'Bagger', 'Flugzeug', 'Panzer', 'Hubschrauber', 'Elektro-Rover', 'Rakete', 'Traktor', 'Bus', 'Planierraupe', 'Rockcrawler', 'Jet', 'Dragster', 'Supercar'),
    'en': ('Car', 'Truck', 'Excavator', 'Airplane', 'Tank', 'Helicopter', 'Electric rover', 'Rocket', 'Tractor', 'Bus', 'Bulldozer', 'Rockcrawler', 'Jet', 'Dragster', 'Supercar'),
    'es': ('Coche', 'Camión', 'Excavadora', 'Avión', 'Tanque', 'Helicóptero', 'Rover eléctrico', 'Cohete', 'Tractor', 'Autobús', 'Topadora', 'Rockcrawler', 'Avión a reacción', 'Dragster', 'Superdeportivo'),
}
_VEHICLE_LABELS = {
    'de': dict(vehicle_no_room='Das Fahrzeug braucht mehr freien Platz.', vehicle_placed='Rechtsklick: einsteigen | Umschalt + Rechtsklick: tanken',
        vehicle_controls='B: Motor | WASD: lenken | Z: aussteigen | R: tanken | U: Werkzeug',
        aircraft_controls='W/S: neigen, A/D: drehen, Q/E: rollen | Umschalt/Strg: Schub | N: SAS | Leertaste: Stufe | Z: aussteigen',
        vehicle_land_first='Zum Aussteigen erst landen und anhalten.', vehicle_needs_fuel='Treibstoffkanister bzw. Raketentreibstoff mitnehmen. Tank schon voll?',
        vehicle_refueled='Getankt: {fuel}', rover_charge='Rover an einer versorgten Ladestation aufladen.',
        tank_needs_ammo='Schwefel als Munition mitnehmen.', refinery_ready='Vier Kanister hergestellt.',
        refinery_needs_power='Raffinerie braucht Strom, Kohle und Schwefel. Für Raketentreibstoff diesen auswählen.',
        pump_needs_vehicle='Versorgte Zapfsäule braucht ein Fahrzeug in fünf Blöcken Entfernung.',
        flight_target='Tab: Ziel {name} | J: Transfer', flight_needs_orbit='Transfer: mindestens 300 m Flughöhe und 100 Treibstoff benötigt.',
        flight_arrival='Ankunft bei {name}. Mit Schub abbremsen und sicher landen.'),
    'en': dict(vehicle_no_room='The vehicle needs more clearance.', vehicle_placed='Right click: board | Shift + right click: refuel',
        vehicle_controls='B: engine | WASD: steer | Z: exit | R: refuel | U: tool',
        aircraft_controls='W/S: pitch, A/D: yaw, Q/E: roll | Shift/Ctrl: throttle | N: SAS | Space: stage | Z: exit',
        vehicle_land_first='Land and stop before exiting.', vehicle_needs_fuel='Carry fuel canisters or rocket propellant. Tank already full?',
        vehicle_refueled='Refueled: {fuel}', rover_charge='Recharge the rover at a powered charging station.',
        tank_needs_ammo='Carry sulfur for ammunition.', refinery_ready='Produced four canisters.',
        refinery_needs_power='Refinery needs electricity, coal and sulfur. Select propellant to refine rocket fuel.',
        pump_needs_vehicle='A powered pump needs a vehicle within five blocks.',
        flight_target='Tab: target {name} | J: transfer', flight_needs_orbit='Transfer requires 300 m altitude and 100 fuel.',
        flight_arrival='Arrived at {name}. Use thrust to brake and land safely.'),
    'es': dict(vehicle_no_room='El vehículo necesita más espacio.', vehicle_placed='Clic derecho: subir | Mayús + clic derecho: repostar',
        vehicle_controls='B: motor | WASD: conducir | Z: salir | R: repostar | U: herramienta',
        aircraft_controls='W/S: inclinación, A/D: giro, Q/E: alabeo | Mayús/Ctrl: potencia | N: SAS | Espacio: etapa | Z: salir',
        vehicle_land_first='Aterriza y detente antes de salir.', vehicle_needs_fuel='Lleva combustible. ¿Depósito lleno?',
        vehicle_refueled='Combustible: {fuel}', rover_charge='Recarga el rover en una estación con electricidad.',
        tank_needs_ammo='Necesitas azufre como munición.', refinery_ready='Cuatro bidones producidos.',
        refinery_needs_power='La refinería necesita electricidad, carbón y azufre. Selecciona propelente para cohetes.',
        pump_needs_vehicle='El surtidor necesita electricidad y un vehículo a cinco bloques.',
        flight_target='Tab: destino {name} | J: transferencia', flight_needs_orbit='Se requieren 300 m de altura y 100 de combustible.',
        flight_arrival='Llegada a {name}. Frena con el motor y aterriza.'),
}
for _language, _new_labels in {
    'de': dict(settings='Einstellungen', music_on='Musik: An', music_off='Musik: Aus', sound_on='Geräusche: An', sound_off='Geräusche: Aus',
               flight_menu='Reiseziel wählen', flight_requirement='Transfer ab 300 m, Kosten: 100 Treibstoff.',
               throttle_hint='Alt/Leertaste: Schub hoch | Strg: Schub runter | X: bremsen',
               hud_thrust='Schub', hud_fuel='Tank', hud_speed='Geschwindigkeit', hud_steer='Steuern',
               hud_exit='Aussteigen', hud_brake='Bremse', hud_throttle='Schub +/-', hud_boost='Boost',
               hud_engine='Motor', hud_refuel='Tanken', hud_altitude='Höhe: {height} m',
               vehicle_boarded='{name}: Umschalt oder Z zum Aussteigen.'),
    'en': dict(settings='Settings', music_on='Music: On', music_off='Music: Off', sound_on='Sounds: On', sound_off='Sounds: Off',
               flight_menu='Choose destination', flight_requirement='Transfer above 300 m, cost: 100 fuel.',
               throttle_hint='Alt/Space: throttle up | Ctrl: throttle down | X: brake',
               hud_thrust='Thrust', hud_fuel='Fuel', hud_speed='Speed', hud_steer='Steer',
               hud_exit='Exit', hud_brake='Brake', hud_throttle='Thrust +/-', hud_boost='Boost',
               hud_engine='Engine', hud_refuel='Refuel', hud_altitude='Altitude: {height} m',
               vehicle_boarded='{name}: Shift or Z to exit.'),
    'es': dict(settings='Ajustes', music_on='Música: Sí', music_off='Música: No', sound_on='Sonidos: Sí', sound_off='Sonidos: No',
               flight_menu='Elige destino', flight_requirement='Transferencia desde 300 m, coste: 100 de combustible.',
               throttle_hint='Alt/Espacio: subir potencia | Ctrl: bajar potencia | X: frenar',
               hud_thrust='Empuje', hud_fuel='Depósito', hud_speed='Velocidad', hud_steer='Conducir',
               hud_exit='Salir', hud_brake='Freno', hud_throttle='Empuje +/-', hud_boost='Turbo',
               hud_engine='Motor', hud_refuel='Repostar', hud_altitude='Altitud: {height} m',
               vehicle_boarded='{name}: Mayús o Z para salir.'),
}.items():
    TRANSLATIONS[_language].update(_new_labels)
    _VEHICLE_LABELS[_language]['aircraft_controls'] = _new_labels['throttle_hint']+' | SHIFT / Z: '+_new_labels['hud_exit']
_VEHICLE_LABELS['de']['vehicle_exit_blocked'] = 'Kein sicherer Ausstieg frei. Etwas weiterfahren und Z erneut drücken.'
_VEHICLE_LABELS['en']['vehicle_exit_blocked'] = 'No safe exit. Move the vehicle and press Z again.'
_VEHICLE_LABELS['es']['vehicle_exit_blocked'] = 'No hay salida segura. Mueve el vehículo y pulsa Z de nuevo.'
for _language, _hint in (('de', ' | Umschalt: aussteigen | X: Bremse | Leertaste: Boost'),
                         ('en', ' | Shift: exit | X: brake | Space: boost'), ('es', ' | Mayús: salir | X: freno | Espacio: turbo')):
    _VEHICLE_LABELS[_language]['vehicle_controls'] += _hint
from blocks.block_definitions import VEHICLE_ITEM_IDS
for _language in SUPPORTED_LANGUAGES:
    _labels = TRANSLATIONS[_language]
    _labels.update(_VEHICLE_LABELS[_language])
    for _iid, _name in zip(VEHICLE_ITEM_IDS.values(), _VEHICLE_NAMES[_language]):
        _labels[f'item.{_iid}'] = _name
        _labels[f'item_use.{_iid}'] = _labels['vehicle_placed']
    for _iid, _name in zip(range(152, 156), {
        'de': ('Motor', 'Treibstoffkanister', 'Raketentreibstoff', 'Rad'),
        'en': ('Engine', 'Fuel canister', 'Rocket propellant', 'Wheel'),
        'es': ('Motor', 'Bidón de combustible', 'Propelente de cohete', 'Rueda'),
    }[_language]):
        _labels[f'item.{_iid}'] = _name
        _labels[f'item_use.{_iid}'] = _labels['vehicle_needs_fuel'] if _iid in (153, 154) else _labels['item_use.151']
        _labels[f'item.{purple_content(_iid)}'] = _name + (' (lila)' if _language == 'de' else ' (purple)')
        _labels[f'item_use.{purple_content(_iid)}'] = _labels[f'item_use.{_iid}']
    for _bid, _name in zip(range(659, 663), {
        'de': ('Elektromotor', 'Raffinerie', 'Zapfsäule', 'Sauerstoffgenerator'),
        'en': ('Electric motor', 'Fuel refinery', 'Fuel pump', 'Oxygen generator'),
        'es': ('Motor eléctrico', 'Refinería', 'Surtidor', 'Generador de oxígeno'),
    }[_language]):
        _labels[f'block.{_bid}'] = _name
        _labels[f'block.{purple_content(_bid)}'] = _name
    for _body, _name in (('luna', 'Krümelmond'), ('ares', 'Rostplanet'), ('frost', 'Frostmond')):
        _labels['dimension.'+_body] = _name
    _labels['how_to_play_text'] += '\n'+_labels['vehicle_placed']+'\n'+_labels['vehicle_controls']+'\n'+_labels['aircraft_controls']

for _language, _new in {
    'de': {'item.168': 'Fallschirm', 'item.169': 'Skydive-Anzug', 'item.170': 'Rost-Döner',
           'item.171': 'Frost-Döner', 'item.172': 'Kristall-Döner',
           'item_use.168': 'Rechtsklick / P im Flug: öffnen oder schließen. Wiederverwendbar; bremst auf 5 m/s.',
           'item_use.169': 'Rechtsklick: Anzug an/aus. In der Luft mit Blickrichtung gleiten; P öffnet den Fallschirm.',
           'item_use.170': 'Essen: 30 s Panzerhaut, halbierter Schaden.',
           'item_use.171': 'Essen: 45 s Schutz vor Kälte und Frost-Ziegen.',
           'item_use.172': 'Essen: 30 s höhere Sprünge und 75 % weniger Fallschaden.',
           'effect_rust': 'Panzerhaut: halber Schaden', 'effect_frost': 'Frostschutz',
           'effect_crystal': 'Kristallsprung: höher springen, weniger Fallschaden',
           'suit_on': 'Skydive-Anzug angelegt', 'suit_off': 'Skydive-Anzug abgelegt',
           'parachute_help': 'In der Luft P drücken oder den Fallschirm rechtsklicken.',
           'parachute_open': 'Fallschirm geöffnet', 'parachute_closed': 'Fallschirm geschlossen',
           'parachute_toggle': 'Fallschirm öffnen/schließen'},
    'en': {'item.168': 'Parachute', 'item.169': 'Wingsuit', 'item.170': 'Rust Doner',
           'item.171': 'Frost Doner', 'item.172': 'Crystal Doner',
           'item_use.168': 'Right click / P in flight: open or close. Reusable; slows descent to 5 m/s.',
           'item_use.169': 'Right click: equip/unequip. Look to steer in flight; P opens the parachute.',
           'item_use.170': 'Eat: 30 s armored skin, half damage.',
           'item_use.171': 'Eat: 45 s protection from cold and frost goats.',
           'item_use.172': 'Eat: 30 s higher jumps and 75% less fall damage.',
           'effect_rust': 'Armored skin: half damage', 'effect_frost': 'Frost protection',
           'effect_crystal': 'Crystal jump: jump higher, less fall damage',
           'suit_on': 'Wingsuit equipped', 'suit_off': 'Wingsuit removed',
           'parachute_help': 'Press P in the air or right click the parachute.',
           'parachute_open': 'Parachute open', 'parachute_closed': 'Parachute closed',
           'parachute_toggle': 'Open/close parachute'},
    'es': {'item.168': 'Paracaídas', 'item.169': 'Traje aéreo', 'item.170': 'Döner de óxido',
           'item.171': 'Döner de escarcha', 'item.172': 'Döner de cristal',
           'item_use.168': 'Clic derecho / P en el aire: abrir/cerrar. Reutilizable; descenso de 5 m/s.',
           'item_use.169': 'Clic derecho: ponerse/quitarse. Mira para dirigir; P abre el paracaídas.',
           'item_use.170': 'Comer: 30 s de armadura, mitad de daño.',
           'item_use.171': 'Comer: 45 s de protección contra frío y cabras de hielo.',
           'item_use.172': 'Comer: 30 s de saltos altos y 75% menos daño por caída.',
           'effect_rust': 'Armadura: mitad de daño', 'effect_frost': 'Protección de escarcha',
           'effect_crystal': 'Salto de cristal: saltos altos, menos daño por caída',
           'suit_on': 'Traje aéreo equipado', 'suit_off': 'Traje aéreo quitado',
           'parachute_help': 'Pulsa P en el aire o haz clic derecho con el paracaídas.',
           'parachute_open': 'Paracaídas abierto', 'parachute_closed': 'Paracaídas cerrado',
           'parachute_toggle': 'Abrir/cerrar paracaídas'},
}.items():
    TRANSLATIONS[_language].update(_new)
    TRANSLATIONS[_language]['how_to_play_text'] += '\nP: '+_new['parachute_toggle']

for _language, _new in {
    'de': {'item.173': 'Raumanzug',
           'item_use.173': 'Rechtsklick: an/aus. Helm und Sauerstoffversorgung schützen im Vakuum und unter Wasser.',
           'space_suit_on': 'Raumanzug angelegt | Sauerstoffversorgung aktiv', 'space_suit_off': 'Raumanzug abgelegt',
           'background_random': 'Zufällige Landschaft', 'background_planet': 'Hintergrund: nächster Planet',
           'vehicle_lights_on': 'Licht an', 'vehicle_lights_off': 'Licht aus', 'tank_fire': 'Feuern (Schwefel)',
           'item_use.169': 'Rechtsklick: an/aus. Gleitflug nach einem Sturz; Steigen verbraucht Schwung. P: Fallschirm.'},
    'en': {'item.173': 'Space suit',
           'item_use.173': 'Right click: equip/unequip. Helmet and oxygen supply protect in vacuum and underwater.',
           'space_suit_on': 'Space suit equipped | Oxygen supply active', 'space_suit_off': 'Space suit removed',
           'background_random': 'Random landscape', 'background_planet': 'Background: next planet',
           'vehicle_lights_on': 'Lights on', 'vehicle_lights_off': 'Lights off', 'tank_fire': 'Fire (sulfur)',
           'item_use.169': 'Right click: equip/unequip. Glide after a fall; climbing spends momentum. P: parachute.'},
    'es': {'item.173': 'Traje espacial',
           'item_use.173': 'Clic derecho: ponerse/quitarse. Casco y oxígeno protegen en el vacío y bajo el agua.',
           'space_suit_on': 'Traje espacial puesto | Oxígeno activo', 'space_suit_off': 'Traje espacial quitado',
           'background_random': 'Paisaje aleatorio', 'background_planet': 'Fondo: siguiente planeta',
           'vehicle_lights_on': 'Luces encendidas', 'vehicle_lights_off': 'Luces apagadas', 'tank_fire': 'Disparar (azufre)',
           'item_use.169': 'Clic derecho: ponerse/quitarse. Planea tras caer; subir consume velocidad. P: paracaídas.'},
}.items():
    TRANSLATIONS[_language].update(_new)
    TRANSLATIONS[_language]['how_to_play_text'] += '\nV: '+_new['vehicle_lights_on']+' / '+_new['vehicle_lights_off']

for _language, _new in {
    'de': {
        'mode.free_survival': 'Döner Deluxe', 'mode_help.free_survival': 'Hunger und Schaden.\nUnbegrenzte Ressourcen.',
        'villager_role.farmer': 'Landwirtin / Landwirt', 'villager_role.smith': 'Schmiedin / Schmied',
        'villager_role.merchant': 'Händlerin / Händler', 'villager_role.resident': 'Dorfbewohner',
        'villager_greeting': '{name}: Willkommen in unserem Dorf!',
        'trade_columns': 'Du gibst   =   Du erhältst · Waren verkaufen, kaufen oder direkt tauschen',
        'trade_iron': 'Dein Eisen: {amount}', 'trade_done': 'Handel abgeschlossen.',
        'trade_missing': 'Die benötigten Waren fehlen oder der Händler ist zu weit entfernt.',
        'village_located': 'Dorf: X {x}, Y {y}, Z {z}. Mit /tp {x} {y} {z} hinreisen.',
        'village_not_found': 'In der Nähe dieser Dimension wurde kein Dorf gefunden.',
        'pixel_editor': 'Skin selbst pixeln', 'pixel_hint': 'Links ziehen: malen · Rechtsklick: Pipette · Strg+Z / Strg+Y: rückgängig / wiederholen',
        'pixel_palette': 'Farbe wählen', 'pixel_fill': 'Fläche füllen', 'pixel_template': 'Neue Vorlage',
        'pixel_undo': 'Rückgängig', 'pixel_redo': 'Wiederholen', 'pixel_apply': 'In Skin übernehmen',
        'pixel_applied': 'Pixel übernommen. Mit „Skin speichern“ dauerhaft speichern.',
    },
    'en': {
        'mode.free_survival': 'Döner Deluxe', 'mode_help.free_survival': 'Hunger and damage.\nUnlimited resources.',
        'villager_role.farmer': 'Farmer', 'villager_role.smith': 'Smith',
        'villager_role.merchant': 'Merchant', 'villager_role.resident': 'Villager',
        'villager_greeting': '{name}: Welcome to our village!',
        'trade_columns': 'You give   =   You receive · Sell, buy or barter goods',
        'trade_iron': 'Your iron: {amount}', 'trade_done': 'Trade completed.',
        'trade_missing': 'Required goods are missing or the trader is too far away.',
        'village_located': 'Village: X {x}, Y {y}, Z {z}. Travel with /tp {x} {y} {z}.',
        'village_not_found': 'No village found nearby in this dimension.',
        'pixel_editor': 'Paint your skin', 'pixel_hint': 'Drag left: paint · Right click: eyedropper · Ctrl+Z / Ctrl+Y: undo / redo',
        'pixel_palette': 'Choose color', 'pixel_fill': 'Fill face', 'pixel_template': 'New template',
        'pixel_undo': 'Undo', 'pixel_redo': 'Redo', 'pixel_apply': 'Apply to skin',
        'pixel_applied': 'Pixels applied. Choose Save skin to keep your changes.',
    },
    'es': {
        'mode.free_survival': 'Döner Deluxe', 'mode_help.free_survival': 'Hambre y daño.\nRecursos ilimitados.',
        'villager_role.farmer': 'Agricultor', 'villager_role.smith': 'Herrero',
        'villager_role.merchant': 'Comerciante', 'villager_role.resident': 'Aldeano',
        'villager_greeting': '¡{name}: Bienvenido a nuestra aldea!',
        'trade_columns': 'Entregas   =   Recibes · Vende, compra o intercambia productos',
        'trade_iron': 'Tu hierro: {amount}', 'trade_done': 'Intercambio completado.',
        'trade_missing': 'Faltan productos o el comerciante está demasiado lejos.',
        'village_located': 'Aldea: X {x}, Y {y}, Z {z}. Viaja con /tp {x} {y} {z}.',
        'village_not_found': 'No se encontró una aldea cercana en esta dimensión.',
        'pixel_editor': 'Pinta tu skin', 'pixel_hint': 'Arrastra: pintar · Clic derecho: cuentagotas · Ctrl+Z / Ctrl+Y: deshacer / rehacer',
        'pixel_palette': 'Elige un color', 'pixel_fill': 'Rellenar cara', 'pixel_template': 'Nueva plantilla',
        'pixel_undo': 'Deshacer', 'pixel_redo': 'Rehacer', 'pixel_apply': 'Aplicar al skin',
        'pixel_applied': 'Píxeles aplicados. Guarda el skin para conservar los cambios.',
    },
}.items():
    TRANSLATIONS[_language].update(_new)
    TRANSLATIONS[_language]['command_help'] += '\n/gamemode survival|creative|free_survival (0|1|2)\n/locate [structure|biome] name | /locate | /debug\n/debug_g | /debug_g list [page]'
    TRANSLATIONS[_language]['how_to_play_text'] += '\n/locate village · /gamemode free_survival'

for _language, _labels in {
    'de': dict(create_world='Welt erstellen', cheats_on='Cheats: AN', cheats_off='Cheats: AUS',
               cheats_creation_hint='Cheats erlauben Spielbefehle. /help, /save, /debug und /debug_g sind immer verfügbar.',
               command_cheats_disabled='Cheats sind in dieser Welt ausgeschaltet. /help, /save, /debug und /debug_g sind verfügbar.'),
    'en': dict(create_world='Create world', cheats_on='Cheats: ON', cheats_off='Cheats: OFF',
               cheats_creation_hint='Cheats allow game commands. /help, /save, /debug and /debug_g are always available.',
               command_cheats_disabled='Cheats are disabled in this world. /help, /save, /debug and /debug_g are available.'),
    'es': dict(create_world='Crear mundo', cheats_on='Trucos: SÍ', cheats_off='Trucos: NO',
               cheats_creation_hint='Los trucos permiten comandos. /help, /save, /debug y /debug_g siempre están disponibles.',
               command_cheats_disabled='Los trucos están desactivados en este mundo. /help, /save, /debug y /debug_g están disponibles.'),
}.items():
    TRANSLATIONS[_language].update(_labels)

for _language, _labels in {
    'de': dict(sound_debug_title='Letzte Geräusche (ID / Variante)',
               sound_debug_on='Geräusch-Debuganzeige an. /debug_g list [Seite] zeigt den Verlauf.',
               sound_debug_off='Geräusch-Debuganzeige aus.',
               sound_debug_empty='Noch keine Geräusche abgespielt.',
               sound_debug_page='Geräuschverlauf, Seite {page}/{pages}'),
    'en': dict(sound_debug_title='Recent sounds (ID / variant)',
               sound_debug_on='Sound debug display on. /debug_g list [page] shows history.',
               sound_debug_off='Sound debug display off.',
               sound_debug_empty='No sounds played yet.',
               sound_debug_page='Sound history, page {page}/{pages}'),
    'es': dict(sound_debug_title='Sonidos recientes (ID / variante)',
               sound_debug_on='Depuración de sonidos activa. /debug_g list [página] muestra el historial.',
               sound_debug_off='Depuración de sonidos desactivada.',
               sound_debug_empty='Todavía no se han reproducido sonidos.',
               sound_debug_page='Historial de sonidos, página {page}/{pages}'),
}.items():
    TRANSLATIONS[_language].update(_labels)

for _language, _labels in {
    'de': dict(debug_started='Messung gestartet. Chat schließen, kurz stehen und dann laufen. /debug stop beendet die Messung.',
               debug_already_running='Messung läuft bereits. /debug stop beendet sie.',
               debug_running='Messung läuft.', debug_stopped='Messung ist beendet.',
               debug_not_running='Keine aktive Messung. /debug startet sie.',
               debug_no_frames='Keine Spielframes erfasst. Schließe für die Messung den Chat.',
               debug_overall='Gesamt', debug_standing='Stand', debug_moving='Bewegung',
               debug_numbers='{group}: {fps:.1f} FPS, 1%-Low {low:.1f} ({count} Frames)',
               debug_top='Teuerster gemessener Bereich: {name} ({mean:.2f} ms pro Frame, Spitze {peak:.1f} ms)',
               debug_report='Bericht gespeichert unter {path}',
               debug_report_failed='Der Bericht konnte nicht gespeichert werden.'),
    'en': dict(debug_started='Recording started. Close chat, stand still, then walk. Use /debug stop to finish.',
               debug_already_running='A recording is already running. Use /debug stop to finish.',
               debug_running='Recording is running.', debug_stopped='Recording is stopped.',
               debug_not_running='No recording is running. Use /debug to start.',
               debug_no_frames='No gameplay frames recorded. Close chat while recording.',
               debug_overall='Overall', debug_standing='Standing', debug_moving='Moving',
               debug_numbers='{group}: {fps:.1f} FPS, 1% low {low:.1f} ({count} frames)',
               debug_top='Most expensive measured stage: {name} ({mean:.2f} ms/frame, peak {peak:.1f} ms)',
               debug_report='Report saved to {path}', debug_report_failed='Could not save the report.'),
    'es': dict(debug_started='Medición iniciada. Cierra el chat, quédate quieto y luego camina. Termina con /debug stop.',
               debug_already_running='Ya hay una medición activa. Termina con /debug stop.',
               debug_running='Medición activa.', debug_stopped='Medición detenida.',
               debug_not_running='No hay medición activa. Iníciala con /debug.',
               debug_no_frames='No se registraron fotogramas de juego. Cierra el chat durante la medición.',
               debug_overall='Total', debug_standing='Quieto', debug_moving='En movimiento',
               debug_numbers='{group}: {fps:.1f} FPS, 1% más lento {low:.1f} ({count} fotogramas)',
               debug_top='Etapa medida más costosa: {name} ({mean:.2f} ms/fotograma, pico {peak:.1f} ms)',
               debug_report='Informe guardado en {path}', debug_report_failed='No se pudo guardar el informe.'),
}.items():
    TRANSLATIONS[_language].update(_labels)

for _language, _names, _usage, _found, _missing, _bodies in (
    ('de', ('Dorf', 'Schiffswrack', 'Ozeanruinen', 'Wüstenschrein', 'Wachturm',
            'Verlassene Hütte', 'Rissheiligtum', 'Versunkenes Heiligtum'),
     '/locate <Ziel> | /locate structure <Bauwerk> | /locate biome <Biom>\nBauwerke: {structures}\nBiome: {biomes}',
     '{name}: X {x}, Y {y}, Z {z} ({distance} Blöcke entfernt). /tp {x} {y} {z}',
     '{name}: In dieser Dimension im Suchradius von {radius} Blöcken nicht gefunden.',
     ('Krümelmond', 'Rostplanet', 'Frostmond')),
    ('en', ('Village', 'Shipwreck', 'Ocean ruins', 'Desert shrine', 'Watchtower',
            'Abandoned cabin', 'Rift sanctum', 'Sunken sanctum'),
     '/locate <target> | /locate structure <name> | /locate biome <name>\nStructures: {structures}\nBiomes: {biomes}',
     '{name}: X {x}, Y {y}, Z {z} ({distance} blocks away). /tp {x} {y} {z}',
     '{name}: Not found in this dimension within a search radius of {radius} blocks.',
     ('Crumb moon', 'Rust planet', 'Frost moon')),
    ('es', ('Aldea', 'Naufragio', 'Ruinas oceánicas', 'Santuario del desierto', 'Torre de vigilancia',
            'Cabaña abandonada', 'Santuario de grieta', 'Santuario hundido'),
     '/locate <destino> | /locate structure <nombre> | /locate biome <nombre>\nEstructuras: {structures}\nBiomas: {biomes}',
     '{name}: X {x}, Y {y}, Z {z} (a {distance} bloques). /tp {x} {y} {z}',
     '{name}: No se encontró en esta dimensión dentro del radio de {radius} bloques.',
     ('Luna de migas', 'Planeta oxidado', 'Luna helada')),
):
    _labels = TRANSLATIONS[_language]
    _labels.update(locate_usage=_usage, locate_found=_found, locate_not_found=_missing)
    for _key, _name in zip(('village', 'shipwreck', 'ocean_ruins', 'desert_shrine',
                            'watchtower', 'abandoned_cabin', 'rift_sanctum', 'sunken_sanctum'), _names):
        _labels['locate.'+_key] = _name
    for _key, _name in zip(('luna', 'ares', 'frost'), _bodies):
        _labels['biome.'+_key] = _name

for _language, _labels in {
    'de': {'locate.city': 'Stadt', 'city_bus_boarded': 'Buslinie 1 · Umschalt zum Aussteigen an der Haltestelle.',
           'city_bus_exit_requested': 'Haltewunsch angemeldet.'},
    'en': {'locate.city': 'City', 'city_bus_boarded': 'Bus route 1 · Press Shift to get off at a stop.',
           'city_bus_exit_requested': 'Stop requested.'},
    'es': {'locate.city': 'Ciudad', 'city_bus_boarded': 'Línea 1 · Pulsa Mayús para bajarte en la parada.',
           'city_bus_exit_requested': 'Parada solicitada.'},
}.items():
    TRANSLATIONS[_language].update(_labels)

for _language, _labels in {
    'de': dict(race_invite_busy='Du hast bereits einen Gegner oder ein Rennen läuft.',
               race_invite_yes='{name}: Ja, ich treffe dich an der Startampel!',
               race_invite_no='{name}: Nein, heute fahre ich kein Rennen.',
               race_need_car='Zum Rennen brauchst du ein Auto, einen Dragster oder ein Supercar.',
               race_active='Das Rennen läuft bereits.', race_no_light='Keine Startampel in Reichweite.',
               race_engine='Erst tanken und den Motor mit B starten.',
               race_stage_wrong='Auf einer Spur gerade ausrichten und vor der weißen Startlinie anhalten.',
               race_border='Die Viertelmeile würde über die Weltgrenze führen.',
               race_second_lane='Die zweite Spur braucht vor der Ampel Platz und festen Boden.',
               race_staged='Bereit. Fahre erst bei Grün los.', race_cancelled='Rennen abgebrochen.',
               race_false_start='Fehlstart! Die Startlinie wurde vor Grün überquert.',
               race_left_lane='Rennen abgebrochen. Du hast deine Spur verlassen.',
               race_countdown='Start in {seconds} s', race_go='GRÜN! Losfahren.',
               race_progress='{distance:.0f} / 402 m · {seconds:.2f} s',
               race_ready='G: Viertelmeile gegen {name}', race_ready_solo='G: Viertelmeile solo',
               race_finished='Viertelmeile: {seconds:.2f} s · {speed:.0f} km/h · Reaktion {reaction:.2f} s',
               race_won='Sieg gegen {name}! {seconds:.2f} s · {speed:.0f} km/h',
               race_lost='{name} gewinnt. Deine Zeit: {seconds:.2f} s · {speed:.0f} km/h'),
    'en': dict(race_invite_busy='You already have an opponent or a race is in progress.',
               race_invite_yes='{name}: Yes, I’ll meet you at the starting lights!',
               race_invite_no='{name}: No, I’m not racing today.',
               race_need_car='Use a car, dragster or supercar to race.',
               race_active='The race is already running.', race_no_light='No starting lights in range.',
               race_engine='Refuel and start the engine with B.',
               race_stage_wrong='Line up straight in a lane and stop behind the white starting line.',
               race_border='The quarter mile would cross the world border.',
               race_second_lane='The second lane needs space and solid ground behind the lights.',
               race_staged='Staged. Wait for green.', race_cancelled='Race cancelled.',
               race_false_start='False start! You crossed the line before green.',
               race_left_lane='Race cancelled. You left your lane.',
               race_countdown='Start in {seconds} s', race_go='GREEN! Go.',
               race_progress='{distance:.0f} / 402 m · {seconds:.2f} s',
               race_ready='G: Quarter mile against {name}', race_ready_solo='G: Solo quarter mile',
               race_finished='Quarter mile: {seconds:.2f} s · {speed:.0f} km/h · reaction {reaction:.2f} s',
               race_won='You beat {name}! {seconds:.2f} s · {speed:.0f} km/h',
               race_lost='{name} wins. Your time: {seconds:.2f} s · {speed:.0f} km/h'),
    'es': dict(race_invite_busy='Ya tienes un rival o la carrera está en marcha.',
               race_invite_yes='{name}: ¡Sí! Nos vemos en el semáforo de salida.',
               race_invite_no='{name}: No, hoy no voy a correr.',
               race_need_car='Usa un coche, dragster o superdeportivo para correr.',
               race_active='La carrera ya ha empezado.', race_no_light='No hay semáforo de salida cerca.',
               race_engine='Reposta y enciende el motor con B.',
               race_stage_wrong='Alinéate en un carril y detente detrás de la línea blanca.',
               race_border='El cuarto de milla cruzaría el límite del mundo.',
               race_second_lane='El segundo carril necesita espacio y suelo firme detrás del semáforo.',
               race_staged='Listo. Espera al verde.', race_cancelled='Carrera cancelada.',
               race_false_start='¡Salida falsa! Cruzaste la línea antes del verde.',
               race_left_lane='Carrera cancelada. Saliste de tu carril.',
               race_countdown='Salida en {seconds} s', race_go='¡VERDE! Adelante.',
               race_progress='{distance:.0f} / 402 m · {seconds:.2f} s',
               race_ready='G: Cuarto de milla contra {name}', race_ready_solo='G: Cuarto de milla en solitario',
               race_finished='Cuarto de milla: {seconds:.2f} s · {speed:.0f} km/h · reacción {reaction:.2f} s',
               race_won='¡Ganaste a {name}! {seconds:.2f} s · {speed:.0f} km/h',
               race_lost='Gana {name}. Tu tiempo: {seconds:.2f} s · {speed:.0f} km/h'),
}.items():
    _race_names = {'de': ('Startampel', 'Viertelmeilenstrecke', ' (lila)'),
                   'en': ('Starting lights', 'Quarter-mile strip', ' (purple)'),
                   'es': ('Semáforo de salida', 'Pista de cuarto de milla', ' (morado)')}
    _light_name, _strip_name, _suffix = _race_names[_language]
    TRANSLATIONS[_language].update(_labels)
    TRANSLATIONS[_language].update({'block.664': _light_name, 'block.1664': _light_name+_suffix,
                                    'locate.dragstrip': _strip_name})

for _language, _parts, _faces in (
    ('de', ('Kopf', 'Körper', 'Rechter Arm', 'Linker Arm', 'Rechtes Bein', 'Linkes Bein'),
           ('Vorne', 'Hinten', 'Links', 'Rechts', 'Oben', 'Unten')),
    ('en', ('Head', 'Body', 'Right arm', 'Left arm', 'Right leg', 'Left leg'),
           ('Front', 'Back', 'Left', 'Right', 'Top', 'Bottom')),
    ('es', ('Cabeza', 'Cuerpo', 'Brazo derecho', 'Brazo izquierdo', 'Pierna derecha', 'Pierna izquierda'),
           ('Frente', 'Espalda', 'Izquierda', 'Derecha', 'Arriba', 'Abajo')),
):
    for _key, _label in zip(('head', 'body', 'right_arm', 'left_arm', 'right_leg', 'left_leg'), _parts):
        TRANSLATIONS[_language]['skin_part.'+_key] = _label
    for _key, _label in zip(('front', 'back', 'left', 'right', 'top', 'bottom'), _faces):
        TRANSLATIONS[_language]['skin_face.'+_key] = _label

for _language, _labels in {
    'de': {'afterburner_on': 'Nachbrenner an', 'afterburner_off': 'Nachbrenner aus',
           'item_use.174': 'Rechtsklick: Jet aufstellen. Alt/Strg: Schub; W/S: neigen; A/D: drehen; J: Nachbrenner (dreifacher Verbrauch).'},
    'en': {'afterburner_on': 'Afterburner on', 'afterburner_off': 'Afterburner off',
           'item_use.174': 'Right click: place jet. Alt/Ctrl: throttle; W/S: pitch; A/D: turn; J: afterburner (triple fuel burn).'},
    'es': {'afterburner_on': 'Poscombustión activada', 'afterburner_off': 'Poscombustión desactivada',
           'item_use.174': 'Clic derecho: colocar avión. Alt/Ctrl: potencia; W/S: inclinación; A/D: giro; J: poscombustión (triple consumo).'},
}.items():
    TRANSLATIONS[_language].update(_labels)
    TRANSLATIONS[_language]['how_to_play_text'] += '\n'+_labels['item_use.174']

for _language, _labels in {
    'de': dict(chest_title='Kiste', chest_items='In der Kiste', chest_backpack='Dein Rucksack',
               chest_hint='Klick: ein Gegenstand · Umschalt + Klick: Stapel · Esc / E: schließen',
               chest_take_all='Alles nehmen', chest_store_selected='Ausgewähltes einlagern',
               chest_capacity='{used} / {maximum} Plätze · 64 Gegenstände pro Stapel',
               chest_transfer_failed='Kein Platz oder kein passender Gegenstand im Rucksack.',
               chest_blocked='Über dem Deckel muss ein Block Platz frei sein.'),
    'en': dict(chest_title='Chest', chest_items='Chest contents', chest_backpack='Your backpack',
               chest_hint='Click: one item · Shift + click: stack · Esc / E: close',
               chest_take_all='Take all', chest_store_selected='Store selected item',
               chest_capacity='{used} / {maximum} slots · 64 items per stack',
               chest_transfer_failed='No space or no matching item in your backpack.',
               chest_blocked='Leave one block clear above the lid.'),
    'es': dict(chest_title='Cofre', chest_items='Contenido del cofre', chest_backpack='Tu mochila',
               chest_hint='Clic: un objeto · Mayús + clic: pila · Esc / E: cerrar',
               chest_take_all='Tomar todo', chest_store_selected='Guardar seleccionado',
               chest_capacity='{used} / {maximum} espacios · 64 objetos por pila',
               chest_transfer_failed='No hay espacio u objetos adecuados en la mochila.',
               chest_blocked='Deja un bloque libre sobre la tapa.'),
}.items():
    TRANSLATIONS[_language].update(_labels)

for _language, _labels in {
    'de': {'block.670': 'Holzschild', 'block.1670': 'Holzschild (lila)',
           'item.177': 'U-Boot', 'item_use.177': 'Rechtsklick: im Wasser platzieren und einsteigen. W/S: fahren, A/D: lenken, Leertaste: auftauchen, Umschalt: abtauchen, Z/Y oder Rechtsklick: aussteigen.',
           'submarine_needs_water': 'Das U-Boot braucht ausreichend tiefes und freies Wasser.',
           'submarine_controls': 'W/S: fahren | A/D: lenken | Leertaste: auf | Umschalt: ab | Z/Y oder Rechtsklick: aussteigen',
           'submarine_depth': 'Tauchtiefe: {depth} m · Sauerstoffversorgung aktiv',
           'sign_edit': 'Schild beschriften', 'sign_save': 'Speichern',
           'sign_help': 'Auf den Boden stellen. Rechtsklick: vier Zeilen beschriften.',
           'monsters_on': 'Monsterspawning: An', 'monsters_off': 'Monsterspawning: Aus'},
    'en': {'block.670': 'Wooden sign', 'block.1670': 'Wooden sign (purple)',
           'item.177': 'Submarine', 'item_use.177': 'Right click: launch in water and board. W/S: drive, A/D: steer, Space: ascend, Shift: dive, Z/Y or right click: exit.',
           'submarine_needs_water': 'The submarine needs deep, unobstructed water.',
           'submarine_controls': 'W/S: drive | A/D: steer | Space: ascend | Shift: dive | Z/Y or right click: exit',
           'submarine_depth': 'Depth: {depth} m · Oxygen supply active',
           'sign_edit': 'Edit sign', 'sign_save': 'Save',
           'sign_help': 'Place on the ground. Right click to edit four lines.',
           'monsters_on': 'Monster spawning: On', 'monsters_off': 'Monster spawning: Off'},
    'es': {'block.670': 'Cartel de madera', 'block.1670': 'Cartel de madera (morado)',
           'item.177': 'Submarino', 'item_use.177': 'Clic derecho: colocar en agua y subir. W/S: avanzar, A/D: girar, Espacio: subir, Mayús: sumergir, Z/Y o clic derecho: salir.',
           'submarine_needs_water': 'El submarino necesita agua profunda y despejada.',
           'submarine_controls': 'W/S: avanzar | A/D: girar | Espacio: subir | Mayús: bajar | Z/Y o clic derecho: salir',
           'submarine_depth': 'Profundidad: {depth} m · Suministro de oxígeno activo',
           'sign_edit': 'Editar cartel', 'sign_save': 'Guardar',
           'sign_help': 'Colócalo en el suelo. Clic derecho para escribir cuatro líneas.',
           'monsters_on': 'Monstruos: Sí', 'monsters_off': 'Monstruos: No'},
}.items():
    TRANSLATIONS[_language].update(_labels)
    TRANSLATIONS[_language]['command_help'] += '\n/gamerule doMobSpawning true|false'
