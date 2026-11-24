"""Catalog feed importers for Shopify JSON and Google Merchant Center (XML / TSV)."""

from __future__ import annotations

import csv
import html
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from egeo.contracts.models import ProductListing, SpecValue

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_PRICE_RE = re.compile(r"([0-9]+(?:[.,][0-9]+)?)\s*([A-Za-z]{3})?")


def _strip_html(raw: str) -> str:
    """Convert basic HTML product descriptions into clean plain text."""
    if not raw:
        return ""
    text = re.sub(r"<\s*(?:br|/p|/li|/div)\s*/?>", "\n", raw, flags=re.IGNORECASE)
    text = re.sub(r"<\s*li[^>]*>", "- ", text, flags=re.IGNORECASE)
    text = _HTML_TAG_RE.sub("", text)
    text = html.unescape(text)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def _parse_price(raw: Any, default_currency: str = "EUR") -> tuple[float | None, str]:
    if raw is None or raw == "":
        return None, default_currency
    if isinstance(raw, (int, float)):
        return float(raw), default_currency
    match = _PRICE_RE.search(str(raw).strip())
    if not match:
        return None, default_currency
    amount = float(match.group(1).replace(",", "."))
    currency = (match.group(2) or default_currency).upper()
    return amount, currency


def import_shopify_json(
    path: str | Path,
    *,
    default_currency: str = "EUR",
    limit: int | None = None,
) -> list[ProductListing]:
    """Import products from a Shopify `/products.json` or Admin API JSON export."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        if "products" in raw and isinstance(raw["products"], list):
            items = raw["products"]
        elif "product" in raw and isinstance(raw["product"], dict):
            items = [raw["product"]]
        else:
            items = [raw]
    elif isinstance(raw, list):
        items = raw
    else:
        raise ValueError("Unsupported Shopify JSON structure.")

    listings: list[ProductListing] = []
    for item in items[:limit]:
        pid = str(item.get("handle") or item.get("id") or f"shopify_{len(listings) + 1}")
        title = str(item.get("title") or pid).strip()
        description = _strip_html(str(item.get("body_html") or item.get("description") or title))
        brand = str(item["vendor"]).strip() if item.get("vendor") else None

        variants = item.get("variants") or []
        first_var = variants[0] if isinstance(variants, list) and variants else {}
        price, currency = _parse_price(first_var.get("price"), default_currency=default_currency)

        specs: dict[str, SpecValue] = {}
        if item.get("product_type"):
            specs["product_type"] = str(item["product_type"]).strip()
        if first_var.get("sku"):
            specs["sku"] = str(first_var["sku"]).strip()
        if first_var.get("grams"):
            specs["weight"] = f"{first_var['grams']} g"
        elif first_var.get("weight") and first_var.get("weight_unit"):
            specs["weight"] = f"{first_var['weight']} {first_var['weight_unit']}"

        for opt in item.get("options") or []:
            if isinstance(opt, dict) and opt.get("name") and opt.get("values"):
                name = str(opt["name"]).strip()
                if name.lower() != "title":
                    vals = [str(v) for v in opt["values"]]
                    specs[name.lower().replace(" ", "_")] = vals if len(vals) > 1 else vals[0]

        tags = item.get("tags")
        if isinstance(tags, str) and tags.strip():
            specs["tags"] = [t.strip() for t in tags.split(",") if t.strip()]
        elif isinstance(tags, list) and tags:
            specs["tags"] = [str(t).strip() for t in tags if str(t).strip()]

        listings.append(
            ProductListing(
                id=pid,
                title=title,
                description=description or title,
                specs=specs,
                price=price,
                currency=currency,
                brand=brand,
                url=item.get("url"),
                metadata={"source": "shopify"},
            )
        )
    return listings


def _xml_text(elem: ET.Element, local_names: tuple[str, ...]) -> str | None:
    for child in elem:
        tag = child.tag.split("}", 1)[-1].lower()
        if tag in local_names and child.text and child.text.strip():
            return child.text.strip()
    return None


def import_merchant_xml(
    path: str | Path,
    *,
    default_currency: str = "EUR",
    limit: int | None = None,
) -> list[ProductListing]:
    """Import products from a Google Merchant Center RSS/Atom XML feed."""
    tree = ET.parse(Path(path))
    root = tree.getroot()
    items = [
        el
        for el in root.iter()
        if el.tag.split("}", 1)[-1].lower() in {"item", "entry"}
    ]

    listings: list[ProductListing] = []
    for item in items[:limit]:
        pid = _xml_text(item, ("id", "mpn", "gtin")) or f"gmc_{len(listings) + 1}"
        title = _xml_text(item, ("title",)) or pid
        desc_raw = _xml_text(item, ("description", "summary")) or title
        description = _strip_html(desc_raw)
        brand = _xml_text(item, ("brand",))
        link = _xml_text(item, ("link",))
        price_raw = _xml_text(item, ("sale_price", "price"))
        price, currency = _parse_price(price_raw, default_currency=default_currency)

        specs: dict[str, SpecValue] = {}
        for attr in ("material", "color", "size", "condition", "product_type", "gtin", "mpn", "shipping_weight"):
            val = _xml_text(item, (attr,))
            if val:
                specs[attr] = val

        # Parse structured <g:product_detail> blocks
        for child in item:
            if child.tag.split("}", 1)[-1].lower() == "product_detail":
                attr_name = _xml_text(child, ("attribute_name",))
                attr_val = _xml_text(child, ("attribute_value",))
                if attr_name and attr_val:
                    specs[attr_name.lower().replace(" ", "_")] = attr_val

        listings.append(
            ProductListing(
                id=pid,
                title=title,
                description=description or title,
                specs=specs,
                price=price,
                currency=currency,
                brand=brand,
                url=link,
                metadata={"source": "google_merchant_xml"},
            )
        )
    return listings


def import_merchant_tsv(
    path: str | Path,
    *,
    default_currency: str = "EUR",
    limit: int | None = None,
) -> list[ProductListing]:
    """Import products from a Google Merchant Center tab-separated (.tsv/.txt) feed."""
    listings: list[ProductListing] = []
    with Path(path).open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        for idx, row in enumerate(reader, start=1):
            if limit is not None and len(listings) >= limit:
                break
            norm = {k.strip().lower(): (v.strip() if v else "") for k, v in row.items() if k}
            pid = norm.get("id") or f"gmc_{idx}"
            title = norm.get("title") or pid
            description = _strip_html(norm.get("description") or title)
            price, currency = _parse_price(
                norm.get("sale_price") or norm.get("price"), default_currency=default_currency
            )
            specs: dict[str, SpecValue] = {}
            for attr in ("material", "color", "size", "condition", "product_type", "gtin", "mpn", "shipping_weight"):
                if norm.get(attr):
                    specs[attr] = norm[attr]
            listings.append(
                ProductListing(
                    id=pid,
                    title=title,
                    description=description or title,
                    specs=specs,
                    price=price,
                    currency=currency,
                    brand=norm.get("brand") or None,
                    url=norm.get("link") or None,
                    metadata={"source": "google_merchant_tsv"},
                )
            )
    return listings


def import_catalog_feed(
    path: str | Path,
    *,
    fmt: str = "auto",
    default_currency: str = "EUR",
    limit: int | None = None,
) -> list[ProductListing]:
    """Auto-detect and import Shopify JSON or Google Merchant Center XML/TSV feeds."""
    p = Path(path)
    chosen = fmt.lower()
    if chosen == "auto":
        suffix = p.suffix.lower()
        if suffix == ".json":
            chosen = "shopify"
        elif suffix == ".xml":
            chosen = "merchant-xml"
        elif suffix in {".tsv", ".txt"}:
            chosen = "merchant-tsv"
        else:
            raise ValueError(
                f"Cannot auto-detect feed format for '{p.name}'. "
                "Specify fmt='shopify', 'merchant-xml', or 'merchant-tsv'."
            )

    if chosen == "shopify":
        return import_shopify_json(p, default_currency=default_currency, limit=limit)
    if chosen == "merchant-xml":
        return import_merchant_xml(p, default_currency=default_currency, limit=limit)
    if chosen == "merchant-tsv":
        return import_merchant_tsv(p, default_currency=default_currency, limit=limit)
    raise ValueError(f"Unsupported feed format: {fmt!r}")
