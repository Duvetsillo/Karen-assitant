from datetime import datetime, timedelta, timezone
import os
import unittest
from unittest.mock import Mock, patch

from web_lab import router
from web_lab.calibrate import CASES, calibrate, measure
from web_lab.policy import public_query
from web_lab.route import Budget

NOW = datetime.fromisoformat("2026-12-19T13:00:00-04:00")
ROW = dict(path="manual.md", modified="2026-12-01T00:00:00Z", body="Conexión al telescopio orbital")


class Routing(unittest.TestCase):
    def setUp(self):
        self.calendar = Mock(return_value="Sin eventos")
        self.agent = Mock(return_value="Hola")
        self.index = Mock(last_refresh=1, last_error=None)
        self.index.search.return_value = []
        self.transport = Mock(return_value=dict(rows=[], errors=[], engines=[]))

    def turn(self, message, **options):
        return router.dispatch(message, now=NOW, calendar=self.calendar, index=self.index,
                               agent=self.agent, transport=self.transport, enabled=True,
                               web_enabled=True, budget=options.pop("budget", object()), **options)

    def test_dates(self):
        for label, day, length in [
            ("hoy", 19, 1), ("mañana", 20, 1), ("pasado mañana", 21, 1),
            ("el lunes", 21, 1), ("el 21", 21, 1), ("la próxima semana", 21, 7),
            ("este fin de semana", 19, 2), ("esta semana", 14, 7),
        ]:
            with self.subTest(label=label):
                result = self.turn(f"¿Qué tengo {label}?")
                self.assertEqual(result.origin, "agenda")
                start, end = self.calendar.call_args.args
                self.assertEqual((start.day, start.hour, str(start.tzinfo)), (day, 0, router.ZONE))
                self.assertEqual(end-start, timedelta(days=length))
        self.index.search.assert_not_called()
        self.agent.assert_not_called()
        self.transport.assert_not_called()

    def test_year_and_timezone(self):
        start, _ = router.decide("agenda el 2", NOW).window
        self.assertEqual(start.date().isoformat(), "2027-01-02")
        start, _ = router.decide("agenda hoy", datetime(2026, 12, 20, 3, tzinfo=timezone.utc)).window
        self.assertEqual(start.day, 19)

    def test_ambiguous(self):
        for phrase in ("el lunes o martes", "algún día", "el 32", "", "el 21 de otro mes"):
            self.assertIn("qué día", self.turn("Qué tengo " + phrase).text)
        self.agent.assert_not_called()
        self.calendar.assert_not_called()

    def test_calendar_failure(self):
        self.calendar.side_effect = OSError("detalle privado")
        result = self.turn("mi agenda mañana")
        self.assertIn("No pude leer el calendario", result.text)
        self.assertNotIn("privado", result.text)
        self.agent.assert_not_called()

    def test_real_formatter(self):
        for label in ("el lunes", "este fin de semana", "la próxima semana"):
            window = router.decide("agenda " + label, NOW).window
            calendar = Mock()
            calendar.list_events.return_value = [dict(title="Ensayo", start=window[0].isoformat())]
            with patch.dict("sys.modules", {"icloud_calendar": calendar}):
                text = router.read_agenda({}, *window)
            self.assertIn("Ensayo", text)
            calendar.list_events.assert_called_once_with(*window, credentials={})

    def test_personal(self):
        for message in ("¿Dónde vive mi madre?", "¿Qué decidimos sobre NASA?",
                        "¿Cuánto pagué?", "¿Qué dicen mis notas?", "¿Dónde estuve ayer?",
                        "¿Qué hablamos de Python?", "busca mi correo", "¿Cuál es mi dirección?"):
            result = self.turn(message)
            self.assertIn("No lo encontré en tus notas", result.text, message)
        self.transport.assert_not_called()
        self.agent.assert_not_called()

    def test_no_secrets(self):
        for value in ("a@b.com", "+1 809 555 1234", "12345678", "sk-demo-token",
                      "https://example.org/?q=secreto", "foo?sig=abc", "10.1.2.3",
                      "Ana García", "ABCDEF1234567890abcdef123456", "a\u200bb", "!g"):
            self.assertIsNone(public_query("busca " + value), value)
            self.turn("busca " + value)
        self.transport.assert_not_called()
        self.assertEqual(public_query("busca fotosíntesis marina"), "fotosíntesis marina")

    def test_memory_first(self):
        self.index.search.return_value = [ROW]
        result = self.turn("¿Qué es telescopio orbital?")
        self.assertEqual(result.origin, "memoria")
        self.assertIn("manual.md", result.text)
        self.assertIn("2026-12-01", result.text)
        self.transport.assert_not_called()

    def test_below_threshold(self):
        self.index.search.return_value = [dict(ROW, body="telescopio y asunto privado")]
        audit = Mock()
        result = self.turn("¿Qué es telescopio orbital?", audit=audit)
        self.assertEqual(result.origin, "web")
        self.assertEqual(result.sent_query, "Qué es telescopio orbital")
        audit.assert_called_once_with(result.sent_query)
        self.transport.assert_called_once_with("search", result.sent_query)
        self.assertNotIn("privado", result.text)

    def test_memory_error_is_not_a_miss(self):
        self.index.search.side_effect = OSError()
        self.assertIn("No pude consultar", self.turn("¿Qué es Python?").text)
        self.transport.assert_not_called()

    def test_search_down(self):
        self.transport.side_effect = TimeoutError()
        self.assertIn("No pude buscar", self.turn("¿Qué es Python?").text)
        self.assertEqual(self.transport.call_count, 2)
        self.agent.assert_not_called()

    def test_general(self):
        for message in ("hola", "redacta un poema", "crea una cita hoy", "traduce mis notas"):
            result = self.turn(message)
            self.assertEqual(result.origin, "agente")
            self.assertIn(router.ZONE, result.text)
        self.index.search.assert_not_called()
        self.transport.assert_not_called()
        self.agent.side_effect = RuntimeError()
        self.assertIn("No pude", self.turn("hola").text)

    def test_disabled(self):
        self.assertIsNone(router.dispatch("agenda hoy", now=NOW, calendar=self.calendar,
                                          index=self.index, agent=self.agent))
        self.calendar.assert_not_called()

    def test_calibration(self):
        rows = list(measure())
        self.assertEqual(calibrate(rows[:len(CASES)]), (len(CASES), router.THRESHOLD))
        for query, expected, score, top in rows[len(CASES):]:
            self.assertEqual(top if score >= router.THRESHOLD else None, expected, query)

    @unittest.skipUnless(os.environ.get("KAREN_VOCAB"), "Tokenizador opcional")
    def test_current_source(self):
        row = dict(title="Mercado", content="Datos de cotización de los metales. " * 7,
                   url="https://example.org/oro", publishedDate="2026-12-19")
        self.transport.return_value["rows"] = [row]
        budget = Budget(os.environ["KAREN_VOCAB"])
        selector = Mock(return_value="[0]")
        result = self.turn("precio del oro hoy", budget=budget, select=selector)
        self.assertIn("example.org, publicación 2026-12-19", result.text)
        row["publishedDate"] = "2020-01-01"
        self.assertIn("No pude verificar", self.turn("precio del oro hoy", budget=budget,
                                                     select=selector).text)
        selector.assert_called_once()
