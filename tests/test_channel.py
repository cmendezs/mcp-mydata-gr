"""Channel rules, and the guard that keeps provider-only documents off the ERP API."""

import pytest
from pytest_httpx import HTTPXMock

from mcp_mydata_gr.standards.channel import determine_issuing_channel
from mcp_mydata_gr.tools.submit import gr__submit_document

from .conftest import BUYER_GR, BUYER_US, make_invoice


@pytest.mark.parametrize(
    ("document_type", "country", "public", "expected"),
    [
        ("1.1", "GR", False, "provider_only"),
        ("1.1", "EL", False, "provider_only"),
        ("1.3", "US", False, "provider_only"),
        ("1.2", "DE", False, "erp_allowed"),
        ("1.2", "DE", True, "provider_only"),
        ("11.1", None, False, "erp_allowed"),
        ("14.1", "DE", False, "erp_allowed"),
        ("1.1", None, False, "undetermined"),
        ("9.3", "GR", False, "undetermined"),
        ("11.3", None, False, "undetermined"),
        ("3.1", "GR", False, "undetermined"),
        ("99.9", "GR", False, "undetermined"),
    ],
)
def test_channel(document_type: str, country: str | None, public: bool, expected: str) -> None:
    decision = determine_issuing_channel(document_type, country, public)
    assert decision.channel == expected
    assert decision.legal_basis


@pytest.mark.parametrize(("document_type", "buyer"), [("1.1", BUYER_GR), ("1.3", BUYER_US)])
async def test_submit_refuses_provider_only(
    httpx_mock: HTTPXMock, document_type: str, buyer: dict
) -> None:
    result = await gr__submit_document(make_invoice(document_type, buyer), "any-token")
    assert result["error"] == "provider_only"
    assert not httpx_mock.get_requests()
