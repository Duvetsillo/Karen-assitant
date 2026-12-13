"""Fixed internal reverse proxy. Never receives the Hindsight upstream credential."""
import http.client
from urllib.parse import urlsplit


def handle(handler):
    parsed = urlsplit(handler.path)
    if not (parsed.path.startswith('/browser/v1/') or parsed.path.startswith('/browser/api/') or parsed.path.startswith('/browser/digital/')):
        handler.reply(404, {'error': 'unsupported_browser_route'}); return
    if handler.command not in {'GET', 'POST', 'OPTIONS'}:
        handler.reply(405, {'error': 'method_denied'}); return
    try:
        length = int(handler.headers.get('Content-Length', '0'))
        if not 0 <= length <= 65536 or handler.headers.get('Transfer-Encoding'):
            raise ValueError('Bounded body required')
        body = handler.rfile.read(length) if length else None
        if body is not None and len(body) != length:
            raise ValueError('Incomplete request')
        allowed = {'authorization', 'origin', 'host', 'content-type', 'access-control-request-method',
                   'access-control-request-headers', 'access-control-request-private-network'}
        headers = {key: value for key, value in handler.headers.items() if key.lower() in allowed}
        connection = http.client.HTTPConnection('browser', 8081, timeout=10)
        try:
            connection.request(handler.command, handler.path, body, headers)
            response = connection.getresponse()
            payload = response.read(512 * 1024 + 1)
            if len(payload) > 512 * 1024:
                raise ValueError('Response exceeds budget')
            handler.send_response(response.status)
            response_headers = {'content-type', 'content-security-policy', 'referrer-policy', 'x-content-type-options',
                                'access-control-allow-origin', 'access-control-allow-headers', 'access-control-allow-methods',
                                'access-control-allow-private-network', 'access-control-max-age', 'vary'}
            for key, value in response.getheaders():
                if key.lower() in response_headers:
                    handler.send_header(key, value)
            handler.send_header('Content-Length', str(len(payload)))
            handler.send_header('Cache-Control', 'no-store')
            handler.end_headers(); handler.wfile.write(payload)
        finally:
            connection.close()
    except ValueError:
        handler.reply(400, {'error': 'invalid_browser_request'})
    except OSError:
        handler.reply(503, {'error': 'browser_unavailable'})
