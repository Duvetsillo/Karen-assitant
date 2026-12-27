import importlib.util
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
import uuid

source = Path(__file__).parents[1] / "integrations/openclaw-residents/broker.py"
spec = importlib.util.spec_from_file_location("resident_wa_broker", source)
broker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(broker)

class ResidentRelayTest(unittest.TestCase):
    def test_compute_mode_persists_closed_set_without_dispatch(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'compute-mode.json'
            for mode in ('gpu', 'cpu', 'auto'):
                self.assertEqual(broker.set_compute_mode(mode, path), {'ok': True, 'mode': mode})
                self.assertEqual(json.loads(path.read_text(encoding='utf-8')), {'mode': mode})
            with self.assertRaises(ValueError):
                broker.set_compute_mode('force', path)

    def test_schema_denies_other_agent_and_fields(self):
        for request in ([], {"agent":"karen","text":"ok"}, {"agent":"aqua","text":" "},
                        {"agent":"rebecca","text":"x"*1201}, {"agent":"aqua","text":"ok","history":[]}):
            with self.assertRaises(ValueError):
                broker.validate(request)
        self.assertEqual(broker.validate({"agent":"aqua","text":" algo "}), ("aqua", "algo"))

    def test_guardian_requires_complete_stream_and_fixed_destination(self):
        reply = io.BytesIO(b'{"type":"text","text":"ok"}\n{"type":"done"}\n')
        reply.status = 200
        connection = Mock()
        connection.getresponse.return_value = reply
        connect = Mock(return_value=connection)
        job, answer = broker.dispatch("private", "rebecca", "tema", connect=connect)
        self.assertEqual(str(uuid.UUID(job)), job)
        self.assertEqual(answer, "ok")
        connect.assert_called_once_with("127.0.0.1", 8781, timeout=120)
        method, route, payload, _headers = connection.request.call_args.args
        self.assertEqual((method, route), ("POST", "/dispatch"))
        self.assertEqual(json.loads(payload), {"id":job,"agent":"rebecca","text":"tema","history":[]})
        reply = io.BytesIO(b'{"type":"text","text":"partial"}\n{"type":"error"}\n')
        reply.status = 200
        connection.getresponse.return_value = reply
        with self.assertRaises(ValueError):
            broker.dispatch("private", "aqua", "tema", connect=connect)
