"""Serialise a ``GRInvoice`` to ``InvoicesDoc`` XML, in XSD element order."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Any

from lxml import etree

from mcp_mydata_gr.models.invoice import (
    ExpensesClassification,
    GRAddress,
    GRInvoice,
    GRParty,
    GRPaymentMethod,
    IncomeClassification,
)
from mcp_mydata_gr.standards.namespaces import EXPENSES_NS, INCOME_NS, INVOICE_NS

_CENT = Decimal("0.01")
_ZERO = Decimal("0")


class Profile(StrEnum):
    """``provider``: file for a licensed provider. ``erp``: AADE ERP API."""

    PROVIDER = "provider"
    ERP = "erp"


def amount(value: Decimal) -> str:
    """Format an amount with 2 decimals.

    Raises:
        ValueError: If rounding would change the value.
    """
    rounded = value.quantize(_CENT, rounding=ROUND_HALF_UP)
    if rounded != value:
        raise ValueError(f"Amount {value} has more than 2 decimals")
    return f"{rounded:.2f}"


def _sub(parent: Any, tag: str, value: Any = None, ns: str = INVOICE_NS) -> Any:
    element = etree.SubElement(parent, f"{{{ns}}}{tag}")
    if isinstance(value, bool):
        element.text = "true" if value else "false"
    elif value is not None:
        element.text = str(value)
    return element


def _opt(parent: Any, tag: str, value: Any, ns: str = INVOICE_NS) -> None:
    if value is None or value == "":
        return
    _sub(parent, tag, amount(value) if isinstance(value, Decimal) else value, ns)


def _address(parent: Any, tag: str, address: GRAddress) -> None:
    node = _sub(parent, tag)
    _opt(node, "street", address.street)
    _opt(node, "number", address.number)
    _sub(node, "postalCode", address.postal_code)
    _sub(node, "city", address.city)


#: Delivery note types, where AADE accepts ``itemDescr`` and ``itemCode``.
_DELIVERY_NOTE_TYPES = frozenset({"9.1", "9.2", "9.3"})


def _is_delivery_note(invoice: GRInvoice) -> bool:
    return bool(invoice.is_delivery_note) or invoice.document_type in _DELIVERY_NOTE_TYPES


def _writes_item_code(invoice: GRInvoice, profile: Profile) -> bool:
    return profile is Profile.PROVIDER or _is_delivery_note(invoice)


def _writes_description(invoice: GRInvoice, profile: Profile) -> bool:
    # special_invoice_category 4 is tax free (ERP API v2.0.2, section 5.4).
    return _writes_item_code(invoice, profile) or invoice.special_invoice_category == 4


def _writes_issuer_address(invoice: GRInvoice, profile: Profile) -> bool:
    # ERP API v2.0.2, section 5.1 note 3. The provider specification does not settle it.
    return profile is Profile.PROVIDER or invoice.seller.country != "GR"


def omitted_fields(invoice: GRInvoice, profile: Profile) -> list[str]:
    """Warnings naming the given values that are left out of the XML."""
    warnings: list[str] = []
    for element, writes, attribute in (
        ("itemDescr", _writes_description, "description"),
        ("itemCode", _writes_item_code, "item_code"),
    ):
        numbers = [str(n.line_number) for n in invoice.lines if getattr(n, attribute)]
        if numbers and not writes(invoice, profile):
            warnings.append(
                f"{element} left out (line {', '.join(numbers)}): AADE does not accept it on "
                "this document through the ERP channel."
            )
    if invoice.seller.postal_address and not _writes_issuer_address(invoice, profile):
        warnings.append("issuer address left out: AADE does not accept it for a Greek issuer.")
    return warnings


def _party(parent: Any, tag: str, party: GRParty, *, address: bool = True) -> None:
    node = _sub(parent, tag)
    _sub(node, "vatNumber", party.tax_id.identifier)
    _sub(node, "country", party.country)
    _sub(node, "branch", party.branch)
    if party.country != "GR":
        _opt(node, "name", party.display_name)
    if address and party.postal_address:
        _address(node, "address", party.postal_address)
    _opt(node, "documentIdNo", party.document_id_no)
    _opt(node, "supplyAccountNo", party.supply_account_no)


def payment_details(parent: Any, payment: GRPaymentMethod, ns: str = INVOICE_NS) -> None:
    node = _sub(parent, "paymentMethodDetails", ns=ns)
    _sub(node, "type", payment.type)
    _sub(node, "amount", amount(payment.amount))
    _opt(node, "paymentMethodInfo", payment.info)
    _opt(node, "tipAmount", payment.tip_amount)
    _opt(node, "transactionId", payment.transaction_id)
    _opt(node, "tid", payment.tid)
    if payment.ecr_signing_author:
        token = _sub(node, "ECRToken")
        _sub(token, "SigningAuthor", payment.ecr_signing_author)
        _sub(token, "SessionNumber", payment.ecr_session_number)


def income_fields(node: Any, item: IncomeClassification) -> None:
    _opt(node, "classificationType", item.classification_type, INCOME_NS)
    _sub(node, "classificationCategory", item.classification_category, INCOME_NS)
    _sub(node, "amount", amount(item.amount), INCOME_NS)


def expenses_fields(node: Any, item: ExpensesClassification) -> None:
    _opt(node, "classificationType", item.classification_type, EXPENSES_NS)
    _opt(node, "classificationCategory", item.classification_category, EXPENSES_NS)
    _sub(node, "amount", amount(item.amount), EXPENSES_NS)
    _opt(node, "vatAmount", item.vat_amount, EXPENSES_NS)
    _opt(node, "vatCategory", item.vat_category, EXPENSES_NS)
    _opt(node, "vatExemptionCategory", item.vat_exemption_category, EXPENSES_NS)


def totals(invoice: GRInvoice) -> dict[str, Decimal]:
    """Document totals. Taxes come from the lines or from ``taxes``, never both (error 224).

    The gross value is net + VAT + fees + stamp duty + other taxes - withheld - deductions
    [Inference: the API documents describe it only as net value plus taxes].
    """

    def line_sum(values: Iterable[Decimal | None]) -> Decimal:
        return sum((v for v in values if v is not None), _ZERO)

    def doc_sum(tax_type: int) -> Decimal:
        return line_sum(t.tax_amount for t in invoice.taxes if t.tax_type == tax_type)

    lines = invoice.lines
    result = {
        "totalNetValue": line_sum(line.total_price for line in lines),
        "totalVatAmount": line_sum(line.vat_amount for line in lines),
        "totalWithheldAmount": line_sum(line.withheld_amount for line in lines) + doc_sum(1),
        "totalFeesAmount": line_sum(line.fees_amount for line in lines) + doc_sum(2),
        "totalStampDutyAmount": line_sum(line.stamp_duty_amount for line in lines) + doc_sum(4),
        "totalOtherTaxesAmount": line_sum(line.other_taxes_amount for line in lines) + doc_sum(3),
        "totalDeductionsAmount": line_sum(line.deductions_amount for line in lines) + doc_sum(5),
    }
    result["totalGrossValue"] = (
        result["totalNetValue"]
        + result["totalVatAmount"]
        + result["totalFeesAmount"]
        + result["totalStampDutyAmount"]
        + result["totalOtherTaxesAmount"]
        - result["totalWithheldAmount"]
        - result["totalDeductionsAmount"]
    )
    return result


def _aggregate(items: Iterable[Any]) -> list[Any]:
    """Sum classifications per (type, category), ERP API v2.0.2 §5.6."""
    grouped: dict[tuple[str | None, str | None], Any] = {}
    for item in items:
        key = (item.classification_type, item.classification_category)
        previous = grouped.get(key)
        if previous is None:
            grouped[key] = item
            continue
        update = {"amount": previous.amount + item.amount}
        if isinstance(item, ExpensesClassification) and (
            previous.vat_amount is not None or item.vat_amount is not None
        ):
            update["vat_amount"] = (previous.vat_amount or _ZERO) + (item.vat_amount or _ZERO)
        grouped[key] = previous.model_copy(update=update)
    return list(grouped.values())


def _header(parent: Any, invoice: GRInvoice) -> None:
    node = _sub(parent, "invoiceHeader")
    _sub(node, "series", invoice.series)
    _sub(node, "aa", invoice.number)
    _sub(node, "issueDate", invoice.date)
    _sub(node, "invoiceType", invoice.document_type)
    _opt(node, "vatPaymentSuspension", invoice.vat_payment_suspension)
    _sub(node, "currency", invoice.currency)
    if invoice.exchange_rate is not None:
        _sub(node, "exchangeRate", str(invoice.exchange_rate))
    for mark in invoice.correlated_invoices:
        _sub(node, "correlatedInvoices", mark)
    _opt(node, "selfPricing", invoice.self_pricing)
    _opt(node, "dispatchDate", invoice.dispatch_date)
    _opt(node, "dispatchTime", invoice.dispatch_time)
    _opt(node, "vehicleNumber", invoice.vehicle_number)
    _opt(node, "movePurpose", invoice.move_purpose)
    _opt(node, "fuelInvoice", invoice.fuel_invoice)
    _opt(node, "specialInvoiceCategory", invoice.special_invoice_category)
    _opt(node, "invoiceVariationType", invoice.invoice_variation_type)
    if invoice.loading_address and invoice.delivery_address:
        delivery = _sub(node, "otherDeliveryNoteHeader")
        _address(delivery, "loadingAddress", invoice.loading_address)
        _address(delivery, "deliveryAddress", invoice.delivery_address)
    _opt(node, "isDeliveryNote", invoice.is_delivery_note)
    _opt(node, "otherMovePurposeTitle", invoice.other_move_purpose_title)
    for mark in invoice.multiple_connected_marks:
        _sub(node, "multipleConnectedMarks", mark)


def build_xml(invoice: GRInvoice, profile: Profile) -> bytes:
    """Build the ``InvoicesDoc`` for one document.

    The provider profile carries item codes, descriptions and the issuer address, and no
    classifications. The ERP profile writes them only where AADE accepts them, see
    ``omitted_fields``.

    Raises:
        ValueError: If an amount has more than 2 decimals.
    """
    classify = profile is Profile.ERP
    nsmap: dict[str | None, str] = {None: INVOICE_NS}
    if classify:
        nsmap |= {"icls": INCOME_NS, "ecls": EXPENSES_NS}
    root = etree.Element(f"{{{INVOICE_NS}}}InvoicesDoc", nsmap=nsmap)  # type: ignore[arg-type]
    node = _sub(root, "invoice")
    _party(node, "issuer", invoice.seller, address=_writes_issuer_address(invoice, profile))
    if invoice.buyer:
        _party(node, "counterpart", invoice.buyer)
    _header(node, invoice)

    if invoice.payment_methods:
        payments = _sub(node, "paymentMethods")
        for payment in invoice.payment_methods:
            payment_details(payments, payment)

    for line in invoice.lines:
        row = _sub(node, "invoiceDetails")
        _sub(row, "lineNumber", line.line_number)
        _opt(row, "recType", line.rec_type)
        if _writes_item_code(invoice, profile):
            _opt(row, "itemCode", line.item_code)
        if _writes_description(invoice, profile):
            _opt(row, "itemDescr", line.description)
        if line.quantity is not None:
            _sub(row, "quantity", str(line.quantity))
        _opt(row, "measurementUnit", line.measurement_unit)
        _opt(row, "invoiceDetailType", line.invoice_detail_type)
        _sub(row, "netValue", amount(line.total_price))
        _sub(row, "vatCategory", line.vat_category)
        _sub(row, "vatAmount", amount(line.vat_amount))
        _opt(row, "vatExemptionCategory", line.vat_exemption_category)
        _opt(row, "discountOption", line.discount_option)
        _opt(row, "withheldAmount", line.withheld_amount)
        _opt(row, "withheldPercentCategory", line.withheld_percent_category)
        _opt(row, "stampDutyAmount", line.stamp_duty_amount)
        _opt(row, "stampDutyPercentCategory", line.stamp_duty_percent_category)
        _opt(row, "feesAmount", line.fees_amount)
        _opt(row, "feesPercentCategory", line.fees_percent_category)
        _opt(row, "otherTaxesPercentCategory", line.other_taxes_percent_category)
        _opt(row, "otherTaxesAmount", line.other_taxes_amount)
        _opt(row, "deductionsAmount", line.deductions_amount)
        _opt(row, "lineComments", line.line_comments)
        if classify:
            for income in line.income_classification:
                income_fields(_sub(row, "incomeClassification"), income)
            for expense in line.expenses_classification:
                expenses_fields(_sub(row, "expensesClassification"), expense)

    if invoice.taxes:
        taxes = _sub(node, "taxesTotals")
        for tax in invoice.taxes:
            entry = _sub(taxes, "taxes")
            _sub(entry, "taxType", tax.tax_type)
            _opt(entry, "taxCategory", tax.tax_category)
            _opt(entry, "underlyingValue", tax.underlying_value)
            _sub(entry, "taxAmount", amount(tax.tax_amount))

    summary = _sub(node, "invoiceSummary")
    for tag, value in totals(invoice).items():
        _sub(summary, tag, amount(value))
    if classify:
        for income in _aggregate(i for line in invoice.lines for i in line.income_classification):
            income_fields(_sub(summary, "incomeClassification"), income)
        for expense in _aggregate(
            e for line in invoice.lines for e in line.expenses_classification
        ):
            expenses_fields(_sub(summary, "expensesClassification"), expense)

    return bytes(etree.tostring(root, xml_declaration=True, encoding="UTF-8"))
