import base64
import email
import email.policy
import io
import json
import tempfile
import unittest
import urllib.error

from server_inference_proxy import with_mail_request
from server_mail_compose import Mailbox
from server_mail_send import Sender

SECRET = {'account': 'yo@example.com', 'client_id': 'c', 'refresh_token': 'r'}
ID = '00000000-0000-4000-8000-00000000000'


class SenderTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, self.calls, self.fail = folder.name, [], None

    def sender(self, only_self=False, secret=SECRET):
        def post(url, data, headers):
            if 'token' in url:
                return {'access_token': 't'}
            self.calls.append(json.loads(data))
            if self.fail:
                raise self.fail
            return {'id': 'x'}
        return Sender(self.folder, lambda: secret, only_self, post)

    def request(self, n=1, **changes):
        return {'op': 'send', 'id': ID + str(n), 'to': 'eva@example.com', 'subject': 'Mañana', 'body': 'Hola, Eva:\n\nNo puedo.', **changes}

    def test_sends_the_exact_text_once(self):
        sender = self.sender()
        self.assertEqual(sender.handle(self.request(thread_id='abcdef12', in_reply_to='<a@b>'))['status'], 'sent')
        self.assertEqual(sender.handle(self.request())['status'], 'duplicate')
        self.assertEqual(len(self.calls), 1)
        message = email.message_from_bytes(base64.urlsafe_b64decode(self.calls[0]['raw']), policy=email.policy.default)
        self.assertEqual((message['To'], message['Subject'], message['In-Reply-To']), ('eva@example.com', 'Mañana', '<a@b>'))
        self.assertEqual(message.get_content().strip(), 'Hola, Eva:\n\nNo puedo.')
        self.assertEqual(self.calls[0]['threadId'], 'abcdef12')

    def test_test_mode_reaches_only_the_own_address(self):
        sender = self.sender(only_self=True)
        self.assertEqual(sender.handle(self.request())['status'], 'test_mode')
        self.assertEqual(self.calls, [])
        self.assertEqual(sender.handle(self.request(to='Yo@example.com'))['status'], 'sent')

    def test_doubtful_results_are_never_repeated(self):
        for n, error, status in ((1, TimeoutError(), 'uncertain'),
                                 (2, urllib.error.HTTPError('u', 503, 'x', {}, io.BytesIO()), 'uncertain'),
                                 (3, urllib.error.HTTPError('u', 400, 'x', {}, io.BytesIO()), 'rejected')):
            self.fail = error
            self.assertEqual(self.sender().handle(self.request(n))['status'], status)
            self.assertEqual(self.sender().handle(self.request(n))['status'], 'duplicate')
        self.assertEqual(len(self.calls), 3)

    def test_rejects_injection_extra_recipients_and_unknown_fields(self):
        for changes in ({'to': 'a@example.com, b@example.com'}, {'to': 'a@example.com\nBcc: b@example.com'}, {'subject': 'x\nBcc: b@example.com'},
                        {'subject': ''}, {'body': ' '}, {'body': 'x' * 5001}, {'bcc': 'b@example.com'}, {'in_reply_to': '<a>\n<b>'}, {'id': '1'}, {'op': 'read'}):
            with self.assertRaises(ValueError, msg=changes):
                self.sender().handle(self.request(**changes))
        self.assertEqual(self.calls, [])

    def test_daily_limit_and_missing_permission(self):
        sender = self.sender()
        results = [sender.handle(self.request(id=f'00000000-0000-4000-8000-{n:012}'))['status'] for n in range(21)]
        self.assertEqual((results.count('sent'), results[-1]), (20, 'daily_limit'))
        self.assertEqual(self.sender(secret=None).handle(self.request(9))['status'], 'no_permission')


