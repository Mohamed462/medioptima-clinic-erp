"""Persistent clinic billing and invoice workflows."""

from __future__ import annotations

import sqlite3
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from database.db import DB_PATH, get_db_connection


def money_to_cents(value: Any) -> int:
    try:
        amount = Decimal(str(value if value not in (None, "") else "0"))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Invalid money amount.") from exc
    if not amount.is_finite() or amount < 0:
        raise ValueError("Money amounts must be finite and non-negative.")
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _invoice_details(conn: sqlite3.Connection, invoice_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        """SELECT i.*, p.first_name || ' ' || p.last_name AS patient_name,
                  d.name AS doctor_name, a.appointment_date, a.appointment_time
           FROM invoices i
           JOIN patients p ON p.id=i.patient_id
           JOIN doctors d ON d.id=i.doctor_id
           LEFT JOIN appointments a ON a.id=i.appointment_id
           WHERE i.id=?""",
        (invoice_id,),
    ).fetchone()
    if not row:
        return None
    result = dict(row)
    result["items"] = [dict(item) for item in conn.execute(
        "SELECT id, description, quantity, unit_price_cents, line_total_cents FROM invoice_items WHERE invoice_id=? ORDER BY id",
        (invoice_id,),
    ).fetchall()]
    result["payments"] = [dict(payment) for payment in conn.execute(
        "SELECT id, amount_cents, method, reference, paid_at FROM invoice_payments WHERE invoice_id=? ORDER BY paid_at DESC, id DESC",
        (invoice_id,),
    ).fetchall()]
    return result


