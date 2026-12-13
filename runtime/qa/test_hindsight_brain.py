"""Bounded real-data visual contract and read-only MCP. Synthetic data, no models."""
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer
import io
import json
import time
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import uuid

from hindsight_memory.brain import Activity, Backend, graph_view
from hindsight_memory.gateway import Handler
from hindsight_memory.mcp_readonly import dispatch, validate_clients
from qa.test_mindspace import running


class BrainTests(unittest.TestCase):
    def test_graph_is_bounded_and_never_invents_edges_or_sends_full_node_text(self):
        rows = [{'data': {'id': str(n), 'label': 'Visible label', 'text': 'Not sent in graph', 'private': 'not sent'}} for n in range(200)]
        raw = {'nodes': rows, 'edges': [{'data': {'source': str(n), 'target': str(m), 'linkType': 'semantic', 'weight': float('nan')}} for n in range(160) for m in range(n + 1, 160)]}
        value = graph_view(raw)
        self.assertEqual(len(value['nodes']), 160)
        self.assertEqual(len(value['edges']), 600)
        self.assertNotIn('Not sent in graph', json.dumps(value))
        self.assertTrue(all(edge['weight'] == 0 for edge in value['edges']))
        self.assertTrue(all(edge['source'] in {str(n) for n in range(160)} for edge in value['edges']))
        self.assertEqual(graph_view({'nodes': [], 'edges': raw['edges']})['edges'], [])

    def test_graph_cache_and_status_do_not_call_inference_or_recall(self):
        fetch = Mock(side_effect=lambda bank, path: {'total_nodes': 3} if path == 'stats' else {'nodes': [], 'edges': []})
        backend = Backend('operator', Activity(), fetch)
        self.assertEqual(backend.overview('obsidian')['stats']['total_nodes'], 3)
        backend.overview('obsidian')
        self.assertEqual(fetch.call_count, 2)
        backend.status('obsidian')
        self.assertEqual(fetch.call_count, 3)
        self.assertEqual(fetch.call_args.args[1], 'stats')

    def test_search_refuses_llm_query_analysis_and_bounds_results(self):
        fetch = Mock(return_value={'config': {'enable_temporal_retrieval': True}})
        backend = Backend('operator', Activity(), fetch)
        with self.assertRaises(ValueError):
            backend.search('obsidian', 'Search')
        self.assertEqual(fetch.call_count, 1)
        fetch.side_effect = [{'config': {'enable_temporal_retrieval': False}},
            {'results': [{'id': str(uuid.uuid4()), 'text': 'X' * 5000, 'metadata': {'verification': 'source_reported', 'path': 'Note.md'}} for _ in range(20)]}]
        result = backend.search('obsidian', 'Search')
        self.assertEqual(len(result['results']), 8)
        self.assertEqual(len(result['results'][0]['text']), 2400)
        self.assertFalse(result['results'][0]['verified'])
        self.assertEqual(fetch.call_args.args[2]['max_tokens'], 512)
        with self.assertRaises(ValueError):
            backend.search('obsidian', '{"token":"syntheticSensitive123456789"}')

    def test_activity_has_no_ambient_or_graph_events_and_uses_real_cursors(self):
        activity = Activity()
        activity.record('dashboard', 'obsidian', 'brain', 200, 4)
        self.assertEqual(activity.snapshot(0)['events'], [])
        for n in range(100):
            activity.record('karen', 'obsidian', 'recall', 200, n, [str(n)], 'request-' + str(n))
        self.assertEqual(len(activity.events), 64)
        result = activity.snapshot(98)
        self.assertEqual([e['sequence'] for e in result['events']], [99, 100])
        self.assertEqual(result['events'][-1]['request_id'], 'request-99')
        with self.assertRaises(ValueError):
            activity.snapshot(-1)

    def test_http_auth_origin_read_only_and_csp(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        server.keys = {'admin': 'a' * 40}; server.brain_key = 'b' * 40
        server.activity = Activity(); server.brain = Mock(); server.mcp_clients = {}
        with running(server), redirect_stdout(io.StringIO()):
            root = 'http://127.0.0.1:' + str(server.server_port)
            with urlopen(root + '/brain/') as response:
                self.assertIn("default-src 'none'", response.headers['Content-Security-Policy'])
                self.assertNotIn(('b' * 40).encode(), response.read())
            for headers, path, body, code in [({}, '/brain/api/overview', None, 401),
                ({'Authorization': 'Bearer ' + 'a' * 40}, '/brain/api/overview', None, 401),
                ({'Authorization': 'Bearer ' + 'b' * 40, 'Origin': 'https://untrusted.invalid'}, '/brain/api/overview', None, 403),
                ({'Authorization': 'Bearer ' + 'b' * 40}, '/brain/api/delete', b'{}', 404)]:
                with self.assertRaises(HTTPError) as error:
                    urlopen(Request(root + path, data=body, headers=headers), timeout=3)
                self.assertEqual(error.exception.code, code); error.exception.close()
            server.brain.assert_not_called()


class MCPTests(unittest.TestCase):
    def test_initialize_tool_list_scope_and_write_methods_never_invoke_backend(self):
        search = Mock(return_value={'results': []})
        result = dispatch({'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-11-25'}}, {'shared'}, search)
        self.assertEqual(result['result']['protocolVersion'], '2025-11-25')
        listing = dispatch({'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}, {'shared'}, search)
        self.assertEqual(listing['result']['tools'][0]['inputSchema']['properties']['bank']['enum'], ['shared'])
        self.assertTrue(listing['result']['tools'][0]['annotations']['readOnlyHint'])
        for method, params in [('retain', {}), ('tools/call', {'name': 'recall_memory', 'arguments': {'bank': 'obsidian', 'query': 'private'}}),
                               ('tools/call', {'name': 'recall_memory', 'arguments': {'bank': 'shared', 'query': 'hello', 'max_tokens': 99999}})]:
            self.assertIn('error', dispatch({'jsonrpc': '2.0', 'id': 3, 'method': method, 'params': params}, {'shared'}, search))
        search.assert_not_called()
        dispatch({'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call', 'params': {'name': 'recall_memory', 'arguments': {'bank': 'shared', 'query': 'hello'}}}, {'shared'}, search)
        search.assert_called_once_with('shared', 'hello')

    def test_expiring_mcp_http_scope_origin_and_empty_notifications(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        server.keys = {}; server.upstream_key = 's' * 40
        server.activity = Activity(); server.brain = Mock()
        server.mcp_clients = validate_clients({'test': {'token': 'm' * 40, 'banks': ['shared'], 'expires': time.time() + 60}})
        headers = {'Authorization': 'Bearer ' + 'm' * 40, 'Accept': 'application/json, text/event-stream'}
        with running(server), redirect_stdout(io.StringIO()):
            root = 'http://127.0.0.1:' + str(server.server_port) + '/mcp/memory'
            with urlopen(Request(root, data=b'{"jsonrpc":"2.0","method":"notifications/initialized"}', headers=headers)) as response:
                self.assertEqual(response.status, 202); self.assertEqual(response.read(), b'')
            for custom, data, code in [({**headers, 'Origin': 'https://untrusted.invalid'}, b'{}', 403), (headers, None, 405)]:
                with self.assertRaises(HTTPError) as error:
                    urlopen(Request(root, data=data, headers=custom), timeout=3)
                self.assertEqual(error.exception.code, code); error.exception.close()
            server.mcp_clients['test']['expires'] = 0
            with self.assertRaises(HTTPError) as error:
                urlopen(Request(root, data=b'{}', headers=headers), timeout=3)
            self.assertEqual(error.exception.code, 401); error.exception.close()
            server.brain.assert_not_called()


if __name__ == '__main__':
    unittest.main()
