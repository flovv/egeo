"""Input/output loaders and standalone HTML reporting."""

from egeo.io.loaders import (
    build_demo_dataset,
    export_demo_dataset,
    load_dataset,
    load_product,
    load_products,
    load_queries,
    save_json,
)
from egeo.io.report import render_html_report

__all__ = [
    "build_demo_dataset",
    "export_demo_dataset",
    "load_dataset",
    "load_product",
    "load_products",
    "load_queries",
    "render_html_report",
    "save_json",
]