class ComposeTests(unittest.TestCase):
    MAILS = {'1': ('Eva Prueba <eva@example.com>', 'yo@example.com'), '2': ('Eva Otra <eva.otra@example.com>', 'yo@example.com'),
             '3': ('Marta <no-reply@example.com>', 'yo@example.com'), '4': ('yo@example.com', 'Leo Ruiz <leo@example.com>')}

    def box(self):
        def get(resource, parameters=None):
            if resource == 'profile':
                return {'emailAddress': 'yo@example.com'}
            if resource.startswith('messages/'):
                sender, to = self.MAILS[resource.split('/')[1]]
                return {'threadId': 'abcdef12', 'payload': {'headers': [{'name': n, 'value': v} for n, v in (
                    ('From', sender), ('To', to), ('Subject', 'Clase'), ('Message-ID', '<m@example.com>'))]}}
            query = parameters['q']
            sent, needle = 'in:sent' in query, query.split(':')[-1].strip('()').lower()
            return {'messages': [{'id': i} for i, (f, t) in self.MAILS.items() if ('yo@' in f) == sent and needle in (t if sent else f).lower()]}
        return Mailbox(get)

    def test_addresses_come_from_the_owner_or_the_mailbox(self):
        box = self.box()
        self.assertIn('error', box.resolve('inventada@example.com', 'escríbele a Eva'))
        self.assertEqual(box.resolve('nuevo@example.com', 'mándale un correo a Nuevo@example.com')['written_before'], False)
        self.assertEqual(len(box.resolve('Eva')['candidatos']), 2)
        self.assertEqual(box.resolve('Leo'), {'to': 'leo@example.com', 'name': 'Leo Ruiz', 'written_before': True})
        self.assertEqual(box.resolve('mí')['to'], 'yo@example.com')
        for name in ('Marta', 'Nadie', '', 'x'):
            self.assertIn('error', box.resolve(name))

    def test_reply_uses_the_real_thread(self):
        found = self.box().resolve('eva@example.com', 'responde a eva@example.com', True)
        self.assertEqual((found['thread_id'], found['in_reply_to'], found['subject']), ('abcdef12', '<m@example.com>', 'Clase'))


class MailTurnTests(unittest.TestCase):
    TOOLS = [{'type': 'function', 'function': {'name': n}} for n in ('exec', 'mail_draft')]

    def narrow(self, *messages):
        return with_mail_request({'tools': self.TOOLS, 'messages': [{'role': 'system', 'content': 'S'}, *messages]})

    def test_only_requests_to_write_are_narrowed(self):
        for text in ('Karen, respóndele a Eva que mañana no puedo', 'Escríbele un correo a Leo diciendo que ya terminé',
                     '¿Puedes mandarle un correo a Eva?', 'redacta un email para mi profesor', 'Envíame un correo de prueba'):
            result = self.narrow({'role': 'user', 'content': text})
            self.assertEqual([t['function']['name'] for t in result['tools']], ['mail_draft'], text)
        for text in ('¿Tengo correos nuevos?', '¿Quién me mandó un correo ayer?', 'léeme el último correo de Eva', 'hola',
                     'hazlo más formal', 'responde corto', 'cambia la hora'):
            self.assertIsNone(self.narrow({'role': 'user', 'content': text}), text)

    def test_changes_follow_a_draft_and_the_second_call_has_no_tools(self):
        before = [{'role': 'user', 'content': 'Escríbele un correo a Leo'},
                  {'role': 'assistant', 'content': '', 'tool_calls': [{'function': {'name': 'mail_draft', 'arguments': {}}}]},
                  {'role': 'tool', 'content': '{}'}, {'role': 'assistant', 'content': 'Aquí tienes el borrador'}]
        self.assertIsNotNone(self.narrow(*before, {'role': 'user', 'content': 'hazlo más formal'}))
        self.assertIsNone(self.narrow(*before, {'role': 'user', 'content': '¿qué tengo hoy?'}))
        self.assertNotIn('tools', self.narrow(*before[:3]))


if __name__ == '__main__':
    unittest.main()
