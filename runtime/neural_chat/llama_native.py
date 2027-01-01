"""Minimal ctypes binding for llama.cpp b13810 (llama.h of that exact tag).

Only what the neural chat needs. The struct layouts are copied from the b13810
headers: using another build needs a review of ModelParams, ContextParams and
Tensor, so load() refuses a library whose defaults do not look as expected.
"""
import ctypes as C
import os
from pathlib import Path

class Candidates(C.Structure):       # llama_token_data_array; each item is (id, logit, p)
    _fields_ = [('data', C.c_void_p), ('size', C.c_size_t), ('selected', C.c_int64), ('sorted', C.c_bool)]


EVAL_CALLBACK = C.CFUNCTYPE(C.c_bool, C.c_void_p, C.c_bool, C.c_void_p)
LOG_CALLBACK = C.CFUNCTYPE(None, C.c_int, C.c_char_p, C.c_void_p)


class ModelParams(C.Structure):
    _fields_ = [('devices', C.c_void_p), ('tensor_buft_overrides', C.c_void_p),
                ('n_gpu_layers', C.c_int32), ('split_mode', C.c_int), ('load_mode', C.c_int),
                ('lazy_mode', C.c_int), ('main_gpu', C.c_int32), ('tensor_split', C.c_void_p),
                ('progress_callback', C.c_void_p), ('progress_user_data', C.c_void_p),
                ('kv_overrides', C.c_void_p),
                *[(name, C.c_bool) for name in ('vocab_only', 'check_tensors', 'use_extra_bufts',
                                                'no_host', 'no_alloc', 'load_mtp')]]


class ContextParams(C.Structure):
    _fields_ = [*[(name, C.c_uint32) for name in ('n_ctx', 'n_batch', 'n_ubatch', 'n_seq_max', 'n_rs_seq',
                                                  'n_outputs_max', 'n_outputs_max_per_seq')],
                ('n_threads', C.c_int32), ('n_threads_batch', C.c_int32),
                *[(name, C.c_int) for name in ('ctx_type', 'rope_scaling_type', 'pooling_type',
                                               'attention_type', 'flash_attn_type')],
                *[(name, C.c_float) for name in ('rope_freq_base', 'rope_freq_scale', 'yarn_ext_factor',
                                                 'yarn_attn_factor', 'yarn_beta_fast', 'yarn_beta_slow')],
                ('yarn_orig_ctx', C.c_uint32), ('cb_eval', EVAL_CALLBACK), ('cb_eval_user_data', C.c_void_p),
                ('type_k', C.c_int), ('type_v', C.c_int), ('type_act', C.c_int),
                ('moe_cache_size', C.c_size_t), ('moe_cache_cpu_share', C.c_float),
                ('moe_cache_host_size', C.c_size_t), ('kv_offload_dir', C.c_char_p),
                ('abort_callback', C.c_void_p), ('abort_callback_data', C.c_void_p),
                *[(name, C.c_bool) for name in ('embeddings', 'offload_kqv', 'no_perf', 'op_offload',
                                                'swa_full', 'kv_unified')],
                ('samplers', C.c_void_p), ('n_samplers', C.c_size_t), ('ctx_other', C.c_void_p)]


class Batch(C.Structure):
    _fields_ = [('n_tokens', C.c_int32), ('token', C.POINTER(C.c_int32)), ('embd', C.c_void_p),
                ('pos', C.c_void_p), ('n_seq_id', C.c_void_p), ('seq_id', C.c_void_p), ('logits', C.c_void_p)]


class ChainParams(C.Structure):
    _fields_ = [('no_perf', C.c_bool)]


class Tensor(C.Structure):
    _fields_ = [('type', C.c_int), ('buffer', C.c_void_p), ('ne', C.c_int64 * 4), ('nb', C.c_size_t * 4),
                ('op', C.c_int), ('op_params', C.c_int32 * 16), ('flags', C.c_int32), ('src', C.c_void_p * 10),
                ('view_src', C.c_void_p), ('view_offs', C.c_size_t), ('data', C.c_void_p),
                ('name', C.c_char * 64), ('extra', C.c_void_p), ('padding', C.c_char * 8)]