def list_invoices(*, db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    with get_db_connection(db_path) as conn:
        rows = conn.execute(
            """SELECT i.id, i.invoice_number, i.patient_id, i.doctor_id, i.appointment_id,
                      i.status, i.subtotal_cents, i.discount_cents, i.tax_cents,
                      i.total_cents, i.paid_cents, i.currency, i.issue_date, i.due_date,
                      i.created_at, p.first_name || ' ' || p.last_name AS patient_name,
                      d.name AS doctor_name, a.appointment_date, a.appointment_time
               FROM invoices i JOIN patients p ON p.id=i.patient_id
               JOIN doctors d ON d.id=i.doctor_id
               LEFT JOIN appointments a ON a.id=i.appointment_id
               ORDER BY i.created_at DESC, i.id DESC"""
        ).fetchall()
        return [dict(row) for row in rows]


def get_invoice(invoice_id: int, *, db_path: Path = DB_PATH) -> dict[str, Any] | None:
    with get_db_connection(db_path) as conn:
        return _invoice_details(conn, invoice_id)


def create_invoice(
    *, patient_id: int, doctor_id: int, appointment_id: int | None,
    items: list[dict[str, Any]], discount: Any = 0, tax_rate: Any = 0,
    issue_date: str | None = None, due_date: str | None = None,
    currency: str = "USD", notes: str = "", created_by: int | None = None,
    db_path: Path = DB_PATH,
) -> dict[str, Any]:
    if not items or len(items) > 30:
        raise ValueError("An invoice needs between 1 and 30 line items.")
    clean_items: list[tuple[str, int, int, int]] = []
    for item in items:
        description = str(item.get("description") or "").strip()
        quantity = int(item.get("quantity") or 0)
        if not description or len(description) > 180 or not 1 <= quantity <= 100:
            raise ValueError("Each invoice line needs a description and quantity from 1 to 100.")
        unit_cents = money_to_cents(item.get("unit_price"))
        clean_items.append((description, quantity, unit_cents, unit_cents * quantity))

    subtotal = sum(line[3] for line in clean_items)
    discount_cents = money_to_cents(discount)
    if discount_cents > subtotal:
        raise ValueError("Discount cannot exceed the invoice subtotal.")
    try:
        rate = Decimal(str(tax_rate or 0))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("Invalid tax rate.") from exc
    if not rate.is_finite() or rate < 0 or rate > 25:
        raise ValueError("Tax rate must be between 0 and 25 percent.")
    tax_cents = int((Decimal(subtotal - discount_cents) * rate / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    total = subtotal - discount_cents + tax_cents
    invoice_day = issue_date or date.today().isoformat()
    try:
        date.fromisoformat(invoice_day)
        if due_date:
            date.fromisoformat(due_date)
    except ValueError as exc:
        raise ValueError("Invoice dates must use YYYY-MM-DD.") from exc
    currency = str(currency or "USD").upper()
    if len(currency) != 3 or not currency.isalpha():
        raise ValueError("Currency must be a three-letter code.")

    with get_db_connection(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.execute(
            """INSERT INTO invoices (patient_id, doctor_id, appointment_id, status,
               subtotal_cents, discount_cents, tax_cents, total_cents, currency,
               issue_date, due_date, notes, created_by)
               VALUES (?, ?, ?, 'issued', ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (patient_id, doctor_id, appointment_id, subtotal, discount_cents,
             tax_cents, total, currency, invoice_day, due_date or None,
             str(notes or "").strip()[:1000], created_by),
        )
        invoice_id = int(cursor.lastrowid)
        number = f"MO-{invoice_day.replace('-', '')}-{invoice_id:05d}"
        conn.execute("UPDATE invoices SET invoice_number=? WHERE id=?", (number, invoice_id))
        conn.executemany(
            "INSERT INTO invoice_items (invoice_id, description, quantity, unit_price_cents, line_total_cents) VALUES (?, ?, ?, ?, ?)",
            [(invoice_id, *line) for line in clean_items],
        )
        result = _invoice_details(conn, invoice_id)
    assert result is not None
    return result


def add_payment(
    invoice_id: int, *, amount: Any, method: str, reference: str = "",
    created_by: int | None = None, db_path: Path = DB_PATH,
) -> dict[str, Any] | None:
    amount_cents = money_to_cents(amount)
    allowed_methods = {"cash", "card", "transfer", "insurance"}
    if amount_cents <= 0 or method not in allowed_methods:
        raise ValueError("Payment needs a positive amount and a supported method.")
    with get_db_connection(db_path) as conn:
        # Lock before checking the balance so concurrent payment requests cannot over-collect.
        conn.execute("BEGIN IMMEDIATE")
        invoice = conn.execute("SELECT * FROM invoices WHERE id=?", (invoice_id,)).fetchone()
        if not invoice:
            return None
        if invoice["status"] == "void":
            raise ValueError("Voided invoices cannot accept payments.")
        remaining = int(invoice["total_cents"]) - int(invoice["paid_cents"])
        if amount_cents > remaining:
            raise ValueError("Payment exceeds the remaining balance.")
        paid = int(invoice["paid_cents"]) + amount_cents
        status = "paid" if paid == int(invoice["total_cents"]) else "partially_paid"
        conn.execute(
            "INSERT INTO invoice_payments (invoice_id, amount_cents, method, reference, created_by) VALUES (?, ?, ?, ?, ?)",
            (invoice_id, amount_cents, method, str(reference or "").strip()[:120], created_by),
        )
        conn.execute(
            "UPDATE invoices SET paid_cents=?, status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (paid, status, invoice_id),
        )
        return _invoice_details(conn, invoice_id)


def void_invoice(invoice_id: int, *, db_path: Path = DB_PATH) -> dict[str, Any] | None:
    with get_db_connection(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        invoice = conn.execute("SELECT * FROM invoices WHERE id=?", (invoice_id,)).fetchone()
        if not invoice:
            return None
        if invoice["paid_cents"] > 0:
            raise ValueError("An invoice with recorded payments cannot be voided; reverse the payment first.")
        conn.execute(
            "UPDATE invoices SET status='void', updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (invoice_id,),
        )
        return _invoice_details(conn, invoice_id)
