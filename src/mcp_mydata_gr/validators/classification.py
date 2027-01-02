"""Classification rules, ERP API v2.0.2 section 7.2, errors 305, 306, 308, 313 and 314.

Allowed combinations come from AADE's workbook, bundled as ``classifications.json``. The
workbook lists no VAT classification (``VAT_*``, ``NOT_VAT_295``): those are not checked
against it and are left out of the line sum [Unverified: AADE does not say how they count].
"""

from __future__ import annotations

import json
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any

from mcp_mydata_gr.models.invoice import GRInvoice

_CLASSIFICATIONS = Path(__file__).resolve().parents[1] / "resources" / "classifications.json"

#: Workbook notes meaning that the category takes no E3 type.
_NO_TYPE_NOTES = ("ενημερώνει E3", "ενημερώνει το E3", "γίνεται χαρακτηρισμός E3")


@lru_cache(maxsize=1)
def load_classifications() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(_CLASSIFICATIONS.read_text(encoding="utf-8"))
    return data


def _is_vat(code: str | None) -> bool:
    return bool(code) and str(code).startswith(("VAT_", "NOT_VAT_"))


def check_classifications(invoice: GRInvoice) -> tuple[list[str], list[str]]:
    """Return ``(errors, warnings)`` for the line classifications of one document."""
    errors: list[str] = []
    warnings: list[str] = []
    kind = invoice.document_type
    table = load_classifications()["document_types"].get(kind)
    if any(line.income_classification for line in invoice.lines) and any(
        line.expenses_classification for line in invoice.lines
    ):
        errors.append("314: give income or expenses classifications, not both.")

    for line in invoice.lines:
        n = line.line_number
        for section, items in (
            ("income", line.income_classification),
            ("expenses", line.expenses_classification),
        ):
            if not items:
                continue
            keys = [(i.classification_type, i.classification_category) for i in items]
            if len(set(keys)) != len(keys):
                errors.append(f"305: line {n}: duplicate {section} classification.")
            summed = [i.amount for i in items if not _is_vat(i.classification_type)]
            if len(summed) != len(items):
                warnings.append(
                    f"Line {n}: VAT_ classifications are not checked and are left out of the "
                    "line sum."
                )
            if summed and sum(summed, Decimal("0")) != line.total_price:
                errors.append(
                    f"306: line {n}: {section} classifications must add up to the net value "
                    f"{line.total_price}."
                )
            if table is None:
                warnings.append(
                    f"The AADE workbook lists no combination for type {kind}: not checked."
                )
                continue
            for item in items:
                category = item.classification_category
                if category is None or _is_vat(item.classification_type):
                    continue
                entry = table.get(section, {}).get(category)
                if entry is None:
                    errors.append(
                        f"308: line {n}: {section} category {category} is not listed for "
                        f"type {kind}."
                    )
                    continue
                code = item.classification_type
                takes_none = any(k in note for note in entry["notes"] for k in _NO_TYPE_NOTES)
                if code and (
                    (entry["types"] and code not in entry["types"])
                    or (not entry["types"] and (takes_none or not entry["notes"]))
                ):
                    errors.append(
                        f"313: line {n}: {code} is not allowed with {category} on type {kind}."
                    )
                if entry["notes"]:
                    warnings.append(
                        f"{category} on type {kind}, condition not evaluated: "
                        + " ".join(entry["notes"])
                    )
    return errors, list(dict.fromkeys(warnings))
