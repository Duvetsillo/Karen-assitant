"""Authenticated loopback Ollama facade. No outbound tools or channel delivery."""
import hmac
import ipaddress
import http.client
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import random
import re
import socket
import sqlite3
import select
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from urllib.parse import unquote, urlsplit
from compute_mode import ComputeModeStore
from server_honesty import LIMITS, honest_reply, needs_limits
from server_music import music_message, split_music
from server_knowledge import VaultIndex, evidence_message, needs_vault, normalized

from server_inference import (Admission, Decision, ModelManager, ReplyCache, Trace, route,
                              light_payload, light_profile, valid_light_reply,
                              LIGHT_PROFILES, intent_text)
from server_neural_events import NeuralEvents


class GPUUnavailable(Exception):
    pass


# System prompt and tool schemas alone take about 20K characters. Keep the
# conversation while the whole request still fits in GPU_CONTEXT_TOKENS.
COMPACT_GPU_HISTORY_AT_CHARS = 36000
MAX_GPU_REQUEST_CHARS = 65536
# A real WhatsApp turn needs about 6K tokens. 16K matches the CT101 route and
# keeps Qwen 3.5 4B fully in the 6 GB RTX 2060.
GPU_CONTEXT_TOKENS = 16384
# A PC that is off, asleep or filtered must not delay the CT101 fallback.
GPU_CONNECT_TIMEOUT_SECONDS = 3
GPU_READ_TIMEOUT_SECONDS = 90


def is_context_notice_only(text):
    if not isinstance(text, str):
        return False
    normalized = ''.join(character for character in unicodedata.normalize('NFKD', text.lower())
                         if not unicodedata.combining(character))
    known_notice = ('la peticion supera el contexto 4096 de qwen 4b en la rtx' in normalized or
                    'la conversacion todavia excede el contexto disponible de la rtx' in normalized)
    if not known_notice:
        return False
    # A pasted notice may be discussed as text. If the same turn asks Karen to
    # perform an operation, keep the full operational prompt and tool schemas.
    return not re.search(
        r'\b(investiga|busca|ejecuta|abre|modifica|instala|actualiza|envia|enciende|apaga|'
        r'cambia|configura|despliega|revisa|haz|crea|borra|elimina|resuelve|soluciona)\b',
        normalized)


def is_gateway_context(message):
    """Recognize the transient carrier OpenClaw appends after the user's turn."""
    content = message.get('content')
    return (message.get('role') == 'user' and isinstance(content, str) and
            content.startswith('<<<BEGIN_OPENCLAW_INTERNAL_CONTEXT>>>\n') and
            content.rstrip().endswith('\n<<<END_OPENCLAW_INTERNAL_CONTEXT>>>'))


SAVE_REQUEST = re.compile(
    r'^(?:(?:hola|oye|ok|karen|por favor|porfa)[\s,.!:]*)*'
    r'(?:recuerda(?:me)? (?:que|esto|eso|lo siguiente)\b|recuerda:|(?:anota|apunta|memoriza)(?:lo|me)?\b|'
    r'guarda(?:lo)? en (?:tu )?memoria\b|no (?:te )?olvides (?:de )?que\b|acuerdate (?:de )?que\b)')
SMALL_TALK = re.compile(r'^(?:hola|hey|buen[oa]s|gracias|ok|vale|adios|chao)\b')


def user_turns(messages):
    return [index for index, message in enumerate(messages)
            if message.get('role') == 'user' and isinstance(message.get('content'), str)
            and not is_gateway_context(message)]


def written_text(content):
    """Return what the user wrote, without the block karen-pre-recall prepends."""
    text = intent_text(content, preserve=True)
    if text.startswith('Recuerdos recuperados del índice local. '):
        start = text.find('\n') + 1
        try:
            _, end = json.JSONDecoder().raw_decode(text, start)
        except ValueError:
            return text
        rest = text[end:]
    elif text.startswith(('La búsqueda local no recuperó recuerdos pertinentes. ',
                          'La recuperación de memoria falló o quedó incompleta. ')):
        rest = text[text.find('\n'):] if '\n' in text else ''
    else:
        return text
    return intent_text(rest, preserve=True) if rest.startswith('\n\n') else text


def with_memory_request(payload):
    """Narrow an explicit "remember this" turn to the append-only memory tool.

    A small model given every tool searches its memory instead of saving. This
    only removes tools and context; the gateway still authorizes and runs it.
    Return None for any other turn.
    """
    messages = payload.get('messages', [])
    tools = [tool for tool in payload.get('tools') or []
             if (tool.get('function') or {}).get('name') == 'memory_note']
    turns = user_turns(messages)
    if not tools or not turns:
        return None
    written = written_text(messages[turns[-1]]['content'])
    text = normalized(written)
    if len(text) > 1500 or text.endswith('?') or not SAVE_REQUEST.match(text):
        return None
    # Recent turns stay, because "anota eso" refers to them.
    start = turns[max(0, len(turns) - 3)]
    kept = [dict(message) for index, message in enumerate(messages)
            if message.get('role') == 'system' or (index >= start and not is_gateway_context(message))]
    answered = any(message.get('role') == 'tool' for message in messages[turns[-1]:])
    turn = kept[user_turns(kept)[-1]]
    turn['content'] = written + '\n\n' + (
        '[memory_note ya respondió. Si indica saved=true, confirma en una frase corta qué guardaste. '
        'Si indica un error, di que no se guardó y el motivo.]' if answered else
        '[Dayver pide guardar un recuerdo. Llama ahora a memory_note con una sola frase completa, en tercera '
        'persona, que conserve los nombres, fechas y datos exactos. No respondas con texto antes.]')
    result = {**payload, 'messages': kept, 'tools': tools}
    if answered:
        result.pop('tools')
    return result


MAIL_VERB = r'(?:redacta|escribe|responde|contesta|manda|envia|prepara|haz)(?:me|le|les|r|rle|rme|rles)?'
MAIL_REQUEST = re.compile(
    rf'\b{MAIL_VERB}\b.{{0,60}}\b(?:correo|email|e-mail|mail)\b|\b(?:correo|email|mail)\b.{{0,60}}\b(?:respondele|contestale)\b|'
    r'^(?:karen[\s,]+)?(?:respondele|contestale) a .{2,60}\b(?:que|diciendo)\b')
