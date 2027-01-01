"""Local chat engine that observes the model while it computes each token."""
import codecs
import ctypes as C
from datetime import date
import os
from pathlib import Path
import re
import subprocess
import threading
import time

import numpy as np

from activity import Activity, pack
from llama_native import EVAL_CALLBACK, Candidates, Library, Tensor

CONTEXT = 8192
CHUNK = 256
THOUGHT_BUDGET = 700     # then the thought is closed and the answer starts
RESERVE_MIB = 1000      # KV cache, compute buffers and room for the desktop
FLOAT, INT = 0, 26
WATCHED = re.compile(rb'(ffn_swiglu|ffn_moe_topk|ffn_moe_probs)-(\d+)$')
LIBRARY = os.environ.get('KAREN_LLAMA_DIR', 'C:/Tools/inference-engines/llamacpp-cuda')
MODELS = {
    'karen-4b': {
        'label': 'Qwen3.5 4B', 'note': 'El modelo de Karen · neuronas', 'ollama': 'qwen3.5/4b',
        'units': 'neurons', 'size': (32, 9216), 'sampling': (20, .8, .7, 0.),
        'thinking_sampling': (20, .95, 1., 1.5), 'bos': '', 'optional_thinking': True},
    'lfm-8b': {
        'label': 'LFM2.5 8B-A1B', 'note': 'Mezcla de expertos · siempre razona',
        'path': 'C:/Tools/inference-engines/models/LFM2.5-8B-A1B-Q4_K_M.gguf',
        'units': 'experts', 'size': (22, 32), 'sampling': (80, .95, .3, 0.), 'bos': '<|startoftext|>', 'optional_thinking': False},
}
# qwen3.5:4b as published in Ollama; the server's own options win.
OLLAMA_DEFAULTS = {'num_ctx': 16384, 'num_predict': 4096, 'temperature': 1., 'top_k': 20, 'top_p': .95, 'repeat_last_n': 64,
                   'repeat_penalty': 1., 'frequency_penalty': 0., 'presence_penalty': 1.5}
MONTHS = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()


def system_prompt():
    now = date.today()
    return ('Eres Karen, la asistente personal de Dayver. Hablas en español, con cercanía, claridad y sin rodeos. '
            f'Hoy es {now.day} de {MONTHS[now.month - 1]} de {now.year}. '
            'Contesta directamente a lo que se pregunta, sin saludar ni presentarte. '
            'Aquí no tienes internet, correo, agenda, control de la casa ni memoria de otras conversaciones. '
            'Dilo solo si te piden algo de eso, y no inventes el resultado.')


def model_path(spec):
    if 'path' in spec:
        return Path(spec['path'])
    import json
    root = Path(os.environ.get('OLLAMA_MODELS', Path.home() / '.ollama/models'))
    name, tag = spec['ollama'].split('/')
    manifest = json.loads((root / 'manifests/registry.ollama.ai/library' / name / tag).read_text())
    digest = next(layer['digest'] for layer in manifest['layers']
                  if layer['mediaType'] == 'application/vnd.ollama.image.model')
    return root / 'blobs' / digest.replace(':', '-')


