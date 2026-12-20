"""Isolated financial notice preview for synthetic evidence. No Gmail or write tools."""
from collections import defaultdict
from dataclasses import asdict, dataclass
import csv
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO
import json
import re
from uuid import uuid4
from zoneinfo import ZoneInfo

SUBJECTS = {
    "Consumo de tarjeta": "consumo",
    "Compra internacional": "consumo",
    "Pago de tarjeta": "pago_tarjeta",
    "Transferencia": "transferencia",
    "Reembolso": "reembolso",
    "Suscripción": "suscripcion",
    "Comisión": "comision",
    "Interés": "interes",
    "Factura": "factura",
}
NOTICE = re.compile(
    r"Fecha: (?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2})\n"
    r"Importe: (?P<currency>DOP|USD|EUR) (?P<amount>[1-9][0-9]{0,10}\.[0-9]{2}|0\.[0-9]{2})\n"
    r"Comercio: (?P<merchant>[^\r\n]{1,80})"
    r"(?:\nTarjeta: \*\*\*\*(?P<card>[0-9]{4}))?"
    r"(?:\nReferencia: (?P<reference>TX-[A-Z0-9]{1,16}))?"
)
SENSITIVE_TEXT = re.compile(
    r"\d(?:[ -]?\d){4,}|\b(?:cvv|cvc|pin|otp|contrase(?:ña|na))\b", re.IGNORECASE
)
EXPENSES = {"consumo", "suscripcion", "comision", "interes"}


@dataclass(frozen=True)
class Notice:
    source_id: str
    bank: str
    date: str
    currency: str
    amount: str
    merchant: str
    last_four: str | None
    reference: str | None
    kind: str


@dataclass(frozen=True)
class FixtureBank:
    sender: str
    name: str

    def __post_init__(self):
        if (not re.fullmatch(r"[a-z0-9._-]+@[a-z0-9.-]+\.invalid", self.sender)
                or not re.fullmatch(r"[A-Za-z][A-Za-z ]{0,39}", self.name)):
            raise ValueError("Se requiere un banco sintético.")

    def parse(self, message):
        source_id = message.get("id")
        subject = message.get("subject")
        body = message.get("body")
        if (message.get("from") != self.sender or message.get("body_truncated") is True
                or message.get("body_source", "message") != "message"
                or not isinstance(subject, str) or subject not in SUBJECTS
                or not isinstance(source_id, str) or not re.fullmatch("[0-9a-f]{1,64}", source_id)
                or not isinstance(body, str) or len(body) > 500):
            return None
        match = NOTICE.fullmatch(body.strip())
        if not match:
            return None
        fields = match.groupdict()
        merchant = fields["merchant"].strip()
        if (not merchant or not merchant[0].isalpha() or
                any(not (char.isalnum() or char in " .&'()-") for char in merchant) or
                SENSITIVE_TEXT.search(merchant) or
                (fields["reference"] and SENSITIVE_TEXT.search(fields["reference"])) or
                Decimal(fields["amount"]) == 0):
            return None
        try:
            date.fromisoformat(fields["date"])
        except ValueError:
            return None
        return Notice(source_id, self.name, fields["date"], fields["currency"], fields["amount"],
                      merchant, fields["card"], fields["reference"], SUBJECTS[subject])


def _facts(notice):
    return {key: value for key, value in notice.items() if key not in {"source_id", "reference"}}


