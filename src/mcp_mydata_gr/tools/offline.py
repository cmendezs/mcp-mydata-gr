"""Tools that make no network call."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Annotated, Any, Literal

from lxml import etree
from mcp_einvoicing_core.base_server import BaseScopeInfo
from mcp_einvoicing_core.models import DocumentValidationResult
from mcp_einvoicing_core.qr import generate_qr_png_base64
from mcp_einvoicing_core.xml_utils import mark_untrusted, safe_fromstring
from pydantic import ValidationError

from mcp_mydata_gr.models.invoice import DOCUMENT_TYPES
from mcp_mydata_gr.standards.builder import Profile, totals
from mcp_mydata_gr.standards.channel import determine_issuing_channel
from mcp_mydata_gr.tools._common import build_checked, invalid, load_invoice, model_errors
from mcp_mydata_gr.validators.classification import load_classifications
from mcp_mydata_gr.validators.rules import business_warnings
from mcp_mydata_gr.validators.xsd import xsd_errors

#: Types that are refused because their mandatory elements are not supported yet.
_UNSUPPORTED_TYPES = ("8.6", "10.1", "10.2")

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
        supported_document_types=[t for t in DOCUMENT_TYPES if t not in _UNSUPPORTED_TYPES],
        out_of_scope=[
            "Transmission to a licensed e-invoicing provider",
            "AADE myDataProvider API",
            "Public sector EN 16931 / Peppol output",
            "AADE timologio application",
            "Transition rules of decision A.1197/2026",
            "Types 8.6, 10.1 and 10.2, fuel invoices and measurement unit 7",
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
    """Build and validate the InvoicesDoc XML of one document. Nothing is sent.

    Read ``warnings``: the ERP profile leaves out values that AADE does not accept.
    """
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
        "warnings": business_warnings(model, Profile(profile)),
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
            model = load_invoice(invoice or {})
            _, errors = build_checked(model, Profile(profile))
            warnings = business_warnings(model, Profile(profile))
        except ValidationError as exc:
            errors = model_errors(exc)
    return DocumentValidationResult(
        valid=not errors, errors=errors, warnings=warnings, metadata={"profile": profile}
    ).model_dump()


def gr__list_classification_options(
    document_type: Annotated[str, "myDATA document type, for example '1.1'"],
    direction: Annotated[Literal["income", "expenses"] | None, "Omit for both"] = None,
) -> dict[str, Any]:
    """List the classification categories and E3 types AADE lists for a document type."""
    data = load_classifications()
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


def _single_invoice(document: str) -> Any:
    root = safe_fromstring(document.encode("utf-8"))
    found = [e for e in root.iter() if isinstance(e.tag, str) and _local(e) == "invoice"]
    if len(found) != 1:
        raise ValueError(f"Expected one invoice element, found {len(found)}")
    return found[0]


def _values(element: Any, prefix: str = "") -> dict[str, str]:
    """Every leaf of an invoice as ``{path: text}``. Lines are keyed by line number."""
    values: dict[str, str] = {}
    seen: dict[str, int] = {}
    for child in element:
        if not isinstance(child.tag, str):
            continue
        name = _local(child)
        if name == "invoiceDetails":
            number = next((c.text for c in child if _local(c) == "lineNumber"), None)
            name = f"line {(number or '').strip()}"
            if name in seen:
                raise ValueError("The same line number appears twice")
        seen[name] = seen.get(name, 0) + 1
        path = prefix + (name if seen[name] == 1 else f"{name}[{seen[name]}]")
        if any(isinstance(c.tag, str) for c in child):
            values.update(_values(child, f"{path}/"))
        else:
            values[path] = (child.text or "").strip()
    return values


#: Elements whose value is a decimal. Everything else is compared as text.
_DECIMAL_ELEMENTS = frozenset(
    {
        "amount", "deductionsAmount", "exchangeRate", "feesAmount", "netValue",
        "otherTaxesAmount", "quantity", "stampDutyAmount", "taxAmount", "tipAmount",
        "totalDeductionsAmount", "totalFeesAmount", "totalGrossValue", "totalNetValue",
        "totalOtherTaxesAmount", "totalStampDutyAmount", "totalVatAmount",
        "totalWithheldAmount", "underlyingValue", "vatAmount", "withheldAmount",
    }
)  # fmt: skip

#: Invoice elements that AADE or the provider adds (AadeBookInvoiceType).
_ADDED_ELEMENTS = frozenset(
    {
        "uid", "mark", "cancelledByMark", "authenticationCode", "transmissionFailure",
        "qrCodeUrl", "downloadingInvoiceUrl", "invoiceDeliveryStatus", "deliveryLifecycle",
    }
)  # fmt: skip


def _added(path: str, built: dict[str, str]) -> str | None:
    """The name under which an element found only in the returned file is ignored."""
    parts = [part.split("[")[0] for part in path.split("/")]
    if parts[0] in _ADDED_ELEMENTS:
        return parts[0]
    if "ProvidersSignature" in parts:
        return "ProvidersSignature"
    if parts[-1] == "id":
        return "id"
    for name in ("incomeClassification", "expensesClassification"):
        # Classifications can be added after issue. Compared only if the file had them.
        if name in parts and not any(name in key for key in built):
            return name
    return None


def _same(path: str, left: str, right: str) -> bool:
    if left == right:
        return True
    if path.split("/")[-1].split("[")[0] not in _DECIMAL_ELEMENTS:
        return False
    try:
        return Decimal(left) == Decimal(right)
    except InvalidOperation:
        return False


def gr__verify_provider_receipt(
    built_xml: Annotated[str, "The provider-ready XML that was handed to the provider"],
    returned_xml: Annotated[str, "The document the provider or AADE returned, as XML"],
) -> dict[str, Any]:
    """Check that the returned document has a MARK and matches the one that was built.

    Every element is compared: amounts as decimals, the rest as text. Elements that AADE or
    the provider adds are listed in ``ignored``. Each file must hold one invoice. Hashes
    such as uid are reported, not recomputed.
    """
    try:
        returned_invoice = _single_invoice(returned_xml)
        built = _values(_single_invoice(built_xml))
        returned = _values(returned_invoice)
    except (etree.XMLSyntaxError, ValueError) as exc:
        return invalid([f"XML could not be read: {exc}"])

    differences: list[dict[str, Any]] = []
    ignored: set[str] = set()
    for path in [*built, *(p for p in returned if p not in built)]:
        left, right = built.get(path), returned.get(path)
        if left is None and (name := _added(path, built)):
            ignored.add(name)
        elif left is None or right is None or not _same(path, left, right):
            marked = mark_untrusted(right) if right else right
            differences.append({"field": path, "built": left, "returned": marked})

    mark = returned.get("mark")
    has_mark = bool(mark and mark.isdigit())
    cancelled = returned.get("cancelledByMark")
    return {
        "success": True,
        "verified": has_mark and not differences and not cancelled,
        "mark": mark if has_mark else None,
        "cancelled_by_mark": cancelled,
        "uid": returned.get("uid"),
        "authentication_code": returned.get("authenticationCode"),
        "qr_url": returned.get("qrCodeUrl"),
        "differences": differences,
        "ignored": sorted(ignored),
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
