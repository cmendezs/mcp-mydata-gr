"""State changes on the AADE ERP API. Each needs a second, confirmed call."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from lxml import etree
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from mcp_mydata_gr.models.invoice import (
    ExpensesClassification,
    GRPaymentMethod,
    IncomeClassification,
)
from mcp_mydata_gr.standards.builder import (
    Profile,
    amount,
    expenses_fields,
    income_fields,
    payment_details,
)
from mcp_mydata_gr.standards.channel import Channel, determine_issuing_channel
from mcp_mydata_gr.standards.namespaces import EXPENSES_NS, INCOME_NS, PAYMENT_NS
from mcp_mydata_gr.tools._common import (
    build_checked,
    confirmed_post,
    invalid,
    load_invoice,
    model_errors,
    serialize,
)
from mcp_mydata_gr.validators.rules import business_warnings
from mcp_mydata_gr.validators.xsd import xsd_errors

Token = Annotated[str | None, "Token from the first call. Omit on the first call."]
Mark = Annotated[int, "AADE MARK of the document"]
EntityVat = Annotated[str | None, "VAT number of the represented entity, if not the caller"]


class _IncomeLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    line_number: int = Field(..., ge=1)
    classifications: list[IncomeClassification] = Field(..., min_length=1)


class _ExpensesLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    line_number: int = Field(..., ge=1)
    classifications: list[ExpensesClassification] = Field(..., min_length=1)


async def gr__submit_document(
    invoice: Annotated[dict[str, Any], "GRInvoice as JSON"],
    confirmation_token: Token = None,
) -> dict[str, Any]:
    """Send one document to AADE (SendInvoices).

    Refused without any network call unless the channel rules say erp_allowed. A document
    identical to an earlier one cancels the earlier one at AADE. Values the ERP channel does
    not accept are left out of the XML and named in ``warnings``.
    """
    try:
        model = load_invoice(invoice)
    except ValidationError as exc:
        return invalid(model_errors(exc))
    buyer = model.buyer
    decision = determine_issuing_channel(
        model.document_type,
        buyer.country if buyer else None,
        buyer.is_public_sector if buyer else False,
    )
    if decision.channel is not Channel.ERP_ALLOWED:
        return {
            "success": False,
            "error": decision.channel.value,
            "channel": decision.model_dump(mode="json"),
            "advice": "Build the file with the provider profile and issue it through a provider.",
        }
    document, errors = build_checked(model, Profile.ERP)
    if document is None or errors:
        return invalid(errors)
    result = await confirmed_post(
        action="gr__submit_document",
        summary=(
            f"Send document type {model.document_type}, series {model.series}, "
            f"number {model.number} dated {model.date} to AADE"
        ),
        confirmation_token=confirmation_token,
        method="SendInvoices",
        body=document,
    )
    return {**result, "warnings": business_warnings(model, Profile.ERP)}


async def gr__cancel_document(
    mark: Mark,
    entity_vat_number: EntityVat = None,
    confirmation_token: Token = None,
) -> dict[str, Any]:
    """Cancel a document sent through the ERP channel (CancelInvoice).

    A document issued through a licensed provider cannot be cancelled this way: AADE answers
    with error 249. Issue a credit note through the provider.
    """
    params = {"mark": str(mark)}
    if entity_vat_number:
        params["entityVatNumber"] = entity_vat_number
    return await confirmed_post(
        action="gr__cancel_document",
        summary=f"Cancel the document with MARK {mark}",
        confirmation_token=confirmation_token,
        method="CancelInvoice",
        params=params,
    )


def _classification_doc(
    *,
    ns: str,
    prefix: str,
    invoice_mark: int,
    entity_vat_number: str | None,
    transaction_mode: int | None,
    lines: list[_IncomeLine] | list[_ExpensesLine] | None,
) -> bytes:
    """Build ``IncomeClassificationsDoc`` or ``ExpensesClassificationsDoc``."""
    title = prefix.capitalize()

    def add(parent: Any, tag: str, value: Any = None) -> Any:
        element = etree.SubElement(parent, f"{{{ns}}}{tag}")
        if value is not None:
            element.text = str(value)
        return element

    root = etree.Element(
        f"{{{ns}}}{title}ClassificationsDoc", nsmap={"icls" if ns == INCOME_NS else "ecls": ns}
    )
    entry = add(root, f"{prefix}InvoiceClassification")
    add(entry, "invoiceMark", invoice_mark)
    if entity_vat_number:
        add(entry, "entityVatNumber", entity_vat_number)
    if transaction_mode is not None:
        add(entry, "transactionMode", transaction_mode)
    for line in lines or []:
        details = add(entry, f"invoices{title}ClassificationDetails")
        add(details, "lineNumber", line.line_number)
        for item in line.classifications:
            data = add(details, f"{prefix}ClassificationDetailData")
            if isinstance(item, IncomeClassification):
                income_fields(data, item)
            else:
                expenses_fields(data, item)
    return serialize(root)


async def _submit_classification(
    *,
    kind: Literal["income", "expenses"],
    line_model: type[_IncomeLine] | type[_ExpensesLine],
    invoice_mark: int,
    lines: list[dict[str, Any]] | None,
    transaction_mode: int | None,
    entity_vat_number: str | None,
    post_per_invoice: bool,
    confirmation_token: str | None,
) -> dict[str, Any]:
    if (lines is None) == (transaction_mode is None):
        return invalid(
            ["Give exactly one of 'lines' or 'transaction_mode' (1 reject, 2 deviation)."]
        )
    if transaction_mode not in (None, 1, 2):
        return invalid(["transaction_mode is 1 (reject) or 2 (deviation)."])
    try:
        parsed: Any = None
        if lines is not None:
            parsed = [line_model.model_validate(line) for line in lines]
            if not parsed:
                return invalid(["'lines' is empty."])
        document = _classification_doc(
            ns=INCOME_NS if kind == "income" else EXPENSES_NS,
            prefix=kind,
            invoice_mark=invoice_mark,
            entity_vat_number=entity_vat_number,
            transaction_mode=transaction_mode,
            lines=parsed,
        )
    except ValidationError as exc:
        return invalid(model_errors(exc))
    except ValueError as exc:
        return invalid([str(exc)])
    errors = xsd_errors(document, kind)
    if errors:
        return invalid(errors)
    return await confirmed_post(
        action=f"gr__submit_{kind}_classification",
        summary=f"Send the {kind} classification of the document with MARK {invoice_mark}",
        confirmation_token=confirmation_token,
        method=f"Send{kind.capitalize()}Classification",
        body=document,
        params={"postPerInvoice": "true"} if post_per_invoice else None,
    )


async def gr__submit_income_classification(
    invoice_mark: Mark,
    lines: Annotated[
        list[dict[str, Any]] | None,
        "[{line_number, classifications: "
        "[{classification_category, classification_type, amount}]}]",
    ] = None,
    transaction_mode: Annotated[int | None, "1 reject, 2 deviation, instead of lines"] = None,
    entity_vat_number: EntityVat = None,
    confirmation_token: Token = None,
) -> dict[str, Any]:
    """Classify the income of a document already at AADE (SendIncomeClassification)."""
    return await _submit_classification(
        kind="income",
        line_model=_IncomeLine,
        invoice_mark=invoice_mark,
        lines=lines,
        transaction_mode=transaction_mode,
        entity_vat_number=entity_vat_number,
        post_per_invoice=False,
        confirmation_token=confirmation_token,
    )


async def gr__submit_expenses_classification(
    invoice_mark: Mark,
    lines: Annotated[
        list[dict[str, Any]] | None,
        "[{line_number, classifications: [{classification_category, classification_type, amount, "
        "vat_amount, vat_category}]}]",
    ] = None,
    transaction_mode: Annotated[int | None, "1 reject, 2 deviation, instead of lines"] = None,
    entity_vat_number: EntityVat = None,
    post_per_invoice: Annotated[bool, "Classify per invoice (postPerInvoice)"] = False,
    confirmation_token: Token = None,
) -> dict[str, Any]:
    """Classify the expenses of a received document (SendExpensesClassification)."""
    return await _submit_classification(
        kind="expenses",
        line_model=_ExpensesLine,
        invoice_mark=invoice_mark,
        lines=lines,
        transaction_mode=transaction_mode,
        entity_vat_number=entity_vat_number,
        post_per_invoice=post_per_invoice,
        confirmation_token=confirmation_token,
    )


async def gr__submit_payment_methods(
    invoice_mark: Mark,
    payments: Annotated[
        list[dict[str, Any]],
        "[{type 1-8, amount, transaction_id, ecr_signing_author, ecr_session_number}]",
    ],
    entity_vat_number: EntityVat = None,
    confirmation_token: Token = None,
) -> dict[str, Any]:
    """Send the payment methods of a document (SendPaymentsMethod).

    At least one POS payment (type 7) is required (error 402).
    """
    try:
        methods = [GRPaymentMethod.model_validate(p) for p in payments]
    except ValidationError as exc:
        return invalid(model_errors(exc))
    if not any(m.type == 7 for m in methods):
        return invalid(["402: at least one POS payment (type 7) is required."])

    root = etree.Element(f"{{{PAYMENT_NS}}}PaymentMethodsDoc", nsmap={None: PAYMENT_NS})  # type: ignore[dict-item]
    entry = etree.SubElement(root, f"{{{PAYMENT_NS}}}paymentMethods")
    etree.SubElement(entry, f"{{{PAYMENT_NS}}}invoiceMark").text = str(invoice_mark)
    if entity_vat_number:
        etree.SubElement(entry, f"{{{PAYMENT_NS}}}entityVatNumber").text = entity_vat_number
    try:
        for method in methods:
            payment_details(entry, method, ns=PAYMENT_NS)
        total = amount(sum((m.amount for m in methods), start=methods[0].amount * 0))
    except ValueError as exc:
        return invalid([str(exc)])
    document = serialize(root)
    errors = xsd_errors(document, "payments")
    if errors:
        return invalid(errors)
    return await confirmed_post(
        action="gr__submit_payment_methods",
        summary=f"Send payment methods totalling {total} for the document with MARK {invoice_mark}",
        confirmation_token=confirmation_token,
        method="SendPaymentsMethod",
        body=document,
    )
