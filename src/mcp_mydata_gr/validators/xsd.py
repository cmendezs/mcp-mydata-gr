"""XSD validation against the bundled AADE schemas, through core's ``XSDValidator``."""

from __future__ import annotations

from functools import cache
from pathlib import Path

from mcp_einvoicing_core.schematron import XSDValidator

XSD_DIR = Path(__file__).resolve().parents[1] / "resources" / "xsd"

SCHEMAS: dict[str, str] = {
    "erp": "InvoicesDoc-v2.0.2.xsd",
    "provider": "InvoicesDoc-v2.0.2_aade_detailed.xsd",
    "income": "incomeClassification-v2.0.2.xsd",
    "expenses": "expensesClassification-v2.0.2.xsd",
    "payments": "paymentMethods-v2.0.2.xsd",
    "register_transfer": "RegisterTransfer-v2.0.2.xsd",
    "confirm_outcome": "ConfirmDeliveryOutcome-v2.0.2.xsd",
    "reject": "RejectDeliveryNote-v2.0.2.xsd",
    "group_qr": "GenerateGroupQRCode-v2.0.2.xsd",
    "confirm_return": "ConfirmDeliveryReturn-v2.0.2.xsd",
}


@cache
def _validator(name: str) -> XSDValidator:
    return XSDValidator(XSD_DIR / SCHEMAS[name])


def xsd_errors(document: bytes, schema: str) -> list[str]:
    """Return XSD errors of *document* against the named bundled schema."""
    result = _validator(schema).validate(document, profile=schema)
    return [f"XSD {e.location}: {e.text}" for e in result.errors]
