"""Loopback RTX worker for the current SSH reverse tunnel."""
import ctypes
import hmac
import http.client
import json
import select
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

from windows_activity import foreground_edge_covers_monitor, fullscreen_signal, idle_seconds, input_desktop_available, process_names
from transcription import JobConflict, MAX_BODY, TranscriptionJobs

MODEL = "qwen3.5:4b"
MODELS = frozenset(("qwen3.5:2b", MODEL))
BASE = Path(__file__).resolve().parent
OLLAMA_PORT = 11434
MAX_INPUT = 12000
MAX_RESULT = 100000
CHAT_DEADLINE_SECONDS = 20
MAX_VIDEO_ENGINE_PERCENT = 5
STATUS_TTL_SECONDS = 10
STREAM_PROCESSES = {"sunshine.exe", "moonlight.exe"}
GAMES = frozenset(name + ".exe" for name in (
    "spider-man", "spider-man2", "cod", "mw", "warzone", "fortniteclient-win64-shipping",
    "r5apex", "valorant-win64-shipping", "gta5", "rdr2", "rocketleague", "eldenring",
    "cyberpunk2077", "ridersrepublic", "cs2", "javaw", "pcsx2-qt", "wrc7", "acc", "ac2-win64-shipping",
))


def read_policy(directory):
    defaults = {"idle_seconds": 90, "max_gpu_percent": 100, "min_vram_mib": 3900,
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


def gpu_metrics():
    data = command("nvidia-smi",
                   "--query-gpu=memory.total,memory.free,utilization.gpu,temperature.gpu,"
                   "utilization.encoder,utilization.decoder",
                   "--format=csv,noheader,nounits").splitlines()
    if len(data) != 1:
        raise ValueError("gpu_topology_unavailable")
    total, free, utilization, temperature, encoder, decoder = data[0].split(",")
    total, free, utilization, encoder, decoder = map(int, (total, free, utilization, encoder, decoder))
    temperature = float(temperature)
    if not (0 <= free <= total and total > 0 and 0 <= utilization <= 100
            and 0 <= temperature <= 120 and 0 <= encoder <= 100 and 0 <= decoder <= 100):
        raise ValueError("invalid_gpu_metrics")
    return {"vram_total_mib": total, "vram_free_mib": free, "gpu_percent": utilization,
            "gpu_temperature_c": temperature, "encoder_percent": encoder, "decoder_percent": decoder}


def memory_metrics():
    status = (ctypes.c_uint64 * 8)()
    status[0] = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("memory_status_unavailable")
    return {"ram_total_mib": status[1] // 1048576, "ram_free_mib": status[2] // 1048576}


class Admission:
    def __init__(self, directory, policy):
        self.directory = directory
        self.policy = policy

    def desktop_status(self):
        if not input_desktop_available():
            return {"interactive_desktop": False}, "desktop_unavailable"
        idle = idle_seconds()
        signal = fullscreen_signal()
        full = signal is not None
        names = process_names()
        gaming = not names.isdisjoint(GAMES)
        streaming = not names.isdisjoint(STREAM_PROCESSES)
        metrics = {"interactive_desktop": True, "idle_seconds": int(idle), "fullscreen": full, "fullscreen_signal": signal,
                   "game_process_present": gaming, "stream_process_present": streaming}
        edge_exception = (signal in {"shell_busy", "window_covers_monitor"}
                          and not gaming and not streaming and foreground_edge_covers_monitor())
        metrics["edge_fullscreen_exception"] = edge_exception
        if gaming or (full and not edge_exception):
            return metrics, "gaming_or_fullscreen"
        if streaming:
            return metrics, "stream_process_present"
        if idle < self.policy["idle_seconds"]:
            return metrics, "user_active"
        # During idle periods Ollama may use all admitted GPU capacity. Games,
        # full-screen apps, streaming, RAM and VRAM checks remain authoritative.
        return metrics, None

    def marker(self):
        if (self.directory / "stop").exists():
            return "stopped"
        if (self.directory / "paused").exists():
            return "paused"
        return None

    def available(self):
        return not (self.directory / "paused").exists() and self.desktop_status()[1] is None

    def resource_block(self, metrics):
        edge_playback = (metrics.get("edge_fullscreen_exception") is True
                         and not metrics.get("game_process_present", True)
                         and not metrics.get("stream_process_present", True))
        if (metrics["encoder_percent"] > MAX_VIDEO_ENGINE_PERCENT
                or (metrics["decoder_percent"] > MAX_VIDEO_ENGINE_PERCENT and not edge_playback)):
            return "video_engine_busy"
        if (metrics["vram_free_mib"] < self.policy["min_vram_mib"]
                or metrics["gpu_percent"] > self.policy["max_gpu_percent"]
                or metrics["ram_free_mib"] < self.policy["min_ram_mib"]):
            return "resource_budget"
        with urlopen(f"http://127.0.0.1:{OLLAMA_PORT}/api/ps", timeout=0.5) as response:
            result = json.loads(response.read(MAX_RESULT))
        models = result.get("models") if isinstance(result, dict) else None
        if not isinstance(models, list):
            raise ValueError("invalid_ollama_status")
        return "ollama_busy" if models else None

    def ready(self):
        desktop, reason = self.desktop_status()
        return (not self.marker() and reason is None
                and self.resource_block(gpu_metrics() | memory_metrics() | desktop) is None)

    def status(self, job_running):
        metrics = {}
        reason = self.marker()
        try:
            activity, desktop_block = self.desktop_status()
            reason = reason or desktop_block or ("job_running" if job_running else None)
            metrics.update(activity)
            metrics.update(memory_metrics())
            metrics.update(gpu_metrics())
            reason = reason or self.resource_block(metrics)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
            reason = reason or "telemetry_unavailable"
        return {"version": 1, "ttl_seconds": STATUS_TTL_SECONDS, "ready": reason is None,
                "reason": reason, "job_running": job_running, "metrics": metrics}


def parse_chat(obj):
    model = obj.get("model", MODEL)
    if model not in MODELS:
        raise ValueError("invalid_model")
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
    return {"model": model, "messages": messages, "stream": False, "think": False, "keep_alive": 0,
            "options": {"num_ctx": ctx, "num_predict": limit, "temperature": 0.2}}


def inference(request, admission, client_open=lambda: True):
    started = time.monotonic()
    connection = http.client.HTTPConnection("127.0.0.1", OLLAMA_PORT, timeout=CHAT_DEADLINE_SECONDS)
    connection.connect()
    peer = connection.sock
    finished = threading.Event()
    result = []

    def exchange():
        try:
            connection.request("POST", "/api/chat", json.dumps(request | {"stream": True}),
                               {"Content-Type": "application/json"})
            response = connection.getresponse()
            if response.status != 200:
                return
            pieces, size, first = [], 0, None
            while line := response.readline(MAX_RESULT + 1):
                size += len(line)
                if size > MAX_RESULT:
                    return
                frame = json.loads(line)
                message = frame.get("message", {})
                if frame.get("error") or message.get("tool_calls"):
                    return
                content = message.get("content", "")
                if not isinstance(content, str):
                    return
                if content:
                    if first is None:
                        first = round((time.monotonic() - started) * 1000, 3)
                    pieces.append(content)
                if frame.get("done") is True:
                    if pieces and frame.get("done_reason") in (None, "stop"):
                        frame["message"] = {"role": "assistant", "content": "".join(pieces)}
                        frame["worker_ttft_ms"] = first
                        result.append(frame)
                    return
        except (OSError, ValueError, AttributeError, http.client.HTTPException):
            pass
        finally:
            finished.set()

    job = threading.Thread(target=exchange, daemon=True)
    job.start()
    deadline = started + CHAT_DEADLINE_SECONDS
    try:
        while not finished.wait(0.25):
            if (admission.directory / "stop").exists():
                deadline = min(deadline, time.monotonic() + admission.policy["shutdown_grace_seconds"])
            if time.monotonic() >= deadline or not admission.available() or not client_open():
                return None
        return result[0] if result and not admission.marker() and admission.available() and client_open() else None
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

        def client_open(self):
            try:
                readable, _, _ = select.select([self.connection], [], [], 0)
                return not readable or bool(self.connection.recv(1, socket.MSG_PEEK))
            except OSError:
                return False

        def do_GET(self):
            if not self.authorized() or self.path not in ("/health", "/v1/status"):
                return self.reply(403, {})
            if self.path == "/v1/status":
                return self.reply(200, admission.status(lock.locked()))
            try:
                ready = not lock.locked() and admission.ready()
            except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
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
                result = None
                if admission.ready():
                    result = (inference(request, admission, self.client_open) if run is inference else run(request, admission))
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
