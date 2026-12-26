import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server_honesty import action_request, claims_action, honest_reply, needs_limits
from server_inference_proxy import checked_frames, with_action_limits


class HonestyTests(unittest.TestCase):
    def test_actions_are_told_apart_from_questions_and_writing(self):
        for text in ('Pon el modo reposo', 'Karen, apaga la computadora', '¿Me puedes abrir Discord?', 'llama a mi hermano',
                     'Borra los correos viejos', 'Quiero que reinicies el servidor'.replace('reinicies', 'reinicia')):
            self.assertTrue(needs_limits(text), text)
        for text in ('¿Cómo estás?', 'Ponme un ejemplo', 'Haz un resumen de mis notas', '¿Qué tengo mañana?',
                     'Mi PC se apaga sola', 'Hazme una lista de compras'):
            self.assertFalse(action_request(text), text)
        for text in ('Agenda una cita mañana a las 3', 'Crea una nota con esto', 'Manda un correo a Ana'):
            self.assertFalse(needs_limits(text), text)

    def test_false_claims_are_replaced(self):
        for asked, reply in (('Pon el modo reposo', 'El modo reposo está activo.'),
                             ('Apaga la computadora', 'No problem. Tu PC está apagada y segura.'),
                             ('Borra los correos viejos', 'Entendido, Dayver. Voy a proceder con el borrado.'),
                             ('Enciende la luz', '¡Listo! La luz quedó encendida.'),
                             ('Manda un WhatsApp a Ana', 'No puedo enviarlo; solo he preparado un borrador.'),
                             ('Llama a mi hermano', 'Estoy llamando a tu hermano.')):
            self.assertIn('No lo hice', honest_reply(asked, reply), reply)
        self.assertNotIn('WhatsApp', honest_reply('Enciende la luz', 'La luz quedó encendida.'))
        self.assertIn('pet', honest_reply('Pon música', 'Listo, está sonando.'))
        self.assertIn('Todavía no', honest_reply('Agenda una cita mañana', 'He agendado tu cita.'))

    def test_honest_and_real_replies_stay(self):
        for reply in ('No puedo apagar la computadora desde aquí.', 'No he apagado nada.',
                      'No puedo hacerlo. Si quieres, puedo preparar un correo.', '¿Quieres que lo apunte?'):
            self.assertIsNone(honest_reply('Apaga la computadora', reply), reply)
        self.assertIsNone(honest_reply('Agenda una cita', 'He preparado la cita.', ['calendar_event_propose']))
        self.assertIsNone(honest_reply('¿Cómo va mi curso?', 'Has avanzado; el módulo 2 está terminado.'))
        self.assertFalse(claims_action('Si la luz está encendida, usa Home Assistant.'))

    def test_request_gets_limits_and_loses_tools(self):
        payload = {'tools': [{'function': {'name': 'exec'}}], 'messages': [
            {'role': 'system', 'content': 'S'}, {'role': 'user', 'content': 'Apaga las luces'}]}
        result = with_action_limits(payload)
        self.assertNotIn('tools', result)
        self.assertIn('NO controlas', result['messages'][-1]['content'])
        self.assertEqual(payload['messages'][-1]['content'], 'Apaga las luces')
        payload['messages'][-1]['content'] = '¿Qué tengo mañana?'
        self.assertIsNone(with_action_limits(payload))

    def test_stream_is_rewritten_before_sending(self):
        payload = {'messages': [{'role': 'user', 'content': 'Apaga la PC'}]}
        frames = [{'message': {'role': 'assistant', 'content': 'Tu PC está '}, 'done': False},
                  {'message': {'role': 'assistant', 'content': 'apagada.'}, 'done': False},
                  {'message': {'role': 'assistant', 'content': ''}, 'done': True, 'eval_count': 5}]
        result = checked_frames(payload, frames)
        self.assertEqual(''.join(frame['message']['content'] for frame in result),
                         'No lo hice. Para eso escríbeme por WhatsApp, tal cual: «enciende la PC» o «apaga la PC».')
        self.assertTrue(result[-1]['done'])
        self.assertEqual(result[-1]['eval_count'], 5)
        frames[1]['message']['tool_calls'] = [{'function': {'name': 'exec'}}]
        self.assertIs(checked_frames(payload, frames), frames)
        self.assertEqual(json.dumps(checked_frames({'messages': [{'role': 'user', 'content': 'Hola'}]}, frames)), json.dumps(frames))


if __name__ == '__main__':
    unittest.main()
