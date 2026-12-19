"""Bounded optional CPU jobs. Transcripts and idempotency records stay in RAM."""
import base64
import binascii
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path

MAX_PCM = 12 * 16000 * 2
MAX_BODY = (MAX_PCM * 4 // 3) + 256


class JobConflict(ValueError):
    pass


class TranscriptionJobs:
    def __init__(self, python, script, root, clock=time.monotonic):
        self.command = [str(python), "-B", "-u", str(script), str(root)]
        self.clock = clock
        self.results = {}

    @classmethod
    def from_local_config(cls, directory):
        # The worker does not take executable or model paths from requests.
        config = directory / "transcription.json"
        if not config.is_file():
            return None
        settings = json.loads(config.read_text(encoding="utf-8"))
        if settings.get("enabled") is not True:
            return None
        root = Path(settings["voice_root"]).resolve(strict=True)
        worker = Path(settings["recognize_script"]).resolve(strict=True)
        python = root / "voice-runtime" / "Scripts" / "python.exe"
        if worker.name != "recognize.py" or not worker.is_file() or not python.is_file():
            raise ValueError("transcription_installation_incomplete")
        return cls(python, worker, root)

    def run(self, payload, available):
        if not isinstance(payload, dict) or set(payload) != {"id", "pcm16"}:
            raise ValueError("invalid_job")
        key = payload["id"]
        if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{32}", key):
            raise ValueError("invalid_job_id")
        if not isinstance(payload["pcm16"], str) or len(payload["pcm16"]) > MAX_BODY:
            raise ValueError("invalid_audio")
        try:
            audio = base64.b64decode(payload["pcm16"], validate=True)
        except (binascii.Error, ValueError):
            raise ValueError("invalid_audio") from None
        if not 3200 <= len(audio) <= MAX_PCM or len(audio) % 2:
            raise ValueError("invalid_audio")
        now = self.clock()
        self.results = {i: entry for i, entry in self.results.items() if entry[0] > now}
        digest = hashlib.sha256(audio).digest()
        if key in self.results:
            _, previous_digest, result = self.results[key]
            if digest != previous_digest:
                raise JobConflict("job_id_in_use")
            return result
        if not available():
            return None
        text = self.recognize(audio, available)
        if text is None:
            return None
        result = {"id": key, "text": text}
        self.results[key] = (self.clock() + 120, digest, result)
        if len(self.results) > 4:
            self.results.pop(next(iter(self.results)))
        return result

    def recognize(self, audio, available):
        deadline = self.clock() + 12
        data = json.dumps({"audio": base64.b64encode(audio).decode()}).encode() + b"\n"
        env = os.environ | {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        with subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, creationflags=flags, env=env) as child:
            try:
                while self.clock() < deadline and available():
                    try:
                        stdout, _ = child.communicate(input=data, timeout=0.25)
                    except subprocess.TimeoutExpired:
                        # communicate retains its input and output across timed waits.
                        data = None
                        continue
                    if child.returncode or len(stdout) > 32000:
                        return None
                    text = json.loads(stdout).get("text")
                    return text[:8000] if isinstance(text, str) and available() else None
                return None
            finally:
                if child.poll() is None:
                    if os.name == "nt":
                        try:
                            subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"], timeout=1,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
                        except (OSError, subprocess.TimeoutExpired):
                            pass
                    if child.poll() is None:
                        child.kill()
