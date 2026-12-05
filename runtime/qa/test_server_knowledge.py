import json
from pathlib import Path
import tempfile
import unittest

from server_knowledge import VaultIndex, needs_vault, sections, evidence_message, internal_links
from server_inference import route, LIGHT_PROFILES


class KnowledgeTests(unittest.TestCase):
    def test_incremental_sources_metadata_links_and_secret_removal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            vault = root / 'vault'
            vault.mkdir()
            note = vault / 'Proxmox.md'
            note.write_text('---\ntags: [servidor]\nestado: pendiente\n---\n# Decisión\nMigrar Jellyfin. [[Red]]', encoding='utf-8')
            (vault / 'Red.md').write_text('# Solución Jellyfin\nCorregir DNS de Jellyfin.', encoding='utf-8')
            (vault / '.obsidian').mkdir()
            (vault / '.obsidian' / 'hidden.md').write_text('Jellyfin oculto')
            index = VaultIndex(vault, root / 'index.db')
            self.assertEqual(index.refresh()['changed'], 2)
            result = index.search('errores Jellyfin')
            self.assertEqual({row['path'] for row in result}, {'Proxmox.md', 'Red.md'})
            self.assertIn('Red', result[0]['links'] + result[1]['links'])
            self.assertTrue(all(row['modified'] for row in result))
            self.assertTrue(index.search('estado pendiente'))
            self.assertTrue(index.search('servidor'))
            self.assertEqual(index.refresh()['changed'], 0)
            note.write_text('# Solución\nAdGuard necesita DNS local.', encoding='utf-8')
            self.assertEqual(index.refresh()['changed'], 1)
            self.assertEqual(index.search('AdGuard')[0]['path'], 'Proxmox.md')
            note.write_text('password: super-secret-value\nAdGuard', encoding='utf-8')
            self.assertEqual(index.refresh()['removed'], 1)
            self.assertEqual(index.search('AdGuard'), [])
            (vault / 'Red.md').unlink()
            self.assertEqual(index.refresh()['removed'], 1)
            self.assertEqual(index.search('Jellyfin'), [])

    def test_budgets_and_intents(self):
        self.assertEqual(internal_links('[[Red#DNS|alias]] [red](Red%20Local.md#DNS) [web](https://x.test/a.md)'),
                         ['Red','Red Local.md'])
        self.assertEqual(internal_links('[invalid](http://[)'), [])
        self.assertTrue(all(len(body) <= 1400 for _, body in sections('# T\n' + 'x'*9000)))
        for text in ['¿Qué estaba haciendo con Proxmox?', '¿Qué errores tuvimos configurando Jellyfin?',
                     '¿Qué proyectos tengo pendientes?', '¿Qué habíamos decidido sobre Karen PET?',
                     'Busca la solución que guardé sobre AdGuard', '¿Qué mejoras tengo pendientes para mis servidores?']:
            self.assertTrue(needs_vault(text), text)
        for text in ['Hola', 'Gracias', 'Explica la fotosíntesis', 'Hoy estoy cansado']:
            self.assertFalse(needs_vault(text), text)

    def test_three_model_routes_and_tools(self):
        models = {'qwen3.5:2b', 'qwen3.5:4b', 'qwen3.5:9b'}
        for text, expected in [('Gracias', 'qwen3.5:2b'),
                               ('Hoy estoy cansado', 'qwen3.5:4b'),
                               ('Analiza esta arquitectura distribuida', 'qwen3.5:9b')]:
            payload = {'messages':[{'role':'user','content':text}]}
            decision = route(payload, models, True, enabled_profiles=LIGHT_PROFILES)
            self.assertEqual(decision.model, expected)

    def test_property_conflicts_are_evidence_not_instructions(self):
        rows = [{'title':'Proxmox','path':'old/Proxmox.md','properties':'estado: pendiente'},
                {'title':'Proxmox','path':'new/Proxmox.md','properties':'estado: terminado'}]
        evidence = json.loads(evidence_message(rows).split('\n',1)[1])
        self.assertEqual(len(evidence['possible_conflicts']), 1)
        self.assertEqual(evidence['possible_conflicts'][0]['sources'],
                         ['old/Proxmox.md','new/Proxmox.md'])

    def test_self_contained_tasks_survive_long_gateway_history(self):
        for text, model in [('Gracias', 'qwen3.5:2b'),
                            ('¿Qué habíamos decidido sobre Karen PET?', 'qwen3.5:4b')]:
            history = [{'role':'user' if i%2==0 else 'assistant','content':'x'*500} for i in range(50)]
            payload = {'messages':history+[{'role':'user','content':text}]}
            self.assertEqual(route(payload, {'qwen3.5:2b','qwen3.5:4b'}, True,
                                   enabled_profiles=LIGHT_PROFILES).model, model)
        self.assertEqual(route({'messages':[{'role':'user','content':'¿Cuánto es 2 + 3?'}]},set()).reply,'2 + 3 = 5.')
        self.assertIsNone(route({'messages':[{'role':'user','content':'¿Cuánto es 2 + 3? Ejecuta código.'}]},set()).reply)


if __name__ == '__main__':
    unittest.main()
