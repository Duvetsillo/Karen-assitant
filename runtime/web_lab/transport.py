"""Transporte efímero con plazo absoluto impuesto por el proceso padre."""
from contextlib import closing
import http.client
import ipaddress
import json
import socket
import ssl
import subprocess
import sys
from html.parser import HTMLParser
from urllib.parse import urlencode, urljoin, urlsplit

ENGINES = "duckduckgo,bing,wikipedia,google"
MAX_BODY = 512 * 1024


def public_ip(value):
    address = ipaddress.ip_address(value)
    if (not address.is_global or address.is_multicast or address.is_reserved
            or address.is_loopback or address.is_link_local or address.is_unspecified
            or "%" in value or value == "168.63.129.16"):
        return False
    if address.version == 6:
        return (address in ipaddress.ip_network("2000::/3")
                and not address.sixtofour and not address.teredo
                and not address.ipv4_mapped)
    return True


def parse_url(url):
    if (not isinstance(url, str) or len(url) > 2048 or "\\" in url
            or any(ord(char) <= 32 or ord(char) == 127 for char in url)):
        raise ValueError("URL inválida")
    parts = urlsplit(url)
    host = parts.hostname
    if (not host or not host.isascii() or "%" in host or parts.username is not None
            or parts.scheme not in ("http", "https")
            or parts.port not in (None, 443 if parts.scheme == "https" else 80)
            or host.rstrip(".").endswith(("localhost", ".local", ".internal", ".home.arpa"))):
        raise ValueError("Destino inválido")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if "." not in host or not host.rstrip(".").split(".")[-1].isalpha():
            raise ValueError("Host inválido")
    else:
        if not public_ip(str(address)):
            raise ValueError("Dirección privada")
    return parts


def pinned_connection(parts):
    secure = parts.scheme == "https"
    port = 443 if secure else 80
    records = socket.getaddrinfo(parts.hostname, port, type=socket.SOCK_STREAM)
    if not records or not all(public_ip(row[4][0]) for row in records):
        raise ValueError("DNS bloqueado")
    family, kind, protocol, _, destination = records[0]
    connection = http.client.HTTPConnection(parts.hostname, port, timeout=2)
    # No usar HTTPConnection.connect: resolvería el host por segunda vez.
    sock = socket.socket(family, kind, protocol)
    try:
        sock.settimeout(2)
        sock.connect(destination)
        if secure:
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=parts.hostname)
        connection.sock = sock
        connection.auto_open = False
        return connection
    except Exception:
        sock.close()
        raise


class Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.in_paragraph = False
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav", "header", "footer", "aside", "form", "noscript"):
            self.hidden += 1
        if tag == "p":
            self.in_paragraph = True

    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "header", "footer", "aside", "form", "noscript"):
            self.hidden = max(0, self.hidden - 1)
        if tag == "p":
            self.in_paragraph = False

    def handle_data(self, data):
        if self.in_paragraph and not self.hidden:
            self.parts.append(data)


def fetch(url):
    for hop in range(3):
        parts = parse_url(url)
        with closing(pinned_connection(parts)) as connection:
            target = (parts.path or "/") + ("?" + parts.query if parts.query else "")
            connection.request("GET", target, headers={"Accept": "text/html", "Connection": "close"})
            with connection.getresponse() as response:
                if response.status in (301, 302, 303, 307, 308):
                    location = response.getheader("Location")
                    if not location or hop == 2:
                        raise ValueError("Redirección inválida")
                    url = urljoin(url, location)
                    continue
                if (response.status != 200 or response.headers.get_content_type() != "text/html"
                        or response.getheader("Content-Encoding", "identity") != "identity"):
                    raise ValueError("Página no disponible")
                parser = Paragraphs()
                parser.feed(response.read(MAX_BODY).decode("utf-8", "replace"))
                return " ".join(" ".join(parser.parts).split())[:8000]


def search(query):
    data = urlencode(dict(q=query, format="json", language="es", engines=ENGINES))
    with closing(http.client.HTTPConnection("127.0.0.1", 18888, timeout=5)) as connection:
        connection.request("POST", "/search", data,
                           {"Content-Type": "application/x-www-form-urlencoded"})
        with connection.getresponse() as response:
            if response.status != 200:
                raise ValueError("Buscador no disponible")
            payload = json.loads(response.read(MAX_BODY))
            results = payload["results"]
            return {
                "rows": [{k: row.get(k, "") for k in ("title", "url", "content", "publishedDate")}
                         for row in results[:5]],
                "engines": sorted({name for row in results for name in row.get("engines", [])
                                   if name in ENGINES.split(",")}),
                "errors": [item for item in payload.get("unresponsive_engines", [])
                           if item[0] in ENGINES.split(",")],
            }


def select_indices(prompt):
    """Solo un Ollama de laboratorio en puerto dedicado, sin historial ni herramientas."""
    body = json.dumps({
        "model": "qwen3.5:4b", "prompt": prompt, "raw": True, "stream": False,
        "think": False, "options": {"num_gpu": 0, "num_predict": 32, "temperature": 0},
        "format": {"type": "array", "items": {"type": "integer"}, "maxItems": 3},
    })
    with closing(http.client.HTTPConnection("127.0.0.1", 18989, timeout=30)) as connection:
        connection.request("POST", "/api/generate", body, {"Content-Type": "application/json"})
        with connection.getresponse() as response:
            if response.status != 200:
                raise ValueError("Modelo no disponible")
            payload = json.loads(response.read(16384))
            if payload.get("done") is not True or payload.get("tool_calls"):
                raise ValueError("Respuesta inválida")
            return payload["response"]


def request(operation, value):
    # Incluye DNS, TLS, redirecciones y lecturas lentas. Sin proxies ni cookies.
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-B", __file__], input=json.dumps([operation, value]),
            capture_output=True, text=True, timeout={"search": 6, "fetch": 5, "select": 32}[operation],
            check=True,
        )
        return json.loads(result.stdout)
    except (subprocess.SubprocessError, ValueError, OSError) as error:
        raise OSError("Transporte no disponible") from error


if __name__ == "__main__":
    operation, value = json.load(sys.stdin)
    try:
        json.dump({"search": search, "fetch": fetch, "select": select_indices}[operation](value), sys.stdout)
    except Exception:
        sys.exit(1)
