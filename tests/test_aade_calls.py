"""Mocked AADE calls: headers, base URLs, errors, paging, retries and confirmation."""

import pytest
from pytest_httpx import HTTPXMock

from mcp_mydata_gr.standards.client import ENDPOINTS
from mcp_mydata_gr.tools.delivery import (
    gr__confirm_delivery_outcome,
    gr__confirm_delivery_return,
    gr__generate_group_qr,
    gr__register_transfer,
    gr__reject_delivery_note,
)
from mcp_mydata_gr.tools.retrieve import gr__fetch_received_documents, gr__fetch_vat_info
from mcp_mydata_gr.tools.submit import (
    gr__cancel_document,
    gr__submit_document,
    gr__submit_expenses_classification,
    gr__submit_income_classification,
    gr__submit_payment_methods,
)

from .conftest import BUYER_DE, make_invoice

SANDBOX = "https://mydataapidev.aade.gr"
QR = "https://mydataapidev.aade.gr/TimologioQR/QRInfo?q=abc"


def _response(status: str = "Success", inner: str = "<invoiceMark>1</invoiceMark>") -> bytes:
    body = f"<response>{inner}<statusCode>{status}</statusCode></response>"
    return f"<ResponseDoc>{body}</ResponseDoc>".encode()


CHANGES = [
    (gr__submit_document, {"invoice": make_invoice("1.2", BUYER_DE)}, "SendInvoices"),
    (gr__cancel_document, {"mark": 1}, "CancelInvoice?mark=1"),
    (
        gr__submit_income_classification,
        {
            "invoice_mark": 1,
            "lines": [
                {
                    "line_number": 1,
                    "classifications": [
                        {
                            "classification_category": "category1_3",
                            "classification_type": "E3_561_005",
                            "amount": "100.00",
                        }
                    ],
                }
            ],
        },
        "SendIncomeClassification",
    ),
    (
        gr__submit_expenses_classification,
        {"invoice_mark": 1, "transaction_mode": 1},
        "SendExpensesClassification",
    ),
    (
        gr__submit_payment_methods,
        {
            "invoice_mark": 1,
            "payments": [
                {
                    "type": 7,
                    "amount": "124.00",
                    "transaction_id": "T1",
                    "ecr_signing_author": "ECR1",
                    "ecr_session_number": "000001",
                }
            ],
        },
        "SendPaymentsMethod",
    ),
    (
        gr__register_transfer,
        {
            "qr_url": QR,
            "vehicle_number": "ABC1234",
            "transport_type": 1,
            "carrier_vat_number": "123456789",
            "longitude": 23.7,
            "latitude": 37.9,
            "packagings": [{"packaging_type": 1, "quantity": 2}],
        },
        "RegisterTransfer",
    ),
    (gr__confirm_delivery_outcome, {"qr_url": QR, "outcome": "FULL"}, "ConfirmDeliveryOutcome"),
    (gr__reject_delivery_note, {"qr_url": QR, "rejection_reason": "Damaged"}, "RejectDeliveryNote"),
    (gr__generate_group_qr, {"qr_urls": [QR, QR + "d"]}, "GenerateGroupQRCode"),
    (gr__confirm_delivery_return, {"qr_url": QR}, "ConfirmDeliveryReturn"),
]


@pytest.mark.parametrize(("tool", "arguments", "path"), CHANGES)
async def test_state_change_needs_confirmation(
    httpx_mock: HTTPXMock, tool, arguments: dict, path: str
) -> None:
    pending = await tool(**arguments)
    assert pending["status"] == "awaiting_confirmation", pending
    assert not httpx_mock.get_requests()

    httpx_mock.add_response(url=f"{SANDBOX}/{path}", content=_response())
    result = await tool(**arguments, confirmation_token=pending["token"])
    assert result.get("environment") == "sandbox", result
    (request,) = httpx_mock.get_requests()
    assert request.method == "POST"
    assert request.headers["aade-user-id"] == "test-user"
    assert request.headers["ocp-apim-subscription-key"] == "test-key"


def test_base_urls() -> None:
    assert ENDPOINTS.production.endswith("/myDATA")
    assert not ENDPOINTS.sandbox.endswith("/myDATA")


async def test_token_is_bound_to_payload(httpx_mock: HTTPXMock) -> None:
    pending = await gr__cancel_document(1)
    other = await gr__cancel_document(2, confirmation_token=pending["token"])
    assert other["status"] == "awaiting_confirmation"
    assert not httpx_mock.get_requests()


async def test_business_error_with_http_200(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(
        content=_response(
            "ValidationError",
            "<errors><error><message>no</message><code>249</code></error></errors>",
        )
    )
    pending = await gr__cancel_document(5)
    result = await gr__cancel_document(5, confirmation_token=pending["token"])
    assert result["success"] is False
    error = result["responses"][0]["errors"]["error"][0]
    assert error["code"] == "249"
    assert error["message"].startswith("<untrusted-content>")


@pytest.mark.parametrize("status", [429, 503])
async def test_submission_is_never_retried(httpx_mock: HTTPXMock, status: int) -> None:
    httpx_mock.add_response(status_code=status)
    pending = await gr__cancel_document(6)
    result = await gr__cancel_document(6, confirmation_token=pending["token"])
    assert result["outcome"] == "unknown"
    assert len(httpx_mock.get_requests()) == 1
    again = await gr__cancel_document(6, confirmation_token=pending["token"])
    assert again["status"] == "awaiting_confirmation"


async def test_fetch_passes_paging_tokens(httpx_mock: HTTPXMock) -> None:
    httpx_mock.add_response(
        content=b"<RequestedDoc><continuationToken><nextPartitionKey>p2</nextPartitionKey>"
        b"<nextRowKey>r2</nextRowKey></continuationToken></RequestedDoc>"
    )
    result = await gr__fetch_received_documents(mark=0, next_partition_key="p1", next_row_key="r1")
    assert result["RequestedDoc"]["continuationToken"]["nextPartitionKey"] == "p2"
    url = httpx_mock.get_requests()[0].url
    assert url.path == "/RequestDocs"
    assert url.params["nextRowKey"] == "r1" and url.params["mark"] == "0"


async def test_fetch_rejects_iso_dates(httpx_mock: HTTPXMock) -> None:
    result = await gr__fetch_vat_info("2027-01-01", "31/01/2027")
    assert result["success"] is False
    assert not httpx_mock.get_requests()


async def test_missing_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MYDATA_SUBSCRIPTION_KEY")
    result = await gr__cancel_document(1)
    assert result["error"] == "configuration"
