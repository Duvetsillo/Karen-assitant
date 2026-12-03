import base64
import json
import unittest

from qa.verify_personality_remote import cases, evaluate, remote_script


class PersonalityRemoteTests(unittest.TestCase):
    def test_cases_are_synthetic_and_defaults_are_isolated(self):
        first = cases()
        first[0][1]['traits']['warmth'] = 0
        self.assertEqual(cases()[0][1]['traits']['warmth'], 80)
        self.assertEqual(first[1][1]['initiative'], 'passive')

    def test_remote_program_only_posts_synthetic_data_to_loopback(self):
        source = remote_script()
        compile(source, '<remote-acceptance>', 'exec')
        encoded = source.split('base64.b64decode(', 1)[1].split(')', 1)[0].strip("'")
        payloads = json.loads(base64.b64decode(encoded))
        self.assertEqual(len(payloads), 2)
        for case in payloads:
            payload = case['payload']
            self.assertFalse(payload['think'])
            self.assertNotIn('tools', payload)
            self.assertEqual(payload['options']['num_gpu'], 0)
            self.assertIn('Caso ficticio:', payload['messages'][1]['content'])
        self.assertIn('http://127.0.0.1:11434/api/chat', source)

    def test_checks_report_failure_instead_of_certifying_bad_outputs(self):
        rows = [{'case': name, 'prompt_sha256': name, 'done': True,
                 'done_reason': 'stop', 'content': content} for name, content in
                [('proactive', '¿Qué quieres fotografiar?'), ('passive', 'Entendido.')]]
        self.assertTrue(evaluate(rows)['passed'])
        rows[1]['content'] = '¿Quieres ideas?'
        self.assertFalse(evaluate(rows)['passed'])
        rows[1]['content'] = 'Entendido.'
        rows[0]['done_reason'] = 'length'
        self.assertFalse(evaluate(rows)['passed'])
        rows[0]['content'] = None
        self.assertFalse(evaluate(rows)['passed'])
        for invalid in ([], rows[::-1], rows[:1]):
            with self.assertRaises(ValueError):
                evaluate(invalid)


if __name__ == '__main__':
    unittest.main()
