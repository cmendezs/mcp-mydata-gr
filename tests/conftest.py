"""Shared fixtures. All VAT numbers and names are invented test data."""

from typing import Any

import pytest

SELLER = {"name": "Test Seller", "tax_id": {"country_code": "GR", "identifier": "123456789"}}
BUYER_GR = {"name": "Test Buyer", "tax_id": {"country_code": "GR", "identifier": "987654321"}}
BUYER_DE = {
    "name": "Test Kunde",
    "tax_id": {"country_code": "DE", "identifier": "DE811907980"},
    "postal_address": {"postal_code": "10115", "city": "Berlin"},
}
BUYER_US = {"name": "Test Inc", "tax_id": {"country_code": "US", "identifier": "000000001"}}


def make_invoice(document_type: str = "1.1", buyer: dict[str, Any] | None = None, **extra: Any):
    data: dict[str, Any] = {
        "document_type": document_type,
        "number": "7",
        "series": "A",
        "date": "2027-03-01",
        "currency": "EUR",
        "seller": SELLER,
        "lines": [
            {
                "line_number": 1,
                "description": "Consulting",
                "item_code": "CONS-1",
                "total_price": "100.00",
                "vat_category": 1,
                "vat_amount": "24.00",
            }
        ],
        "payment_methods": [{"type": 3, "amount": "124.00"}],
    }
    if buyer is not None:
        data["buyer"] = buyer
    data.update(extra)
    return data


@pytest.fixture(autouse=True)
def _sandbox_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MYDATA_ENVIRONMENT", "sandbox")
    monkeypatch.setenv("MYDATA_USER_ID", "test-user")
    monkeypatch.setenv("MYDATA_SUBSCRIPTION_KEY", "test-key")
