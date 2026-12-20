"""Loopback RTX worker for the current SSH reverse tunnel."""
import csv
import hmac
import http.client
import io
import json
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

from windows_activity import fullscreen, idle_seconds
from transcription import JobConflict, MAX_BODY, TranscriptionJobs

MODEL = "qwen3.5:4b"
BASE = Path(__file__).resolve().parent
OLLAMA_PORT = 11434
MAX_INPUT = 12000
MAX_RESULT = 100000
GAMES = frozenset(name + ".exe" for name in (
    "spider-man", "spider-man2", "cod", "mw", "warzone", "fortniteclient-win64-shipping",
    "r5apex", "valorant-win64-shipping", "gta5", "rdr2", "rocketleague", "eldenring",
    "cyberpunk2077", "ridersrepublic", "cs2", "javaw", "pcsx2-qt",
))


def read_policy(directory):
    defaults = {"idle_seconds": 90, "max_gpu_percent": 18, "min_vram_mib": 3900,
                "min_ram_mib": 2048, "shutdown_grace_seconds": 5}
    try:
        override = json.loads((directory / "policy.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return defaults
    limits = {"idle_seconds": (5, 3600), "max_gpu_percent": (0, 100),
              "min_vram_mib": (512, 98304), "min_ram_mib": (512, 65536),
              "shutdown_grace_seconds": (0, 8)}
    if not isinstance(override, dict):
        raise ValueError("policy_object_required")
    for key, value in override.items():
        if key not in limits or type(value) is not int or not limits[key][0] <= value <= limits[key][1]:
            raise ValueError("invalid_policy")
    return defaults | override


def command(*args):
    return subprocess.check_output(args, timeout=2, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                   stderr=subprocess.DEVNULL).decode(errors="replace")


class Admission:
    def __init__(self, directory, policy):
        self.directory = directory
        self.policy = policy

    def available(self):
        return (not (self.directory / "paused").exists()
                and idle_seconds() >= self.policy["idle_seconds"] and not fullscreen())

    def ready(self):
        if (self.directory / "stop").exists() or not self.available():
            return False
        tasks = csv.reader(io.StringIO(command("tasklist", "/FO", "CSV", "/NH")))
        if any(row and row[0].casefold() in GAMES for row in tasks):
            return False
        free, utilization = map(int, command("nvidia-smi", "--query-gpu=memory.free,utilization.gpu",
                                            "--format=csv,noheader,nounits").splitlines()[0].split(","))
        if free < self.policy["min_vram_mib"] or utilization > self.policy["max_gpu_percent"]:
            return False
        import ctypes
        status = (ctypes.c_uint64 * 8)()
        status[0] = ctypes.sizeof(status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return False
        if status[2] < self.policy["min_ram_mib"] * 1048576:
            return False
        with urlopen(f"http://127.0.0.1:{OLLAMA_PORT}/api/ps", timeout=0.5) as response:
            models = json.loads(response.read(MAX_RESULT))["models"]
        return isinstance(models, list) and not models


def parse_chat(obj):
    messages = obj["messages"]
    if not isinstance(messages, list) or not 1 <= len(messages) <= 8 or any(
        not isinstance(message, dict) or set(message) != {"role", "content"}
        or message["role"] not in ("system", "user", "assistant")
        or not isinstance(message["content"], str) for message in messages
    ):
        raise ValueError("invalid_messages")
    ctx = obj.get("options", {}).get("num_ctx", 2048)
    limit = obj.get("options", {}).get("num_predict", 80)
    if (type(ctx) is not int or type(limit) is not int or not 256 <= ctx <= 4096
            or not 1 <= limit <= 160 or sum(len(message["content"]) for message in messages) > 5500):
        raise ValueError("invalid_budget")
    return {"model": MODEL, "messages": messages, "stream": False, "think": False, "keep_alive": 0,
            "options": {"num_ctx": ctx, "num_predict": limit, "temperature": 0.2}}


def inference(request, admission):
    connection = http.client.HTTPConnection("127.0.0.1", OLLAMA_PORT, timeout=8)
    connection.connect()
    peer = connection.sock
    finished = threading.Event()
    result = []

    def exchange():
        try:
            connection.request("POST", "/api/chat", json.dumps(request), {"Content-Type": "application/json"})
            response = connection.getresponse()
            data = response.read(MAX_RESULT + 1)
            if response.status == 200 and len(data) <= MAX_RESULT:
                value = json.loads(data)
                if value.get("done") is True and value.get("message", {}).get("content"):
                    result.append(value)
        except (OSError, ValueError, AttributeError, http.client.HTTPException):
            pass
        finally:
            finished.set()

    job = threading.Thread(target=exchange, daemon=True)
    job.start()
    deadline = time.monotonic() + 8
    try:
        while not finished.wait(0.25):
            if (admission.directory / "stop").exists():
                deadline = min(deadline, time.monotonic() + admission.policy["shutdown_grace_seconds"])
            if time.monotonic() >= deadline or not admission.available():
                return None
        return result[0] if result else None
    finally:
        if not finished.is_set():
            try:
                peer.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            job.join(1)
        connection.close()


def handler(admission, token, run=inference, transcription=None):
    lock = threading.Lock()
    background = threading.Event()
    foreground = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        timeout = 3

        def log_message(self, *_):
            pass

        def reply(self, code, value):
            data = json.dumps(value).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            try:
                self.wfile.write(data)
            except OSError:
                pass

        def authorized(self):
            return hmac.compare_digest(self.headers.get("Authorization", "").encode(), b"Bearer " + token)

        def do_GET(self):
            if self.path != "/health" or not self.authorized():
                return self.reply(403, {})
            try:
                ready = not lock.locked() and admission.ready()
            except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                ready = False
            self.reply(200 if ready else 503, {"ready": ready})

        def do_POST(self):
            if not self.authorized():
                return self.reply(403, {})
            if self.path == "/v1/jobs/transcribe" and transcription is not None:
                return self.transcribe()
            if self.path != "/chat":
                return self.reply(403, {})
            if not lock.acquire(False):
                if background.is_set():
                    foreground.set()
                return self.reply(503, {})
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 1 <= length <= MAX_INPUT or self.headers.get("Transfer-Encoding"):
                    return self.reply(400, {})
                request = parse_chat(json.loads(self.rfile.read(length)))
                result = run(request, admission) if admission.ready() else None
                self.reply(200 if result else 503, result or {})
            except (ValueError, TypeError, AttributeError, KeyError):
                self.reply(400, {})
            except (OSError, subprocess.SubprocessError):
                self.reply(503, {})
            finally:
                lock.release()

        def transcribe(self):
            if not lock.acquire(False):
                return self.reply(503, {})
            background.set()
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 1 <= length <= MAX_BODY or self.headers.get("Transfer-Encoding"):
                    return self.reply(400, {})
                if not admission.ready():
                    return self.reply(503, {})
                result = transcription.run(json.loads(self.rfile.read(length)), lambda:
                    not foreground.is_set() and not (admission.directory / "stop").exists() and admission.available())
                return self.reply(200 if result is not None else 503, result or {})
            except JobConflict:
                return self.reply(409, {})
            except (ValueError, TypeError, AttributeError, KeyError):
                return self.reply(400, {})
            except (OSError, subprocess.SubprocessError):
                return self.reply(503, {})
            finally:
                background.clear()
                foreground.clear()
                lock.release()

    return Handler


def main():
    token = (BASE / "token").read_bytes().strip()
    if not 32 <= len(token) <= 256:
        raise ValueError("invalid_local_credential")
    admission = Admission(BASE, read_policy(BASE))
    transcription = TranscriptionJobs.from_local_config(BASE)
    with ThreadingHTTPServer(("127.0.0.1", 11437), handler(admission, token, transcription=transcription)) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
