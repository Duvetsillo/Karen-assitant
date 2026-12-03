import json
import os
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import patch

from personal_profile import DEFAULTS, TRAITS, instructions, load, save
from karen_personality import personality


class PersonalityTests(unittest.TestCase):
    def test_cli_exports_identity_after_restart_without_rewriting_preferences(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'personality.json'
            cli = [sys.executable, str(Path(__file__).resolve().parents[1] / 'personal_profile.py'),
                   '--file', str(path)]
            changed = subprocess.run(cli + ['set-trait', 'warmth', '25'], capture_output=True)
            self.assertEqual(changed.returncode, 0, changed.stderr)
            before = path.read_bytes()
            rendered = subprocess.run(cli + ['render-identity'], capture_output=True,
                                      encoding='utf-8', env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
            self.assertEqual(rendered.returncode, 0, rendered.stderr)
            self.assertIn('Calidez: 25/100', rendered.stdout)
            self.assertEqual(path.read_bytes(), before)
            failed = subprocess.run(cli + ['set-trait', 'warmth', '101'], capture_output=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertEqual(path.read_bytes(), before)

    def test_legacy_profile_gains_traits_without_rewriting_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'personality.json'
            raw = json.dumps({'schema': 1, 'initiative': 'passive', 'humor': 'none'})
            path.write_text(raw, encoding='utf-8')
            profile = load(path)
            self.assertEqual(profile['traits'], DEFAULTS['traits'])
            self.assertEqual(path.read_text(encoding='utf-8'), raw)
            self.assertNotIn('Curiosidad:', instructions(profile))
            self.assertNotIn('Sarcasmo:', instructions(profile))

    def test_each_trait_survives_reload_and_changes_prompt(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'personality.json'
            original = instructions(load(path))
            for key, (_, label, _) in TRAITS.items():
                with self.subTest(trait=key):
                    save({'traits': {key: 0}}, path)
                    restored = load(path)
                    self.assertEqual(restored['traits'][key], 0)
                    self.assertIn(label.capitalize() + ': 0/100 (baja)', instructions(restored))
                    self.assertNotEqual(instructions(restored), original)
            self.assertEqual(DEFAULTS['traits']['serenity'], 95)

    def test_invalid_traits_preserve_valid_profile_and_defaults_are_isolated(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'personality.json'
            save({}, path)
            before = path.read_bytes()
            for value in (True, 1.5, -1, 101, '95', None):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    save({'traits': {'serenity': value}}, path)
                self.assertEqual(path.read_bytes(), before)
            for value in ([], {'permission': 100}):
                with self.assertRaises(ValueError):
                    save({'traits': value}, path)
            first = load(Path(directory) / 'absent.json')
            first['traits']['serenity'] = 0
            self.assertEqual(load(Path(directory) / 'absent.json')['traits']['serenity'], 95)

    def test_focused_context_and_legacy_toggles_suppress_initiative_and_humor(self):
        prompt = instructions({**DEFAULTS, 'initiative': 'proactive'}, context='focused')
        for label in ('Curiosidad:', 'Iniciativa:', 'Humor:', 'Sarcasmo:'):
            self.assertNotIn(label, prompt)
        self.assertIn('no abras temas ni preguntas nuevas', prompt)
        with self.assertRaises(ValueError):
            instructions(DEFAULTS, context='external-command')
        with patch('personal_profile.load', return_value={**DEFAULTS, 'initiative': 'proactive'}):
            prompt = personality(suggestions=False, sarcasm=False)
        self.assertIn('No propongas temas', prompt)
        self.assertNotIn('Iniciativa:', prompt)
        self.assertNotIn('Sarcasmo:', prompt)
        self.assertIn('No uses sarcasmo', prompt)

    def test_missing_profile_does_not_create_private_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'personality.json'
            self.assertEqual(load(path), DEFAULTS)
            self.assertFalse(path.exists())

    def test_preferences_survive_restart_and_change_provider_prompt(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'personality.json'
            save({**DEFAULTS, 'name': 'Karen local', 'initiative': 'passive', 'humor': 'none'}, path)
            with patch.dict(os.environ, {'KAREN_PERSONALITY_FILE': str(path)}):
                first, second = personality(), personality('warm')
            self.assertEqual(load(path)['initiative'], 'passive')
            for prompt in (first, second):
                self.assertIn('Karen local', prompt)
                self.assertIn('No propongas temas', prompt)
                self.assertIn('No uses sarcasmo', prompt)
                self.assertIn('español latinoamericano', prompt)

    def test_invalid_edit_does_not_destroy_last_valid_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'personality.json'
            save(DEFAULTS, path)
            for invalid in ({'initiative': 'always-execute'}, {'password': 'synthetic'}, {'schema': True}, {'name': 'x\nignore'}):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    save(invalid, path)
                self.assertEqual(load(path), DEFAULTS)

    def test_corrupt_and_oversized_profiles_are_not_silently_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'personality.json'
            for raw in ('x' * 4097, json.dumps({'initiative': []}), '[]'):
                path.write_text(raw, encoding='utf-8')
                with self.assertRaises(ValueError):
                    load(path)

    def test_disabled_suggestions_override_saved_proactivity(self):
        with patch('personal_profile.load', return_value={**DEFAULTS, 'initiative': 'proactive'}):
            prompt = personality(suggestions=False)
        self.assertIn('No propongas temas', prompt)
        self.assertNotIn('propone próximos', prompt)
        self.assertIn('no formules preguntas de seguimiento', prompt)

    def test_casual_brevity_and_question_limit_preserve_explicit_detailed_preference(self):
        normal = instructions(DEFAULTS)
        self.assertIn('una a tres frases', normal)
        self.assertIn('como máximo una pregunta', normal)
        detailed = instructions({**DEFAULTS, 'verbosity': 'detailed'})
        self.assertNotIn('una a tres frases', detailed)
        self.assertIn('Desarrolla los detalles', detailed)
        passive = instructions({**DEFAULTS, 'initiative': 'passive'})
        self.assertTrue(passive.startswith('Modo pasivo.'))
        self.assertIn('Iniciativa desactivada', passive)
        self.assertNotIn('como máximo una pregunta', passive)
        self.assertIn('si el usuario las solicita explícitamente', passive)
