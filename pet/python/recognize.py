"""Offline PCM16 speech recognition. Audio remains in stdin/stdout and memory."""
import base64
import binascii
import json
import os
import sys
from pathlib import Path

model = None
on_gpu = False

# Orders are compared with the sound itself. Prompting the model with this list
# instead made it write "abre Spotify" for other orders, so it only scores them.
ORDERS = (
    "abre Spotify", "abre Discord", "abre WhatsApp", "pausa la música", "continúa la música", "siguiente canción",
    "canción anterior", "sube el volumen", "baja el volumen", "qué canción está sonando", "escribe un correo",
    "envíalo", "recuerda esto", "cancela eso", "llama a mi hermano", "qué tengo mañana", "cómo está el servidor",
)
MARGIN = 0.6  # Mean log-probability over the next order.
FREE_GAP = 1.5  # "Sube la persiana" fits its own words far better than "sube el volumen".
LONGEST_ORDER = 6 * 16000


def gpu_libraries(root):
    """Reuse the CUDA 12 libraries Karen's expressive voice already installs."""
    folder = Path(root) / "expressive-runtime/Lib/site-packages/torch/lib"
    if sys.platform != "win32" or not (folder / "cublas64_12.dll").is_file():
        return False
    import ctypes
    os.add_dll_directory(str(folder))
    os.environ["PATH"] = str(folder) + os.pathsep + os.environ.get("PATH", "")
    for name in ("cublasLt64_12.dll", "cublas64_12.dll"):
        ctypes.WinDLL(str(folder / name))
    return True


def load(gpu=True):
    """Prefer the graphics card; the processor always remains available."""
    global model, on_gpu
    import numpy as np
    from faster_whisper import WhisperModel
    models = Path(sys.argv[1]) / "voice-models"
    folder = str(models / "faster-whisper-small")
    larger = models / "faster-whisper-turbo"
    if gpu and os.environ.get("KAREN_STT_DEVICE") != "cpu":
        try:
            if gpu_libraries(sys.argv[1]):
                candidate = WhisperModel(str(larger) if (larger / "model.bin").is_file() else folder, device="cuda", compute_type="int8_float16", local_files_only=True)
                # The first run compiles kernels: do it before anyone speaks.
                list(candidate.transcribe(np.zeros(16000, np.float32), language="es", beam_size=5)[0])
                model, on_gpu = candidate, True
                return
        except Exception:
            pass
    model, on_gpu = WhisperModel(folder, device="cpu", compute_type="int8", cpu_threads=4, local_files_only=True), False


def score_orders(audio, heard):
    """Best addressed order for this audio: text, margin over the next, gap to the free text."""
    import ctranslate2
    import numpy as np
    from faster_whisper.tokenizer import Tokenizer
    choices = [(order, text) for order in ORDERS for text in
               (f"Karen, {order}.", f"{order[0].upper()}{order[1:]}, Karen.", f"{order[0].upper()}{order[1:]}.")]
    if "karen" in heard.lower() or "caren" in heard.lower():
        choices = [choice for choice in choices if "Karen" in choice[1]]
    texts = [text for _, text in choices] + [heard]
    features = model.feature_extractor(audio)[:, :3000]
    features = np.pad(features, ((0, 0), (0, 3000 - features.shape[1])))
    encoded = np.array(model.encode(features).to_device(ctranslate2.Device.cpu))
    tokenizer = Tokenizer(model.hf_tokenizer, True, task="transcribe", language="es")
    results = model.model.align(
        ctranslate2.StorageView.from_array(np.repeat(encoded, len(texts), 0)), tokenizer.sot_sequence,
        [tokenizer.encode(" " + text) for text in texts], [len(audio) // 160] * len(texts))
    scores = [float(np.mean(np.log(np.maximum(result.text_token_probs, 1e-8)))) for result in results]
    best = max(range(len(choices)), key=scores.__getitem__)
    other = max(score for score, (order, _) in zip(scores, choices) if order != choices[best][0])
    return choices[best][1], scores[best] - other, scores[-1] - scores[best]


def spoken_order(audio, heard):
    """Return the known order this audio clearly is, or None to keep the free text."""
    if not on_gpu or not heard or len(audio) > LONGEST_ORDER:
        return None
    text, margin, gap = score_orders(audio, heard)
    return text if "Karen" in text and margin >= MARGIN and gap <= FREE_GAP else None


def transcribe(audio):
    segments, _ = model.transcribe(audio, language="es", beam_size=5, vad_filter=True,
        initial_prompt="Karen, Caren, Spotify. Conversación en español.", condition_on_previous_text=False)
    heard = " ".join(segment.text.strip() for segment in segments)
    try:
        return spoken_order(audio, heard) or heard
    except (ImportError, RuntimeError, ValueError):
        return heard  # Scoring is an improvement, never a requirement.


def recognize(request):
    global model
    try:
        import numpy as np
        import faster_whisper  # noqa: F401
    except (ImportError, OSError):
        return {"error": "dependencies"}
    try:
        audio = np.frombuffer(base64.b64decode(request["audio"], validate=True), dtype=np.int16).astype(np.float32) / 32768
    except (KeyError, ValueError, binascii.Error):
        return {"error": "audio"}
    if not 1600 <= len(audio) <= 960000:
        return {"error": "audio"}
    if model is None:
        try:
            load()
        except Exception:
            return {"error": "model"}
    try:
        return {"text": transcribe(audio)}
    except Exception:
        if not on_gpu:
            return {"error": "recognition"}
    # A game or another model may take the graphics memory: continue on the CPU.
    try:
        model = None
        load(gpu=False)
        return {"text": transcribe(audio)}
    except Exception:
        return {"error": "recognition"}

if __name__ == "__main__":
    if "--persistent" in sys.argv:
        try:
            load()
        except Exception:
            pass  # The first request reports the precise reason.
    for line in sys.stdin:
        try:
            result = recognize(json.loads(line))
        except Exception:
            result = {"error": "request"}
        print(json.dumps(result, ensure_ascii=True), flush=True)
        if '--persistent' not in sys.argv:
            break
