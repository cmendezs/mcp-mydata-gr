"""myDATA document model, built on core's ``InvoiceDocument``.

Field names and code ranges follow the AADE myDATA v2.0.2 XSD set.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from mcp_einvoicing_core.models import InvoiceDocument, InvoiceLineItem, InvoiceParty, TaxIdentifier
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

#: VAT category code to percentage (ERP API v2.0.2, appendix 8.2). Category 8 carries no rate.
VAT_CATEGORY_RATES: dict[int, Decimal] = {
    1: Decimal("24"),
    2: Decimal("13"),
    3: Decimal("6"),
    4: Decimal("17"),
    5: Decimal("9"),
    6: Decimal("4"),
    7: Decimal("0"),
    8: Decimal("0"),
    9: Decimal("3"),
    10: Decimal("4"),
}

DOCUMENT_TYPES: tuple[str, ...] = (
    "1.1", "1.2", "1.3", "1.4", "1.5", "1.6", "2.1", "2.2", "2.3", "2.4", "3.1", "3.2",
    "5.1", "5.2", "6.1", "6.2", "7.1", "8.1", "8.2", "8.4", "8.5", "8.6", "9.1", "9.2", "9.3",
    "10.1", "10.2", "11.1", "11.2", "11.3", "11.4", "11.5", "13.1", "13.2", "13.3", "13.4",
    "13.30", "13.31", "14.1", "14.2", "14.3", "14.4", "14.5", "14.30", "14.31", "15.1",
    "16.1", "17.1", "17.2", "17.3", "17.4", "17.5", "17.6",
)  # fmt: skip

#: Retail documents are issued without an identified counterpart.
RETAIL_TYPES: frozenset[str] = frozenset({"11.1", "11.2", "11.3", "11.4", "11.5"})


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GRAddress(_Model):
    """``AddressType``: only postal code and city are mandatory."""

    street: str | None = Field(default=None, max_length=150)
    number: str | None = None
    postal_code: str
    city: str = Field(..., max_length=150)


class GRParty(InvoiceParty):
    """Issuer, counterpart or correlated entity.

    ``name`` is required by the shared model. It is left out of the XML for Greek
    parties, which myDATA refuses (errors 219 and 220). The ERP profile also leaves out
    the address of a Greek issuer.
    """

    branch: int = Field(default=0, ge=0, description="Establishment number, 0 for head office")
    postal_address: GRAddress | None = None
    is_public_sector: bool = Field(
        default=False,
        description="General Government body. Used by the channel rules, not sent to AADE.",
    )
    document_id_no: str | None = Field(default=None, max_length=100)
    supply_account_no: str | None = Field(default=None, max_length=100)

    @field_validator("tax_id")
    @classmethod
    def _check_tax_id(cls, value: TaxIdentifier) -> TaxIdentifier:
        country = "GR" if value.country_code == "EL" else value.country_code
        number = value.identifier.strip()
        if country == "GR":
            ok, error = TaxIdentifier.validate_gr_afm(number)
            if not ok:
                raise ValueError(error)
        if len(number) > 30:
            raise ValueError("vatNumber is limited to 30 characters")
        return value.model_copy(update={"country_code": country, "identifier": number})

    @property
    def country(self) -> str:
        return self.tax_id.country_code


class IncomeClassification(_Model):
    classification_category: str
    classification_type: str | None = None
    amount: Decimal = Field(..., ge=0)


class ExpensesClassification(_Model):
    classification_category: str | None = None
    classification_type: str | None = None
    amount: Decimal = Field(..., ge=0)
    vat_amount: Decimal | None = Field(default=None, ge=0)
    vat_category: int | None = Field(default=None, ge=1, le=10)
    vat_exemption_category: int | None = Field(default=None, ge=1, le=31)


class GRLine(InvoiceLineItem):
    """``InvoiceRowType``. ``total_price`` is the net value of the line."""

    model_config = ConfigDict(extra="forbid")

    description: str = Field(default="", max_length=300)
    unit_price: Decimal = Field(default=Decimal("0"), description="Not transmitted to myDATA")
    total_price: Decimal = Field(..., ge=0, description="Net value of the line")
    vat_category: int = Field(..., ge=1, le=10)
    vat_amount: Decimal = Field(..., ge=0)
    vat_exemption_category: int | None = Field(default=None, ge=1, le=31)
    item_code: str | None = Field(default=None, max_length=50)
    measurement_unit: int | None = Field(default=None, ge=1, le=7)
    rec_type: int | None = Field(default=None, ge=1, le=7)
    invoice_detail_type: int | None = Field(default=None, ge=1, le=2)
    discount_option: bool | None = None
    withheld_amount: Decimal | None = Field(default=None, ge=0)
    withheld_percent_category: int | None = Field(default=None, ge=1, le=18)
    stamp_duty_amount: Decimal | None = Field(default=None, ge=0)
    stamp_duty_percent_category: int | None = Field(default=None, ge=1, le=4)
    fees_amount: Decimal | None = Field(default=None, ge=0)
    fees_percent_category: int | None = Field(default=None, ge=1, le=22)
    other_taxes_percent_category: int | None = Field(default=None, ge=1, le=30)
    other_taxes_amount: Decimal | None = Field(default=None, ge=0)
    deductions_amount: Decimal | None = Field(default=None, ge=0)
    line_comments: str | None = Field(default=None, max_length=150)
    income_classification: list[IncomeClassification] = Field(default_factory=list)
    expenses_classification: list[ExpensesClassification] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _derive_rate(cls, data: Any) -> Any:
        if isinstance(data, dict) and data.get("vat_category") in VAT_CATEGORY_RATES:
            data = {**data, "vat_rate": VAT_CATEGORY_RATES[data["vat_category"]]}
        return data


class GRTax(_Model):
    """A document-level entry of ``taxesTotals``."""

    tax_type: int = Field(..., ge=1, le=5)
    tax_category: int | None = Field(default=None, ge=1)
    underlying_value: Decimal | None = Field(default=None, ge=0)
    tax_amount: Decimal = Field(..., ge=0)


class GRPaymentMethod(_Model):
    type: int = Field(..., ge=1, le=8)
    amount: Decimal = Field(..., ge=0)
    info: str | None = None
    tip_amount: Decimal | None = Field(default=None, ge=0)
    transaction_id: str | None = None
    tid: str | None = Field(default=None, max_length=200)
    ecr_signing_author: str | None = Field(default=None, max_length=15)
    ecr_session_number: str | None = Field(default=None, min_length=6, max_length=6)

    @model_validator(mode="after")
    def _ecr_pair(self) -> GRPaymentMethod:
        if (self.ecr_signing_author is None) != (self.ecr_session_number is None):
            raise ValueError("ecr_signing_author and ecr_session_number go together")
        return self


class GRInvoice(InvoiceDocument):
    """A myDATA document. ``document_type`` is the AADE type, ``number`` is ``aa``."""

    model_config = ConfigDict(extra="forbid")

    seller: GRParty
    buyer: GRParty | None = None  # type: ignore[assignment]
    lines: list[GRLine] = Field(..., min_length=1)  # type: ignore[assignment]
    series: str = Field(default="0", max_length=50, description="'0' when no series is used")
    exchange_rate: Decimal | None = Field(default=None, gt=0, le=50000)
    vat_payment_suspension: bool | None = None
    self_pricing: bool | None = None
    correlated_invoices: list[int] = Field(default_factory=list)
    multiple_connected_marks: list[int] = Field(default_factory=list)
    special_invoice_category: int | None = Field(default=None, ge=1, le=13)
    invoice_variation_type: int | None = Field(default=None, ge=1, le=4)
    fuel_invoice: bool | None = None
    is_delivery_note: bool | None = None
    dispatch_date: str | None = None
    dispatch_time: str | None = None
    vehicle_number: str | None = Field(default=None, max_length=150)
    move_purpose: int | None = Field(default=None, ge=1, le=20)
    other_move_purpose_title: str | None = Field(default=None, max_length=150)
    loading_address: GRAddress | None = None
    delivery_address: GRAddress | None = None
    taxes: list[GRTax] = Field(default_factory=list)
    payment_methods: list[GRPaymentMethod] = Field(default_factory=list)

    @field_validator("document_type")
    @classmethod
    def _known_type(cls, value: str) -> str:
        if value not in DOCUMENT_TYPES:
            raise ValueError(f"Unknown myDATA document type {value!r}")
        return value

    @model_validator(mode="after")
    def _cross_checks(self) -> GRInvoice:
        if self.buyer is None and self.document_type not in RETAIL_TYPES:
            if not self.document_type.startswith(("6.", "8.", "9.", "10.", "13.", "17.")):
                raise ValueError(f"Document type {self.document_type} needs a buyer")
        if (self.loading_address is None) != (self.delivery_address is None):
            raise ValueError("loading_address and delivery_address go together")
        return self