MAIL_CHANGE = re.compile(
    r'\b(?:cambia(?:le|lo)?|corrige(?:lo)?|ponle|ponlo|quita(?:le)?|agrega(?:le)?|anade(?:le)?|hazlo|dile|mejor|'
    r'mas (?:formal|corto|largo|serio|amable|directo)|en ingles)\b')


def with_mail_request(payload):
    """Narrow a request to write an email, or to change its draft, to mail_draft.

    The tool only prepares a draft; a separate program sends it after the owner
    approves the exact text. Return None for any other turn.
    """
    messages = payload.get('messages', [])
    tools = [tool for tool in payload.get('tools') or []
             if (tool.get('function') or {}).get('name') == 'mail_draft']
    turns = user_turns(messages)
    if not tools or not turns:
        return None
    written = written_text(messages[turns[-1]]['content'])
    text = normalized(written)
    if len(text) > 3000 or text.startswith(('[cron:', '<<<', 'system:')):
        return None
    start = turns[max(0, len(turns) - 3)]
    drafted = any((call.get('function') or {}).get('name') == 'mail_draft'
                  for message in messages[start:turns[-1]] for call in message.get('tool_calls') or [])
    if not MAIL_REQUEST.search(text) and not (drafted and MAIL_CHANGE.search(text)):
        return None
    kept = [dict(message) for index, message in enumerate(messages)
            if message.get('role') == 'system' or (index >= start and not is_gateway_context(message))]
    answered = any(message.get('role') == 'tool' for message in messages[turns[-1]:])
    turn = kept[user_turns(kept)[-1]]
    turn['content'] = written + '\n\n' + (
        '[mail_draft ya respondió. El correo NO está enviado. Si indica borrador=true, contesta solo «Aquí tienes el '
        'borrador». Si indica candidatos, pregunta a cuál dirección. Si indica error, explícalo en una frase.]' if answered else
        '[Dayver pide preparar un correo. Llama ahora a mail_draft. «para»: el nombre o la dirección tal como él lo '
        'escribió; no inventes direcciones. «mensaje»: el correo completo en primera persona, como si lo escribiera él, '
        'con saludo y la firma Dayver, sin añadir motivos, fechas ni promesas que no dijo. «responder»: true solo si '
        'pide responder o contestar. No respondas con texto antes.]')
    result = {**payload, 'messages': kept, 'tools': tools}
    if answered:
        result.pop('tools')
    return result


def with_action_limits(payload):
    """Remind the model of its real tools when asked for something outside them."""
    messages = payload.get('messages', [])
    turns = user_turns(messages)
    if not turns:
        return None
    written = written_text(messages[turns[-1]]['content'])
    if written.startswith(('[cron:', '<<<', 'System:')) or not needs_limits(written):
        return None
    start = turns[max(0, len(turns) - 3)]
    kept = [dict(message) for index, message in enumerate(messages)
            if message.get('role') == 'system' or (index >= start and not is_gateway_context(message))]
    kept[user_turns(kept)[-1]]['content'] = written + '\n\n' + LIMITS
    return {key: item for key, item in {**payload, 'messages': kept}.items() if key != 'tools'}


def checked_frames(payload, frames):
    """Replace a reply that claims an action no tool performed in this turn."""
    messages = payload.get('messages', [])
    turns = user_turns(messages)
    parts = [frame.get('message') or {} for frame in frames]
    if not turns or any(part.get('tool_calls') for part in parts):
        return frames
    asked = written_text(messages[turns[-1]]['content'])
    used = [(call.get('function') or {}).get('name') for message in messages[turns[-1]:]
            for call in message.get('tool_calls') or []]
    if asked.startswith(('[cron:', '<<<', 'System:')):
        return frames
    honest = honest_reply(asked, ''.join(part.get('content') or '' for part in parts), used)
    if honest is None:
        return frames
    print(json.dumps({'kind': 'unbacked_action_replaced'}), flush=True)
    final = frames[-1]
    if len(frames) == 1:
        return [{**final, 'message': {'role': 'assistant', 'content': honest}}]
    return [{'model': final.get('model'), 'message': {'role': 'assistant', 'content': honest}, 'done': False},
            {**final, 'message': {'role': 'assistant', 'content': ''}}]


def with_vault_context(payload, vault):
    """Add matching notes to the latest user turn, for this request only.

    The gateway keeps the original message. Automated turns are left untouched.
    """
    messages = payload.get('messages', [])
    turns = user_turns(messages)
    if vault is None or not turns:
        return payload, 0
    turn = messages[turns[-1]]
    text = written_text(turn['content'])
    if len(text) > 1500 or text.startswith(('[cron:', '<<<', 'System:')) or 'HEARTBEAT' in text:
        return payload, 0
    previous = written_text(messages[turns[-2]]['content'])[:1500] if len(turns) > 1 else ''
    if SMALL_TALK.match(normalized(text)):
        previous = ''  # A greeting does not continue the previous topic.
    try:
        context, sources = vault.context_for(text, previous)
    except sqlite3.Error:
        # Notes are optional evidence. Their outage must not block the reply.
        return payload, 0
    if not context:
        return payload, 0
    messages = [*messages]
    messages[turns[-1]] = {**turn, 'content': turn['content'] + '\n\n' + context}
    return {**payload, 'messages': messages}, sources


def vault_for(payload, note, vault):
    """The pet attaches music to messages about it; notes would only distract unless he asks for them."""
    turns = user_turns(payload.get('messages', []))
    if note and turns and not needs_vault(written_text(payload['messages'][turns[-1]]['content'])):
        return None
    return vault


def with_music(payload, note):
    turns = user_turns(payload.get('messages', []))
    if not note or not turns:
        return payload
    messages = [*payload['messages']]
    turn = messages[turns[-1]]
    messages[turns[-1]] = {**turn, 'content': turn['content'] + '\n\n' + music_message(note)}
    return {**payload, 'messages': messages}


