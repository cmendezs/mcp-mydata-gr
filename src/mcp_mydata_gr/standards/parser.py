"""Parse AADE responses. Matching is by local name, so namespaces do not matter."""

from __future__ import annotations

from typing import Any

from lxml import etree
from mcp_einvoicing_core.xml_utils import mark_untrusted, safe_fromstring

#: Free-text elements that carry content written by a third party.
UNTRUSTED_TAGS = frozenset(
    {
        "name", "itemDescr", "lineComments", "street", "city", "message", "rejectionReason",
        "reason", "otherMovePurposeTitle", "otherMovePurposeLineTitle",
        "otherMeasurementUnitTitle", "otherPackagingTypeTitle", "paymentMethodInfo",
        "otherReceivingNotePurposeTitle", "series",
    }
)  # fmt: skip

#: Elements returned as lists even when they occur once.
_LIST_TAGS = frozenset(
    {
        "invoice", "cancelledInvoice", "invoiceDetails", "response", "error",
        "incomeClassification", "expensesClassification", "paymentMethodDetails", "taxes",
        "bookInfo", "VatInfo", "E3Info", "qrUrl",
    }
)  # fmt: skip


def _local(element: Any) -> str:
    return str(etree.QName(element).localname)


def _convert(element: Any) -> Any:
    children = [child for child in element if isinstance(child.tag, str)]
    if not children:
        text = (element.text or "").strip()
        return mark_untrusted(text) if text and _local(element) in UNTRUSTED_TAGS else text
    result: dict[str, Any] = {}
    for child in children:
        key = _local(child)
        value = _convert(child)
        if key in result:
            if not isinstance(result[key], list):
                result[key] = [result[key]]
            result[key].append(value)
        elif key in _LIST_TAGS:
            result[key] = [value]
        else:
            result[key] = value
    return result


def parse_document(body: bytes) -> dict[str, Any]:
    """Turn an AADE XML answer into nested dicts, with free text marked untrusted."""
    root = safe_fromstring(body)
    converted = _convert(root)
    return {_local(root): converted}


def parse_response(body: bytes) -> dict[str, Any]:
    """Parse a ``ResponseDoc``. AADE reports business errors with HTTP 200.

    Returns:
        ``{"success": bool, "responses": [...]}``. ``success`` is True only when there is
        at least one response and every ``statusCode`` is ``Success``.
    """
    root = safe_fromstring(body)
    nodes = [e for e in root.iter() if isinstance(e.tag, str) and _local(e) == "response"]
    responses = [_convert(node) for node in nodes]
    success = bool(responses) and all(
        isinstance(r, dict) and r.get("statusCode") == "Success" for r in responses
    )
    return {"success": success, "responses": responses}


def parse_status(body: bytes) -> dict[str, Any]:
    """Parse an answer that carries a single top-level ``statusCode`` (group QR code)."""
    document = parse_document(body)
    (content,) = document.values()
    status = content.get("statusCode") if isinstance(content, dict) else None
    return {"success": status in (None, "Success"), **document}
