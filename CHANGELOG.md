# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

---

## [0.1.1] - 2027-01-02

### Breaking changes
Tool names and parameters are unchanged. The results are stricter.

- Refused because mandatory elements are not supported yet, in both profiles: types 8.6, 10.1
  and 10.2, fuel invoices (`fuel_invoice`) and `measurement_unit` 7.
- `gr__validate_invoice` and `gr__build_invoice` now refuse documents they accepted before:
  classifications that do not add up to the line net value, are duplicated, mix income and
  expenses or are not allowed for the type (305, 306, 308, 313, 314); reserved or forbidden
  values (212, 237, 239, 240, 241, 242, 246, 247, closed movement purposes, special invoice
  categories, `multipleConnectedMarks`, `documentIdNo`, `supplyAccountNo`).
- ERP profile, XML content: `itemDescr` and `itemCode` are written only where AADE accepts
  them, and the address of a Greek issuer is not written. `warnings` names what was left out.
- `gr__verify_provider_receipt` compares every element, text as text and amounts as decimals,
  and refuses files with several invoices or repeated line numbers. Values from the returned
  file in `differences` are marked untrusted.

### Added
- `warnings` on build, validate and submit results, including an issue date later than today.
- `ignored` on the receipt check: elements added by AADE or the provider.

### Fixed
- After a transport error or an unreadable answer, a state change reports `outcome: unknown`
  instead of raising, and a read returns `success: false`.
- A refused group QR code or read call is no longer reported as successful.
- A wrong `MYDATA_ENVIRONMENT` value returns a configuration error.

### Changed
- Requires `mcp-einvoicing-core>=1.46.1`.

---

## [0.1.0] - 2026-12-30

### Added
- 25 `gr__` tools for AADE myDATA v2.0.2: offline build and validation, ERP submission and
  retrieval, and the digital delivery note lifecycle.
- `provider` and `erp` output profiles, validated against the bundled AADE schemas.
- Issuing channel rules for the regime from 1 February 2027.

### Notes
- AADE calls are tested against mocked responses only.
