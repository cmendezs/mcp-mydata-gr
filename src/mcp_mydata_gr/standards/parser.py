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


class UnreadableAnswer(ValueError):
    """The answer is well-formed XML but not an AADE answer."""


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
    if _local(root).lower() == "html":
        raise UnreadableAnswer("The answer is an HTML page, not an AADE answer")
    converted = _convert(root)
    return {_local(root): converted}


def _succeeded(responses: list[Any]) -> bool:
    return all(isinstance(r, dict) and r.get("statusCode") == "Success" for r in responses)


def parse_read(body: bytes) -> dict[str, Any]:
    """Parse a read answer. A ``ResponseDoc`` with another status than Success is a failure."""
    document = parse_document(body)
    content = document.get("ResponseDoc")
    responses = content.get("response", []) if isinstance(content, dict) else []
    failed = any(
        isinstance(r, dict) and r.get("statusCode") not in (None, "Success") for r in responses
    )
    return {"success": not failed, **document}


def parse_response(body: bytes) -> dict[str, Any]:
    """Parse a ``ResponseDoc``. AADE reports business errors with HTTP 200.

    Returns:
        ``{"success": bool, "responses": [...]}``. ``success`` is True only when every
        ``statusCode`` is ``Success``.

    Raises:
        UnreadableAnswer: If there is no response, or one without ``statusCode``.
    """
    root = safe_fromstring(body)
    nodes = [e for e in root.iter() if isinstance(e.tag, str) and _local(e) == "response"]
    responses = [_convert(node) for node in nodes]
    if not responses or not all(isinstance(r, dict) and r.get("statusCode") for r in responses):
        raise UnreadableAnswer("The answer carries no statusCode")
    return {"success": _succeeded(responses), "responses": responses}


def parse_status(body: bytes) -> dict[str, Any]:
    """Parse the group QR code answer, which carries one top-level ``statusCode``.

    A ``ResponseDoc`` is read as such.

    Raises:
        UnreadableAnswer: If there is no ``statusCode``.
    """
    document = parse_document(body)
    if "ResponseDoc" in document:
        return parse_response(body)
    (content,) = document.values()
    status = content.get("statusCode") if isinstance(content, dict) else None
    if not status:
        raise UnreadableAnswer("The answer carries no statusCode")
    return {"success": status == "Success", **document}
