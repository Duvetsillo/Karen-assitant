"""Read-only Home Lab snapshot for Home Assistant, run on Datacenter."""
import argparse
import json
import os
import re
import socket
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path


def command(*args, timeout=25):
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=True)
    return result.stdout


def pve(path):
    return json.loads(command("pvesh", "get", path, "--output-format", "json"))


def percent(used, total):
    return round(100 * used / total, 1) if total else None


def node(name):
    raw = pve(f"/nodes/{name}/status")
    resources = pve("/cluster/resources")
    summary = next((item for item in resources if item.get("id") == f"node/{name}"), {})
    memory = raw.get("memory", {})
    root = raw.get("rootfs", {})
    return {
        "name": name,
        "cpu": round(100 * summary.get("cpu", raw.get("cpu", 0)), 1),
        "memory": percent(memory.get("used", 0), memory.get("total", 0)),
        "memory_used_gb": round(memory.get("used", 0) / 1024**3, 1),
        "memory_total_gb": round(memory.get("total", 0) / 1024**3, 1),
        "root": percent(root.get("used", 0), root.get("total", 0)),
        "uptime_hours": round(raw.get("uptime", 0) / 3600, 1),
    }


def workloads():
    result = []
    resources = json.loads(command("pvesh", "get", "/cluster/resources", "--type", "vm", "--output-format", "json"))
    for item in resources:
        result.append({
            "name": item.get("name") or str(item.get("vmid")),
            "vmid": item.get("vmid"),
            "node": item.get("node"),
            "type": item.get("type"),
            "status": item.get("status"),
            "cpu": round(100 * item.get("cpu", 0), 1),
            "memory": percent(item.get("mem", 0), item.get("maxmem", 0)),
            "memory_used_gb": round(item.get("mem", 0) / 1024**3, 1),
        })
    return sorted(result, key=lambda item: (item["node"] or "", item["vmid"] or 0))


def storage():
    result = []
    for name in ("Datacenter", "home"):
        for item in pve(f"/nodes/{name}/storage"):
            if item.get("active") and item.get("total"):
                result.append({
                    "name": item["storage"], "node": name, "kind": "Proxmox",
                    "used": percent(item.get("used", 0), item["total"]),
                    "used_gb": round(item.get("used", 0) / 1024**3, 1),
                    "total_gb": round(item["total"] / 1024**3, 1),
                    "free_gb": round(item.get("avail", 0) / 1024**3, 1),
                })
    for name, path in (("Series", "/mnt/series"), ("Series 2", "/mnt/Series_2"), ("Películas", "/mnt/movies")):
        if not os.path.ismount(path):
            result.append({"name": name, "node": "Datacenter", "kind": "Externo", "mounted": False})
            continue
        stats = os.statvfs(path)
        total = stats.f_blocks * stats.f_frsize
        free = stats.f_bavail * stats.f_frsize
        result.append({
            "name": name, "node": "Datacenter", "kind": "Externo", "mounted": True,
            "used": percent(total - free, total),
            "used_gb": round((total - free) / 1024**3, 1),
            "total_gb": round(total / 1024**3, 1),
            "free_gb": round(free / 1024**3, 1),
        })
    return result


def docker():
    prefix = ("pct", "exec", "101", "--", "docker")
    listed = [json.loads(line) for line in command(*prefix, "ps", "-a", "--format", "{{json .}}").splitlines() if line]
    stats = {item["Name"]: item for line in command(*prefix, "stats", "--all", "--no-stream", "--format", "{{json .}}", timeout=45).splitlines() if line for item in [json.loads(line)]}
    result = []
    for item in listed:
        detail = stats.get(item["Names"], {})
        result.append({
            "name": item["Names"], "status": item.get("State", "unknown"),
            "cpu": detail.get("CPUPerc", "—"),
            "memory": detail.get("MemUsage", "—").split(" / ")[0],
        })
    return sorted(result, key=lambda item: item["name"])


def controller_online():
    try:
        with socket.create_connection(("192.168.100.109", 8444), timeout=3):
            return True
    except OSError:
        return False


def unifi():
    online = controller_online()
    if not online:
        return {"controller_online": False, "devices": [], "clients": [], "client_count": 0}
    raw = command("pct", "exec", "101", "--", "docker", "exec", "homeassistant",
                  "python3", "/config/homelab/unifi_snapshot.py", timeout=28)
    data = json.loads(raw)
    guests = {}
    for node_name in ("Datacenter", "home"):
        for kind, folder in (("LXC", "lxc"), ("VM", "qemu-server")):
            for path in Path(f"/etc/pve/nodes/{node_name}/{folder}").glob("*.conf"):
                config = path.read_text(errors="replace")
                name = next((line.partition(":")[2].strip() for line in config.splitlines()
                             if line.startswith(("hostname:", "name:"))), path.stem)
                for mac in re.findall(r"(?:hwaddr=|virtio=|e1000=|vmxnet3=)([0-9A-Fa-f:]{17})", config):
                    guests[mac.lower()] = f"{name} · {kind} {path.stem}"
    for client in data.get("clients", []):
        if client.get("mac", "").lower() in guests:
            client["name"] = guests[client["mac"].lower()]
    data["clients"].sort(key=lambda item: item["name"].casefold())
    return {"controller_online": True, **data}


def health():
    script = Path("/usr/local/libexec/salud_servidor.py")
    home = subprocess.run(["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "StrictHostKeyChecking=yes", "-o", "HostKeyAlias=home",
                           "-o", "UserKnownHostsFile=/etc/pve/nodes/home/ssh_known_hosts", "-o", "GlobalKnownHostsFile=/dev/null",
                           "root@192.168.100.2", "python3 -"], input=script.read_text(encoding="utf-8"), capture_output=True, text=True, timeout=25)
    return {"Datacenter": json.loads(command("python3", str(script))), "home": json.loads(home.stdout) if home.returncode == 0 else None}


def main_pc():
    """The PC reports itself to Home Assistant; this only tells whether it answers on the wire."""
    subprocess.run(["ping", "-c", "1", "-W", "1", "192.168.100.184"], capture_output=True)
    neighbour = command("ip", "neigh", "show", "192.168.100.184")
    return {"encendida": bool(neighbour) and not any(word in neighbour for word in ("FAILED", "INCOMPLETE"))}


def collect():
    result = {"updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "errors": []}
    sources = (
        ("nodes", lambda: {name: node(name) for name in ("Datacenter", "home")}),
        ("workloads", workloads), ("storage", storage), ("docker", docker),
        ("unifi", unifi), ("salud", health), ("pc", main_pc),
    )
    pool = ThreadPoolExecutor(len(sources))
    jobs = [(key, pool.submit(func)) for key, func in sources]
    for key, job in jobs:
        try:
            result[key] = job.result()
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired, ValueError, KeyError) as error:
            result[key] = {} if key in ("nodes", "unifi", "salud", "pc") else []
            result["errors"].append(f"{key}: {type(error).__name__}")
    result["workload_running"] = sum(item["status"] == "running" for item in result["workloads"])
    result["workload_total"] = len(result["workloads"])
    result["docker_running"] = sum(item["status"] == "running" for item in result["docker"])
    result["docker_total"] = len(result["docker"])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    payload = json.dumps(collect(), ensure_ascii=False, separators=(",", ":"))
    if args.output:
        args.output.write_text(payload + "\n", encoding="utf-8")
    else:
        print(payload)
