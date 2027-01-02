"""Helpers shared by the tool modules."""

from __future__ import annotations

from typing import Any

import httpx
from lxml import etree
from mcp_einvoicing_core.confirmation import ConfirmationGate
from mcp_einvoicing_core.exceptions import EInvoicingError, PlatformError
from mcp_einvoicing_core.xml_utils import mark_untrusted
from pydantic import ValidationError

from mcp_mydata_gr.models.invoice import GRInvoice
from mcp_mydata_gr.standards.builder import Profile, build_xml
from mcp_mydata_gr.standards.client import MyDataClient, environment
from mcp_mydata_gr.standards.parser import parse_read, parse_response, parse_status
from mcp_mydata_gr.validators.rules import business_errors
from mcp_mydata_gr.validators.xsd import xsd_errors


def invalid(errors: list[str]) -> dict[str, Any]:
    return {"success": False, "error": "validation_failed", "errors": errors}


def load_invoice(data: dict[str, Any]) -> GRInvoice:
    return GRInvoice.model_validate(data)


def model_errors(exc: ValidationError) -> list[str]:
    return [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()]


def build_checked(invoice: GRInvoice, profile: Profile) -> tuple[bytes | None, list[str]]:
    """Build and validate. Business rules run first, then the XSD."""
    errors = business_errors(invoice, profile)
    try:
        document = build_xml(invoice, profile)
    except ValueError as exc:
        return None, [*errors, str(exc)]
    return document, errors + xsd_errors(document, profile.value)


#: Failures after which nobody knows whether AADE received or recorded the request.
#: ``httpx.HTTPError`` is listed because core 1.46 does not wrap transport errors.
_TRANSPORT_ERRORS = (EInvoicingError, OSError, httpx.HTTPError)
_UNREADABLE = (etree.XMLSyntaxError, ValueError)


def serialize(root: Any) -> bytes:
    return bytes(etree.tostring(root, xml_declaration=True, encoding="UTF-8"))


def _platform_error(exc: Exception) -> dict[str, Any]:
    result: dict[str, Any] = {
        "success": False,
        "error": "aade_request_failed",
        "detail": mark_untrusted(f"{type(exc).__name__}: {exc}"),
    }
    if isinstance(exc, PlatformError):
        result["status_code"] = exc.status_code
    return result


async def confirmed_post(
    *,
    action: str,
    summary: str,
    confirmation_token: str | None,
    method: str,
    body: bytes | None = None,
    params: dict[str, str] | None = None,
    single_status: bool = False,
) -> dict[str, Any]:
    """Run one state change on AADE after the two-step confirmation.

    The token is bound to the environment, method, body and query. It is given back only
    when nothing was sent. After any other failure the outcome is unknown.
    """
    try:
        env = environment().value
        client = MyDataClient.from_env()
    except ValueError as exc:
        return {"success": False, "error": "configuration", "detail": str(exc)}
    summary = f"{summary} ({env})"
    payload = {
        "environment": env,
        "method": method,
        "body": body.decode("utf-8") if body else None,
        "params": params,
    }
    gate = ConfirmationGate.get_default()
    try:
        if not gate.is_confirmed(
            confirmation_token, action=action, payload=payload, summary=summary
        ):
            pending = gate.pending_response(action, summary, confirmation_token, payload=payload)
            if body:
                pending["request_xml"] = body.decode("utf-8")
            return pending
        parse = parse_status if single_status else parse_response
        try:
            return {"environment": env, **parse(await client.post_xml(method, body, params))}
        except (*_TRANSPORT_ERRORS, *_UNREADABLE) as exc:
            return {
                **_platform_error(exc),
                "environment": env,
                "outcome": "unknown",
                "advice": "Check with AADE whether the request was recorded before sending again.",
            }
    finally:
        await client.aclose()


async def fetch(method: str, params: dict[str, Any]) -> dict[str, Any]:
    """Run one read-only call, dropping empty parameters."""
    query = {k: str(v) for k, v in params.items() if v is not None and v != ""}
    try:
        client = MyDataClient.from_env(retry=True)
    except ValueError as exc:
        return {"success": False, "error": "configuration", "detail": str(exc)}
    try:
        answer = parse_read(await client.get_xml(method, query))
    except _TRANSPORT_ERRORS as exc:
        return _platform_error(exc)
    except _UNREADABLE as exc:
        return {**_platform_error(exc), "error": "unreadable_answer"}
    finally:
        await client.aclose()
    return {"environment": environment().value, **answer}
