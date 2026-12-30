"""Convert AADE's classification combinations workbook into the bundled JSON file.

Usage:
    uv run --with openpyxl python scripts/build_classifications.py

One sheet per document type. Columns B and C hold income combinations, columns E and F
expense combinations. A category cell applies to the rows below it until the next one.
Cells that are not a code are kept as notes: they describe conditions this package does
not evaluate.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
_SOURCE = _ROOT / "specs" / "api" / "syndiasmoi_xaraktirismwn_v2.0.2_0.xlsx"
_TARGET = _ROOT / "src" / "mcp_mydata_gr" / "resources" / "classifications.json"
_CATEGORY = re.compile(r"^category\d(_\d+)?$")
_TYPE = re.compile(r"^(E3_\d{3}(_\d{3})?|VAT_\d{3}|NOT_VAT_295)$")


def _text(value: Any) -> str:
    return " ".join(str(value).split()) if value is not None else ""


def parse_sheet(rows: list[tuple[Any, ...]]) -> dict[str, Any]:
    """Parse one document-type sheet."""
    result: dict[str, Any] = {"income": {}, "expenses": {}, "notes": []}
    blocks = (("income", 1, 2), ("expenses", 4, 5))
    current: dict[str, str | None] = {"income": None, "expenses": None}
    for row in rows:
        for side, category_col, type_col in blocks:
            category = _text(row[category_col]) if len(row) > category_col else ""
            code = _text(row[type_col]) if len(row) > type_col else ""
            if _CATEGORY.match(category):
                current[side] = category
                result[side].setdefault(category, {"types": [], "notes": []})
            active = current[side]
            if not code or active is None:
                continue
            entry = result[side][active]
            if _TYPE.match(code):
                if code not in entry["types"]:
                    entry["types"].append(code)
            elif code not in entry["notes"]:
                entry["notes"].append(code)
    return result


def main() -> None:
    import openpyxl

    book = openpyxl.load_workbook(_SOURCE, data_only=True, read_only=True)
    types = {
        name: parse_sheet(list(book[name].iter_rows(values_only=True))) for name in book.sheetnames
    }
    payload = {"source": _SOURCE.name, "version": "2.0.2", "document_types": types}
    _TARGET.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(types)} document types written to {_TARGET.name}")


if __name__ == "__main__":
    main()