def pc_gpu_payload(payload, workspace=None):
    value = dict(payload)
    value['model'] = 'qwen3.5:4b'
    value['think'] = False
    value['keep_alive'] = '10m'
    options = dict(payload.get('options', {}))
    options.pop('num_gpu', None)
    options['num_ctx'] = GPU_CONTEXT_TOKENS
    value.pop('num_gpu', None)
    value['options'] = options

    messages = list(value.get('messages', []))
    # The carrier is not what the user wrote. Set it aside so that compaction
    # and classification see the real turn, then restore it in its place.
    carriers = []
    while len(messages) > 1 and is_gateway_context(messages[-1]):
        carriers.insert(0, messages.pop())
    if carriers and messages[-1].get('role') != 'user':
        messages, carriers = messages + carriers, []
    value['messages'] = messages
    # The light profile drops tools and history. Use it only when the complete
    # request does not fit, not for every short message.
    oversized = (len(json.dumps(payload, ensure_ascii=False, separators=(',', ':')))
                 > COMPACT_GPU_HISTORY_AT_CHARS)
    if oversized and workspace is not None and messages and messages[-1].get('role') == 'user':
        # Old WhatsApp tool exchanges can prevent the regular classifier from
        # recognizing a self-contained short request. Classify only the latest
        # turn; the reviewed profile itself rejects requests needing context.
        systems = [message for message in messages if message.get('role') == 'system']
        system_texts = [message.get('content') for message in systems]
        isolated_messages = ([{'role': 'system', 'content': '\n\n'.join(system_texts)}]
                             if systems and all(isinstance(text, str) for text in system_texts)
                             else systems)
        classification_turn = dict(messages[-1])
        context_notice_only = is_context_notice_only(classification_turn.get('content'))
        if context_notice_only:
            # The gateway notice is a quoted status message, not an action.
            # Classify this narrow case as pure text, then restore the user's
            # exact text after the reviewed no-tools payload is built.
            classification_turn['content'] = (
                'Resume este texto: aviso técnico de contexto de inferencia GPU.')
        if isinstance(classification_turn.get('content'), str):
            classification_turn['content'] = re.sub(
                r'(?i)/karen\s+(?:auto|gpu|cpu)\b', 'modo de cómputo',
                classification_turn['content'])
        isolated = {**value, 'messages': isolated_messages + [classification_turn]}
        classification_payload = {key: item for key, item in isolated.items()
                                  if key not in {'format', 'tool_choice'}}
        profile = light_profile(classification_payload)
        if profile in LIGHT_PROFILES:
            try:
                value = light_payload({**classification_payload,
                                       'messages': isolated_messages + [classification_turn
                                           if context_notice_only else messages[-1]]},
                                      workspace, profile)
                if context_notice_only and value.get('messages'):
                    value['messages'][-1]['content'] = messages[-1].get('content', '')
                messages = list(value.get('messages', []))
            except (OSError, ValueError, TypeError):
                pass
    encoded_size = len(json.dumps(value, ensure_ascii=False, separators=(',', ':')))
    if encoded_size > COMPACT_GPU_HISTORY_AT_CHARS and messages and messages[-1].get('role') == 'user':
        system_messages = [message for message in messages if message.get('role') == 'system']
        conversation = [message for message in messages if message.get('role') != 'system']
        # Keep the latest turn and a compact, completed assistant reply. Older
        # tool transcripts can exceed this model's 4K context before inference.
        recent = [conversation[-1]]
        previous_answer = next((message for message in reversed(conversation[:-1])
                                if message.get('role') == 'assistant' and
                                not message.get('tool_calls') and
                                isinstance(message.get('content'), str)), None)
        if previous_answer is not None:
            recent.insert(0, previous_answer)
        value['messages'] = system_messages + recent
    if carriers:
        value['messages'] = [*value['messages'], *carriers]

    encoded_size = len(json.dumps(value, ensure_ascii=False, separators=(',', ':')))
    if encoded_size > MAX_GPU_REQUEST_CHARS:
        raise GPUUnavailable('pc_context_too_large')
    return value


class ClientAwareHTTPHandler(urllib.request.HTTPHandler):
    """Cancel native inference when its gateway HTTP client disconnects.

    Start monitoring before response headers: CPU prefill can take minutes.
    A duplicate socket permits shutdown even after urllib transfers ownership
    of the response file. No gateway process or model process is terminated.
    """

    def http_open(self, request):
        client = getattr(request, 'client_socket', None)
        done = getattr(request, 'client_done', None)
        cancelled = getattr(request, 'client_cancelled', None)
        if client is None or done is None:
            return super().http_open(request)

        class Connection(http.client.HTTPConnection):
            def connect(connection):
                connect_timeout = getattr(request, 'connect_timeout', None)
                if connect_timeout is None:
                    super().connect()
                else:
                    read_timeout, connection.timeout = connection.timeout, connect_timeout
                    try:
                        super().connect()
                    finally:
                        connection.timeout = read_timeout
                    connection.sock.settimeout(read_timeout)
                upstream = connection.sock.dup()

                def monitor():
                    try:
                        while not done.wait(.1):
                            ready, _, _ = select.select([client], [], [], 0)
                            if ready and not client.recv(1, socket.MSG_PEEK):
                                if cancelled is not None:
                                    cancelled.set()
                                upstream.shutdown(socket.SHUT_RDWR)
                                return
                    except (OSError, ValueError):
                        if not done.is_set():
                            if cancelled is not None:
                                cancelled.set()
                            try:
                                upstream.shutdown(socket.SHUT_RDWR)
                            except OSError:
                                pass
                    finally:
                        upstream.close()

                threading.Thread(target=monitor, daemon=True).start()

        return self.do_open(Connection, request)


def available_memory(backend_cgroup='/sys/fs/cgroup/system.slice/ollama.service', cgroup_root='/sys/fs/cgroup'):
    try:
        data = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
        available = int(data['MemAvailable'].split()[0]) * 1024
        # Measure the backend and its ancestors, not this proxy's 512 MB limit.
        # The proxy budget does not describe RAM available for model residency.
        current = Path(backend_cgroup)
        root = Path(cgroup_root)
        if not current.is_dir() or not current.is_relative_to(root):
            return None
        while current.is_relative_to(root):
            limit = (current / 'memory.max').read_text().strip()
            if limit != 'max':
                stats = dict(line.split() for line in (current / 'memory.stat').read_text().splitlines())
                used = int((current / 'memory.current').read_text())
                # Inactive file cache is reclaimable, unlike anonymous/KV memory.
                used = max(0, used - int(stats.get('inactive_file', 0)))
                available = min(available, int(limit) - used)
            if current == root:
                break
            current = current.parent
        return max(0, available)
    except (OSError, ValueError, StopIteration):
        return None


