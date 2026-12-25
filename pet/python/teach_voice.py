"""Record a few phrases so Karen can be tuned to how her owner speaks.

Usage: teach_voice.py FOLDER [MICROPHONE NAME]. Nothing is recorded until the button is pressed,
and the audio never leaves FOLDER.
"""
import array
import json
import sys
import wave
from pathlib import Path

RATE = 16000
QUIET = 400  # Peak of a 16-bit sample; real speech is well above it.
PHRASES = [
    "Karen, abre Spotify", "Karen, abre Discord", "Karen, llama a mi hermano", "Karen, ¿qué tengo mañana?",
    "Karen, pausa la música", "Karen, siguiente canción", "Karen, sube el volumen", "Karen, baja el volumen",
    "Karen, escribe un correo", "Karen, envíalo", "Karen, recuerda esto", "Karen, abre WhatsApp",
    "Abre Spotify, Karen", "Karen, ¿cómo está el servidor?", "Karen, cancela eso",
    "Ahora voy a salir un rato", "Mañana tengo que trabajar temprano", "Eso no era lo que yo quería",
]


def save(folder, index, phrase, samples):
    """Write one phrase and its text; repeating a phrase replaces it."""
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{index + 1:02}.wav"
    with wave.open(str(folder / name), "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", ""))
        out.writeframes(samples)
    path = folder / "frases.json"
    known = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    known[name] = phrase
    path.write_text(json.dumps(known, ensure_ascii=False, indent=1), encoding="utf-8")


def peak(samples):
    return max(map(abs, array.array("h", samples)), default=0)


def microphone(sd, wanted):
    """First input whose name contains the text, or the system default."""
    if not wanted:
        return None
    for index, device in enumerate(sd.query_devices()):
        if device["max_input_channels"] and wanted.lower() in device["name"].lower():
            return index
    raise SystemExit("No encuentro ese micrófono.")


def main(folder, wanted=""):
    import tkinter as tk
    import sounddevice as sd
    device = microphone(sd, wanted)

    root = tk.Tk()
    root.title("Enseñar mi voz a Karen")
    root.geometry("640x380")
    root.configure(bg="#10131c")
    state = {"index": 0, "stream": None, "chunks": []}
    label = lambda size, color: tk.Label(root, bg="#10131c", fg=color, font=("Segoe UI", size), wraplength=600)
    count, phrase, hint = label(11, "#9aa3b8"), label(24, "#ffffff"), label(11, "#9aa3b8")
    button = tk.Button(root, font=("Segoe UI", 14), bg="#a7e8f0", width=22, relief="flat", takefocus=0)

    meter = tk.Canvas(root, width=400, height=14, bg="#232838", highlightthickness=0)
    bar = meter.create_rectangle(0, 0, 0, 14, fill="#a7e8f0", width=0)

    def level():
        last = peak(state["chunks"][-1]) if state["stream"] and state["chunks"] else 0
        meter.coords(bar, 0, 0, min(400, last / 20), 14)
        root.after(60, level)

    def show(note="Habla como siempre, sin vocalizar de más."):
        done = state["index"] >= len(PHRASES)
        count.config(text="" if done else f"Frase {state['index'] + 1} de {len(PHRASES)}")
        phrase.config(text="Listo, gracias." if done else PHRASES[state["index"]])
        hint.config(text="Ya puedes cerrar esta ventana." if done else note)
        button.config(text="Cerrar" if done else "Grabar")

    def press(_event=None):
        if state["stream"]:
            state["stream"].stop(); state["stream"].close(); state["stream"] = None
            samples = b"".join(state["chunks"])
            if len(samples) < RATE:
                show("Fue muy corto; repítela."); return
            if peak(samples) < QUIET:
                show("No te oí nada: la barra debe moverse al hablar. Repítela."); return
            save(folder, state["index"], PHRASES[state["index"]], samples)
            state["index"] += 1
            show(); return
        if state["index"] >= len(PHRASES):
            root.destroy(); return
        state["chunks"] = []
        try:
            stream = sd.RawInputStream(device=device, samplerate=RATE, channels=1, dtype="int16",
                callback=lambda data, *_: state["chunks"].append(bytes(data)))
            stream.start()
        except Exception:
            show("No pude abrir el micrófono."); return
        state["stream"] = stream
        button.config(text="Terminar")
        hint.config(text="Grabando… di la frase y pulsa Terminar.")

    def back():
        if not state["stream"] and state["index"]:
            state["index"] -= 1; show()

    button.config(command=press)
    root.bind("<space>", press)
    for widget, pad in ((count, 18), (phrase, 16), (hint, 6), (meter, 4), (button, 12)):
        widget.pack(pady=pad)
    tk.Button(root, text="Repetir la anterior", command=back, relief="flat", bg="#10131c", fg="#9aa3b8").pack()
    show()
    level()
    return root


if __name__ == "__main__":
    main(Path(sys.argv[1]), " ".join(sys.argv[2:])).mainloop()
