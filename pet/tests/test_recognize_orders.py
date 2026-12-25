import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import recognize

AUDIO = [0.0] * 16000


class SpokenOrder(unittest.TestCase):
    def decide(self, text="Karen, abre Spotify.", margin=1.0, gap=0.5, audio=AUDIO, heard="Karen, ahora es", gpu=True):
        with patch.object(recognize, "on_gpu", gpu), patch.object(recognize, "score_orders", return_value=(text, margin, gap)):
            return recognize.spoken_order(audio, heard)

    def test_accepts_a_clear_addressed_order(self):
        self.assertEqual(self.decide(), "Karen, abre Spotify.")

    def test_keeps_the_free_text_when_in_doubt(self):
        self.assertIsNone(self.decide(margin=0.52))
        self.assertIsNone(self.decide(gap=2.3))  # "Karen, pausa el video"
        self.assertIsNone(self.decide(text="Sube el volumen."))  # Not addressed to Karen
        self.assertIsNone(self.decide(heard=""))
        self.assertIsNone(self.decide(gpu=False))
        self.assertIsNone(self.decide(audio=[0.0] * (recognize.LONGEST_ORDER + 1)))


if __name__ == "__main__":
    unittest.main()
