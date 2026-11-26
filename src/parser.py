"""Pure HTTP/XML/HTML parser for Spain (PLACSP CODICE Atom) & LATAM public procurement notices."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from urllib.parse import urljoin
from bs4 import BeautifulSoup

AMOUNT_RE = re.compile(
    r"(?:EUR|USD|ARS|CLP|MXN|\$|€)\s*([0-9]{1,3}(?:[.,][0-9]{3})*(?:[.,][0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)",
    re.IGNORECASE,
)
EXPEDIENTE_RE = re.compile(
    r"\b(?:EXP|EXPEDIENTE|LICITACI[OÓ]N|PROCESO|ID)[:\sN°º\-]*([A-Z0-9\-/]{4,32})\b",
    re.IGNORECASE,
)


def matches_keywords(text: str, keywords: list[str]) -> bool:
    if not keywords:
        return True
    low = text.lower()
    return any(k.strip().lower() in low for k in keywords if k.strip())


def parse_procurement_payload(raw_text: str, source_url: str, keywords: list[str] | None = None) -> list[dict]:
    kw = keywords or []
    stripped = raw_text.lstrip()
    if stripped.startswith("<?xml") or "<feed" in stripped[:400] or "<rss" in stripped[:400]:
        return _parse_xml_feed(stripped, source_url, kw)
    return _parse_html_table_or_cards(raw_text, source_url, kw)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _parse_xml_feed(xml_str: str, source_url: str, keywords: list[str]) -> list[dict]:
    items: list[dict] = []
    try:
        root = ET.fromstring(xml_str)
    except ET.ParseError:
        return items

    entries = [el for el in root.iter() if _local_name(el.tag) in ("entry", "item")]
    for entry in entries:
        title = ""
        summary = ""
        link = source_url
        tender_id = ""
        updated = ""
        buyer = ""
        budget = ""
        currency = ""
        cpv_codes: list[str] = []

        for child in entry.iter():
            ln = _local_name(child.tag)
            txt = (child.text or "").strip()
            if ln == "title" and not title and txt:
                title = txt
            elif ln in ("summary", "description") and not summary and txt:
                summary = BeautifulSoup(txt, "html.parser").get_text(" ", strip=True)
            elif ln == "id" and not tender_id and txt:
                tender_id = txt.rsplit("/", 1)[-1]
            elif ln in ("updated", "pubdate", "issuedate") and not updated and txt:
                updated = txt
            elif ln == "link":
                href = child.attrib.get("href") or txt
                if href:
                    link = urljoin(source_url, href)
            elif ln in ("partyname", "locatedparty") or (ln == "name" and not buyer and child is not entry):
                if txt and len(txt) > 2 and txt != title:
                    buyer = buyer or txt
            elif ln in ("totalamount", "taxexclusiveamount", "estimatedoverallcontractamount") and txt:
                budget = budget or txt
                currency = currency or child.attrib.get("currencyID", "EUR")
            elif ln == "itemclassificationcode" and txt:
                cpv_codes.append(txt)
            elif ln == "contractfolderid" and txt:
                tender_id = txt

        blob = f"{title} {summary} {buyer} {tender_id}"
        if not matches_keywords(blob, keywords):
            continue

        if not budget:
            m = AMOUNT_RE.search(blob)
            if m:
                budget = m.group(1)

        items.append({
            "tender_id": tender_id or title[:40],
            "title": title,
            "buyer": buyer,
            "budget": budget,
            "currency": currency,
            "cpv_codes": sorted(set(cpv_codes)),
            "published_at": updated,
            "url": link,
            "summary": summary[:500],
            "source_feed": source_url,
        })
    return items


def _parse_html_table_or_cards(html: str, source_url: str, keywords: list[str]) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    items: list[dict] = []

    for row in soup.select("table tr, article, .tender-row, .licitacion-item"):
        cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "h2", "h3", "p", "span"])]
        text = " | ".join(c for c in cells if c)
        if len(text) < 18 or row.find("th"):
            continue
        if not matches_keywords(text, keywords):
            continue

        a_tag = row.find("a", href=True)
        link = urljoin(source_url, str(a_tag["href"])) if a_tag else source_url
        title = a_tag.get_text(" ", strip=True) if a_tag else (cells[0] if cells else text[:100])

        id_match = EXPEDIENTE_RE.search(text)
        amt_match = AMOUNT_RE.search(text)
        items.append({
            "tender_id": id_match.group(1) if id_match else link.rsplit("/", 1)[-1][:36],
            "title": title[:200],
            "buyer": cells[1][:120] if len(cells) > 1 else "",
            "budget": amt_match.group(1) if amt_match else "",
            "currency": "",
            "cpv_codes": [],
            "published_at": "",
            "url": link,
            "summary": text[:400],
            "source_feed": source_url,
        })
    return items
