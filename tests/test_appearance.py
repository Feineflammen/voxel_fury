import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from player import appearance
import ui.localization as loc


class AppearanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'settings.json'
        self.path_patch = patch.object(appearance, 'SETTINGS_PATH', self.path)
        self.path_patch.start()
        self.state_patch = patch.object(appearance, 'current_appearance', dict(appearance.DEFAULT_APPEARANCE))
        self.state_patch.start()

    def tearDown(self):
        self.state_patch.stop()
        self.path_patch.stop()
        self.temp.cleanup()

    def test_missing_or_invalid_settings_use_new_default(self):
        self.assertEqual(appearance.load_appearance(), appearance.DEFAULT_APPEARANCE)
        for text in ('broken json', '[]', 'null', '{"appearance": false}'):
            self.path.write_text(text, encoding='utf-8')
            self.assertEqual(appearance.load_appearance(), appearance.DEFAULT_APPEARANCE)

    def test_invalid_fields_fall_back_individually(self):
        data = {'shirt': [12, 34, 56], 'pants': [0, 999, 0], 'skin': [True, 20, 40],
                'eyes': 'red', 'hair': [1, 2], 'eye_shape': [], 'hair_style': 'invalid'}
        result = appearance.normalize_appearance(data)
        self.assertEqual(result['shirt'], (12, 34, 56))
        for field in ('pants', 'skin', 'eyes', 'hair', 'eye_shape', 'hair_style'):
            self.assertEqual(result[field], appearance.DEFAULT_APPEARANCE[field])

    def test_save_round_trip_preserves_other_settings(self):
        self.path.write_text(json.dumps({'language': 'es', 'volume': 0.7}), encoding='utf-8')
        skin = dict(appearance.DEFAULT_APPEARANCE, shirt=(1, 50, 255), eye_shape='angry', hair_style='bald')
        self.assertTrue(appearance.save_appearance(skin))
        self.assertEqual(appearance.load_appearance(), skin)
        saved = json.loads(self.path.read_text(encoding='utf-8'))
        self.assertEqual(saved['language'], 'es')
        self.assertEqual(saved['volume'], 0.7)
        self.assertEqual(appearance.current_appearance, skin)

    def test_failed_save_keeps_previous_file_and_active_skin(self):
        self.path.write_text('{"language": "de"}', encoding='utf-8')
        before = self.path.read_bytes()
        with patch.object(appearance.os, 'replace', side_effect=PermissionError):
            self.assertFalse(appearance.save_appearance({'shirt': (1, 2, 3)}))
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(appearance.current_appearance, appearance.DEFAULT_APPEARANCE)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_language_change_preserves_saved_skin(self):
        self.assertTrue(appearance.save_appearance({'eye_shape': 'sleepy'}))
        saved_skin = appearance.load_appearance()
        with patch.object(loc, 'SETTINGS_PATH', str(self.path)), patch.object(loc, 'current_language'):
            self.assertTrue(loc.set_language('es'))
        self.assertEqual(appearance.load_appearance(), saved_skin)

    def test_every_customization_label_is_translated(self):
        keys = ['wardrobe', 'custom_color', 'appearance_save', 'appearance_save_failed']
        keys += ['appearance_' + field for field in appearance.COLOR_FIELDS]
        keys += ['appearance_' + choice for choice in appearance.EYE_SHAPES + appearance.HAIR_STYLES]
        for language in loc.SUPPORTED_LANGUAGES:
            for key in keys:
                self.assertIn(key, loc.TRANSLATIONS[language])


if __name__ == '__main__':
    unittest.main()
