from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).parents[1] / 'python'))
from spoken_text import spoken_text


class SpokenText(unittest.TestCase):
    def test_no_symbol_is_left_to_be_named(self):
        for written, said in (
            ('Mañana tendrás más música, ¿está bien?',) * 2,
            ('**Claro**: abro `Spotify`… o «Discord»', 'Claro: abro espótifai. o díscord'),
            ('### Hoy\n- 💻 Proyecto ~ 2 horas', 'Hoy Proyecto 2 horas'),
            ('A las 5:25 p. m. y a las 14:00', 'A las 5 y 25 de la tarde y a las 14 en punto'),
            ('El PET usa la GPU, el PDF y el USB', 'El pet usa la GPU, el PDF y el USB'),
            ('MUY IMPORTANTE', 'muy importante'),
            ('Son las 9 p.m.', 'Son las 9 de la noche'),
            ('Listo - ya está', 'Listo, ya está'),
            ('Cuesta 20 % menos', 'Cuesta 20% menos'),
        ):
            with self.subTest(written):
                self.assertEqual(spoken_text(written).replace(' %', '%'), said)

    def test_only_symbols_is_silence(self):
        self.assertEqual(spoken_text('👍 **'), '')


if __name__ == '__main__':
    unittest.main()
