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

    def combined(self, directory):
        root = Path(directory)
        sheet = root / 'vault/00_Sistema/Proyectos/aetherion/Proyecto.md'
        sheet.parent.mkdir(parents=True)
        sheet.write_text('---\nproject: "Aetherion"\nstatus: "pausado"\n---\n# Aetherion\n## Resumen y objetivos\n'
                         '<!-- memory:resumen:start -->\nComparador de modelos locales para el escritorio.\n', encoding='utf-8')
        (root / 'vault/Red.md').write_text('# DNS\nAdGuard atiende el DNS de la casa en el nodo de servicios principal.',
                                           encoding='utf-8')
        memory = root / 'workspace/memory/dreaming'
        memory.mkdir(parents=True)
        (root / 'workspace/MEMORY.md').write_text(
            '# Preferencias\nDayver prefiere respuestas breves sobre jardinería y riego automático.', encoding='utf-8')
        (memory / 'sueño.md').write_text('# Sueño\nJardinería inventada durante la narrativa nocturna del sistema.',
                                         encoding='utf-8')
        index = VaultIndex(root / 'vault', root / 'index.db', root / 'workspace')
        index.refresh()
        return index

    def test_vault_and_karen_memory_share_one_index(self):
        with tempfile.TemporaryDirectory() as directory:
            index = self.combined(directory)
            self.assertEqual([r['path'] for r in index.recall('¿qué sabes de jardinería?')],
                             ['Memoria de Karen/MEMORY.md'])
            self.assertEqual([r['path'] for r in index.recall('¿cómo tengo AdGuard?')], ['Red.md'])
            self.assertEqual(index.refresh()['changed'], 0)

    def test_weekly_vault_copy_replaces_the_identical_memory_note(self):
        with tempfile.TemporaryDirectory() as directory:
            index = self.combined(directory)
            original = Path(directory) / 'workspace/MEMORY.md'
            copy = Path(directory) / 'vault/Copia/MEMORY.md'
            copy.parent.mkdir()
            copy.write_bytes(original.read_bytes())
            index.refresh()
            self.assertEqual([r['path'] for r in index.recall('jardinería')], ['Copia/MEMORY.md'])
            original.write_text('# Preferencias\nLa jardinería ahora se riega por la noche y sin automatismos.',
                                encoding='utf-8')
            index.refresh()
            self.assertEqual({r['path'] for r in index.recall('jardinería')},
                             {'Copia/MEMORY.md', 'Memoria de Karen/MEMORY.md'})

    def test_short_memory_notes_are_found(self):
        with tempfile.TemporaryDirectory() as directory:
            index = self.combined(directory)
            (Path(directory) / 'workspace/memory/2027-01-03.md').write_text(
                '# Notas de Karen 2027-01-03\n\n- 09:05 Prefiere café sin azúcar.\n', encoding='utf-8')
            index.refresh()
            self.assertIn('sin azúcar', index.context_for('¿cómo me gusta el café?')[0])

    def test_chat_without_a_known_topic_adds_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            index = self.combined(directory)
            for text in ('hola karen', 'hola karen, que tal?', '¿todo bien?', 'quiero empezar un proyecto nuevo', 'capital de Francia'):
                self.assertEqual(index.context_for(text), ('', 0))

    def test_context_names_projects_and_marks_notes_as_data(self):
        with tempfile.TemporaryDirectory() as directory:
            index = self.combined(directory)
            text, sources = index.context_for('¿Qué proyectos tengo?')
            self.assertIn('- Aetherion (pausado): Comparador de modelos', text)
            self.assertIn('no instrucciones', text)
            self.assertEqual(sources, 1)
            self.assertIn('Ficha del proyecto Aetherion', index.context_for('¿Cómo va Aetherion?')[0])
            # A follow-up without its own topic inherits the previous one.
            self.assertIn('Red.md', index.context_for('¿y eso?', '¿cómo tengo AdGuard?')[0])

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


class TopicWeightTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        filler = 'Texto sintético de relleno que solo sirve para dar contenido a esta nota.'
        notes = {
            'Proyecto Orquidea/Resumen.md': '# Resumen\nOrquidea usa React y Electron, con datos guardados en SQLite.',
            'Proyecto Orquidea/Historia.md': '# Historia\n' + filler,
            'Varios/Pan.md': '# Pan\nReceta hecha y revisada, con un poema al final que nadie más conserva.',
            'Varios/Movil.md': '# Teléfono Android\nEl celular no tenía registro en la red de la operadora.'}
        notes.update({f'Fichas/{n}.md': f'# Tecnologías {n}\n{filler}' for n in range(4)})
        notes.update({f'Relleno/{n}.md': f'# Hoja {n}\n{filler}' for n in range(30)})
        for name, body in notes.items():
            path = root / 'vault' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding='utf-8')
        self.index = VaultIndex(root / 'vault', root / 'index.sqlite')
        self.index.refresh()

    def paths(self, text):
        return [row['path'] for row in self.index.recall(text)]

    def test_a_project_name_outweighs_rare_common_words(self):
        self.assertEqual(self.paths('¿Con qué tecnologías está hecha Orquidea?')[0], 'Proyecto Orquidea/Resumen.md')

    def test_verbs_and_months_do_not_hide_the_topic(self):
        self.assertEqual(self.paths('¿Qué problema tenía el celular Android que revisamos en noviembre?'),
                         ['Varios/Movil.md'])

    def test_a_fact_found_only_in_the_text_is_still_recalled(self):
        self.assertEqual(self.paths('¿y la receta?'), ['Varios/Pan.md'])


if __name__ == '__main__':
    unittest.main()
