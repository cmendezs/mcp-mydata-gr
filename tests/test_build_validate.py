"""Build and validate each document family against the real AADE XSDs."""

import pytest
from lxml import etree
from pydantic import ValidationError

from mcp_mydata_gr.models.invoice import GRInvoice
from mcp_mydata_gr.standards.builder import Profile, build_xml
from mcp_mydata_gr.standards.namespaces import INVOICE_NS
from mcp_mydata_gr.tools.offline import (
    gr__build_invoice,
    gr__list_classification_options,
    gr__validate_invoice,
    gr__verify_provider_receipt,
)

from .conftest import BUYER_DE, BUYER_GR, BUYER_US, make_invoice

FAMILIES = [
    ("1.1", BUYER_GR),
    ("1.2", BUYER_DE),
    ("1.3", BUYER_US),
    ("2.1", BUYER_GR),
    ("5.2", BUYER_GR),
    ("11.1", None),
]


@pytest.mark.parametrize("profile", ["provider", "erp"])
@pytest.mark.parametrize(("document_type", "buyer"), FAMILIES)
def test_families_build(document_type: str, buyer: dict | None, profile: str) -> None:
    result = gr__build_invoice(make_invoice(document_type, buyer), profile)
    assert result["success"], result
    assert result["totals"]["totalGrossValue"] == "124.00"


def test_greek_names_are_omitted_and_foreign_names_kept() -> None:
    greek = gr__build_invoice(make_invoice("1.1", BUYER_GR), "erp")["xml"]
    assert "Test Buyer" not in greek and "Test Seller" not in greek
    assert "Test Kunde" in gr__build_invoice(make_invoice("1.2", BUYER_DE), "erp")["xml"]


def test_classifications_only_in_erp_profile() -> None:
    data = make_invoice("1.1", BUYER_GR)
    data["lines"][0]["income_classification"] = [
        {
            "classification_category": "category1_3",
            "classification_type": "E3_561_001",
            "amount": "100.00",
        }
    ]
    erp = gr__build_invoice(data, "erp")
    assert erp["success"], erp
    root = etree.fromstring(erp["xml"].encode())
    summary = root.find(f".//{{{INVOICE_NS}}}invoiceSummary")
    assert summary is not None and "incomeClassification" in etree.tostring(summary).decode()
    provider = gr__build_invoice(data, "provider")
    assert "Classification" not in provider["xml"]


def test_provider_profile_needs_item_code() -> None:
    data = make_invoice("1.1", BUYER_GR)
    del data["lines"][0]["item_code"]
    assert not gr__build_invoice(data, "provider")["success"]
    assert gr__build_invoice(data, "erp")["success"]


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"vat_category": 7, "vat_amount": "0"}, "217"),
        ({"vat_exemption_category": 3}, "271"),
        ({"vat_amount": "13.00"}, "does not match"),
        ({"fees_amount": "1.00"}, "225/227"),
    ],
)
def test_line_rules(change: dict, code: str) -> None:
    data = make_invoice("1.1", BUYER_GR)
    data["lines"][0] |= change
    result = gr__validate_invoice("erp", invoice=data)
    assert not result["valid"]
    assert any(code in e for e in result["errors"]), result["errors"]


def test_country_rules() -> None:
    result = gr__validate_invoice("erp", invoice=make_invoice("1.2", BUYER_GR))
    assert any(e.startswith("243") for e in result["errors"])


def test_three_decimals_rejected() -> None:
    data = make_invoice("1.1", BUYER_GR)
    data["lines"][0]["total_price"] = "100.001"
    assert not gr__validate_invoice("erp", invoice=data)["valid"]


def test_bad_greek_vat_number_rejected() -> None:
    data = make_invoice("1.1", BUYER_GR)
    data["seller"] = {"name": "x", "tax_id": {"country_code": "GR", "identifier": "12345"}}
    with pytest.raises(ValidationError):
        GRInvoice.model_validate(data)


def test_xsd_catches_broken_xml() -> None:
    xml = gr__build_invoice(make_invoice("1.1", BUYER_GR), "erp")["xml"]
    broken = xml.replace("<vatCategory>1</vatCategory>", "<vatCategory>99</vatCategory>")
    assert gr__validate_invoice("erp", xml=xml)["valid"]
    assert not gr__validate_invoice("erp", xml=broken)["valid"]


def test_classification_options() -> None:
    result = gr__list_classification_options("1.1", "income")
    assert result["success"] and result["income"]


def _receipt(mark: str = "400001234567890") -> tuple[str, str]:
    built = build_xml(
        GRInvoice.model_validate(make_invoice("1.1", BUYER_GR)), Profile.PROVIDER
    ).decode()
    returned = built.replace("<issuer>", f"<mark>{mark}</mark><issuer>", 1)
    return built, returned


def test_verify_receipt() -> None:
    built, returned = _receipt()
    result = gr__verify_provider_receipt(built, returned)
    assert result["verified"] and result["mark"] == "400001234567890"


def test_verify_receipt_without_mark_or_with_changes() -> None:
    built, returned = _receipt()
    assert not gr__verify_provider_receipt(built, built)["verified"]
    changed = returned.replace("<netValue>100.00<", "<netValue>90.00<")
    result = gr__verify_provider_receipt(built, changed)
    assert not result["verified"]
    assert result["differences"][0]["field"] == "line 1/netValue"
