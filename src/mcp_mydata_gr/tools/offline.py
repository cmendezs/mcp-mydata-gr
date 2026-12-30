"""Tools that make no network call."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal

from lxml import etree
from mcp_einvoicing_core.base_server import BaseScopeInfo
from mcp_einvoicing_core.models import DocumentValidationResult
from mcp_einvoicing_core.qr import generate_qr_png_base64
from mcp_einvoicing_core.xml_utils import safe_fromstring
from pydantic import ValidationError

from mcp_mydata_gr.models.invoice import DOCUMENT_TYPES
from mcp_mydata_gr.standards.builder import Profile, totals
from mcp_mydata_gr.standards.channel import determine_issuing_channel
from mcp_mydata_gr.tools._common import build_checked, invalid, load_invoice, model_errors
from mcp_mydata_gr.validators.xsd import xsd_errors

_CLASSIFICATIONS = Path(__file__).resolve().parents[1] / "resources" / "classifications.json"

InvoiceData = Annotated[
    dict[str, Any],
    "GRInvoice as JSON: document_type, number (aa), series, date (YYYY-MM-DD), currency, "
    "seller and buyer {name, tax_id {country_code, identifier}, branch}, lines [{line_number, "
    "total_price (net), vat_category 1-10, vat_amount, description, item_code}], "
    "payment_methods [{type 1-8, amount}].",
]
ProfileName = Annotated[
    Literal["provider", "erp"],
    "'provider' for a licensed provider, 'erp' for the AADE ERP API",
]


class GRScopeInfo(BaseScopeInfo):
    issuing_channel_note: str
    api_calls: str


def gr__get_supported_scope() -> dict[str, Any]:
    """Describe what this server covers for Greek myDATA, and what it does not."""
    return GRScopeInfo(
        schema_version="2.0.2",
        phase="Regime from 1 February 2027",
        supported_document_types=list(DOCUMENT_TYPES),
        out_of_scope=[
            "Transmission to a licensed e-invoicing provider",
            "AADE myDataProvider API",
            "Public sector EN 16931 / Peppol output",
            "AADE timologio application",
            "Transition rules of decision A.1197/2026",
        ],
        issuing_channel_note=(
            "Domestic B2B, non-EU non-retail and public sector invoices are authentic only when "
            "issued through a licensed provider or timologio. This server builds the file and "
            "checks what the provider returns. It does not issue them."
        ),
        api_calls="Untested against AADE: no sandbox round trip has been run.",
    ).model_dump()


def gr__determine_issuing_channel(
    document_type: Annotated[str, "myDATA document type, for example '1.1'"],
    counterpart_country: Annotated[str | None, "ISO country code of the counterpart"] = None,
    counterpart_is_public_sector: Annotated[bool, "General Government body"] = False,
) -> dict[str, Any]:
    """Say which channel may issue a document: erp_allowed, provider_only or undetermined."""
    return determine_issuing_channel(
        document_type, counterpart_country, counterpart_is_public_sector
    ).model_dump(mode="json")


def gr__build_invoice(invoice: InvoiceData, profile: ProfileName) -> dict[str, Any]:
    """Build and validate the InvoicesDoc XML of one document. Nothing is sent."""
    try:
        model = load_invoice(invoice)
    except ValidationError as exc:
        return invalid(model_errors(exc))
    document, errors = build_checked(model, Profile(profile))
    if document is None or errors:
        return invalid(errors)
    buyer = model.buyer
    channel = determine_issuing_channel(
        model.document_type,
        buyer.country if buyer else None,
        buyer.is_public_sector if buyer else False,
    )
    return {
        "success": True,
        "profile": profile,
        "xml": document.decode("utf-8"),
        "totals": {k: f"{v:.2f}" for k, v in totals(model).items()},
        "channel": channel.model_dump(mode="json"),
    }


def gr__validate_invoice(
    profile: ProfileName,
    invoice: Annotated[dict[str, Any] | None, "GRInvoice as JSON"] = None,
    xml: Annotated[str | None, "An InvoicesDoc XML, checked against the XSD only"] = None,
) -> dict[str, Any]:
    """Validate a structured invoice (XSD and business rules) or an XML file (XSD only)."""
    if (invoice is None) == (xml is None):
        return invalid(["Give exactly one of 'invoice' or 'xml'."])
    warnings: list[str] = []
    if xml is not None:
        errors = xsd_errors(xml.encode("utf-8"), profile)
        warnings = ["XML input: AADE business rules were not evaluated."]
    else:
        try:
            _, errors = build_checked(load_invoice(invoice or {}), Profile(profile))
        except ValidationError as exc:
            errors = model_errors(exc)
    return DocumentValidationResult(
        valid=not errors, errors=errors, warnings=warnings, metadata={"profile": profile}
    ).model_dump()


@lru_cache(maxsize=1)
def _classifications() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(_CLASSIFICATIONS.read_text(encoding="utf-8"))
    return data


def gr__list_classification_options(
    document_type: Annotated[str, "myDATA document type, for example '1.1'"],
    direction: Annotated[Literal["income", "expenses"] | None, "Omit for both"] = None,
) -> dict[str, Any]:
    """List the classification categories and E3 types AADE lists for a document type."""
    data = _classifications()
    if document_type not in DOCUMENT_TYPES:
        return invalid([f"Unknown document type {document_type!r}."])
    entry = data["document_types"].get(document_type)
    result: dict[str, Any] = {
        "success": True,
        "document_type": document_type,
        "source": data["source"],
    }
    if entry is None:
        result["note"] = "The AADE workbook lists no combination for this type."
        return result
    for name in (direction,) if direction else ("income", "expenses"):
        result[name] = entry.get(name, {})
    result["notes"] = entry.get("notes", [])
    return result


def _local(element: Any) -> str:
    return str(etree.QName(element).localname)


def _find(element: Any, path: str) -> str | None:
    for name in path.split("/"):
        element = next((c for c in element if isinstance(c.tag, str) and _local(c) == name), None)
        if element is None:
            return None
    return (element.text or "").strip()


def _first_invoice(document: str) -> Any:
    root = safe_fromstring(document.encode("utf-8"))
    for element in root.iter():
        if isinstance(element.tag, str) and _local(element) == "invoice":
            return element
    raise ValueError("No invoice element found")


_HEADER_FIELDS = (
    "issuer/vatNumber", "issuer/country", "issuer/branch",
    "counterpart/vatNumber", "counterpart/country",
    "invoiceHeader/series", "invoiceHeader/aa", "invoiceHeader/issueDate",
    "invoiceHeader/invoiceType", "invoiceHeader/currency",
    "invoiceSummary/totalNetValue", "invoiceSummary/totalVatAmount",
    "invoiceSummary/totalWithheldAmount", "invoiceSummary/totalFeesAmount",
    "invoiceSummary/totalStampDutyAmount", "invoiceSummary/totalOtherTaxesAmount",
    "invoiceSummary/totalDeductionsAmount", "invoiceSummary/totalGrossValue",
)  # fmt: skip
_LINE_FIELDS = ("netValue", "vatCategory", "vatAmount", "vatExemptionCategory")


def _lines(invoice: Any) -> dict[str, dict[str, str | None]]:
    return {
        str(_find(row, "lineNumber")): {f: _find(row, f) for f in _LINE_FIELDS}
        for row in invoice
        if isinstance(row.tag, str) and _local(row) == "invoiceDetails"
    }


def _same(left: str | None, right: str | None) -> bool:
    if left == right:
        return True
    try:
        return float(left or "") == float(right or "")
    except ValueError:
        return False


def gr__verify_provider_receipt(
    built_xml: Annotated[str, "The provider-ready XML that was handed to the provider"],
    returned_xml: Annotated[str, "The document the provider or AADE returned, as XML"],
) -> dict[str, Any]:
    """Check that the returned document has a MARK and matches the one that was built.

    Fields are compared one by one. Hashes such as uid are reported, not recomputed.
    """
    try:
        built, returned = _first_invoice(built_xml), _first_invoice(returned_xml)
    except (etree.XMLSyntaxError, ValueError) as exc:
        return invalid([f"XML could not be read: {exc}"])

    differences: list[dict[str, Any]] = [
        {"field": path, "built": _find(built, path), "returned": _find(returned, path)}
        for path in _HEADER_FIELDS
        if not _same(_find(built, path), _find(returned, path))
    ]
    built_lines, returned_lines = _lines(built), _lines(returned)
    for number in sorted(set(built_lines) | set(returned_lines)):
        left, right = built_lines.get(number), returned_lines.get(number)
        if left is None or right is None:
            differences.append({"field": f"line {number}", "built": left, "returned": right})
            continue
        differences += [
            {"field": f"line {number}/{f}", "built": left[f], "returned": right[f]}
            for f in _LINE_FIELDS
            if not _same(left[f], right[f])
        ]

    mark = _find(returned, "mark")
    has_mark = bool(mark and mark.isdigit())
    cancelled = _find(returned, "cancelledByMark")
    return {
        "success": True,
        "verified": has_mark and not differences and not cancelled,
        "mark": mark if has_mark else None,
        "cancelled_by_mark": cancelled,
        "uid": _find(returned, "uid"),
        "authentication_code": _find(returned, "authenticationCode"),
        "qr_url": _find(returned, "qrCodeUrl"),
        "differences": differences,
        "note": "Matching fields does not prove that the returned file came from AADE.",
    }


def gr__render_qr_png(
    qr_url: Annotated[str, "The qrUrl returned by AADE or the provider"],
    size_px: Annotated[int, "Image size in pixels, 100 to 1000"] = 200,
) -> dict[str, Any]:
    """Render a myDATA qrUrl as a base64 PNG."""
    if not qr_url.startswith("https://") or not 100 <= size_px <= 1000:
        return invalid(["qr_url must start with https:// and size_px be 100 to 1000."])
    return {"success": True, "png_base64": generate_qr_png_base64(qr_url, size_px=size_px)}
