# mcp-mydata-gr: specification assets

Normative source material for Greek myDATA, as published by AADE and the Government Gazette.

## Directory layout

- `api/`: AADE API descriptions and the classification combinations workbook
- `xsd/`: the v2.0.2 schema set, unchanged, with its ZIP
- `law/`: laws and decisions

## Sources and versions

| Standard | Version | Authority URL | Retrieved |
|---|---|---|---|
| myDATA REST API, ERP users (`api/`) | 2.0.2 | https://www.aade.gr/mydata | 2026-12-30 |
| myDATA REST API, providers (`api/`) | 2.0.2 | https://www.aade.gr/mydata | 2026-12-30 |
| myDATA REST API, digital delivery note (`api/`) | 2.0.2 | https://www.aade.gr/mydata | 2026-12-30 |
| Classification combinations workbook (`api/`) | 2.0.2 | https://www.aade.gr/mydata | 2026-12-30 |
| XSD set (`xsd/`) | 2.0.2 | https://www.aade.gr/mydata | 2026-12-30 |
| Law 5222/2025 (`law/`), arts. 239 and 240 | ΦΕΚ Α 134 | https://www.et.gr | 2026-12-30 |
| Law 4972/2022 (`law/`) | | https://www.et.gr | 2026-12-30 |
| Law 5104/2024 (`law/`) | | https://www.et.gr | 2026-12-30 |
| Α.1197/2026 and Α.1198/2026 (`law/`) | ΦΕΚ Β 5905, 30.09.2026 | https://www.et.gr | 2026-12-30 |

All files were supplied by the maintainer. The authority URLs are the publishers' sites and
were not fetched from them for this table.

## Notes on the supplied files

- `xsd/expensesClassification-v2.0.2 1.xsd` duplicates `expensesClassification-v2.0.2.xsd` by name.
  The one without the suffix is bundled.
- `xsd/GenerateGroupQRCodeResponse -v2.0.2.xsd` has a space in its file name, as published.
- The two-page Law 4972 printout (`ΝΟΜΟΣ 4972_2022.pdf`) is a cover page only.
- RequestDocs and RequestTransmittedDocs: the URL template names `counterVatNumber`, the
  parameter table names `receiverVatNumber`. This package sends `receiverVatNumber`.
- ECRToken: the API description names a `Signature` element, the XSD names `SigningAuthor` and
  `SessionNumber`. This package follows the XSD.
- Delivery note methods: the sandbox URLs in the description carry no `/myDATA` segment.

## Pending specs

| Document | Status | Effect |
|---|---|---|
| Α.1128/2025, consolidated | `[NEED:]` | first period scope and exemptions; some types stay `undetermined` |
| Α.1138/2020, consolidated | `[NEED:]` | which types the ERP channel keeps from February 2027 |
| Α.1122/2024 and Α.1123/2024 | `[NEED:]` | delivery note types stay `undetermined` |
| VAT Code, Law 5144/2024 | `[NEED:]` | rate and exemption conditions are not checked |
| Official AFM format and check digit | `[NEED:]` | only the 9-digit shape is checked |
| A licensed provider's API specification | `[NEED:]` | no provider transport |
| AADE sandbox credentials | `[NEED:]` | live calls are untested |
