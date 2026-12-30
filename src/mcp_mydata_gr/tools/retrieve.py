"""Read-only calls on the AADE ERP API.

Paged answers carry ``continuationToken``. Pass its two keys back to get the next page.
"""

from __future__ import annotations

import re
from typing import Annotated, Any

from mcp_mydata_gr.tools._common import fetch, invalid

_DATE = re.compile(r"\d{2}/\d{2}/\d{4}")

Date = Annotated[str, "dd/MM/yyyy"]
OptionalDate = Annotated[str | None, "dd/MM/yyyy"]
Text = Annotated[str | None, "Optional"]


def _bad_dates(*dates: str | None) -> list[str]:
    return [f"Date {d!r} is not dd/MM/yyyy." for d in dates if d and not _DATE.fullmatch(d)]


async def _documents(method: str, **params: Any) -> dict[str, Any]:
    errors = _bad_dates(params.get("dateFrom"), params.get("dateTo"))
    return invalid(errors) if errors else await fetch(method, params)


async def gr__fetch_received_documents(
    mark: Annotated[int, "Return documents with a MARK greater than this. 0 for all."] = 0,
    date_from: OptionalDate = None,
    date_to: OptionalDate = None,
    entity_vat_number: Text = None,
    counterpart_vat_number: Text = None,
    invoice_type: Text = None,
    max_mark: int | None = None,
    next_partition_key: Text = None,
    next_row_key: Text = None,
) -> dict[str, Any]:
    """Documents others have filed with you as counterpart (RequestDocs)."""
    return await _documents(
        "RequestDocs",
        mark=mark,
        dateFrom=date_from,
        dateTo=date_to,
        entityVatNumber=entity_vat_number,
        receiverVatNumber=counterpart_vat_number,
        invType=invoice_type,
        maxMark=max_mark,
        nextPartitionKey=next_partition_key,
        nextRowKey=next_row_key,
    )


async def gr__fetch_transmitted_documents(
    mark: Annotated[int, "Return documents with a MARK greater than this. 0 for all."] = 0,
    date_from: OptionalDate = None,
    date_to: OptionalDate = None,
    entity_vat_number: Text = None,
    counterpart_vat_number: Text = None,
    invoice_type: Text = None,
    max_mark: int | None = None,
    next_partition_key: Text = None,
    next_row_key: Text = None,
) -> dict[str, Any]:
    """Documents you have filed (RequestTransmittedDocs)."""
    return await _documents(
        "RequestTransmittedDocs",
        mark=mark,
        dateFrom=date_from,
        dateTo=date_to,
        entityVatNumber=entity_vat_number,
        receiverVatNumber=counterpart_vat_number,
        invType=invoice_type,
        maxMark=max_mark,
        nextPartitionKey=next_partition_key,
        nextRowKey=next_row_key,
    )


async def gr__fetch_income(
    date_from: Date,
    date_to: Date,
    counterpart_vat_number: Text = None,
    entity_vat_number: Text = None,
    invoice_type: Text = None,
    next_partition_key: Text = None,
    next_row_key: Text = None,
) -> dict[str, Any]:
    """Income book entries for a period (RequestMyIncome)."""
    return await _documents(
        "RequestMyIncome",
        dateFrom=date_from,
        dateTo=date_to,
        counterVatNumber=counterpart_vat_number,
        entityVatNumber=entity_vat_number,
        invType=invoice_type,
        nextPartitionKey=next_partition_key,
        nextRowKey=next_row_key,
    )


async def gr__fetch_expenses(
    date_from: Date,
    date_to: Date,
    counterpart_vat_number: Text = None,
    entity_vat_number: Text = None,
    invoice_type: Text = None,
    next_partition_key: Text = None,
    next_row_key: Text = None,
) -> dict[str, Any]:
    """Expense book entries for a period (RequestMyExpenses)."""
    return await _documents(
        "RequestMyExpenses",
        dateFrom=date_from,
        dateTo=date_to,
        counterVatNumber=counterpart_vat_number,
        entityVatNumber=entity_vat_number,
        invType=invoice_type,
        nextPartitionKey=next_partition_key,
        nextRowKey=next_row_key,
    )


async def gr__fetch_vat_info(
    date_from: Date,
    date_to: Date,
    entity_vat_number: Text = None,
    grouped_per_day: bool = False,
    next_partition_key: Text = None,
    next_row_key: Text = None,
) -> dict[str, Any]:
    """VAT return input figures for a period (RequestVatInfo)."""
    return await _documents(
        "RequestVatInfo",
        dateFrom=date_from,
        dateTo=date_to,
        entityVatNumber=entity_vat_number,
        GroupedPerDay="true" if grouped_per_day else "false",
        nextPartitionKey=next_partition_key,
        nextRowKey=next_row_key,
    )


async def gr__fetch_e3_info(
    date_from: Date,
    date_to: Date,
    entity_vat_number: Text = None,
    grouped_per_day: bool = False,
    next_partition_key: Text = None,
    next_row_key: Text = None,
) -> dict[str, Any]:
    """E3 income statement figures for a period (RequestE3Info)."""
    return await _documents(
        "RequestE3Info",
        dateFrom=date_from,
        dateTo=date_to,
        entityVatNumber=entity_vat_number,
        GroupedPerDay="true" if grouped_per_day else "false",
        nextPartitionKey=next_partition_key,
        nextRowKey=next_row_key,
    )
