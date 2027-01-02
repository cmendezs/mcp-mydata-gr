# Tool reference — `mcp_mydata_gr`

This file is generated from the MCP server's tool registry by `scripts/gen_tool_reference.py`. Do not edit it by hand; run the script instead.

**Tools:** 25

## `gr__build_invoice`

Build and validate the InvoicesDoc XML of one document. Nothing is sent.

Read ``warnings``: the ERP profile leaves out values that AADE does not accept.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `invoice` | object | yes |  | GRInvoice as JSON: document_type, number (aa), series, date (YYYY-MM-DD), currency, seller and buyer {name, tax_id {country_code, identifier}, branch}, lines [{line_number, total_price (net), vat_category 1-10, vat_amount, description, item_code}], payment_methods [{type 1-8, amount}]. |
| `profile` | string | yes |  | 'provider' for a licensed provider, 'erp' for the AADE ERP API |

## `gr__cancel_document`

Cancel a document sent through the ERP channel (CancelInvoice).

A document issued through a licensed provider cannot be cancelled this way: AADE answers
with error 249. Issue a credit note through the provider.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `mark` | integer | yes |  | AADE MARK of the document |
| `entity_vat_number` | string | null | no | `None` | VAT number of the represented entity, if not the caller |
| `confirmation_token` | string | null | no | `None` | Token from the first call. Omit on the first call. |

## `gr__confirm_delivery_outcome`

Report the outcome of a delivery (ConfirmDeliveryOutcome).

PARTIAL is for the carrier only and needs delivered_packaging (error 814).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `qr_url` | string | yes |  | qrUrl of the delivery note |
| `outcome` | string | yes |  |  |
| `delivered_without_recipient` | boolean | null | no | `None` |  |
| `delivered_packaging` | array[object] | null | no | `None` | [{packaging_type 1-6, quantity, other_title}] |
| `confirmation_token` | string | null | no | `None` | Token from the first call. Omit on the first call. |

## `gr__confirm_delivery_return`

Confirm that returned goods of a delivery note came back (ConfirmDeliveryReturn).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `qr_url` | string | yes |  | qrUrl of the delivery note |
| `confirmation_token` | string | null | no | `None` | Token from the first call. Omit on the first call. |

## `gr__determine_issuing_channel`

Say which channel may issue a document: erp_allowed, provider_only or undetermined.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `document_type` | string | yes |  | myDATA document type, for example '1.1' |
| `counterpart_country` | string | null | no | `None` | ISO country code of the counterpart |
| `counterpart_is_public_sector` | boolean | no | `False` | General Government body |

## `gr__fetch_e3_info`

E3 income statement figures for a period (RequestE3Info).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `date_from` | string | yes |  | dd/MM/yyyy |
| `date_to` | string | yes |  | dd/MM/yyyy |
| `entity_vat_number` | string | null | no | `None` | Optional |
| `grouped_per_day` | boolean | no | `False` |  |
| `next_partition_key` | string | null | no | `None` | Optional |
| `next_row_key` | string | null | no | `None` | Optional |

## `gr__fetch_expenses`

Expense book entries for a period (RequestMyExpenses).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `date_from` | string | yes |  | dd/MM/yyyy |
| `date_to` | string | yes |  | dd/MM/yyyy |
| `counterpart_vat_number` | string | null | no | `None` | Optional |
| `entity_vat_number` | string | null | no | `None` | Optional |
| `invoice_type` | string | null | no | `None` | Optional |
| `next_partition_key` | string | null | no | `None` | Optional |
| `next_row_key` | string | null | no | `None` | Optional |

## `gr__fetch_income`

Income book entries for a period (RequestMyIncome).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `date_from` | string | yes |  | dd/MM/yyyy |
| `date_to` | string | yes |  | dd/MM/yyyy |
| `counterpart_vat_number` | string | null | no | `None` | Optional |
| `entity_vat_number` | string | null | no | `None` | Optional |
| `invoice_type` | string | null | no | `None` | Optional |
| `next_partition_key` | string | null | no | `None` | Optional |
| `next_row_key` | string | null | no | `None` | Optional |

## `gr__fetch_received_documents`

Documents others have filed with you as counterpart (RequestDocs).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `mark` | integer | no | `0` | Return documents with a MARK greater than this. 0 for all. |
| `date_from` | string | null | no | `None` | dd/MM/yyyy |
| `date_to` | string | null | no | `None` | dd/MM/yyyy |
| `entity_vat_number` | string | null | no | `None` | Optional |
| `counterpart_vat_number` | string | null | no | `None` | Optional |
| `invoice_type` | string | null | no | `None` | Optional |
| `max_mark` | integer | null | no | `None` |  |
| `next_partition_key` | string | null | no | `None` | Optional |
| `next_row_key` | string | null | no | `None` | Optional |

## `gr__fetch_transmitted_documents`

Documents you have filed (RequestTransmittedDocs).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `mark` | integer | no | `0` | Return documents with a MARK greater than this. 0 for all. |
| `date_from` | string | null | no | `None` | dd/MM/yyyy |
| `date_to` | string | null | no | `None` | dd/MM/yyyy |
| `entity_vat_number` | string | null | no | `None` | Optional |
| `counterpart_vat_number` | string | null | no | `None` | Optional |
| `invoice_type` | string | null | no | `None` | Optional |
| `max_mark` | integer | null | no | `None` |  |
| `next_partition_key` | string | null | no | `None` | Optional |
| `next_row_key` | string | null | no | `None` | Optional |

## `gr__fetch_vat_info`

VAT return input figures for a period (RequestVatInfo).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `date_from` | string | yes |  | dd/MM/yyyy |
| `date_to` | string | yes |  | dd/MM/yyyy |
| `entity_vat_number` | string | null | no | `None` | Optional |
| `grouped_per_day` | boolean | no | `False` |  |
| `next_partition_key` | string | null | no | `None` | Optional |
| `next_row_key` | string | null | no | `None` | Optional |

