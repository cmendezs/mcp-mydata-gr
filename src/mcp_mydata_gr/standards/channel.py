"""Which channel may issue a document once the Greek e-invoicing transition has ended.

Legal basis: Law 4308/2014 art. 14(1), replaced by Law 5222/2025 art. 239, and art. 15(4),
added by art. 240. The rules describe the regime from 1 February 2027. Nothing here covers
the transition of Α.1197/2026, and there is no override.

Every case the supplied texts do not settle resolves to ``undetermined``, which is not sent.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel

from mcp_mydata_gr.models.invoice import DOCUMENT_TYPES

#: EU member states other than Greece.
EU_OTHER: frozenset[str] = frozenset(
    "AT BE BG CY CZ DE DK EE ES FI FR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split()
)

_SALES_TYPES = frozenset("1.1 1.2 1.3 1.4 1.5 1.6 2.1 2.2 2.3 2.4 5.1 5.2".split())
_NOT_ISSUED_INVOICES = frozenset(
    t for t in DOCUMENT_TYPES if t.split(".")[0] in {"13", "14", "15", "16", "17"}
)
_RETAIL_OR_RECEIPTS = frozenset("8.2 8.4 8.5 8.6 11.1 11.2 11.4 11.5".split())

_BASIS_MANDATE = (
    "Law 4308/2014 art. 14(1) and art. 15(4) (Law 5222/2025, arts. 239 and 240): authentic only "
    "through a licensed provider or AADE's timologio application."
)


class Channel(StrEnum):
    ERP_ALLOWED = "erp_allowed"
    PROVIDER_ONLY = "provider_only"
    UNDETERMINED = "undetermined"


class ChannelDecision(BaseModel):
    channel: Channel
    legal_basis: str
    document_type: str
    counterpart_country: str | None = None


def determine_issuing_channel(
    document_type: str,
    counterpart_country: str | None = None,
    counterpart_is_public_sector: bool = False,
) -> ChannelDecision:
    """Resolve the issuing channel of one document. Unsettled cases are ``undetermined``."""
    country = counterpart_country.strip().upper() if counterpart_country else None
    if country == "EL":
        country = "GR"

    def decide(channel: Channel, basis: str) -> ChannelDecision:
        return ChannelDecision(
            channel=channel,
            legal_basis=basis,
            document_type=document_type,
            counterpart_country=country,
        )

    if document_type not in DOCUMENT_TYPES:
        return decide(Channel.UNDETERMINED, "Unknown document type.")
    if counterpart_is_public_sector:
        return decide(Channel.PROVIDER_ONLY, "Public contracts, art. 14(1)(c). " + _BASIS_MANDATE)
    if document_type in _SALES_TYPES:
        if country is None:
            return decide(Channel.UNDETERMINED, "Counterpart country is needed.")
        if country == "GR":
            return decide(Channel.PROVIDER_ONLY, "Domestic B2B, art. 14(1)(a). " + _BASIS_MANDATE)
        if country in EU_OTHER:
            return decide(
                Channel.ERP_ALLOWED,
                "Intra-EU recipient: outside art. 14(1)(a) to (c), e-invoicing is optional.",
            )
        return decide(
            Channel.PROVIDER_ONLY, "Non-EU non-retail recipient, art. 14(1)(b). " + _BASIS_MANDATE
        )
    if document_type in _RETAIL_OR_RECEIPTS:
        return decide(
            Channel.ERP_ALLOWED,
            "Retail document or receipt, outside art. 14(1). Separate rules on fiscal devices "
            "and retail issuance apply and are not evaluated.",
        )
    if document_type in _NOT_ISSUED_INVOICES:
        return decide(
            Channel.ERP_ALLOWED,
            "Expense record or adjustment entry, not an invoice issued to a customer "
            "[Inference]. [NEED: Α.1138/2020 consolidated] for the types the ERP channel keeps.",
        )
    if document_type.startswith(("9.", "10.")):
        return decide(
            Channel.UNDETERMINED,
            "Delivery or quantity receipt note: [NEED: Α.1122/2024 and Α.1123/2024].",
        )
    return decide(
        Channel.UNDETERMINED,
        "Whether this type falls under art. 14(1) is not settled by the available texts: "
        "[NEED: Α.1128/2025 and Α.1138/2020 consolidated].",
    )
