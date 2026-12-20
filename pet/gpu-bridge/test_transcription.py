import base64
import unittest
from unittest.mock import patch

from transcription import JobConflict, TranscriptionJobs


class TranscriptionJobTest(unittest.TestCase):
    def test_replay_and_conflict_without_reexecution(self):
        now = [50]
        jobs = TranscriptionJobs("python", "recognize.py", ".", clock=lambda: now[0])
        key = "a" * 32
        payload = {"id": key, "pcm16": base64.b64encode(b"\x00" * 3200).decode()}
        with patch.object(jobs, "recognize", return_value="Texto sintético") as run:
            self.assertEqual(jobs.run(payload, lambda: True), {"id": key, "text": "Texto sintético"})
            jobs.run(payload, lambda: True)
            with self.assertRaises(JobConflict):
                jobs.run(payload | {"pcm16": base64.b64encode(b"\x01" * 3200).decode()}, lambda: True)
            run.assert_called_once()
            now[0] += 121
            jobs.run(payload, lambda: True)
            self.assertEqual(run.call_count, 2)

    def test_interrupted_job_can_retry_and_bad_audio_never_runs(self):
        jobs = TranscriptionJobs("python", "recognize.py", ".")
        payload = {"id": "b" * 32, "pcm16": base64.b64encode(b"\x00" * 3200).decode()}
        with patch.object(jobs, "recognize", side_effect=[None, ""]) as run:
            self.assertIsNone(jobs.run(payload, lambda: False))
            self.assertIsNone(jobs.run(payload, lambda: True))
            self.assertEqual(jobs.run(payload, lambda: True)["text"], "")
            with self.assertRaises(ValueError):
                jobs.run(payload | {"pcm16": "bad"}, lambda: True)
            self.assertEqual(run.call_count, 2)
