"""Validated, world-independent character preferences."""
import json
import os
from pathlib import Path
import tempfile

SETTINGS_PATH = Path('settings.json')
COLOR_FIELDS = ('shirt', 'pants', 'skin', 'hair', 'shoes', 'eyes')
EYE_SHAPES = ('square', 'round', 'sleepy', 'angry')
HAIR_STYLES = ('short', 'crest', 'bald')
DEFAULT_APPEARANCE = {
    'shirt': (232, 119, 57), 'pants': (45, 51, 65), 'skin': (190, 133, 92),
    'hair': (127, 81, 180), 'shoes': (230, 225, 207), 'eyes': (56, 154, 111),
    'eye_shape': 'round', 'hair_style': 'crest',
}


def normalize_appearance(data):
    result = dict(DEFAULT_APPEARANCE)
    if not isinstance(data, dict):
        return result
    for field in COLOR_FIELDS:
        rgb = data.get(field)
        if (isinstance(rgb, (list, tuple)) and len(rgb) == 3
                and all(type(c) is int and 0 <= c <= 255 for c in rgb)):
            result[field] = tuple(rgb)
    for field, choices in (('eye_shape', EYE_SHAPES), ('hair_style', HAIR_STYLES)):
        if data.get(field) in choices:
            result[field] = data[field]
    from player import pixel_skin
    if pixel_skin.valid(data.get('pixel_skin')):
        result['pixel_skin'] = data['pixel_skin'].lower()
    return result


def read_settings():
    try:
        data = json.loads(Path(SETTINGS_PATH).read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load_appearance():
    return normalize_appearance(read_settings().get('appearance'))


current_appearance = load_appearance()


def save_appearance(data):
    """Preserve language/other settings; commit the live skin only after saving."""
    global current_appearance
    appearance = normalize_appearance(data)
    settings = read_settings()
    settings['appearance'] = appearance
    temporary_path = None
    try:
        target = Path(SETTINGS_PATH)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=target.resolve().parent,
                                         prefix='appearance-', suffix='.tmp', delete=False) as file:
            temporary_path = Path(file.name)
            json.dump(settings, file, ensure_ascii=False, indent=2)
            file.write('\n')
        os.replace(temporary_path, target)
    except OSError:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass
        return False
    current_appearance = appearance
    return True
