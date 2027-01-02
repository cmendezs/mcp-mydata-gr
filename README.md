# mcp-mydata-gr 🇬🇷

[English](README.md) | [Ελληνικά](README.el.md)

<!-- mcp-name: io.github.cmendezs/mcp-mydata-gr -->

![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)
[![PyPI version](https://img.shields.io/pypi/v/mcp-mydata-gr.svg)](https://pypi.org/project/mcp-mydata-gr/)
[![Python](https://img.shields.io/pypi/pyversions/mcp-mydata-gr.svg)](https://pypi.org/project/mcp-mydata-gr/)

## Introduction

A Python MCP server for Greek e-invoicing on **AADE myDATA v2.0.2**. It builds and validates
`InvoicesDoc` XML, checks what a licensed provider returns, and calls the 18 methods of the AADE
ERP and digital delivery note APIs. It is built on
[**mcp-einvoicing-core**](https://github.com/cmendezs/mcp-einvoicing-core), the shared base
library for e-invoicing MCP servers.

**Which channel issues what.** Under Law 4308/2014 as amended by Law 5222/2025 and decision
Α.1197/2026, domestic B2B invoices, invoices to non-EU recipients outside retail, and public
sector invoices are authentic only when issued through a licensed provider or AADE's
`timologio` application. This package targets the regime from 1 February 2027 and implements
nothing for the transition period. For those invoices it prepares the file and verifies the
result; issuing stays with your provider.

**Status.** All AADE calls are tested against mocked responses only. No sandbox round trip has
been run yet.

## Installation

```bash
uvx mcp-mydata-gr
```

```bash
git clone https://github.com/cmendezs/mcp-mydata-gr.git
cd mcp-mydata-gr
uv sync --all-extras
```

## Configuration

| Variable | Required | Meaning |
|---|---|---|
| `MYDATA_USER_ID` | for AADE calls | myDATA user name (`aade-user-id`) |
| `MYDATA_SUBSCRIPTION_KEY` | for AADE calls | subscription key (`ocp-apim-subscription-key`) |
| `MYDATA_ENVIRONMENT` | no | `sandbox` (default) or `production` |

The offline tools work without credentials.

## Claude Desktop integration

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "mydata-gr": {
      "command": "uvx",
      "args": [
        "mcp-mydata-gr"
      ],
      "env": {
        "MYDATA_USER_ID": "your-aade-user-id",
        "MYDATA_SUBSCRIPTION_KEY": "your-subscription-key",
        "MYDATA_ENVIRONMENT": "sandbox"
      }
    }
  }
}
```

## Cursor integration

Add the same block to either file, then reload Cursor:

- Global: `~/.cursor/mcp.json`
- Project: `.cursor/mcp.json`

```json
{
  "mcpServers": {
    "mydata-gr": {
      "command": "uvx",
      "args": [
        "mcp-mydata-gr"
      ],
      "env": {
        "MYDATA_USER_ID": "your-aade-user-id",
        "MYDATA_SUBSCRIPTION_KEY": "your-subscription-key",
        "MYDATA_ENVIRONMENT": "sandbox"
      }
    }
  }
}
```

## Kiro integration

Add to either file. Kiro reloads MCP configuration on save.

- Global: `~/.kiro/settings/mcp.json`
- Workspace: `.kiro/settings/mcp.json`

```json
{
  "mcpServers": {
    "mydata-gr": {
      "command": "uvx",
      "args": [
        "mcp-mydata-gr"
      ],
      "env": {
        "MYDATA_USER_ID": "${MYDATA_USER_ID}",
        "MYDATA_SUBSCRIPTION_KEY": "${MYDATA_SUBSCRIPTION_KEY}",
        "MYDATA_ENVIRONMENT": "sandbox"
      },
      "disabled": false,
      "autoApprove": []
    }
  }
}
```

Security tip: keep secrets out of this file with `"VAR_NAME": "${VAR_NAME}"` interpolation.

## Available tools

### Offline

- `gr__get_supported_scope`: what the server covers and what it leaves out
- `gr__determine_issuing_channel`: which channel may issue a document: `erp_allowed`, `provider_only` or `undetermined`, with the legal basis
- `gr__build_invoice`: builds and validates `InvoicesDoc` XML, `provider` or `erp` profile
- `gr__validate_invoice`: XSD and offline business rules, with AADE error codes
- `gr__list_classification_options`: classification categories and E3 types per document type
- `gr__verify_provider_receipt`: checks that a returned document has a MARK and that every element matches what was built
- `gr__render_qr_png`: a `qrUrl` as a PNG

### Submit

- `gr__submit_document`: SendInvoices, only for documents the ERP channel may issue
- `gr__cancel_document`: CancelInvoice
- `gr__submit_income_classification`: SendIncomeClassification
- `gr__submit_expenses_classification`: SendExpensesClassification
- `gr__submit_payment_methods`: SendPaymentsMethod

### Retrieve

- `gr__fetch_received_documents`: RequestDocs
- `gr__fetch_transmitted_documents`: RequestTransmittedDocs
- `gr__fetch_income`: RequestMyIncome
- `gr__fetch_expenses`: RequestMyExpenses
- `gr__fetch_vat_info`: RequestVatInfo
- `gr__fetch_e3_info`: RequestE3Info

### Digital delivery note

- `gr__register_transfer`: RegisterTransfer
- `gr__confirm_delivery_outcome`: ConfirmDeliveryOutcome
- `gr__reject_delivery_note`: RejectDeliveryNote
- `gr__get_delivery_note_status`: GetDeliveryNoteStatus
- `gr__generate_group_qr`: GenerateGroupQRCode
- `gr__get_group_qr_details`: RequestGroupQRDetails
- `gr__confirm_delivery_return`: ConfirmDeliveryReturn

## Confirmation and safety

- Every tool that changes state at AADE first returns `awaiting_confirmation`. The second call
  carries the token, which is bound to the exact request and environment.
- Submissions are never retried automatically. Sending an identical document again through the
  ERP API cancels the earlier one. After a network or server error, or an answer that cannot
  be read, the result says `outcome: unknown`: check with AADE before sending again.
- A document issued through a provider cannot be cancelled with `gr__cancel_document`
  (AADE error 249).

## Architecture

`GRInvoice` subclasses `InvoiceDocument` from `mcp_einvoicing_core.models`, because myDATA has
no EN 16931 lineage. XSD validation, the HTTP client, the confirmation gate, QR rendering and
untrusted-content marking come from core. The bundled AADE schemas are used unchanged.

Two output profiles exist. `provider` is validated against
`InvoicesDoc-v2.0.2_aade_detailed.xsd`, needs item codes and descriptions, and carries no
classifications. `erp` is validated against `InvoicesDoc-v2.0.2.xsd`. Offline validation covers
a subset of AADE's rules, so a valid result is not acceptance.

The `erp` profile writes `itemDescr` only on delivery notes, invoices that are also delivery
notes and tax free documents, writes `itemCode` only on the first two, and does not write the
address of a Greek issuer. The result's `warnings` names what was left out. The `provider`
profile keeps all three.

Not supported yet, and refused: types 8.6, 10.1 and 10.2, fuel invoices and measurement unit 7,
whose mandatory elements cannot be written. VAT classifications (`VAT_*`) are sent as given and
not checked.

## Vendor neutrality

This server implements the standard itself: it builds and validates the document locally, and
your credentials stay in your infrastructure. It is not a client for a commercial invoicing
platform. For mandated invoices a licensed provider must issue the document, and this server
hands it a validated file; ERP and delivery note calls go straight to AADE.

## Supported standards

- myDATA REST API 2.0.2 (ERP users and digital delivery note) and XSD set 2.0.2
- Law 4308/2014 art. 14 and 15, as amended by Law 5222/2025 arts. 239 and 240
- Decisions Α.1197/2026 and Α.1198/2026

Not covered: transmission to a provider, the `myDataProvider` API, public sector
EN 16931/Peppol output, `timologio`. Open questions are listed in
[`specs/README.md`](specs/README.md).

## Tests

```bash
uv run pytest
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Other e-invoicing MCP servers

| Country | Server |
|---------|--------|
| 🌍 Global | [mcp-einvoicing-core](https://github.com/cmendezs/mcp-einvoicing-core) |
| 🇧🇪 Belgium | [mcp-einvoicing-be](https://github.com/cmendezs/mcp-einvoicing-be) |
| 🇧🇷 Brazil | [mcp-nfe-br](https://github.com/cmendezs/mcp-nfe-br) |
| 🇭🇷 Croatia | [mcp-eracun-hr](https://github.com/cmendezs/mcp-eracun-hr) |
| 🇫🇷 France | [mcp-facture-electronique-fr](https://github.com/cmendezs/mcp-facture-electronique-fr) |
| 🇩🇪 Germany | [mcp-einvoicing-de](https://github.com/cmendezs/mcp-einvoicing-de) |
| 🇬🇷 Greece | [mcp-mydata-gr](https://github.com/cmendezs/mcp-mydata-gr) |
| 🇮🇳 India | [mcp-einvoicing-in](https://github.com/cmendezs/mcp-einvoicing-in) |
| 🇮🇹 Italy | [mcp-fattura-elettronica-it](https://github.com/cmendezs/mcp-fattura-elettronica-it) |
| 🇲🇽 Mexico | [mcp-cfdi-mx](https://github.com/cmendezs/mcp-cfdi-mx) |
| 🇴🇲 Oman | [mcp-fawtara-om](https://github.com/cmendezs/mcp-fawtara-om) |
| 🇵🇱 Poland | [mcp-ksef-pl](https://github.com/cmendezs/mcp-ksef-pl) |
| 🇷🇴 Romania | [mcp-efactura-ro](https://github.com/cmendezs/mcp-efactura-ro) |
| 🇸🇦 Saudi Arabia | [mcp-zatca-sa](https://github.com/cmendezs/mcp-zatca-sa) |
| 🇸🇬 Singapore | [mcp-invoicenow-sg](https://github.com/cmendezs/mcp-invoicenow-sg) |
| 🇸🇰 Slovakia | [mcp-elektronicka-faktura-sk](https://github.com/cmendezs/mcp-elektronicka-faktura-sk) |
| 🇪🇸 Spain | [mcp-facturacion-electronica-es](https://github.com/cmendezs/mcp-facturacion-electronica-es) |
| 🇦🇪 United Arab Emirates | [mcp-einvoicing-ae](https://github.com/cmendezs/mcp-einvoicing-ae) |

## License

This project is licensed under the **Apache 2.0** license: see [LICENSE](LICENSE) for details.
For the full version history, see [CHANGELOG.md](CHANGELOG.md).
