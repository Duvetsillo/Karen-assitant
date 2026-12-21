"""Optional, bounded Windows lease. The gateway retains CPU authority."""
import http.client
import json
import os
from pathlib import Path
import re
import urllib.error
import urllib.request

from desktop_compute_status import poll_compute_offer
from server_inference import normalize, intent_text, light_payload

MODEL = 'qwen3.5:4b'
MAX_REPLY_BYTES = 100000
WORKER_TIMEOUT_SECONDS = 22
PUBLIC_TURNS = {
    'social': {
        'gracias': 'Gracias.', 'muchas gracias': 'Muchas gracias.',
        'hasta luego': 'Hasta luego.', 'hasta manana': 'Hasta mañana.', 'adios': 'Adiós.',
    },
    'conversation': {
        'como estas': '¿Cómo estás?', 'cuentame algo': 'Cuéntame algo en una frase.',
        'cuentame un chiste': 'Cuéntame un chiste breve.',
    },
}
PUBLIC_SYSTEM = ('Eres Karen, una asistente personal. Responde en español con una frase breve, '
                 'calmada y natural. No tienes herramientas ni acceso a información personal.')


def public_windows_turn(payload, workspace, profiles):
    """Recognize isolated public turns even after a long gateway history.

    Only the allowlisted canonical prompt is sent by WindowsCompute.evaluated.
    The original history, identity files and tool schemas stay on CT101.
    """
    messages = payload.get('messages', [])
    if (not messages or payload.get('format') or payload.get('think')
            or messages[-1].get('role') != 'user'
            or any(messages[-1].get(key) for key in ('images', 'tool_calls'))
            or (len(messages) > 1 and (messages[-2].get('role') == 'tool'
                                       or messages[-2].get('tool_calls')))):
        return None
    content = messages[-1].get('content')
    if not isinstance(content, str):
        return None
    key = normalize(intent_text(content, preserve=True)).strip(' ¿?¡!.')
    for profile, turns in PUBLIC_TURNS.items():
        if profile not in profiles or key not in turns:
            continue
        isolated = {**payload, 'messages': [m for m in messages if m.get('role') == 'system'] +
                    [{'role': 'user', 'content': turns[key]}]}
        try:
            compact = light_payload(isolated, workspace, profile)
        except (OSError, ValueError, TypeError):
            return None
        return profile, compact
    return None


class WindowsCompute:
    def __init__(self, token, port=11436):
        if not isinstance(token, str) or not re.fullmatch(r'[!-~]{32,256}', token):
            raise ValueError('Invalid Windows worker credential')
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError('Invalid Windows worker port')
        self.token, self.port = token, port

    @classmethod
    def configured(cls):
        if os.getenv('KAREN_WINDOWS_COMPUTE') != '1':
            return None
        credential = Path(os.environ['CREDENTIALS_DIRECTORY']) / 'gpu_token'
        return cls(credential.read_text().strip(), int(os.getenv('KAREN_WINDOWS_COMPUTE_PORT', '11436')))

    def chat(self, messages, budget, transport=None, model=MODEL):
        offer = poll_compute_offer(self.port, self.token)
        if offer is None or not offer.current():
            return None
        # The worker repeats admission immediately before contacting Ollama.
        request = urllib.request.Request(f'http://127.0.0.1:{self.port}/chat',
            json.dumps({'messages': messages, 'options': budget, 'model': model}).encode(),
            {'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/json'})
        if transport is None:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        else:
            opener, request.client_socket, request.client_done, request.client_cancelled = transport
        try:
            with opener.open(request, timeout=WORKER_TIMEOUT_SECONDS) as response:
                if response.status != 200:
                    return None
                data = response.read(MAX_REPLY_BYTES + 1)
            if len(data) > MAX_REPLY_BYTES:
                return None
            result = json.loads(data)
            if (not isinstance(result, dict) or result.get('model') != model or result.get('done') is not True or
                    result.get('done_reason') not in (None, 'stop')):
                return None
            message = result.get('message')
            if (not isinstance(message, dict) or message.get('role') != 'assistant' or message.get('tool_calls') or
                    not isinstance(message.get('content'), str) or not message['content'].strip()):
                return None
            # Emit only evaluated output plus aggregate timing. Other worker fields
            # must not become upstream protocol events.
            final = {'model': model, 'done': True, 'done_reason': 'stop',
                     'message': {'role': 'assistant', 'content': message['content']}}
            for name in ('eval_count', 'eval_duration', 'prompt_eval_count', 'prompt_eval_duration',
                         'total_duration', 'load_duration'):
                value = result.get(name)
                if type(value) is int and 0 <= value <= 2**63 - 1:
                    final[name] = value
            first_token = result.get('worker_ttft_ms')
            if type(first_token) in (int, float) and 0 <= first_token <= WORKER_TIMEOUT_SECONDS * 1000:
                final['worker_ttft_ms'] = first_token
            return final
        except urllib.error.HTTPError as error:
            error.close()
            return None
        except (OSError, ValueError, http.client.HTTPException):
            return None

    def evaluated(self, compact, profile, original, valid, transport=None):
        # Forward only canonical, non-personal turns. The CPU route retains the
        # complete personality bootstrap, private preferences, memory and history.
        if compact.get('think') or profile not in PUBLIC_TURNS:
            return None
        user = compact['messages'][-1]
        if set(user) != {'role', 'content'} or user['role'] != 'user' or not isinstance(user['content'], str):
            return None
        key = normalize(user['content']).strip(' ¿?¡!.')
        prompt = PUBLIC_TURNS[profile].get(key)
        if prompt is None:
            return None
        options = compact['options']
        result = self.chat([{'role': 'system', 'content': PUBLIC_SYSTEM}, {'role': 'user', 'content': prompt}],
                           {'num_ctx': min(4096, options['num_ctx']), 'num_predict': min(160, options['num_predict'])},
                           transport=transport, model="qwen3.5:2b" if profile == "social" else MODEL)
        return result if result is not None and valid(result, profile, original) else None
