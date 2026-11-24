"""Tests for Shopify JSON and Google Merchant Center XML/TSV catalog importers."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from egeo.cli import app
from egeo.io.importers import (
    import_catalog_feed,
    import_merchant_tsv,
    import_merchant_xml,
    import_shopify_json,
)

runner = CliRunner()


def test_import_shopify_json(tmp_path: Path) -> None:
    shopify_payload = {
        "products": [
            {
                "id": 987654,
                "handle": "alpine-insulated-bottle",
                "title": "Alpine 750ml Insulated Stainless Bottle",
                "vendor": "AlpineGear",
                "product_type": "Water Bottles",
                "tags": "bpa-free, insulated, outdoor",
                "body_html": "<p>Double-wall <strong>18/8 stainless steel</strong>.</p><ul><li>Keeps cold 24h</li><li>Dishwasher-safe</li></ul>",
                "variants": [{"sku": "AG-750-BLK", "price": "34.90", "grams": 320}],
                "options": [{"name": "Color", "values": ["Matte Black", "Forest Green"]}],
            }
        ]
    }
    src = tmp_path / "products.json"
    src.write_text(json.dumps(shopify_payload), encoding="utf-8")

    listings = import_shopify_json(src)
    assert len(listings) == 1
    p = listings[0]
    assert p.id == "alpine-insulated-bottle"
    assert p.brand == "AlpineGear"
    assert p.price == 34.9
    assert "18/8 stainless steel" in p.description
    assert "<strong>" not in p.description
    assert p.specs["weight"] == "320 g"
    assert p.specs["sku"] == "AG-750-BLK"
    assert p.specs["color"] == ["Matte Black", "Forest Green"]


def test_import_google_merchant_xml(tmp_path: Path) -> None:
    xml_feed = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0" xmlns:g="http://base.google.com/ns/1.0">
      <channel>
        <item>
          <g:id>SKU-42</g:id>
          <g:title>Nordic 2-Slice Steel Toaster</g:title>
          <g:description><![CDATA[<p>Brushed steel with 38 mm slots.</p>]]></g:description>
          <g:link>https://example.com/toaster</g:link>
          <g:price>79.50 EUR</g:price>
          <g:brand>NordicHome</g:brand>
          <g:material>Stainless Steel</g:material>
          <g:product_detail>
            <g:attribute_name>Power</g:attribute_name>
            <g:attribute_value>950 W</g:attribute_value>
          </g:product_detail>
        </item>
      </channel>
    </rss>
    """
    src = tmp_path / "merchant.xml"
    src.write_text(xml_feed, encoding="utf-8")

    listings = import_merchant_xml(src)
    assert len(listings) == 1
    p = listings[0]
    assert p.id == "SKU-42"
    assert p.price == 79.5
    assert p.currency == "EUR"
    assert p.brand == "NordicHome"
    assert p.specs["material"] == "Stainless Steel"
    assert p.specs["power"] == "950 W"
    assert p.url == "https://example.com/toaster"


def test_import_google_merchant_tsv_and_cli(tmp_path: Path) -> None:
    tsv = (
        "id\ttitle\tdescription\tprice\tbrand\tmaterial\tlink\n"
        "M-1\tCast Iron Skillet 28cm\tPre-seasoned cast iron pan.\t64.00 EUR\tHearthPro\tCast Iron\thttps://example.com/pan\n"
        "M-2\tSteel Saucepan 2L\tTri-ply stainless saucepan.\t52.00 EUR\tHearthPro\tStainless Steel\thttps://example.com/pot\n"
    )
    src = tmp_path / "feed.tsv"
    src.write_text(tsv, encoding="utf-8")

    listings = import_merchant_tsv(src)
    assert len(listings) == 2
    assert listings[0].id == "M-1"
    assert listings[0].price == 64.0

    # Auto-detect via CLI
    out_json = tmp_path / "out.json"
    res = runner.invoke(app, ["import-feed", "--source", str(src), "--limit", "1", "--out", str(out_json)])
    assert res.exit_code == 0, res.output
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["id"] == "M-1"
    assert len(import_catalog_feed(src)) == 2
