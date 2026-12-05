import json
import unittest
from server_latency import summarize


class LatencyTests(unittest.TestCase):
    def test_stage_correlation_and_no_content_export(self):
        lines = ['2026-12-05T01:17:42.541-04:00 [whatsapp] Inbound message PRIVATE BODY',
                 '2026-12-05T01:18:00.000-04:00 [agent/embedded] embedded run tool start toolCallId=one arguments=SECRET',
                 '2026-12-05T01:18:00.250-04:00 [agent/embedded] embedded run tool end toolCallId=one output=SECRET',
                 '2026-12-05T01:26:02.203-04:00 [whatsapp] Sent message SECRET']
        result = summarize(lines,[json.dumps({'total_ms':300110,'prompt':'SECRET','model':'qwen3.5:9b'})])
        self.assertAlmostEqual(result['single_inbound_to_last_send_seconds'],499.662)
        self.assertEqual(result['tool_execution_ms'],250)
        self.assertNotIn('SECRET',json.dumps(result))
        self.assertNotIn('PRIVATE',json.dumps(result))
        self.assertIsNone(summarize(lines+lines,[])['single_inbound_to_last_send_seconds'])


if __name__ == '__main__':
    unittest.main()
