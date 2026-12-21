"""Private, bounded text bridge; Guardian retains inference and STOP authority."""
import http.client
import json
import os
from pathlib import Path
import socket
import socketserver
import struct
import uuid

AGENTS = frozenset(("aqua", "rebecca"))
COMPUTE_MODES = frozenset(("auto", "gpu", "cpu"))
MAX_WIRE = 16000


def set_compute_mode(mode, path=None):
    if not isinstance(mode, str) or mode not in COMPUTE_MODES:
        raise ValueError("Invalid compute mode")
    target = Path(path or os.environ.get(
        "KAREN_COMPUTE_MODE_FILE", "/var/lib/karen/owner-compute-mode/compute-mode.json"))
    if not target.parent.is_dir():
        raise OSError("Compute mode state is unavailable")
    temporary = target.with_name(target.name + ".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o640)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump({"mode": mode}, stream, separators=(",", ":"))
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o640)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return {"ok": True, "mode": mode}


class Handler(socketserver.StreamRequestHandler):
    def setup(self):
        self.request.settimeout(3)
        super().setup()

    def handle(self):
        _, uid, _ = struct.unpack("3i", self.request.getsockopt(
            socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
        if uid != self.server.karen_uid:
            return
        result = {"ok": False}
        try:
            line = self.rfile.readline(MAX_WIRE + 1)
            if not line.endswith(b"\n") or len(line) > MAX_WIRE:
                raise ValueError("Invalid limit")
            request = json.loads(line)
            if isinstance(request, dict) and set(request) == {"project_text"}:
                result = project_turn(self.server.operator_token, request["project_text"])
                self.wfile.write(json.dumps(result, ensure_ascii=False).encode() + b"\n")
                return
            if isinstance(request, dict) and set(request) == {"compute_mode"}:
                result = set_compute_mode(request["compute_mode"])
                self.wfile.write(json.dumps(result).encode() + b"\n")
                return
            agent, prompt = validate(request)
            request_id, answer = dispatch(self.server.token, agent, prompt)
            result = {"ok": True, "id": request_id, "agent": agent, "answer": answer}
        except (OSError, ValueError, TypeError, http.client.HTTPException):
            pass
        self.wfile.write(json.dumps(result, ensure_ascii=False).encode() + b"\n")

def project_turn(token, text):
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 800:
        raise ValueError("Invalid project request")
    connection = http.client.HTTPConnection("127.0.0.1", 8780, timeout=10)
    try:
        connection.request("POST", "/api/personal/turn", json.dumps({"id": str(uuid.uuid4()), "text": text}),
                           {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise OSError("Core denied request")
        data = json.loads(response.read(MAX_WIRE + 1))
        return {"ok": True, "project": data.get("project"), "answer": str(data.get("text", ""))[:1000]}
    finally:
        connection.close()


def validate(request):
    if not isinstance(request, dict) or set(request) != {"agent", "text"}:
        raise ValueError("Closed request schema")
    agent, prompt = request["agent"], request["text"]
    if not isinstance(agent, str) or agent not in AGENTS or not isinstance(prompt, str):
        raise ValueError("Invalid request")
    if not 1 <= len(prompt.strip()) <= 1200:
        raise ValueError("Invalid prompt length")
    return agent, prompt.strip()

def dispatch(token, agent, prompt, connect=http.client.HTTPConnection):
    request_id = str(uuid.uuid4())
    connection = connect("127.0.0.1", 8781, timeout=120)
    try:
        payload = {"id": request_id, "agent": agent, "text": prompt, "history": []}
        connection.request("POST", "/dispatch", json.dumps(payload), {
            "Authorization": "Bearer " + token, "Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise OSError("Guardian unavailable")
        chunks, total = [], 0
        while True:
            line = response.readline(MAX_WIRE + 1)
            total += len(line)
            if not line or len(line) > MAX_WIRE or total > 128000:
                raise ValueError("Incomplete or excessive response")
            frame = json.loads(line)
            if not isinstance(frame, dict):
                raise ValueError("Invalid frame")
            if frame.get("type") == "done":
                answer = "".join(chunks).strip()
                if not answer:
                    raise ValueError("Empty response")
                return request_id, answer[:3500]
            if frame.get("type") != "text" or not isinstance(frame.get("text"), str):
                raise ValueError("Interrupted resident response")
            chunks.append(frame["text"])
    finally:
        connection.close()

def main():
    import pwd
    class BusyServer(socketserver.UnixStreamServer):
        request_queue_size = 1
    token = (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "guardian.token").read_text().strip()
    if len(token) < 32:
        raise ValueError("Credential unavailable")
    path = "/run/karen-resident-relay/relay.sock"
    with BusyServer(path, Handler) as server:
        operator = (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "operator.token").read_text().strip()
        if len(operator) < 32:
            raise ValueError("Operator credential unavailable")
        server.operator_token = operator
        server.token, server.karen_uid = token, pwd.getpwnam("karen").pw_uid
        os.chmod(path, 0o660)
        server.serve_forever()

if __name__ == "__main__":
    main()