class PreviewLedger:
    """Small scratch SQLite ledger. Only encrypted records and random IDs reach SQLite."""

    def __init__(self, connection, cipher):
        self.db = connection
        self.cipher = cipher
        self.db.execute("CREATE TABLE IF NOT EXISTS finance_preview (id TEXT PRIMARY KEY, payload BLOB NOT NULL)")

    def records(self):
        return [(key, json.loads(self.cipher.decrypt(data))) for key, data in
                self.db.execute("SELECT id, payload FROM finance_preview")]

    def ingest(self, adapter, message):
        notice = adapter.parse(message)
        if notice is None:
            return "ignored"
        candidate = asdict(notice)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            shortlist = []
            for key, record in self.records():
                first = record["notice"]
                if notice.source_id in record["sources"]:
                    # Message IDs represent immutable provider evidence in this single-mailbox preview.
                    return "duplicate"
                if first["bank"] != notice.bank:
                    continue
                if notice.reference and first["reference"] == notice.reference and first["kind"] == notice.kind:
                    record["sources"].append(notice.source_id)
                    if _facts(first) != _facts(candidate):
                        record["state"] = "contradiction"
                        record["evidence"].append(candidate)
                    self._write(key, record)
                    return record["state"] if record["state"] == "contradiction" else "duplicate"
                if (not notice.reference or not first["reference"]) and _facts(first) == _facts(candidate):
                    shortlist.append((key, record))
            state = "possible_duplicate" if shortlist else "recorded"
            for key, record in shortlist:
                if record["state"] == "recorded":
                    record["state"] = state
                    self._write(key, record)
            self._write(uuid4().hex, {"notice": candidate, "sources": [notice.source_id], "state": state,
                                    "evidence": []})
            return state

    def _write(self, key, record):
        protected = self.cipher.encrypt(json.dumps(record, ensure_ascii=False).encode("utf-8"))
        self.db.execute("INSERT INTO finance_preview VALUES (?,?) ON CONFLICT(id) DO UPDATE "
                        "SET payload=excluded.payload", (key, protected))

    def monthly(self, month):
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", month):
            raise ValueError("Período esperado AAAA-MM.")
        date.fromisoformat(month + "-01")
        totals = defaultdict(lambda: {"gross": Decimal(0), "refunds": Decimal(0),
                                      "fees": Decimal(0), "net": Decimal(0)})
        groups = defaultdict(lambda: defaultdict(Decimal))
        review = payments = 0
        for _, record in self.records():
            notice = record["notice"]
            if record["state"] != "recorded":
                if notice["date"][:7] == month or any(
                    item["date"][:7] == month for item in record["evidence"]
                ):
                    review += 1
                continue
            if notice["date"][:7] != month:
                continue
            kind = notice["kind"]
            if kind == "pago_tarjeta":
                payments += 1
            if kind not in EXPENSES and kind != "reembolso":
                continue
            amount = Decimal(notice["amount"])
            currency = notice["currency"]
            row = totals[currency]
            if kind == "reembolso":
                row["refunds"] += amount
                row["net"] -= amount
            else:
                row["gross"] += amount
                row["net"] += amount
                if kind == "comision":
                    row["fees"] += amount
                for dimension in ("bank", "merchant", "last_four", "kind"):
                    key = (currency, dimension, notice[dimension] or "sin dato")
                    if dimension == "last_four":
                        key = (*key, notice["bank"])
                    groups[key]["gross"] += amount
        return {"month": month, "coverage": "synthetic_partial", "review": review, "card_payments": payments,
                "totals": {code: {key: format(value, ".2f") for key, value in row.items()}
                           for code, row in totals.items()},
                "groups": [{"currency": key[0], "dimension": key[1], "label": key[2],
                            **({"bank": key[3]} if len(key) == 4 else {}),
                            "gross": format(row["gross"], ".2f")} for key, row in groups.items()]}


def fixture_ledger(connection, key):
    from cryptography.fernet import Fernet

    return PreviewLedger(connection, Fernet(key))


def due_report_month(now):
    if now.utcoffset() is None:
        raise ValueError("Se requiere fecha con zona horaria.")
    day = now.astimezone(ZoneInfo("America/Santo_Domingo")).date()
    return (day - timedelta(days=1)).isoformat()[:7] if day.day == 1 else None


def render_monthly(report, output_format):
    """Return only aggregate fixture totals; the caller decides the destination."""
    fields = ("gross", "refunds", "fees", "net")
    rows = [(currency, *(totals[key] for key in fields)) for currency, totals in sorted(report["totals"].items())]
    headings = ("Moneda", "Bruto", "Reembolsos", "Comisiones", "Neto")
    if output_format == "csv":
        output = StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(("Mes", "Cobertura", *headings, "En revisión", "Pagos de tarjeta excluidos"))
        for row in rows or [("", "", "", "", "")]:
            writer.writerow((report["month"], "Sintética, parcial", *row,
                             report["review"], report["card_payments"]))
        return output.getvalue()
    if output_format == "markdown":
        table = ["| " + " | ".join(headings) + " |", "| --- | ---: | ---: | ---: | ---: |"]
        table.extend("| " + " | ".join(row) + " |" for row in rows)
        return "\n".join([f"# {report['month']}", "", "Cobertura sintética y parcial.", "",
                          f"En revisión: {report['review']}. Pagos de tarjeta excluidos: {report['card_payments']}.",
                          "", *(table if rows else ["Sin importes contabilizados."]), ""])
    raise ValueError("Formato de vista previa no disponible.")
