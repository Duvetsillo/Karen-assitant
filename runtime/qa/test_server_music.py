import unittest

from server_inference_proxy import vault_for, with_music
from server_music import split_music

BLOCK = '\n\n[karen-musica]\nSuena ahora: «Prueba» de Artista.\n[/karen-musica]'
CARRIER = {'role': 'user', 'content': '<<<BEGIN_OPENCLAW_INTERNAL_CONTEXT>>>\nx\n<<<END_OPENCLAW_INTERNAL_CONTEXT>>>'}


class Music(unittest.TestCase):
    def test_every_block_leaves_the_text_and_only_the_last_one_counts(self):
        messages, note = split_music([{'role': 'user', 'content': 'hola' + BLOCK.replace('Prueba', 'Vieja')},
                                      {'role': 'assistant', 'content': 'dime'},
                                      {'role': 'user', 'content': '¿qué suena?' + BLOCK}, CARRIER])
        self.assertEqual([m['content'] for m in messages[:3]], ['hola', 'dime', '¿qué suena?'])
        self.assertEqual(note, 'Suena ahora: «Prueba» de Artista.')

    def test_an_old_block_is_not_reused(self):
        _, note = split_music([{'role': 'user', 'content': 'hola' + BLOCK}, {'role': 'assistant', 'content': 'dime'},
                               {'role': 'user', 'content': '¿qué hora es?'}])
        self.assertEqual(note, '')

    def test_tool_turns_keep_it_and_the_input_is_not_modified(self):
        source = [{'role': 'user', 'content': 'hola' + BLOCK}, {'role': 'tool', 'content': 'x'}]
        messages, note = split_music(source)
        result = with_music({'messages': messages}, note)
        self.assertIn('Prueba', result['messages'][0]['content'])
        self.assertTrue(result['messages'][0]['content'].startswith('hola\n\n[Música'))
        self.assertTrue(source[0]['content'].endswith(BLOCK))
        self.assertEqual(messages[0]['content'], 'hola')

    def test_without_music_nothing_changes(self):
        payload = {'messages': [{'role': 'user', 'content': 'hola'}]}
        messages, note = split_music(payload['messages'])
        self.assertEqual(messages, payload['messages'])
        self.assertIs(with_music(payload, note), payload)


    def test_notes_are_searched_for_music_only_when_requested(self):
        def ask(text):
            return {'messages': [{'role': 'user', 'content': text}]}
        self.assertIsNone(vault_for(ask('¿te gusta lo que escucho?'), 'x', 'notas'))
        self.assertEqual(vault_for(ask('¿te gusta lo que escucho?'), '', 'notas'), 'notas')
        self.assertEqual(vault_for(ask('busca en mis notas de Obsidian esa canción'), 'x', 'notas'), 'notas')

if __name__ == '__main__':
    unittest.main()
