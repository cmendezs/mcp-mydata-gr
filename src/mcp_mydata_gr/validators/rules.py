"""AADE business rules that can be checked without calling AADE.

Error codes are those of the ERP API v2.0.2, section 7.2. A pass here is not acceptance:
AADE applies many more checks on receipt.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from mcp_mydata_gr.models.invoice import RETAIL_TYPES, GRInvoice
from mcp_mydata_gr.standards.builder import Profile, omitted_fields, totals
from mcp_mydata_gr.standards.channel import EU_OTHER
from mcp_mydata_gr.validators.classification import check_classifications

_PROVIDER_PREFIXES = ("1.", "2.", "3.", "5.", "6.", "7.", "8.", "9.", "10.", "11.")

#: Types whose counterpart country is fixed (errors 242, 243, 244).
_COUNTRY_RULES: dict[str, str] = {
    "1.1": "GR",
    "2.1": "GR",
    "1.2": "EU",
    "2.2": "EU",
    "1.3": "THIRD",
    "2.3": "THIRD",
}


_MAX_AA = 2**64 - 1

#: Values AADE reserves, or no longer accepts (ERP API v2.0.2, appendixes 8.14, 8.16, 8.19).
_RESERVED_REC_TYPES = frozenset({1, 4, 5})
_CLOSED_MOVE_PURPOSES = frozenset({6, 15, 16, 17, 18})
_READ_ONLY_CATEGORIES = frozenset({8, 9})


def unsupported(invoice: GRInvoice) -> list[str]:
    """Cases whose mandatory elements this package cannot write yet."""
    missing: list[str] = []
    if invoice.document_type in ("10.1", "10.2"):
        missing.append(f"Type {invoice.document_type} needs receivingNotePurpose")
    if invoice.document_type == "8.6":
        missing.append("Type 8.6 needs tableAA")
    if invoice.fuel_invoice:
        missing.append("A fuel invoice needs fuelCode")
    if any(line.measurement_unit == 7 for line in invoice.lines):
        missing.append(
            "measurement_unit 7 needs otherMeasurementUnitQuantity and otherMeasurementUnitTitle"
        )
    return [f"{text}, which is not supported yet." for text in missing]


def _value_errors(invoice: GRInvoice) -> list[str]:
    """Reserved, forbidden or inconsistent values."""
    errors: list[str] = []
    kind = invoice.document_type
    if invoice.move_purpose in _CLOSED_MOVE_PURPOSES:
        errors.append(f"movePurpose {invoice.move_purpose} can no longer be sent.")
    category = invoice.special_invoice_category
    if category in _READ_ONLY_CATEGORIES:
        errors.append(f"specialInvoiceCategory {category} is read only.")
    if category == 13 and kind not in ("11.4", "14.30"):
        errors.append("specialInvoiceCategory 13 is only for types 11.4 and 14.30.")
    if kind == "1.5" and not {1, 2} <= {line.invoice_detail_type for line in invoice.lines}:
        errors.append("246: type 1.5 needs one line with invoice_detail_type 1 and one with 2.")
    if invoice.multiple_connected_marks and kind in ("1.6", "2.4", "5.1"):
        errors.append(f"multipleConnectedMarks is not accepted for type {kind}.")
    parties = [party for party in (invoice.seller, invoice.buyer) if party]
    if category != 4 and any(party.document_id_no for party in parties):
        errors.append("documentIdNo is only for tax free documents (special category 4).")
    if not invoice.fuel_invoice and any(party.supply_account_no for party in parties):
        errors.append("supplyAccountNo is only for fuel invoices.")

    net = totals(invoice)["totalNetValue"]
    for tax in invoice.taxes:
        if tax.underlying_value is not None and tax.underlying_value > net:
            errors.append(f"237: underlying value {tax.underlying_value} exceeds the net total.")
        if tax.tax_amount > net:
            errors.append(f"239: tax amount {tax.tax_amount} exceeds the net total.")
        if tax.underlying_value is not None and tax.tax_amount > tax.underlying_value:
            errors.append(f"240: tax amount {tax.tax_amount} exceeds its underlying value.")

    for line in invoice.lines:
        n = line.line_number
        if line.rec_type in _RESERVED_REC_TYPES:
            errors.append(f"247: line {n}: recType {line.rec_type} is reserved.")
        for label, value in (
            ("withheldAmount", line.withheld_amount),
            ("stampDutyAmount", line.stamp_duty_amount),
            ("feesAmount", line.fees_amount),
            ("otherTaxesAmount", line.other_taxes_amount),
        ):
            if value is not None and value > line.total_price:
                errors.append(f"241: line {n}: {label} exceeds the net value.")
    return errors


def business_warnings(invoice: GRInvoice, profile: Profile) -> list[str]:
    """Omitted values and points that do not block the document."""
    warnings = omitted_fields(invoice, profile)
    try:
        future = date.fromisoformat(str(invoice.date)) > date.today()
    except ValueError:
        future = False  # The XSD reports a malformed date.
    if future:
        warnings.append(
            f"253/260: {invoice.date} is later than today. AADE refuses it until that day."
        )
    if profile is Profile.ERP:
        warnings += check_classifications(invoice)[1]
    return warnings


def _zone(country: str) -> str:
    if country == "GR":
        return "GR"
    return "EU" if country in EU_OTHER else "THIRD"


def business_errors(invoice: GRInvoice, profile: Profile) -> list[str]:
    """Return rule violations, each prefixed with the AADE error code where one exists."""
    errors: list[str] = []
    kind = invoice.document_type

    if profile is Profile.PROVIDER:
        if not kind.startswith(_PROVIDER_PREFIXES):
            errors.append(f"Providers may only issue types 1.1 to 11.5, not {kind}.")
        if invoice.invoice_variation_type is not None:
            errors.append("invoiceVariationType is not allowed through a provider.")
        for line in invoice.lines:
            if not line.item_code or not line.description:
                errors.append(
                    f"Line {line.line_number}: item_code and description are mandatory in the "
                    "provider profile."
                )

    if invoice.currency != "EUR" and invoice.exchange_rate is None:
        errors.append("211: exchange_rate is required when the currency is not EUR.")
    if invoice.currency == "EUR" and invoice.exchange_rate is not None:
        errors.append("exchange_rate is filled only when the currency is not EUR.")

    if invoice.seller.country == "GR" and not (
        re.fullmatch("[0-9]+", invoice.number) and int(invoice.number) <= _MAX_AA
    ):
        errors.append(f"212: aa must be a number from 0 to {_MAX_AA} for a Greek issuer.")
    if _COUNTRY_RULES.get(kind) == "GR" and invoice.seller.country != "GR":
        errors.append(f"242: issuer country {invoice.seller.country} does not fit {kind}.")

    if invoice.buyer and kind not in RETAIL_TYPES:
        same = (invoice.buyer.tax_id.identifier, invoice.buyer.country) == (
            invoice.seller.tax_id.identifier,
            invoice.seller.country,
        )
        if same and kind.startswith(("1.", "2.", "5.")):
            errors.append("235: issuer and counterpart must differ.")
        expected = _COUNTRY_RULES.get(kind)
        if expected and _zone(invoice.buyer.country) != expected:
            code = {"GR": "242", "EU": "243", "THIRD": "244"}[expected]
            errors.append(
                f"{code}: counterpart country {invoice.buyer.country} does not fit {kind}."
            )

    numbers = [line.line_number for line in invoice.lines]
    if len(set(numbers)) != len(numbers):
        errors.append("261: line numbers must be unique.")

    for line in invoice.lines:
        n = line.line_number
        if line.vat_category == 7 and line.vat_exemption_category is None:
            errors.append(f"217: line {n}: vatCategory 7 needs vatExemptionCategory.")
        if line.vat_category != 7 and line.vat_exemption_category is not None:
            errors.append(f"271: line {n}: vatExemptionCategory is only used with vatCategory 7.")
        if line.vat_category in (7, 8) and line.vat_amount != 0:
            errors.append(
                f"218: line {n}: vatAmount must be 0 for vatCategory {line.vat_category}."
            )
        elif line.vat_category not in (7, 8):
            expected_vat = line.total_price * line.vat_rate / Decimal(100)
            # Tolerance of one cent for rounding; AADE does not publish one.
            if abs(expected_vat - line.vat_amount) > Decimal("0.01"):
                errors.append(f"Line {n}: vatAmount {line.vat_amount} does not match the rate.")
        for label, value, category in (
            ("withheld", line.withheld_amount, line.withheld_percent_category),
            ("stampDuty", line.stamp_duty_amount, line.stamp_duty_percent_category),
            ("fees", line.fees_amount, line.fees_percent_category),
            ("otherTaxes", line.other_taxes_amount, line.other_taxes_percent_category),
        ):
            # recType 2 and 3 carry the fee or tax in netValue.
            if line.rec_type not in (2, 3) and (value is None) != (category is None):
                errors.append(f"225/227: line {n}: {label} amount and category go together.")

    has_line_taxes = any(
        value is not None
        for line in invoice.lines
        for value in (
            line.withheld_amount,
            line.stamp_duty_amount,
            line.fees_amount,
            line.other_taxes_amount,
            line.deductions_amount,
        )
    )
    if (
        has_line_taxes
        and invoice.taxes
        and not any(line.rec_type in (2, 3) for line in invoice.lines)
    ):
        errors.append("224: give taxes per line or per document, not both.")

    errors += _value_errors(invoice)
    errors += unsupported(invoice)

    if profile is Profile.ERP:
        errors += check_classifications(invoice)[0]
        classified = [
            bool(line.income_classification or line.expenses_classification)
            for line in invoice.lines
        ]
        if any(classified) and not all(classified):
            errors.append("304: either every line carries classifications or none does.")
    return errors