## `gr__generate_group_qr`

Create one QR code covering several delivery notes (GenerateGroupQRCode).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `qr_urls` | array[string] | yes |  | At least two delivery note qrUrls |
| `confirmation_token` | string | null | no | `None` | Token from the first call. Omit on the first call. |

## `gr__get_delivery_note_status`

Status and history of a delivery note (GetDeliveryNoteStatus).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `mark` | integer | null | no | `None` |  |
| `qr_url` | string | null | no | `None` |  |
| `issuer_vat_number` | string | null | no | `None` | Only together with mark |

## `gr__get_group_qr_details`

List the delivery notes of a group QR code (RequestGroupQRDetails).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `group_id` | string | yes |  |  |

## `gr__get_supported_scope`

Describe what this server covers for Greek myDATA, and what it does not.

_No parameters._

## `gr__list_classification_options`

List the classification categories and E3 types AADE lists for a document type.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `document_type` | string | yes |  | myDATA document type, for example '1.1' |
| `direction` | string | null | no | `None` | Omit for both |

## `gr__register_transfer`

Declare that goods of a delivery note start or continue moving (RegisterTransfer).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `qr_url` | string | yes |  | qrUrl of the delivery note |
| `vehicle_number` | string | yes |  |  |
| `transport_type` | integer | yes |  | 1 to 7 |
| `carrier_vat_number` | string | yes |  |  |
| `transfer_mark` | integer | null | no | `None` |  |
| `time_stamp` | string | null | no | `None` | ISO 8601 |
| `p_number` | string | null | no | `None` |  |
| `longitude` | number | null | no | `None` |  |
| `latitude` | number | null | no | `None` |  |
| `packagings` | array[object] | null | no | `None` | [{packaging_type 1-6, quantity, other_title}] |
| `confirmation_token` | string | null | no | `None` | Token from the first call. Omit on the first call. |

## `gr__reject_delivery_note`

Reject a delivery note, identified by qr_url or invoice_mark (RejectDeliveryNote).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `qr_url` | string | null | no | `None` |  |
| `invoice_mark` | integer | null | no | `None` |  |
| `rejection_reason` | string | null | no | `None` |  |
| `confirmation_token` | string | null | no | `None` | Token from the first call. Omit on the first call. |

## `gr__render_qr_png`

Render a myDATA qrUrl as a base64 PNG.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `qr_url` | string | yes |  | The qrUrl returned by AADE or the provider |
| `size_px` | integer | no | `200` | Image size in pixels, 100 to 1000 |

## `gr__submit_document`

Send one document to AADE (SendInvoices).

Refused without any network call unless the channel rules say erp_allowed. A document
identical to an earlier one cancels the earlier one at AADE. Values the ERP channel does
not accept are left out of the XML and named in ``warnings``.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `invoice` | object | yes |  | GRInvoice as JSON |
| `confirmation_token` | string | null | no | `None` | Token from the first call. Omit on the first call. |

## `gr__submit_expenses_classification`

Classify the expenses of a received document (SendExpensesClassification).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `invoice_mark` | integer | yes |  | AADE MARK of the document |
| `lines` | array[object] | null | no | `None` | [{line_number, classifications: [{classification_category, classification_type, amount, vat_amount, vat_category}]}] |
| `transaction_mode` | integer | null | no | `None` | 1 reject, 2 deviation, instead of lines |
| `entity_vat_number` | string | null | no | `None` | VAT number of the represented entity, if not the caller |
| `post_per_invoice` | boolean | no | `False` | Classify per invoice (postPerInvoice) |
| `confirmation_token` | string | null | no | `None` | Token from the first call. Omit on the first call. |

## `gr__submit_income_classification`

Classify the income of a document already at AADE (SendIncomeClassification).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `invoice_mark` | integer | yes |  | AADE MARK of the document |
| `lines` | array[object] | null | no | `None` | [{line_number, classifications: [{classification_category, classification_type, amount}]}] |
| `transaction_mode` | integer | null | no | `None` | 1 reject, 2 deviation, instead of lines |
| `entity_vat_number` | string | null | no | `None` | VAT number of the represented entity, if not the caller |
| `confirmation_token` | string | null | no | `None` | Token from the first call. Omit on the first call. |

## `gr__submit_payment_methods`

Send the payment methods of a document (SendPaymentsMethod).

At least one POS payment (type 7) is required (error 402).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `invoice_mark` | integer | yes |  | AADE MARK of the document |
| `payments` | array[object] | yes |  | [{type 1-8, amount, transaction_id, ecr_signing_author, ecr_session_number}] |
| `entity_vat_number` | string | null | no | `None` | VAT number of the represented entity, if not the caller |
| `confirmation_token` | string | null | no | `None` | Token from the first call. Omit on the first call. |

## `gr__validate_invoice`

Validate a structured invoice (XSD and business rules) or an XML file (XSD only).

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `profile` | string | yes |  | 'provider' for a licensed provider, 'erp' for the AADE ERP API |
| `invoice` | object | null | no | `None` | GRInvoice as JSON |
| `xml` | string | null | no | `None` | An InvoicesDoc XML, checked against the XSD only |

## `gr__verify_provider_receipt`

Check that the returned document has a MARK and matches the one that was built.

Every element is compared: amounts as decimals, the rest as text. Elements that AADE or
the provider adds are listed in ``ignored``. Each file must hold one invoice. Hashes
such as uid are reported, not recomputed.

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| `built_xml` | string | yes |  | The provider-ready XML that was handed to the provider |
| `returned_xml` | string | yes |  | The document the provider or AADE returned, as XML |
