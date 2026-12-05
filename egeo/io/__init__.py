"""Input/output loaders, feed importers, and standalone HTML reporting."""

from egeo.io.importers import (
    import_catalog_feed,
    import_merchant_tsv,
    import_merchant_xml,
    import_shopify_json,
)
from egeo.io.loaders import (
    build_demo_dataset,
    build_demo_pretest_inputs,
    export_demo_dataset,
    load_dataset,
    load_product,
    load_products,
    load_queries,
    save_json,
)
from egeo.io.report import render_html_report, render_pretest_html_report

__all__ = [
    "build_demo_dataset",
    "build_demo_pretest_inputs",
    "export_demo_dataset",
    "import_catalog_feed",
    "import_merchant_tsv",
    "import_merchant_xml",
    "import_shopify_json",
    "load_dataset",
    "load_product",
    "load_products",
    "load_queries",
    "render_html_report",
    "render_pretest_html_report",
    "save_json",
]
