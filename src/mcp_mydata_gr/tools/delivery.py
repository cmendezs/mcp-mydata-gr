"""Digital delivery note lifecycle. State changes need a second, confirmed call."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from lxml import etree

from mcp_mydata_gr.tools._common import confirmed_post, fetch, invalid, serialize
from mcp_mydata_gr.validators.xsd import xsd_errors

QrUrl = Annotated[str, "qrUrl of the delivery note"]
Token = Annotated[str | None, "Token from the first call. Omit on the first call."]
Packagings = Annotated[
    list[dict[str, Any]] | None,
    "[{packaging_type 1-6, quantity, other_title}]",
]


def _add(parent: Any, tag: str, value: Any = None) -> Any:
    element = etree.SubElement(parent, tag)
    if isinstance(value, bool):
        element.text = "true" if value else "false"
    elif value is not None:
        element.text = str(value)
    return element


def _packagings(parent: Any, tag: str, items: list[dict[str, Any]] | None) -> list[str]:
    for item in items or []:
        unknown = set(item) - {"packaging_type", "quantity", "other_title"}
        if unknown or "packaging_type" not in item or "quantity" not in item:
            return ["Each packaging needs packaging_type and quantity, optionally other_title."]
        node = _add(parent, tag)
        _add(node, "packagingType", item["packaging_type"])
        _add(node, "quantity", item["quantity"])
        if item.get("other_title"):
            _add(node, "otherPackagingTypeTitle", item["other_title"])
    return []


async def _send(
    root: Any,
    schema: str,
    *,
    action: str,
    summary: str,
    method: str,
    token: str | None,
    single_status: bool = False,
) -> dict[str, Any]:
    document = serialize(root)
    errors = xsd_errors(document, schema)
    if errors:
        return invalid(errors)
    return await confirmed_post(
        action=action,
        summary=summary,
        confirmation_token=token,
        method=method,
        body=document,
        single_status=single_status,
    )


async def gr__register_transfer(
    qr_url: QrUrl,
    vehicle_number: str,
    transport_type: Annotated[int, "1 to 7"],
    carrier_vat_number: str,
    transfer_mark: int | None = None,
    time_stamp: Annotated[str | None, "ISO 8601"] = None,
    p_number: str | None = None,
    longitude: float | None = None,
    latitude: float | None = None,
    packagings: Packagings = None,
    confirmation_token: Token = None,
) -> dict[str, Any]:
    """Declare that goods of a delivery note start or continue moving (RegisterTransfer)."""
    if (longitude is None) != (latitude is None):
        return invalid(["longitude and latitude go together."])
    root = etree.Element("Transport")
    if transfer_mark is not None:
        _add(root, "transferMark", transfer_mark)
    _add(root, "qrUrl", qr_url)
    detail = _add(root, "transportDetail")
    _add(detail, "vehicleNumber", vehicle_number)
    _add(detail, "transportType", transport_type)
    if time_stamp:
        _add(detail, "timeStamp", time_stamp)
    _add(detail, "carrierVatNumber", carrier_vat_number)
    if p_number:
        _add(detail, "pNumber", p_number)
    if longitude is not None:
        location = _add(detail, "location")
        _add(location, "longitude", longitude)
        _add(location, "latitude", latitude)
    errors = _packagings(detail, "packingsDeclaration", packagings)
    if errors:
        return invalid(errors)
    return await _send(
        root,
        "register_transfer",
        action="gr__register_transfer",
        summary=f"Register a transfer with vehicle {vehicle_number} for {qr_url}",
        method="RegisterTransfer",
        token=confirmation_token,
    )


async def gr__confirm_delivery_outcome(
    qr_url: QrUrl,
    outcome: Literal["FULL", "PARTIAL", "NONE"],
    delivered_without_recipient: bool | None = None,
    delivered_packaging: Packagings = None,
    confirmation_token: Token = None,
) -> dict[str, Any]:
    """Report the outcome of a delivery (ConfirmDeliveryOutcome).

    PARTIAL is for the carrier only and needs delivered_packaging (error 814).
    """
    if outcome == "PARTIAL" and not delivered_packaging:
        return invalid(["814: PARTIAL needs delivered_packaging."])
    root = etree.Element("ConfirmDeliveryOutcomeRequest")
    _add(root, "qrUrl", qr_url)
    _add(root, "outcome", outcome)
    if delivered_without_recipient is not None:
        _add(root, "deliveredWithoutRecipient", delivered_without_recipient)
    errors = _packagings(root, "deliveredPackaging", delivered_packaging)
    if errors:
        return invalid(errors)
    return await _send(
        root,
        "confirm_outcome",
        action="gr__confirm_delivery_outcome",
        summary=f"Report delivery outcome {outcome} for {qr_url}",
        method="ConfirmDeliveryOutcome",
        token=confirmation_token,
    )


async def gr__reject_delivery_note(
    qr_url: str | None = None,
    invoice_mark: int | None = None,
    rejection_reason: str | None = None,
    confirmation_token: Token = None,
) -> dict[str, Any]:
    """Reject a delivery note, identified by qr_url or invoice_mark (RejectDeliveryNote)."""
    if (qr_url is None) == (invoice_mark is None):
        return invalid(["Give exactly one of qr_url or invoice_mark."])
    root = etree.Element("RejectDeliveryNoteRequest")
    if qr_url is not None:
        _add(root, "qrUrl", qr_url)
    else:
        _add(root, "invoiceMark", invoice_mark)
    if rejection_reason:
        _add(root, "rejectionReason", rejection_reason)
    return await _send(
        root,
        "reject",
        action="gr__reject_delivery_note",
        summary=f"Reject the delivery note {qr_url or invoice_mark}",
        method="RejectDeliveryNote",
        token=confirmation_token,
    )


async def gr__get_delivery_note_status(
    mark: int | None = None,
    qr_url: str | None = None,
    issuer_vat_number: Annotated[str | None, "Only together with mark"] = None,
) -> dict[str, Any]:
    """Status and history of a delivery note (GetDeliveryNoteStatus)."""
    if (mark is None) == (qr_url is None):
        return invalid(["Give exactly one of mark or qr_url."])
    if issuer_vat_number and mark is None:
        return invalid(["issuer_vat_number is only allowed with mark."])
    return await fetch(
        "GetDeliveryNoteStatus",
        {"mark": mark, "qrUrl": qr_url, "issuerVatNumber": issuer_vat_number},
    )


async def gr__generate_group_qr(
    qr_urls: Annotated[list[str], "At least two delivery note qrUrls"],
    confirmation_token: Token = None,
) -> dict[str, Any]:
    """Create one QR code covering several delivery notes (GenerateGroupQRCode)."""
    if len(qr_urls) < 2:
        return invalid(["At least two qrUrls are needed."])
    root = etree.Element("GenerateGroupQRCodeRequest")
    wrapper = _add(root, "qrUrls")
    for url in qr_urls:
        _add(wrapper, "qrUrl", url)
    return await _send(
        root,
        "group_qr",
        action="gr__generate_group_qr",
        summary=f"Create a group QR code for {len(qr_urls)} delivery notes",
        method="GenerateGroupQRCode",
        token=confirmation_token,
        single_status=True,
    )


async def gr__get_group_qr_details(group_id: str) -> dict[str, Any]:
    """List the delivery notes of a group QR code (RequestGroupQRDetails)."""
    if not group_id:
        return invalid(["group_id is required."])
    return await fetch("RequestGroupQRDetails", {"groupId": group_id})


async def gr__confirm_delivery_return(
    qr_url: QrUrl,
    confirmation_token: Token = None,
) -> dict[str, Any]:
    """Confirm that returned goods of a delivery note came back (ConfirmDeliveryReturn)."""
    root = etree.Element("ConfirmDeliveryReturnRequest")
    _add(root, "qrUrl", qr_url)
    return await _send(
        root,
        "confirm_return",
        action="gr__confirm_delivery_return",
        summary=f"Confirm the return for {qr_url}",
        method="ConfirmDeliveryReturn",
        token=confirmation_token,
    )
