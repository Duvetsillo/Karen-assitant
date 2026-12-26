"""Local Kokoro voice. A request may name an online voice; Kokoro replaces it if it fails.

The caller decides what may leave this computer: without `online`, nothing does.
"""
import asyncio
import base64
import io
import json
from pathlib import Path
import sys
import time
from spoken_text import spoken_text
from voice_style import style_audio, validate_style

root = Path(sys.argv[1])
VOICE = 'if_sara'  # Chosen by ear; the accent rules stay Latin American Spanish.
ONLINE = {'salome': 'es-CO-SalomeNeural', 'dalia': 'es-MX-DaliaNeural'}
ONLINE_SECONDS = 6
RETRY_SECONDS = 60
offline_until = 0.
model = None


async def stream(text, voice):
    import edge_tts
    speaker = edge_tts.Communicate(text, voice=voice, rate='-4%', connect_timeout=3, receive_timeout=5)
    return b''.join([item['data'] async for item in speaker.stream() if item['type'] == 'audio'])


def online_speech(text, name):
    """WAV from the online voice, or None so that the local one speaks."""
    global offline_until
    if name not in ONLINE or time.monotonic() < offline_until:
        return None
    try:
        import soundfile as sf
        audio = asyncio.run(asyncio.wait_for(stream(spoken_text(text, respell=False), ONLINE[name]), ONLINE_SECONDS))
        wave, rate = sf.read(io.BytesIO(audio), dtype='float32')
        output = io.BytesIO()
        sf.write(output, wave, rate, format='WAV', subtype='PCM_16')
        return output.getvalue()
    except Exception:
        offline_until = time.monotonic() + RETRY_SECONDS
        return None


def local_speech(text, style):
    import soundfile as sf
    load()
    wave, rate = model.create(spoken_text(text) or '.', voice=VOICE, speed=.95, lang='es-419', sentence_pause=.25, clause_pause=.1)
    output = io.BytesIO()
    sf.write(output, wave, rate, format='WAV', subtype='PCM_16')
    return style_audio(output.getvalue(), root, style)


def load():
    global model
    from kokoro_onnx import Kokoro
    if model is None:
        model = Kokoro(str(root / 'voice-models/kokoro-v1.0.onnx'), str(root / 'voice-models/voices-v1.0.bin'))
        # The first phrase also loads the Spanish pronunciation rules.
        model.create('Hola.', voice=VOICE, speed=1., lang='es-419')


try:
    load()
except Exception:
    pass  # The first request reports the failure.
# Electron writes UTF-8; the Windows default would turn every accent into symbols.
for line in sys.stdin.buffer:
    try:
        request = json.loads(line)
        text = request['text']
        if not isinstance(text, str) or not text.strip() or len(text) > 4096:
            raise ValueError()
        style = validate_style(request.get('style', 'serene'))
        audio = online_speech(text, request.get('online')) or local_speech(text, style)
        result = {'audio': base64.b64encode(audio).decode('ascii')}
    except Exception:
        result = {'error': 'No se pudo generar la voz rápida. Revisa Kokoro, sus voces y FFmpeg.'}
    print(json.dumps(result), flush=True)
