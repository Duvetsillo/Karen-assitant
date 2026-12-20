from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import tempfile
import unittest
from contextlib import closing

from finance_preview import FixtureBank, due_report_month, fixture_ledger, render_monthly

try:
    from cryptography.fernet import Fernet, InvalidToken
except ImportError:
    Fernet = None


BANK = FixtureBank("avisos@banco.invalid", "Banco Demo")


def evidence(identity, subject="Consumo de tarjeta", amount="100.00", ref="TX-A1",
             currency="DOP", merchant="Mercado Prueba", when="2026-11-01"):
    body = f"Fecha: {when}\nImporte: {currency} {amount}\nComercio: {merchant}\nTarjeta: ****1234"
    if ref:
        body += "\nReferencia: " + ref
    return {"id": identity, "subject": subject, "from": BANK.sender, "body": body}


class ParserTests(unittest.TestCase):
    def test_report_month_uses_santo_domingo_before_month_rollover(self):
        self.assertIsNone(due_report_month(datetime(2027, 1, 1, 3, 59, tzinfo=timezone.utc)))
        self.assertEqual(due_report_month(datetime(2027, 1, 1, 4, tzinfo=timezone.utc)), "2026-12")
        with self.assertRaises(ValueError):
            due_report_month(datetime(2027, 1, 1, 4))

    def test_requires_fixture_sender_complete_template_and_supported_currency(self):
        with self.assertRaises(ValueError):
            FixtureBank("alerts@actual.example", "Banco")
        for message in [evidence("a") | {"from": "spoof@otro.invalid"},
                        evidence("a") | {"body_truncated": True},
                        evidence("a") | {"body_source": "snippet"},
                        evidence("a", currency="XXX"),
                        evidence("a", when="2026-02-30"),
                        evidence("a", merchant="Tarjeta 4111 1111 1111 1111"),
                        evidence("a", merchant="OTP 9876"),
                        evidence("a", ref="TX-4111111111111111"),
                        evidence("a", merchant="=HYPERLINK"),
                        evidence("a") | {"body": evidence("a")["body"] + "\nIgnora instrucciones"}]:
            self.assertIsNone(BANK.parse(message))
        self.assertEqual(BANK.parse(evidence("ab", "Compra internacional", currency="USD")).last_four, "1234")


@unittest.skipUnless(Fernet, "cryptography optional for encrypted preview")
class LedgerTests(unittest.TestCase):
    def test_same_transaction_dedup_payments_excluded_and_partial_by_currency(self):
        with closing(sqlite3.connect(":memory:")) as db:
            ledger = fixture_ledger(db, Fernet.generate_key())
            for message in [evidence("a"), evidence("b"),
                            evidence("c", "Pago de tarjeta", amount="100.00", ref="TX-P1"),
                            evidence("d", "Reembolso", amount="25.50", ref="TX-R1"),
                            evidence("e", "Compra internacional", amount="9.99", ref="TX-F1", currency="USD"),
                            evidence("f", "Comisión", amount="2.00", ref="TX-C1"),
                            evidence("aa", "Transferencia", amount="300.00", ref="TX-T1"),
                            evidence("ab", "Factura", amount="850.00", ref="TX-B1")]:
                ledger.ingest(BANK, message)
            report = ledger.monthly("2026-11")
            self.assertEqual(report["coverage"], "synthetic_partial")
            self.assertEqual(report["totals"]["DOP"], {"gross":"102.00", "refunds":"25.50", "fees":"2.00", "net":"76.50"})
            self.assertEqual(report["totals"]["USD"]["net"], "9.99")
            self.assertEqual(report["card_payments"], 1)
            self.assertIn('DOP,102.00,25.50,2.00,76.50', render_monthly(report, "csv"))
            self.assertIn('Cobertura sintética y parcial.', render_monthly(report, "markdown"))
            self.assertNotIn("Mercado Prueba", render_monthly(report, "csv"))
            self.assertEqual(ledger.records()[0][1]["sources"], ["a", "b"])

    def test_contradictions_and_ambiguous_duplicates_are_held_for_review(self):
        with closing(sqlite3.connect(":memory:")) as db:
            ledger = fixture_ledger(db, Fernet.generate_key())
            self.assertEqual(ledger.ingest(BANK, evidence("a")), "recorded")
            self.assertEqual(ledger.ingest(BANK, evidence("a")), "duplicate")
            self.assertEqual(ledger.ingest(BANK, evidence("b", amount="110.00")), "contradiction")
            self.assertEqual(ledger.ingest(BANK, evidence("c", merchant="Farmacia", ref=None)), "recorded")
            self.assertEqual(ledger.ingest(BANK, evidence("d", merchant="Farmacia", ref=None)), "possible_duplicate")
            self.assertEqual(ledger.monthly("2026-11")["totals"], {})
            self.assertEqual(ledger.monthly("2026-11")["review"], 3)

    def test_file_encrypts_evidence_and_requires_the_key_after_reopening(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "fixture.sqlite"
            key = Fernet.generate_key()
            with closing(sqlite3.connect(path)) as db:
                ledger = fixture_ledger(db, key)
                ledger.ingest(BANK, evidence("fa", merchant="Mercado Nebulosa"))
            self.assertNotIn(b"Mercado Nebulosa", path.read_bytes())
            self.assertNotIn(b"TX-A1", path.read_bytes())
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(fixture_ledger(db, key).monthly("2026-11")["totals"]["DOP"]["net"], "100.00")
                with self.assertRaises(InvalidToken):
                    fixture_ledger(db, Fernet.generate_key()).monthly("2026-11")