SIGNATURES = {
    'llama_model_default_params': (ModelParams, []),
    'llama_context_default_params': (ContextParams, []),
    'llama_backend_init': (None, []),
    'llama_log_set': (None, [LOG_CALLBACK, C.c_void_p]),
    'llama_model_load_from_file': (C.c_void_p, [C.c_char_p, ModelParams]),
    'llama_model_free': (None, [C.c_void_p]),
    'llama_init_from_model': (C.c_void_p, [C.c_void_p, ContextParams]),
    'llama_free': (None, [C.c_void_p]),
    'llama_model_get_vocab': (C.c_void_p, [C.c_void_p]),
    'llama_model_n_layer': (C.c_int32, [C.c_void_p]),
    'llama_model_n_params': (C.c_uint64, [C.c_void_p]),
    'llama_model_meta_val_str': (C.c_int32, [C.c_void_p, C.c_char_p, C.c_char_p, C.c_size_t]),
    'llama_tokenize': (C.c_int32, [C.c_void_p, C.c_char_p, C.c_int32, C.POINTER(C.c_int32), C.c_int32,
                                   C.c_bool, C.c_bool]),
    'llama_token_to_piece': (C.c_int32, [C.c_void_p, C.c_int32, C.c_char_p, C.c_int32, C.c_int32, C.c_bool]),
    'llama_vocab_is_eog': (C.c_bool, [C.c_void_p, C.c_int32]),
    'llama_batch_get_one': (Batch, [C.POINTER(C.c_int32), C.c_int32]),
    'llama_decode': (C.c_int32, [C.c_void_p, Batch]),
    'llama_get_memory': (C.c_void_p, [C.c_void_p]),
    'llama_memory_clear': (None, [C.c_void_p, C.c_bool]),
    'llama_sampler_chain_default_params': (ChainParams, []),
    'llama_sampler_chain_init': (C.c_void_p, [ChainParams]),
    'llama_sampler_chain_add': (None, [C.c_void_p, C.c_void_p]),
    'llama_sampler_init_top_k': (C.c_void_p, [C.c_int32]),
    'llama_sampler_init_top_p': (C.c_void_p, [C.c_float, C.c_size_t]),
    'llama_sampler_init_temp': (C.c_void_p, [C.c_float]),
    'llama_sampler_init_dist': (C.c_void_p, [C.c_uint32]),
    'llama_vocab_n_tokens': (C.c_int32, [C.c_void_p]),
    'llama_sampler_init_penalties': (C.c_void_p, [C.c_int32, C.c_int32, C.c_float, C.c_float, C.c_float]),
    'llama_sampler_apply': (None, [C.c_void_p, C.c_void_p]),
    'llama_sampler_accept': (None, [C.c_void_p, C.c_int32]),
    'llama_get_logits_ith': (C.POINTER(C.c_float), [C.c_void_p, C.c_int32]),
    'llama_sampler_init_grammar': (C.c_void_p, [C.c_void_p, C.c_char_p, C.c_char_p]),
    'llama_sampler_init_greedy': (C.c_void_p, []),
    'llama_sampler_sample': (C.c_int32, [C.c_void_p, C.c_void_p, C.c_int32]),
    'llama_sampler_free': (None, [C.c_void_p]),
}


class Library:
    def __init__(self, folder):
        folder = Path(folder)
        if os.name == 'nt':
            self._dll_directory = os.add_dll_directory(str(folder))
            # ggml loads ggml-cuda.dll with a plain LoadLibrary, which ignores
            # add_dll_directory: load its CUDA dependencies first.
            self._cuda = [C.CDLL(str(path)) for pattern in ('cudart64_*.dll', 'cublasLt64_*.dll', 'cublas64_*.dll')
                          for path in folder.glob(pattern)]
        self.base = C.CDLL(str(folder / 'ggml-base.dll'))
        self.ggml = C.CDLL(str(folder / 'ggml.dll'))
        self.ggml.ggml_backend_load_all_from_path.argtypes = [C.c_char_p]
        self.ggml.ggml_backend_load_all_from_path.restype = None
        self.base.ggml_backend_tensor_get.argtypes = [C.c_void_p, C.c_void_p, C.c_size_t, C.c_size_t]
        self.base.ggml_backend_tensor_get.restype = None
        self.base.ggml_backend_buffer_is_host.argtypes = [C.c_void_p]
        self.base.ggml_backend_buffer_is_host.restype = C.c_bool
        self.llama = C.CDLL(str(folder / 'llama.dll'))
        for name, (result, arguments) in SIGNATURES.items():
            function = getattr(self.llama, name)
            function.restype, function.argtypes = result, arguments
            setattr(self, name, function)
        self.errors = []
        self._log = LOG_CALLBACK(self._keep_error)
        self.llama_log_set(self._log, None)
        self.ggml.ggml_backend_load_all_from_path(str(folder).encode())
        self.llama_backend_init()
        # A different header layout would scramble these documented defaults.
        model, context = self.llama_model_default_params(), self.llama_context_default_params()
        if (context.n_ctx != 512 or context.n_seq_max != 1 or context.cb_eval or context.samplers
                or context.n_samplers or not context.offload_kqv or model.vocab_only or model.kv_overrides):
            raise RuntimeError('llama.dll does not match the reviewed b13810 layout')

    def _keep_error(self, level, text, _):
        if level == 4 and text:   # GGML_LOG_LEVEL_ERROR
            self.errors = [*self.errors[-5:], text.decode('utf-8', 'replace').strip()]
