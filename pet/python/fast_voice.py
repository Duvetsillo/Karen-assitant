"""Optional offline Kokoro voice. Its fixed timbre differs from the Qwen reference."""
import base64
import io
import json
from pathlib import Path
import sys
from spoken_text import spoken_text
from voice_style import style_audio, validate_style

root = Path(sys.argv[1])
model = None


def load():
    global model
    from kokoro_onnx import Kokoro
    if model is None:
        model = Kokoro(str(root / 'voice-models/kokoro-v1.0.onnx'), str(root / 'voice-models/voices-v1.0.bin'))
        # The first phrase also loads the Spanish pronunciation rules.
        model.create('Hola.', voice='ef_dora', speed=1., lang='es-419')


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
        import soundfile as sf
        load()
        speaker = .85 * model.get_voice_style('ef_dora') + .15 * model.get_voice_style('af_bella')
        wave, rate = model.create(spoken_text(text) or '.', voice=speaker, speed=1., lang='es-419', sentence_pause=.2, clause_pause=.08)
        output = io.BytesIO()
        sf.write(output, wave, rate, format='WAV', subtype='PCM_16')
        audio = style_audio(output.getvalue(), root, style)
        result = {'audio': base64.b64encode(audio).decode('ascii')}
    except Exception:
        result = {'error': 'No se pudo generar la voz rápida. Revisa Kokoro, sus voces y FFmpeg.'}
    print(json.dumps(result), flush=True)
