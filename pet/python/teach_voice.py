"""Record a few phrases so Karen can be tuned to how her owner speaks.

Usage: teach_voice.py FOLDER. Nothing is recorded until the button is pressed,
and the audio never leaves FOLDER.
"""
import json
import sys
import wave
from pathlib import Path

RATE = 16000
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


def main(folder):
    import tkinter as tk
    import sounddevice as sd

    root = tk.Tk()
    root.title("Enseñar mi voz a Karen")
    root.geometry("640x330")
    root.configure(bg="#10131c")
    state = {"index": 0, "stream": None, "chunks": []}
    label = lambda size, color: tk.Label(root, bg="#10131c", fg=color, font=("Segoe UI", size), wraplength=600)
    count, phrase, hint = label(11, "#9aa3b8"), label(24, "#ffffff"), label(11, "#9aa3b8")
    button = tk.Button(root, font=("Segoe UI", 14), bg="#a7e8f0", width=22, relief="flat", takefocus=0)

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
            save(folder, state["index"], PHRASES[state["index"]], samples)
            state["index"] += 1
            show(); return
        if state["index"] >= len(PHRASES):
            root.destroy(); return
        state["chunks"] = []
        try:
            stream = sd.RawInputStream(samplerate=RATE, channels=1, dtype="int16",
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
    for widget, pad in ((count, 18), (phrase, 16), (hint, 6), (button, 12)):
        widget.pack(pady=pad)
    tk.Button(root, text="Repetir la anterior", command=back, relief="flat", bg="#10131c", fg="#9aa3b8").pack()
    show()
    return root


if __name__ == "__main__":
    main(Path(sys.argv[1])).mainloop()
