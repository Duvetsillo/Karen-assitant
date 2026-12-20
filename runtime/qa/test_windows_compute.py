import unittest
from unittest.mock import patch

from windows_compute import WindowsCompute


class WindowsComputeBoundaryTests(unittest.TestCase):
    def test_canonical_turn_never_transmits_bootstrap_history_or_preferences(self):
        compute = WindowsCompute('a' * 40)
        compact = {'messages': [{'role': 'system', 'content': 'private bootstrap'},
                                {'role': 'user', 'content': 'Muchas gracias.'}],
                   'options': {'num_ctx': 8192, 'num_predict': 384}}
        original = {'messages': [*compact['messages'][:-1], {'role': 'assistant', 'content': 'private history'},
                                 compact['messages'][-1]]}
        result = {'done': True}
        with patch.object(compute, 'chat', return_value=result) as chat:
            self.assertIs(compute.evaluated(compact, 'social', original, lambda *_: True), result)
            messages, budget = chat.call_args.args
            self.assertEqual(messages[-1], {'role': 'user', 'content': 'Muchas gracias.'})
            self.assertNotIn('private', repr(messages))
            self.assertEqual(budget, {'num_ctx': 4096, 'num_predict': 160})

    def test_private_and_reasoning_turns_stay_on_ct101(self):
        compute = WindowsCompute('a' * 40)
        compact = {'messages': [{'role': 'user', 'content': 'Hoy me siento muy cansado.'}], 'options': {}}
        with patch.object(compute, 'chat') as chat:
            self.assertIsNone(compute.evaluated(compact, 'conversation', compact, lambda *_: True))
            compact.update(think=True, messages=[{'role': 'user', 'content': 'Muchas gracias.'}])
            self.assertIsNone(compute.evaluated(compact, 'social', compact, lambda *_: True))
            chat.assert_not_called()

    def test_stale_offer_cannot_open_inference_connection(self):
        compute = WindowsCompute('a' * 40)
        with patch('windows_compute.poll_compute_offer', return_value=None), \
                patch('windows_compute.urllib.request.build_opener') as connection:
            self.assertIsNone(compute.chat([], {}))
            connection.assert_not_called()
