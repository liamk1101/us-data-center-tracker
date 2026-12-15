"""US Census Bureau, Value of Construction Put in Place (C30): the private "Data center" series.

National context only: one figure (seasonally adjusted annual rate, millions of dollars) for the latest
month. It never feeds a project field or a total. The spreadsheet is public domain; the Census API needs
a key, so the download is used instead. Only the small parsed result is committed
(data/sources/census_c30/latest.json).
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from datetime import datetime, timezone

from lxml import etree

from tracker import net
from tracker.config import DATA
from tracker.models import Source

URL = "https://www.census.gov/construction/c30/xlsx/privsatime.xlsx"
PAGE_URL = "https://www.census.gov/construction/c30/historical_data.html"
OUT = DATA / "sources" / "census_c30" / "latest.json"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
MONTHS = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}


def read_rows(content: bytes) -> list[dict[str, str]]:
    """The first worksheet as {column letter: text} per row. Read as plain XML, so no extra package."""
    z = zipfile.ZipFile(io.BytesIO(content))
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    shared = ["".join(si.itertext()) for si in etree.fromstring(z.read("xl/sharedStrings.xml"), parser).findall("m:si", NS)]
    rows = []
    for row in etree.fromstring(z.read("xl/worksheets/sheet1.xml"), parser).iterfind(".//m:row", NS):
        out = {}
        for c in row.findall("m:c", NS):
            v = c.find("m:v", NS)
            if v is None or v.text is None:
                continue
            out[re.match(r"[A-Z]+", c.get("r")).group()] = shared[int(v.text)] if c.get("t") == "s" else v.text
        rows.append(out)
    return rows


def parse(rows: list[dict[str, str]]) -> dict:
    """-> {"month": "2026-10", "value_musd_saar": 41234.0, "preliminary": True}. Raises ValueError if the
    table's layout is not the expected one (a changed layout must not publish a wrong figure)."""
    col = [k for r in rows[:12] for k, v in r.items() if " ".join(v.split()).lower() == "data center"]
    if len(set(col)) != 1:
        raise ValueError(f"expected one 'Data center' column, found {len(set(col))}")
    best = None
    for r in rows:
        m = re.match(r"^\s*([A-Z][a-z]{2})-(\d{2})\s*([pr]?)\s*$", r.get("A", ""))
        if not m or m.group(1) not in MONTHS or not r.get(col[0], "").strip():
            continue
        month = f"20{m.group(2)}-{MONTHS[m.group(1)]:02d}"
        if best is None or month > best["month"]:
            best = {"month": month, "value_musd_saar": float(r[col[0]]), "preliminary": m.group(3) == "p"}
    if best is None:
        raise ValueError("no monthly rows found")
    if not 1_000 <= best["value_musd_saar"] <= 1_000_000:
        raise ValueError(f"value out of range: {best['value_musd_saar']}")
    return best


def refresh(client) -> str:
    r = net.get(URL, client)
    r.raise_for_status()
    new = parse(read_rows(r.content))
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    if {k: old.get(k) for k in new} == new:
        return "unchanged"
    new["retrieved_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lm = r.headers.get("last-modified")
    new["file_last_modified"] = datetime.strptime(lm, "%a, %d %b %Y %H:%M:%S %Z").date().isoformat() if lm else None
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(new, indent=1, sort_keys=True), encoding="utf-8", newline="\n")
    return f"updated to {new['month']}"


def context() -> tuple[dict | None, Source | None]:
    """The manifest entry and its source, or (None, None) before the first download."""
    if not OUT.exists():
        return None, None
    d = json.loads(OUT.read_text(encoding="utf-8"))
    src = Source(
        id=f"src-census-c30-private-sa-{d['month']}", url=PAGE_URL, publisher="US Census Bureau",
        title="Value of Private Construction Put in Place, seasonally adjusted annual rate (C30), Data center column",
        pub_date=d.get("file_last_modified"), retrieved_at=datetime.fromisoformat(d["retrieved_at"]), tier=1,
        license="Public domain (US Government work)", kind="dataset",
    )
    return {"month": d["month"], "value_musd_saar": d["value_musd_saar"], "preliminary": d["preliminary"],
            "source_id": src.id}, src
