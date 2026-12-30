"""AADE business rules that can be checked without calling AADE.

Error codes are those of the ERP API v2.0.2, section 7.2. A pass here is not acceptance:
AADE applies many more checks on receipt.
"""

from __future__ import annotations

from decimal import Decimal

from mcp_mydata_gr.models.invoice import RETAIL_TYPES, GRInvoice
from mcp_mydata_gr.standards.builder import Profile
from mcp_mydata_gr.standards.channel import EU_OTHER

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

    if invoice.seller.country == "GR" and not invoice.number.isdigit():
        errors.append("212: aa must be a number for a Greek issuer.")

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
        for income in line.income_classification:
            if income.amount > line.total_price:
                errors.append(f"306: line {n}: classifications exceed the net value.")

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

    if profile is Profile.ERP:
        classified = [bool(line.income_classification) for line in invoice.lines]
        if any(classified) and not all(classified):
            errors.append("304: either every line carries classifications or none does.")
    return errors
