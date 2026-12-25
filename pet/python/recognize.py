"""Offline PCM16 speech recognition. Audio remains in stdin/stdout and memory."""
import base64
import binascii
import json
import os
import sys
from pathlib import Path

model = None
on_gpu = False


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
    folder = str(Path(sys.argv[1]) / "voice-models" / "faster-whisper-small")
    if gpu and os.environ.get("KAREN_STT_DEVICE") != "cpu":
        try:
            if gpu_libraries(sys.argv[1]):
                candidate = WhisperModel(folder, device="cuda", compute_type="int8_float16", local_files_only=True)
                # The first run compiles kernels: do it before anyone speaks.
                list(candidate.transcribe(np.zeros(16000, np.float32), language="es", beam_size=5)[0])
                model, on_gpu = candidate, True
                return
        except Exception:
            pass
    model, on_gpu = WhisperModel(folder, device="cpu", compute_type="int8", cpu_threads=4, local_files_only=True), False


def transcribe(audio):
    segments, _ = model.transcribe(audio, language="es", beam_size=5, vad_filter=True,
        initial_prompt="Karen, Caren, Spotify. Conversación en español.", condition_on_previous_text=False)
    return " ".join(segment.text.strip() for segment in segments)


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