class Proxy(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, token, fast_enabled=False, workspace=None, residency_limit=1, profiles=None,
                 evaluation=False, compute_mode_path=None, pc_ollama_url=None):
        if len(token) < 32:
            raise ValueError('Proxy token must contain at least 32 characters')
        self.token = token
        self.catalog = set()
        self.catalog_until = 0
        self.fast_enabled = fast_enabled
        if fast_enabled and (residency_limit < 2 or workspace is None):
            raise ValueError('Fast greetings require reviewed workspace and dual residency')
        self.workspace = workspace
        self.evaluation = evaluation
        self.profiles = frozenset(profiles or {'greeting'})
        if not self.profiles <= LIGHT_PROFILES:
            raise ValueError('Unreviewed task profile')
        self.admission = Admission()
        self.compute_mode = ComputeModeStore(compute_mode_path)
        endpoint = pc_ollama_url or os.environ.get('KAREN_PC_OLLAMA_URL', 'http://192.168.100.184:11434')
        try:
            parsed = urlsplit(endpoint)
            address_value = ipaddress.ip_address(parsed.hostname or '')
            if (not isinstance(endpoint, str) or parsed.scheme != 'http' or address_value.version != 4 or
                    not address_value.is_private or parsed.port != 11434 or parsed.username or parsed.password or
                    parsed.path not in ('', '/') or parsed.query or parsed.fragment):
                raise ValueError('Unreviewed PC Ollama endpoint')
            self.pc_ollama_url = f'http://{address_value}:11434'
        except (ValueError, TypeError):
            raise ValueError('Unreviewed PC Ollama endpoint')
        self.manager = ModelManager()
        self.reply_cache = ReplyCache()
        self.cache_enabled = os.environ.get('KAREN_REPLY_CACHE', '1') == '1'
        self.instant_greetings = os.environ.get('KAREN_INSTANT_GREETINGS', '1') == '1'
        self.threads = int(os.environ.get('KAREN_INFERENCE_THREADS', '4'))
        if self.threads not in {4, 6, 8}:
            raise ValueError('Unreviewed CPU thread count')
        self.neural = NeuralEvents()
        self.vault = None
        self.vault_stop = threading.Event()
        vault_path = os.environ.get('KAREN_VAULT_PATH')
        if vault_path:
            from hindsight_memory.semantic import SemanticNotes
            self.vault = VaultIndex(vault_path, os.environ['KAREN_VAULT_INDEX'], self.workspace,
                                    SemanticNotes.from_credentials())
            self.vault.start(self.vault_stop)
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), ClientAwareHTTPHandler())
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, *args):
        pass  # Default logging includes untrusted URL paths.

    def authorized(self):
        return hmac.compare_digest(self.headers.get('Authorization', '').encode(),
                                   ('Bearer ' + self.server.token).encode())

    def respond(self, status, body):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        if getattr(self, 'request_id', None):
            self.send_header('X-Karen-Request-Id', self.request_id)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.authorized():
            self.respond(401, {'error': 'unauthorized'})
            return
        if self.path == '/health':
            self.respond(200, {'ready': True, 'queue_depth': len(self.server.admission.waiters),
                               'busy': self.server.admission.busy})
        elif self.path.startswith('/neural/snapshot?after='):
            try:
                after = int(self.path.split('=', 1)[1])
                if not 0 <= after <= 2**63 - 1:
                    raise ValueError('Invalid cursor')
                self.respond(200, self.server.neural.snapshot(after))
            except ValueError:
                self.respond(400, {'error': 'invalid_cursor'})
        elif self.path in {'/api/tags', '/api/ps', '/api/version'}:
            self.read_upstream()
        else:
            self.respond(404, {'error': 'unsupported'})

    def read_upstream(self, data=None):
        try:
            request = urllib.request.Request('http://127.0.0.1:11434' + self.path,
                data=data, headers={'Content-Type': 'application/json'})
            with self.server.opener.open(request, timeout=5) as response:
                body = response.read(1024 * 1024 + 1)
                if len(body) > 1024 * 1024:
                    raise ValueError('Response too large')
                self.respond(200, json.loads(body))
        except (OSError, ValueError):
            self.respond(503, {'error': 'ollama_unavailable'})

    def owner_gpu_request(self, payload, trace, client_cancelled, original=None):
        original = original or payload
        body = json.dumps(pc_gpu_payload(payload, self.server.workspace), allow_nan=False).encode()
        trace.calls = 1
        trace.prompt_chars = sum(len(message.get('content', '')) for message in payload['messages']
                                 if isinstance(message.get('content'), str))
        request = urllib.request.Request(self.server.pc_ollama_url + '/api/chat', data=body,
            headers={'Content-Type': 'application/json'})
        client_done = threading.Event()
        request.connect_timeout = GPU_CONNECT_TIMEOUT_SECONDS
        request.client_socket, request.client_done, request.client_cancelled = (
            self.connection, client_done, client_cancelled)
        final = None
        first_text = None
        with trace.stage('upstream'):
            try:
                with self.server.opener.open(request, timeout=GPU_READ_TIMEOUT_SECONDS) as response:
                    if response.status != 200:
                        raise GPUUnavailable('pc_status')
                    size = 0
                    if payload.get('stream', True):
                        frames = []
                        for raw in response:
                            size += len(raw)
                            if size > 1024 * 1024:
                                raise GPUUnavailable('pc_response_too_large')
                            try:
                                frame = json.loads(raw)
                            except (ValueError, TypeError) as error:
                                raise GPUUnavailable('pc_invalid_stream') from error
                            if not isinstance(frame, dict) or frame.get('error'):
                                raise GPUUnavailable('pc_inference_failed')
                            message = frame.get('message')
                            if isinstance(message, dict) and message.get('content') and first_text is None:
                                first_text = round((time.monotonic() - trace.started) * 1000, 3)
                            if frame.get('done') is True:
                                final = frame
                            frames.append(frame)
                        if final is None:
                            raise GPUUnavailable('pc_incomplete_stream')
                        frames = [(json.dumps(frame, ensure_ascii=False) + '\n').encode()
                                  for frame in checked_frames(original, frames)]
                        self.gpu_reply_started = True
                        with trace.stage('send'):
                            self.send_response(200)
                            self.send_header('Content-Type', 'application/x-ndjson')
                            self.send_header('Cache-Control', 'no-store')
                            self.end_headers()
                            for frame in frames:
                                self.wfile.write(frame)
                            self.wfile.flush()
                    else:
                        raw = response.read(1024 * 1024 + 1)
                        if len(raw) > 1024 * 1024:
                            raise GPUUnavailable('pc_response_too_large')
                        final = json.loads(raw)
                        if not isinstance(final, dict) or final.get('done') is not True or final.get('error'):
                            raise GPUUnavailable('pc_inference_failed')
                        final = checked_frames(original, [final])[0]
                        first_text = round((time.monotonic() - trace.started) * 1000, 3)
                        self.gpu_reply_started = True
                        with trace.stage('send'):
                            self.respond(200, final)
            except urllib.error.HTTPError as error:
                detail = 'pc_http_' + str(error.code)
                try:
                    body_text = error.read(4096).decode('utf-8', 'replace').lower()
                    if 'context' in body_text and ('exceed' in body_text or 'length' in body_text):
                        detail = 'pc_context_limit'
                    elif error.code == 404:
                        detail = 'pc_model_missing'
                except OSError:
                    pass
                raise GPUUnavailable(detail) from error
            except (OSError, ValueError, TypeError, urllib.error.URLError) as error:
                raise GPUUnavailable('pc_unavailable') from error
            finally:
                client_done.set()
        trace.model_ttft_ms = first_text
        self.server.neural.emit(trace.request_id, 'generating', 'qwen3.5:4b')
        return final, first_text

    def do_POST(self):
        if self.path == '/hindsight/api/chat':
            from hindsight_memory.inference import handle_memory
            handle_memory(self)
            return
        if self.path == '/mindspace/chat':
            from mindspace.resident_inference import handle_resident
            handle_resident(self)
            return
        if not self.authorized():
            self.respond(401, {'error': 'unauthorized'})
            return
        if self.path not in {'/api/chat', '/api/show'}:
            self.respond(404, {'error': 'unsupported'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 1024 * 1024 or self.headers.get('Transfer-Encoding'):
                raise ValueError('Invalid body size')
            data = self.rfile.read(length)
            def invalid_constant(value):
                raise ValueError('Non-finite number')
            payload = json.loads(data, parse_constant=invalid_constant)
            if not isinstance(payload, dict):
                raise ValueError('Invalid body')
            json.dumps(payload, allow_nan=False)
            if not isinstance(payload.get('model'), str) or payload['model'] not in {'qwen3.5:9b', 'qwen3.5:4b'}:
                raise ValueError('Unregistered model')
            if self.path == '/api/show':
                self.read_upstream(data)
                return
            messages = payload.get('messages')
            if not isinstance(messages, list) or not all(isinstance(m, dict) for m in messages):
                raise ValueError('Invalid messages')
            if not isinstance(payload.get('options', {}), dict):
                raise ValueError('Invalid options')
            predict = payload.get('options', {}).get('num_predict', 2048)
            if type(predict) is not int or not 1 <= predict <= 32768:
                raise ValueError('Invalid token budget')
            priority = self.headers.get('X-Karen-Priority', '0')
            if priority not in {'0', '1', '2', '3', '4'}:
                raise ValueError('Invalid priority')
            if type(payload.get('stream', True)) is not bool:
                raise ValueError('Invalid streaming flag')
            if not all(isinstance(m.get('role'), str) and
                       m['role'] in {'system', 'user', 'assistant', 'tool'} for m in messages):
                raise ValueError('Invalid role')
        except (ValueError, OSError, RecursionError):
            self.respond(400, {'error': 'invalid_request'})
            return
        self.chat(payload)

    def chat(self, payload):
        from server_inference import bounded_conversation  # KAREN_CONTEXT_V1
        messages, music = split_music(payload['messages'])
        payload = {**payload, 'messages': messages}
        trace = Trace()
        trace.compute_mode = self.server.compute_mode.get()
        self.request_id = trace.request_id
        trace.tool_results = sum(m.get('role') == 'tool' for m in payload['messages'])
        last = payload['messages'][-1]
        trace.context_sizes = {'last_user_chars': len(last.get('content', '')),
                              'history_messages': len(payload['messages']),
                              'previous_tool_calls': int(bool(len(payload['messages']) > 1 and
                                  payload['messages'][-2].get('tool_calls')))}
        from server_inference import light_conversation_view
        routing_payload = light_conversation_view(payload)
        bounded = bounded_conversation(routing_payload)
        trace.context_sizes.update({
            'bounded_candidate': int(bounded is not None),
            'bounded_messages': len(bounded) if bounded is not None else 0,
            'last_user_clean_chars': len(intent_text(last['content'], preserve=True))
                if last.get('role') == 'user' and isinstance(last.get('content'), str) else 0})
        decision = Decision(3, 'qwen3.5:9b', 'quality_preserving_default')
        final, ttft, error, headers_sent = None, None, None, False
        client_done = threading.Event()
        client_cancelled = threading.Event()
        compact, cache_key = None, None
        gpu_elapsed = 0
        self.gpu_reply_started = False
        self.server.neural.emit(trace.request_id, 'routing')
        try:
            if trace.compute_mode == 'gpu':
                decision = Decision(3, 'qwen3.5:4b', 'owner_gpu', context=GPU_CONTEXT_TOKENS, output=4096)
                with trace.stage('queue'):
                    lease = self.server.admission.lease(
                        priority=int(self.headers.get('X-Karen-Priority', '0')), timeout=30)
                    lease.__enter__()
                try:
                    trace.backend = 'pc-gpu'
                    with trace.stage('memory'):
                        gpu_payload = (with_memory_request(payload) or with_mail_request(payload)
                                       or with_action_limits(payload))
                        if gpu_payload is None:
                            gpu_payload, trace.retrieved_sources = with_vault_context(
                                payload, vault_for(payload, music, self.server.vault))
                        gpu_payload = with_music(gpu_payload, music)
                    final, ttft = self.owner_gpu_request(gpu_payload, trace, client_cancelled, payload)
                    return
                except GPUUnavailable as exc:
                    # Never answer twice, nor spend CPU on a client that left.
                    if self.gpu_reply_started or client_cancelled.is_set():
                        raise ConnectionResetError('Client left GPU inference') from exc
                    gpu_elapsed = time.monotonic() - trace.started
                    print(json.dumps({'kind': 'gpu_fallback', 'request_id': trace.request_id,
                                      'reason': str(exc)}), flush=True)
                finally:
                    lease.__exit__(None, None, None)
                # Continue on the reviewed CT101 route with the original payload.
                trace.backend, trace.fallback = 'server-cpu', True
                trace.calls, trace.prompt_chars, trace.retrieved_sources = 0, 0, 0
                self.server.neural.emit(trace.request_id, 'routing', None, 'fallback')
            with trace.stage('routing'):
                memory = available_memory() if self.server.fast_enabled else None
                fast = self.server.fast_enabled and memory is not None and memory >= 8 * 1024**3
                profiles = self.server.profiles
                requested = self.headers.get('X-Karen-Evaluate-Profile')
                if requested:
                    if not self.server.evaluation or requested not in LIGHT_PROFILES:
                        self.respond(403, {'error': 'evaluation_disabled'})
                        return
                    profiles = {requested}
                decision = route(routing_payload, {'qwen3.5:9b', 'qwen3.5:4b', 'qwen3.5:2b'}, fast,
                                 enabled_profiles=profiles,
                                 instant_greetings=self.server.instant_greetings)
                if decision.reason in {'quality_preserving_default', 'requires_tools', 'tool_continuation'}:
                    decision = replace(decision, timeout=min(decision.timeout, 180))
                if gpu_elapsed:
                    # Deadlines count from the request start; keep the full CPU budget.
                    decision = replace(decision, timeout=decision.timeout + gpu_elapsed)
            if decision.reply is not None:
                reply = decision.reply
                if decision.reason == 'exact_greeting':
                    lead = reply.split('.',1)[0]
                    reply = random.choice((reply, lead+'. Te escucho.', lead+'. Lista para ayudarte.'))
                final = {'model': payload['model'], 'message': {'role': 'assistant', 'content': reply},
                         'done': True, 'done_reason': 'stop', 'eval_count': 0, 'prompt_eval_count': 0,
                         'total_duration': 0, 'load_duration': 0, 'eval_duration': 0,
                         'prompt_eval_duration': 0}
                with trace.stage('send'):
                    self.respond(200, final)
                return
            rows = None
            if not (bounded is not None and decision.reason == 'evaluated_conversation') and last.get('role') == 'user' and isinstance(last.get('content'), str) and needs_vault(intent_text(last['content'])):
                with trace.stage('memory'):
                    ready = (self.server.vault is not None and self.server.vault.last_refresh is not None
                             and not self.server.vault.last_error)
                    rows = self.server.vault.search(intent_text(last['content'])) if ready else []
                    trace.retrieved_sources = len(rows)
                    self.server.neural.emit(trace.request_id, 'memory', decision.model)
                # A source outage is explicit; never let a model invent personal records.
                if not ready or not rows:
                    reply = ('La fuente Obsidian no está disponible ahora.' if not ready else
                             'No encontré evidencia suficiente en las notas indexadas de Obsidian.')
                    final = {'model': payload['model'], 'message': {'role':'assistant','content':reply},
                             'done':True, 'done_reason':'stop', 'eval_count':0, 'prompt_eval_count':0}
                    self.respond(200, final)
                    return
                payload = {**payload, 'messages': [*payload['messages'][:-1],
                    {**last, 'content': last['content'] + '\n\n' + evidence_message(rows)}]}
                payload = {k:v for k,v in payload.items() if k not in {'tools','tool_choice'}}
            if decision.reason.startswith('evaluated_'):
                try:
                    with trace.stage('prompt'):
                        # Classification uses the original turn; source excerpts do not
                        # change the selected task or bypass its input budget.
                        original = (
                            routing_payload
                            if decision.reason.startswith('evaluated_') and rows is None
                            else {**payload, 'messages': [*payload['messages'][:-1], last]}
                        )
                        compact = light_payload(original, self.server.workspace,
                                                decision.reason.removeprefix('evaluated_'))
                        if (
                            decision.model == 'qwen3.5:2b'
                            and decision.reason == 'evaluated_conversation'
                            and rows is None
                        ):
                            from server_inference import ultra_social_payload
                            compact = ultra_social_payload(compact)
                        if rows is not None:
                            compact['messages'][-1] = dict(payload['messages'][-1])
                            compact['messages'][-1]['content'] = intent_text(
                                compact['messages'][-1]['content'],preserve=True)
                    if self.server.cache_enabled and decision.reason in {'evaluated_greeting', 'evaluated_social'}:
                        cache_key = self.server.reply_cache.key(payload, compact)
                        final = self.server.reply_cache.get(cache_key)
                        if final is not None:
                            trace.cache_hit = True
                            ttft = round((time.monotonic() - trace.started) * 1000, 3)
                            with trace.stage('send'):
                                self.respond(200, final)
                            return
                except (OSError, ValueError, TypeError):
                    decision = Decision(3, 'qwen3.5:9b', 'light_profile_fallback')
            self.server.neural.emit(trace.request_id, 'processing', decision.model)
            if any(m.get('role') == 'tool' for m in payload['messages'][-2:]):
                self.server.neural.emit(trace.request_id, 'tools', decision.model, 'tool_result')
            # No /tags call on deterministic requests: they survive an Ollama outage.
            if time.monotonic() >= self.server.catalog_until:
                with self.server.opener.open('http://127.0.0.1:11434/api/tags', timeout=3) as response:
                    raw = response.read(1024 * 1024 + 1)
                    if len(raw) > 1024 * 1024:
                        raise ValueError('Catalog too large')
                    self.server.catalog = {m['name'] for m in json.loads(raw).get('models', [])}
                    self.server.catalog_until = time.monotonic() + 30
            if decision.model not in self.server.catalog:
                if decision.tier < 3 and 'qwen3.5:4b' in self.server.catalog:
                    decision = Decision(3, 'qwen3.5:9b', 'optional_model_unavailable')
                else:
                    self.respond(503, {'error': 'model_unavailable'})
                    error = 'upstream'
                    return
            if not self.server.manager.permitted(decision.model):
                if decision.tier < 3 and self.server.manager.permitted('qwen3.5:4b'):
                    decision = Decision(3, 'qwen3.5:9b', 'optional_circuit_open')
                else:
                    self.respond(503, {'error': 'model_circuit_open'})
                    error = 'upstream'
                    return
            with trace.stage('queue'):
                lease = self.server.admission.lease(priority=int(self.headers.get('X-Karen-Priority', '0')), timeout=30)
                lease.__enter__()
            try:
                if decision.reason == 'quality_preserving_default' and fast and rows is None and not client_cancelled.is_set():
                    from windows_compute import public_windows_turn
                    from karen_gpu_optional import try_windows
                    public = public_windows_turn(payload, self.server.workspace, profiles)
                    if public is not None:
                        profile, compact = public
                        compact['options'] = {'num_ctx': 4096, 'num_predict': 128}
                        with trace.stage('upstream'):
                            candidate = try_windows(compact, profile, payload, valid_light_reply)
                        if client_cancelled.is_set():
                            raise ConnectionResetError('Client cancelled inference')
                        if candidate is not None:
                            final = candidate
                            decision = replace(decision, model=final['model'], tier=2, reason='windows_public_' + profile,
                                               context=4096, output=128)
                            trace.calls += 1
                            trace.model_ttft_ms = final.get('worker_ttft_ms')
                            ttft = round((time.monotonic() - trace.started) * 1000, 3)
                            self.server.neural.emit(trace.request_id, 'generating', decision.model, 'windows_gpu')
                            with trace.stage('send'):
                                self.respond(200, final)
                            return
                if decision.reason.startswith('evaluated_'):
                    # Buffer the small reply so invalid/tool-bearing output cannot
                    # reach the gateway. Only a verified error may escalate once.
                    candidate = None
                    try:
                        profile = decision.reason.removeprefix('evaluated_')
                        trace.context_sizes.update({
                            'system_chars_before': sum(len(m['content']) for m in payload['messages'] if m['role'] == 'system'),
                            'system_chars_after': len(compact['messages'][0]['content']),
                            'tool_schemas_before': len(payload.get('tools', [])), 'tool_schemas_after': 0})
                        compact.update(model=decision.model, stream=True, think=decision.reasoning,
                                       keep_alive=self.server.manager.keep_alive(decision.model, available_memory()))
                        compact['options'] = {**payload.get('options', {}), 'num_ctx': decision.context,
                            'num_thread': self.server.threads, 'num_gpu': 0, 'num_predict': decision.output}
                        if rows is None and (profile == 'social' or
                                (profile == 'conversation' and bounded is not None)) and not decision.reasoning:
                            from karen_gpu_optional import try_windows
                            with trace.stage('upstream'):
                                gpu_result = try_windows(compact, profile, payload, valid_light_reply)
                            if client_cancelled.is_set():
                                raise ConnectionResetError('Client cancelled inference')
                            if gpu_result is not None:
                                trace.calls += 1
                                print(json.dumps({'kind':'optional_gpu','request_id':trace.request_id,'backend':'windows'}),flush=True)
                                trace.prompt_chars = sum(len(m.get('content', '')) for m in compact['messages'])
                                final = gpu_result
                                self.server.neural.emit(trace.request_id, 'generating', 'qwen3.5:4b', 'windows_gpu')
                                ttft = round((time.monotonic() - trace.started) * 1000, 3)
                                with trace.stage('send'):
                                    self.respond(200, final)
                                return
                        trace.calls += 1
                        trace.prompt_chars = sum(len(m.get('content', '')) for m in compact['messages'])
                        request = urllib.request.Request('http://127.0.0.1:11434/api/chat',
                            data=json.dumps(compact).encode(), headers={'Content-Type': 'application/json'})
                        request.client_socket, request.client_done = self.connection, client_done
                        request.client_cancelled = client_cancelled
                        with trace.stage('upstream'):
                            with self.server.opener.open(request, timeout=decision.timeout) as response:
                                content, size, candidate = [], 0, None
                                for raw in response:
                                    size += len(raw)
                                    if size > 1024 * 1024 or time.monotonic() - trace.started > decision.timeout:
                                        raise ValueError('Light reply exceeds budget')
                                    event = json.loads(raw)
                                    if event.get('error'):
                                        raise ValueError('Upstream light reply failed')
                                    message = event.get('message', {})
                                    if message.get('tool_calls'):
                                        raise ValueError('Unexpected light tool call')
                                    trace.thinking_chars += len(message.get('thinking', ''))
                                    if message.get('content'):
                                        content.append(message['content'])
                                        if trace.model_ttft_ms is None:
                                            trace.model_ttft_ms = round((time.monotonic() - trace.started) * 1000, 3)
                                    if event.get('done'):
                                        candidate = event
                                if candidate is None:
                                    raise ValueError('Incomplete light reply')
                                candidate['message'] = {**candidate.get('message', {}), 'content': ''.join(content)}
                        if not valid_light_reply(candidate, profile, payload):
                            raise ValueError('Invalid greeting')
                        if rows and not any(row['path'] in unquote(candidate['message']['content']) for row in rows):
                            # Cite retrieved evidence by code, without another model
                            # call merely to reproduce filenames and relative paths.
                            candidate['message']['content'] += '\n\nNotas recuperadas:\n' + '\n'.join(
                                '['+row['title']+']('+row['path']+')' for row in rows)
                        final = candidate
                        if cache_key is not None:
                            self.server.reply_cache.put(cache_key, final)
                        self.server.neural.emit(trace.request_id, 'generating', decision.model)
                        ttft = round((time.monotonic() - trace.started) * 1000, 3)
                        with trace.stage('send'):
                            self.respond(200, final)
                        self.server.manager.completed(decision.model, True)
                        return
                    except (BrokenPipeError, ConnectionResetError):
                        raise
                    except (OSError, ValueError, TypeError):
                        if client_cancelled.is_set():
                            raise ConnectionResetError('Client cancelled inference')
                        if trace.calls:
                            self.server.manager.completed(decision.model, False)
                        if rows:
                            # Never spend another large prefill just to repair a
                            # citation. Return bounded, attributed evidence instead.
                            excerpts = ['['+r['title']+']('+r['path']+')\n> '+
                                r['body'][:650].replace('\n','\n> ') for r in rows[:2]]
                            final = {**(candidate or {}), 'model':decision.model,
                                'message':{'role':'assistant','content':
                                    'No pude elaborar un resumen fiable. Encontré estas notas relevantes:\n\n'+
                                    '\n\n'.join(excerpts)},'done':True,'done_reason':'stop'}
                            self.respond(200,final)
                            return
                        if bounded is not None and profile == 'conversation':
                            # Do not retry an explicitly bounded opinion with the entire history.
                            error = 'invalid'
                            final = {'model': decision.model, 'message': {'role': 'assistant',
                                'content': 'No pude formular una opinión fiable en esta ocasión. '
                                           'Podemos retomarla con los datos concretos que quieras valorar.'},
                                'done': True, 'done_reason': 'stop'}
                            self.respond(200, final)
                            return
                        decision = Decision(3, 'qwen3.5:9b', 'light_profile_fallback')
                        self.server.neural.emit(trace.request_id, 'routing', decision.model, 'fallback')
                # No history, personality or tool schema is silently truncated.
                # Context is a capacity bound, not an invented token estimate.
                payload = {**payload, 'model': decision.model,
                    'keep_alive': self.server.manager.keep_alive(decision.model, available_memory()),
                    'options': {**payload.get('options', {}), 'num_ctx': decision.context,
                                'num_thread': self.server.threads, 'num_gpu': 0,
                                'num_predict': min(decision.output,
                                    max(1, int(payload.get('options', {}).get('num_predict', decision.output))))}}
                if decision.tier < 3:
                    payload['think'] = False
                elif decision.reason in {'requires_tools', 'tool_continuation'}:
                    payload['options']['temperature'] = 0
                    payload['think'] = False
                trace.calls += 1
                trace.prompt_chars = sum(len(m.get('content', '')) for m in payload['messages'])
                request = urllib.request.Request('http://127.0.0.1:11434/api/chat',
                    data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'})
                trace.backend = 'server-cpu'
                request.client_socket, request.client_done = self.connection, client_done
                request.client_cancelled = client_cancelled
                stream = payload.get('stream', True)
                with trace.stage('upstream'):
                    with self.server.opener.open(request, timeout=decision.timeout) as response:
                        self.send_response(200)
                        self.send_header('Content-Type', 'application/x-ndjson' if stream else 'application/json')
                        self.send_header('X-Karen-Request-Id', trace.request_id)
                        self.end_headers()
                        headers_sent = True
                        if not stream:
                            raw = response.read(8 * 1024 * 1024 + 1)
                            if len(raw) > 8 * 1024 * 1024:
                                raise ValueError('Response too large')
                            final = json.loads(raw)
                            self.server.neural.emit(trace.request_id, 'generating', decision.model)
                            self.wfile.write(raw)
                        else:
                            size, has_output = 0, False
                            for raw in response:
                                size += len(raw)
                                if size > 8 * 1024 * 1024 or time.monotonic() - trace.started > decision.timeout:
                                    raise TimeoutError('Request deadline')
                                event = json.loads(raw)
                                message = event.get('message', {})
                                has_output = has_output or bool(message.get('content') or message.get('tool_calls'))
                                if event.get('done') and not has_output:
                                    raise ValueError('Empty upstream reply')
                                trace.thinking_chars += len(message.get('thinking', ''))
                                if event.get('message', {}).get('content') or event.get('message', {}).get('thinking'):
                                    self.server.neural.emit(trace.request_id, 'generating', decision.model)
                                if event.get('error'):
                                    raise ValueError('Upstream error')
                                if ttft is None and event.get('message', {}).get('content'):
                                    ttft = round((time.monotonic() - trace.started) * 1000, 3)
                                    trace.model_ttft_ms = ttft
                                if event.get('done'):
                                    final = event
                                self.wfile.write(raw)
                                self.wfile.flush()
                            if not final:
                                raise ValueError('Incomplete stream')
                self.server.manager.completed(decision.model, True)
            finally:
                lease.__exit__(None, None, None)
        except (BrokenPipeError, ConnectionResetError):
            error = 'client'
        except (OSError, ValueError, TypeError, TimeoutError, sqlite3.Error) as exc:
            error = 'client' if client_cancelled.is_set() else (
                'timeout' if isinstance(exc, (TimeoutError, socket.timeout)) else 'upstream')
            # Admission pressure is not evidence that a healthy model failed.
            if trace.calls and error != 'client':
                self.server.manager.completed(decision.model, False)
            if not headers_sent and error != 'client':
                self.respond(503, {'error': error})
            elif headers_sent and stream and error != 'client':
                try:
                    self.wfile.write((json.dumps({'error': error}) + '\n').encode())
                    self.wfile.flush()
                except OSError:
                    pass
        finally:
            client_done.set()
            report = trace.report(decision, final, ttft, error)
            self.server.neural.finish(trace.request_id, report, decision.model)
            print(json.dumps(report), flush=True)


def main():
    server = Proxy(('127.0.0.1', 11435), os.environ.get('KAREN_INFERENCE_TOKEN', ''),
                   os.environ.get('KAREN_FAST_GREETINGS') == '1',
                   '/var/lib/karen/workspace', int(os.environ.get('KAREN_MODEL_RESIDENCY_LIMIT', '1')),
                   os.environ.get('KAREN_LIGHT_PROFILES', 'greeting').split(','),
                   os.environ.get('KAREN_EVALUATE_PROFILES') == '1')
    try:
        server.serve_forever(poll_interval=.25)
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