def gpu():
    """(free, total, busy %) as reported by the driver, or None."""
    try:
        output = subprocess.run(
            ['nvidia-smi', '--query-gpu=memory.free,memory.total,utilization.gpu', '--format=csv,noheader,nounits'],
            capture_output=True, text=True, timeout=4, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return [int(value) for value in output.stdout.splitlines()[0].split(',')]
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def clean(text):
    """User text must not be able to open or close turns."""
    return re.sub(r'<\|[^|<>]{1,40}\|>', '', text)


def build_prompt(spec, messages, thinking):
    text = spec['bos'] + '<|im_start|>system\n' + system_prompt() + '<|im_end|>\n'
    for message in messages:
        text += f"<|im_start|>{message['role']}\n{clean(message['content'])}<|im_end|>\n"
    text += '<|im_start|>assistant\n'
    if spec['optional_thinking']:
        text += '<think>\n' if thinking else '<think>\n\n</think>\n\n'
    return text


class Engine:
    def __init__(self):
        self.lock = threading.Lock()      # one conversation at a time
        self.cancel = threading.Event()
        self.library = self.model = self.context = None
        self.name, self.size = None, 0
        self.used_at = time.monotonic()
        self.capture = {}
        self.on_host = {}
        self.capture_error = None
        self._callback = EVAL_CALLBACK(self._observe)

    # -- observation -----------------------------------------------------
    def _observe(self, pointer, ask, _):
        try:
            tensor = C.cast(pointer, C.POINTER(Tensor)).contents
            match = WATCHED.match(tensor.name)
            if ask:
                return bool(match)
            rows = tensor.ne[1]
            if match and rows and tensor.type in (FLOAT, INT):
                # Only the newest token of the batch: the one being read or written.
                count = tensor.ne[0]
                buffer = np.empty(count, np.float32 if tensor.type == FLOAT else np.int32)
                self.library.base.ggml_backend_tensor_get(
                    pointer, buffer.ctypes.data, tensor.nb[1] * (rows - 1), count * 4)
                key = match[1].decode(), int(match[2])
                self.capture[key] = buffer
                self.on_host[key[1]] = bool(self.library.base.ggml_backend_buffer_is_host(tensor.buffer))
        except Exception as error:      # must not propagate into C
            self.capture_error = repr(error)
        return True

    def frame(self):
        layers, lit = [], 0
        for index in self.layers:
            if self.units == 'experts':
                probabilities, chosen = self.capture.get(('ffn_moe_probs', index)), self.capture.get(('ffn_moe_topk', index))
                entry = None if probabilities is None or chosen is None else Activity.experts(probabilities, chosen)
            else:
                values = self.capture.get(('ffn_swiglu', index))
                entry = None if values is None else self.activity.neurons(index, values)
            entry = entry or (np.empty(0, int), np.empty(0), 0., 0)   # not observed: stays dark
            lit += entry[3]
            layers.append(entry)
        return pack(layers), lit

    # -- model -----------------------------------------------------------
    def unload(self):
        if self.context:
            self.library.llama_free(self.context)
        if self.model:
            self.library.llama_model_free(self.model)
        self.context = self.model = self.name = None

    def load(self, name, context=CONTEXT):
        if self.name == name and self.size >= context:
            return
        self.unload()
        spec = MODELS[name]
        path = model_path(spec)
        if not path.is_file():
            raise RuntimeError('No encuentro el archivo del modelo ' + spec['label'])
        if self.library is None:
            self.library = Library(LIBRARY)
        free = (gpu() or [0])[0]
        for attempt in range(3):
            if self._open(path, spec, int(free * .6 ** attempt), context):
                self.name, self.spec, self.size = name, spec, context
                return
        raise RuntimeError('No hay memoria suficiente para ' + spec['label'])

    def _open(self, path, spec, free, context):
        library = self.library
        params = library.llama_model_default_params()
        blocks = {'neurons': 33, 'experts': 25}[spec['units']]
        per_layer = path.stat().st_size / 2**20 / blocks
        params.n_gpu_layers = max(0, min(blocks, int((free - RESERVE_MIB) / per_layer)))
        self.model = library.llama_model_load_from_file(str(path).encode(), params)
        if not self.model:
            return False
        options = library.llama_context_default_params()
        options.n_ctx, options.n_batch, options.n_ubatch = context, CHUNK, CHUNK
        options.n_threads = options.n_threads_batch = max(2, (os.cpu_count() or 4) // 2)
        options.cb_eval = self._callback
        self.context = library.llama_init_from_model(self.model, options)
        if not self.context:
            self.unload()
            return False
        self.vocab = library.llama_model_get_vocab(self.model)
        self.parameters = library.llama_model_n_params(self.model)
        self.units, self.activity, self.cached = spec['units'], Activity(), []
        # Learn the real shape by observing one evaluation, not from a table.
        self.capture, self.on_host = {}, {}
        try:
            self._decode(self.tokenize('Hola'))
        except RuntimeError:
            self.unload()
            return False
        kind = 'ffn_moe_probs' if self.units == 'experts' else 'ffn_swiglu'
        self.layers = sorted(layer for name, layer in self.capture if name == kind)
        if not self.layers:
            self.unload()
            raise RuntimeError('Este modelo no expone la actividad de sus capas')
        self.per_layer = int(self.capture[kind, self.layers[0]].size)
        self.gpu_layers = [not self.on_host[layer] for layer in self.layers]
        library.llama_memory_clear(library.llama_get_memory(self.context), True)
        self.cached = []
        return True

    def describe(self):
        return {'model': self.name, 'label': self.spec['label'], 'units': self.units, 'layers': len(self.layers),
                'per_layer': self.per_layer, 'gpu_layers': self.gpu_layers, 'parameters': self.parameters}

    def tokenize(self, text):
        raw = text.encode()
        buffer = (C.c_int32 * (len(raw) + 8))()
        count = self.library.llama_tokenize(self.vocab, raw, len(raw), buffer, len(buffer), False, True)
        if count < 0:
            raise RuntimeError('No pude leer ese texto')
        return list(buffer[:count])

    def _decode(self, tokens):
        self.capture = {}
        buffer = (C.c_int32 * len(tokens))(*tokens)     # the batch only borrows it: keep it alive
        if self.library.llama_decode(self.context, self.library.llama_batch_get_one(buffer, len(tokens))):
            self.cached = []
            raise RuntimeError('El motor no pudo calcular la respuesta')
        self.cached += tokens
        if self.capture_error:
            raise RuntimeError('Lectura de actividad interrumpida: ' + self.capture_error)

    def _sampler(self, values):
        top_k, top_p, temperature, presence = values
        library = self.library
        chain = library.llama_sampler_chain_init(library.llama_sampler_chain_default_params())
        for part in (library.llama_sampler_init_top_k(top_k),
                     library.llama_sampler_init_penalties(library.llama_vocab_n_tokens(self.vocab), 256, 1., 0., presence),
                     library.llama_sampler_init_top_p(top_p, 1), library.llama_sampler_init_temp(temperature),
                     library.llama_sampler_init_dist(int.from_bytes(os.urandom(4), 'little'))):
            library.llama_sampler_chain_add(chain, part)
        return chain

    def _read(self, prompt):
        # Recurrent layers cannot rewind, so reuse only an exact prefix.
        reuse = len(self.cached)
        if reuse >= len(prompt) or prompt[:reuse] != self.cached:
            self.library.llama_memory_clear(self.library.llama_get_memory(self.context), True)
            self.cached, reuse = [], 0
        pending = prompt[reuse:]
        for start in range(0, len(pending), CHUNK):
            if self.cancel.is_set():
                return
            self._decode(pending[start:start + CHUNK])
            packed, lit = self.frame()
            yield {'t': 'read', 'done': min(start + CHUNK, len(pending)), 'of': len(pending), 'a': packed, 'n': lit}

    def _within(self, rules, token):
        """The chosen token if the format allows it; otherwise the likeliest one that it does."""
        def allowed(ids, logits):
            data = np.zeros(len(ids), np.dtype([('id', np.int32), ('logit', np.float32), ('p', np.float32)]))
            data['id'], data['logit'] = ids, logits
            self.library.llama_sampler_apply(rules, C.byref(Candidates(data.ctypes.data, len(ids), -1, False)))
            return data
        if np.isfinite(allowed([token], [1.])['logit'][0]):
            return token
        count = self.library.llama_vocab_n_tokens(self.vocab)
        logits = np.ctypeslib.as_array(self.library.llama_get_logits_ith(self.context, -1), (count,))
        data = allowed(np.arange(count), logits)
        best = int(np.argmax(data['logit']))
        if not np.isfinite(data['logit'][best]):
            raise RuntimeError('El formato no deja continuar')
        return int(data['id'][best])

    def complete(self, name, text, options, grammar=None):
        """Continue an exact text with Ollama's options. The caller holds self.lock."""
        option = {**OLLAMA_DEFAULTS, **{key: value for key, value in options.items() if value is not None}}
        self.load(name, int(option['num_ctx']))
        library, prompt = self.library, self.tokenize(text)
        limit = min(int(option['num_predict']), self.size - len(prompt))
        if limit < 1:
            raise RuntimeError('El contexto del servidor no cabe')
        yield {'t': 'model', **self.describe(), 'dropped': 0}
        yield from self._read(prompt)
        temperature = float(option['temperature'])
        sampler, rules = library.llama_sampler_chain_init(library.llama_sampler_chain_default_params()), None
        try:
            if grammar:
                rules = library.llama_sampler_init_grammar(self.vocab, grammar.encode(), b'root')
                if not rules:
                    raise RuntimeError('Formato no admitido')
            parts = [library.llama_sampler_init_penalties(
                library.llama_vocab_n_tokens(self.vocab), int(option['repeat_last_n']), float(option['repeat_penalty']),
                float(option['frequency_penalty']), float(option['presence_penalty']))]
            parts += [library.llama_sampler_init_greedy()] if temperature <= 0 else [
                library.llama_sampler_init_top_k(int(option['top_k'])), library.llama_sampler_init_top_p(float(option['top_p']), 1),
                library.llama_sampler_init_temp(temperature),
                library.llama_sampler_init_dist(int.from_bytes(os.urandom(4), 'little'))]
            for part in parts:
                library.llama_sampler_chain_add(sampler, part)
            decoder, piece = codecs.getincrementaldecoder('utf-8')('replace'), C.create_string_buffer(512)
            started, count, reason = time.monotonic(), 0, 'length'
            while count < limit:
                if self.cancel.is_set():
                    reason = 'stopped'
                    break
                token = library.llama_sampler_sample(sampler, self.context, -1)
                if rules:
                    token = self._within(rules, token)
                if library.llama_vocab_is_eog(self.vocab, token):
                    reason = 'stop'
                    break
                if rules:
                    library.llama_sampler_accept(rules, token)
                size = library.llama_token_to_piece(self.vocab, token, piece, len(piece), 0, True)
                said = decoder.decode(piece.raw[:max(0, size)])
                self._decode([token])
                packed, lit = self.frame()
                count += 1
                yield {'t': 'token', 'text': said, 'a': packed, 'n': lit,
                       'speed': round(count / max(.001, time.monotonic() - started), 1)}
            yield {'t': 'done', 'reason': reason, 'tokens': count, 'prompt': len(prompt),
                   'seconds': round(time.monotonic() - started, 2)}
        finally:
            library.llama_sampler_free(sampler)
            if rules:
                library.llama_sampler_free(rules)
            self.used_at = time.monotonic()

    # -- chat ------------------------------------------------------------
    def chat(self, name, messages, thinking=False, limit=None):
        """Yields dict events. The caller holds self.lock."""
        self.cancel.clear()
        sampler = None
        try:
            if self.name != name:
                yield {'t': 'phase', 'phase': 'loading'}
            self.load(name)
            library, spec = self.library, self.spec
            thinks = thinking or not spec['optional_thinking']
            limit = limit or 1536 + THOUGHT_BUDGET * thinks
            messages, dropped = list(messages), 0
            while True:
                prompt = self.tokenize(build_prompt(spec, messages, thinking))
                if len(prompt) + limit <= CONTEXT:
                    break
                if len(messages) < 3:
                    raise RuntimeError('El mensaje es demasiado largo para este modelo')
                messages, dropped = messages[2:], dropped + 2
            yield {'t': 'model', **self.describe(), 'dropped': dropped}

            yield from self._read(prompt)
            if self.cancel.is_set():
                return

            opens, closes = self.tokenize('<think>'), self.tokenize('</think>')
            in_thought = thinking and spec['optional_thinking']
            sampler = self._sampler(spec['thinking_sampling' if in_thought else 'sampling'])
            decoder = codecs.getincrementaldecoder('utf-8')('replace')
            piece = C.create_string_buffer(512)
            started, count, thought, forced, reason = time.monotonic(), 0, 0, [], 'length'
            while count < limit:
                if self.cancel.is_set():
                    reason = 'stopped'
                    break
                if in_thought and not forced and thought >= THOUGHT_BUDGET:
                    forced = self.tokenize('\n</think>\n\n')
                token = forced.pop(0) if forced else library.llama_sampler_sample(sampler, self.context, -1)
                if library.llama_vocab_is_eog(self.vocab, token):
                    reason = 'stop'
                    break
                size = library.llama_token_to_piece(self.vocab, token, piece, len(piece), 0, False)
                text = decoder.decode(piece.raw[:max(0, size)])
                if [token] == opens:
                    in_thought, text = True, ''
                elif [token] == closes:
                    in_thought, text = False, ''
                    library.llama_sampler_free(sampler)
                    sampler = None
                    sampler = self._sampler(spec['sampling'])
                self._decode([token])
                packed, lit = self.frame()
                count += 1
                thought += in_thought
                yield {'t': 'token', 'text': text, 'phase': 'thinking' if in_thought else 'writing',
                       'a': packed, 'n': lit,
                       'speed': round(count / max(.001, time.monotonic() - started), 1)}
            yield {'t': 'done', 'reason': reason, 'tokens': count, 'seconds': round(time.monotonic() - started, 2)}
        finally:
            if sampler:
                self.library.llama_sampler_free(sampler)
            self.used_at = time.monotonic()
