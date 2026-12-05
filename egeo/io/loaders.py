"""JSON/CSV/directory loaders and built-in offline demo dataset builder."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from egeo.contracts.models import (
    ConstraintQuery,
    ConsumerPersona,
    DatasetBundle,
    ProductListing,
    SpecVariant,
)


def load_product(path: str | Path) -> ProductListing:
    """Load a single `ProductListing` from a JSON file."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return ProductListing.model_validate(data)


def load_products(path: str | Path) -> list[ProductListing]:
    """Load a list of `ProductListing` objects from JSON, JSONL, or CSV."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix == ".csv":
        products: list[ProductListing] = []
        with p.open("r", encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                specs = json.loads(row["specs"]) if row.get("specs") else {}
                exclusions = (
                    [x.strip() for x in row["exclusions"].split("|") if x.strip()]
                    if row.get("exclusions")
                    else []
                )
                price = float(row["price"]) if row.get("price") else None
                products.append(
                    ProductListing(
                        id=row["id"],
                        title=row["title"],
                        description=row["description"],
                        specs=specs,
                        exclusions=exclusions,
                        price=price,
                        currency=row.get("currency") or "EUR",
                        brand=row.get("brand") or None,
                        url=row.get("url") or None,
                    )
                )
        return products

    if suffix == ".jsonl":
        return [
            ProductListing.model_validate(json.loads(line))
            for line in p.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    raw = json.loads(p.read_text(encoding="utf-8"))
    items = raw if isinstance(raw, list) else raw.get("products", raw.get("competitors", []))
    return [ProductListing.model_validate(item) for item in items]


def load_queries(path: str | Path) -> list[ConstraintQuery]:
    """Load `ConstraintQuery` objects from JSON, JSONL, or CSV."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix == ".csv":
        queries: list[ConstraintQuery] = []
        with p.open("r", encoding="utf-8", newline="") as fh:
            for idx, row in enumerate(csv.DictReader(fh), start=1):
                queries.append(
                    ConstraintQuery(
                        id=row.get("id") or f"q_{idx:02d}",
                        text=row["text"],
                        category=row.get("category") or None,
                        hard_constraints=[
                            x.strip()
                            for x in (row.get("hard_constraints") or "").split("|")
                            if x.strip()
                        ],
                        soft_preferences=[
                            x.strip()
                            for x in (row.get("soft_preferences") or "").split("|")
                            if x.strip()
                        ],
                    )
                )
        return queries

    if suffix == ".jsonl":
        return [
            ConstraintQuery.model_validate(json.loads(line))
            for line in p.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    raw = json.loads(p.read_text(encoding="utf-8"))
    items = raw if isinstance(raw, list) else raw.get("queries", [])
    return [ConstraintQuery.model_validate(item) for item in items]


def load_dataset(path: str | Path) -> DatasetBundle:
    """Load a `DatasetBundle` from either a single JSON file or a directory.

    Directory convention:
      - `product.json` (target product)
      - `competitors.json` (or `.csv` / `.jsonl`)
      - `queries.json` (or `.csv` / `.jsonl`)
    """
    p = Path(path)
    if p.is_file():
        data = json.loads(p.read_text(encoding="utf-8"))
        return DatasetBundle.model_validate(data)

    if not p.is_dir():
        raise FileNotFoundError(f"Dataset path not found: {p}")

    target_file = p / "product.json"
    comp_file = next(
        (p / name for name in ("competitors.json", "competitors.jsonl", "competitors.csv") if (p / name).exists()),
        None,
    )
    query_file = next(
        (p / name for name in ("queries.json", "queries.jsonl", "queries.csv") if (p / name).exists()),
        None,
    )
    if not target_file.exists() or comp_file is None or query_file is None:
        raise FileNotFoundError(
            f"Dataset directory '{p}' must contain product.json, competitors.(json|jsonl|csv), "
            "and queries.(json|jsonl|csv)."
        )
    return DatasetBundle(
        target=load_product(target_file),
        competitors=load_products(comp_file),
        queries=load_queries(query_file),
    )


def save_json(obj: Any, path: str | Path) -> Path:
    """Serialize a Pydantic model or JSON-compatible structure to disk."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    if hasattr(obj, "model_dump"):
        payload = obj.model_dump(mode="json")
    else:
        payload = obj
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def build_demo_dataset() -> DatasetBundle:
    """Return a realistic offline e-commerce demo bundle (1 target + 9 competitors + 12 queries).

    The target product starts with typical vague agency storytelling copy while its structured
    PIM specs hold strong factual differentiators (German X50CrMoV15 steel, dishwasher-safe,
    10-year warranty, full tang, under 120 EUR).
    """
    target = ProductListing(
        id="solingen_pro_set",
        title="SolingenCraft Kitchen Knife Set",
        brand="SolingenCraft",
        price=119.0,
        currency="EUR",
        description=(
            "Elevate every evening meal into a culinary journey inspired by generations of "
            "passionate craftsmanship. Designed to bring warmth, joy, and effortless elegance "
            "to your modern kitchen table, these knives turn ordinary cooking into pure art."
        ),
        specs={
            "blade_steel": "German X50CrMoV15 high-carbon stainless steel (56 HRC)",
            "pieces": "5 pieces (20 cm chef knife, 20 cm bread knife, 16 cm utility, 10 cm paring, beechwood block)",
            "construction": "Full-tang forged bolster",
            "handle_material": "POM riveted ergonomic handle",
            "maintenance": "Dishwasher-safe (hand-wash recommended for longest edge retention)",
            "warranty": "10-year manufacturer warranty",
            "origin": "Made in Solingen, Germany",
            "weight_chef_knife": "210 g",
        },
        exclusions=[
            "Not suitable for cutting frozen bones or hard squash rinds",
            "Knife block does not include built-in sharpener",
        ],
    )

    competitors = [
        ProductListing(
            id="comp_nordblade",
            title="NordBlade 6-Piece Stainless Chef Knife Set",
            brand="NordBlade",
            price=139.0,
            currency="EUR",
            description=(
                "Best for home cooks seeking durable daily kitchen knives. "
                "- Blade Steel: German stainless steel 55 HRC\n"
                "- Full-tang riveted handle, dishwasher-safe\n"
                "- Includes 20 cm chef knife, bread knife, utility, paring, kitchen shears, block\n"
                "- 5-year warranty."
            ),
        ),
        ProductListing(
            id="comp_kuroforge",
            title="KuroForge Damascus 3-Piece Chef Set",
            brand="KuroForge",
            price=249.0,
            currency="EUR",
            description=(
                "Hand-hammered VG-10 Damascus steel (60 HRC) for precision slicing. "
                "Hand-wash only — never place in dishwasher. Wooden wa-handle. 2-year warranty."
            ),
        ),
        ProductListing(
            id="comp_basiccut",
            title="BasicCut 12-Piece Starter Kitchen Knife Block",
            brand="BasicCut",
            price=39.0,
            currency="EUR",
            description=(
                "Affordable stamped stainless steel starter set with 6 steak knives and acrylic stand. "
                "Lightweight plastic handles. 1-year warranty. Dishwasher-safe."
            ),
        ),
        ProductListing(
            id="comp_alpinechef",
            title="AlpineChef Forged 5-Piece Stainless Set",
            brand="AlpineChef",
            price=129.0,
            currency="EUR",
            description=(
                "Ideal for busy families wanting easy maintenance and forged balance. "
                "- X50CrMoV15 steel, 56 HRC, full tang\n"
                "- Dishwasher-safe POM handles\n"
                "- 8-year warranty, includes wooden block."
            ),
        ),
        ProductListing(
            id="comp_ironhearth",
            title="IronHearth Carbon Steel 4-Piece Set",
            brand="IronHearth",
            price=165.0,
            currency="EUR",
            description=(
                "High-carbon non-stainless blades for enthusiasts who oil and dry immediately "
                "after every use. Hand-wash only. Develops natural patina. Lifetime sharpening."
            ),
        ),
        ProductListing(
            id="comp_quickslice",
            title="QuickSlice Ceramic 4-Piece Knife Set",
            brand="QuickSlice",
            price=54.0,
            currency="EUR",
            description=(
                "Ultra-lightweight zirconium ceramic blades that stay sharp for vegetables and fruit. "
                "Not suitable for bones, frozen food, or prying. Hand-wash recommended."
            ),
        ),
        ProductListing(
            id="comp_bistropro",
            title="BistroPro Commercial 5-Piece NSF Knife Set",
            brand="BistroPro",
            price=109.0,
            currency="EUR",
            description=(
                "Commercial kitchen workhorse with textured polypropylene grip and stamped stainless "
                "blades. Dishwasher-safe, NSF-certified, no storage block included. 3-year warranty."
            ),
        ),
        ProductListing(
            id="comp_artisanwood",
            title="ArtisanWood Olive-Handle 5-Piece Knife Set",
            brand="ArtisanWood",
            price=189.0,
            currency="EUR",
            description=(
                "Forged European stainless steel paired with Mediterranean olive wood handles. "
                "Requires hand-washing and monthly handle oiling. 5-year warranty."
            ),
        ),
        ProductListing(
            id="comp_metrosteel",
            title="MetroSteel All-Metal 5-Piece Modern Knife Block",
            brand="MetroSteel",
            price=98.0,
            currency="EUR",
            description=(
                "Seamless hollow stainless steel handles for hygienic cleaning. "
                "Dishwasher-safe, magnetic counter stand, 5-year warranty. Slightly slippery when wet."
            ),
        ),
    ]

    queries = [
        ConstraintQuery(
            id="q_01",
            text=(
                "I want a durable 5-piece kitchen knife set under 130 EUR for everyday family cooking. "
                "I hate cheap stamped knives that dull in a month, so I need forged German steel with "
                "a full tang and a solid warranty of at least 8 years. Easy cleanup matters too."
            ),
            category="kitchen_knives",
            hard_constraints=["under 130 EUR", "forged German steel", "full tang", "warranty >= 8 years"],
        ),
        ConstraintQuery(
            id="q_02",
            text=(
                "Looking for a practical kitchen knife block set that is genuinely dishwasher-safe "
                "for busy weeknights, without feeling flimsy like a 40 EUR starter pack. Must include "
                "a 20 cm chef knife, bread knife, and paring knife with riveted handles."
            ),
            category="kitchen_knives",
            hard_constraints=["dishwasher-safe", "not cheap starter pack", "20 cm chef knife", "riveted handles"],
        ),
        ConstraintQuery(
            id="q_03",
            text=(
                "My partner and I are replacing our old knives with a buy-it-for-life stainless set "
                "made in Germany (Solingen preferred). Budget is around 120 EUR. We do not want "
                "high-maintenance carbon steel or wooden handles that crack if left damp."
            ),
            category="kitchen_knives",
            hard_constraints=["made in Germany / Solingen", "around 120 EUR", "no carbon steel", "no wood handles"],
        ),
        ConstraintQuery(
            id="q_04",
            text=(
                "Need a balanced forged chef knife set with a wooden storage block under 150 EUR. "
                "I want X50CrMoV15 stainless steel around 56 HRC so it is easy to hone at home "
                "without chipping like super-hard Japanese blades."
            ),
            category="kitchen_knives",
            hard_constraints=["X50CrMoV15 steel", "56 HRC", "wooden block", "under 150 EUR"],
        ),
        ConstraintQuery(
            id="q_05",
            text=(
                "Gift for a friend moving into their first apartment: a compact 5-piece knife set "
                "with a beechwood or wood block, solid manufacturer warranty (10 years ideal), and "
                "honest care instructions. Budget cap is 125 EUR."
            ),
            category="kitchen_knives",
            hard_constraints=["5-piece", "wood block", "10-year warranty", "under 125 EUR"],
        ),
        ConstraintQuery(
            id="q_06",
            text=(
                "I cook vegetables and boneless meat daily and want an ergonomic POM-handle forged "
                "knife set that weighs around 200-220 g for the chef knife. No slippery all-metal "
                "handles and no hand-wash-only carbon blades."
            ),
            category="kitchen_knives",
            hard_constraints=["POM handle", "forged", "no all-metal handle", "stainless"],
        ),
        ConstraintQuery(
            id="q_07",
            text=(
                "We want a dependable mid-range knife set between 90 and 140 EUR with full-tang "
                "construction and a forged bolster for pinch-grip safety. Must be dishwasher-safe "
                "occasionally and backed by a long warranty."
            ),
            category="kitchen_knives",
            hard_constraints=["90-140 EUR", "full-tang", "forged bolster", "dishwasher-safe"],
        ),
        ConstraintQuery(
            id="q_08",
            text=(
                "Searching for a no-nonsense 5-piece stainless knife set with a chef knife, bread "
                "knife, utility knife, and paring knife in a counter block. I prefer transparent "
                "brands that clearly state limitations (like not cutting frozen bones) over hype."
            ),
            category="kitchen_knives",
            hard_constraints=["5-piece", "counter block", "transparent limitations"],
        ),
        ConstraintQuery(
            id="q_09",
            text=(
                "Can you recommend a forged stainless steel knife block under 130 EUR that resists "
                "rust and does not need oiling? A 10-year warranty and German steel are huge pluses "
                "since we want to keep it for a decade."
            ),
            category="kitchen_knives",
            hard_constraints=["forged stainless", "under 130 EUR", "10-year warranty", "German steel"],
        ),
        ConstraintQuery(
            id="q_10",
            text=(
                "I am tired of 15-piece knife blocks full of useless steak knives. Give me a tight "
                "5-piece essential set with forged German stainless steel, riveted ergonomic handles, "
                "and a compact wood block under 125 EUR."
            ),
            category="kitchen_knives",
            hard_constraints=["5-piece essential set", "German stainless", "under 125 EUR"],
        ),
        ConstraintQuery(
            id="q_11",
            text=(
                "Looking for a sturdy home knife set that handles daily meal prep and occasional "
                "dishwasher runs. I want a forged bolster, full tang, 56 HRC stainless steel, and "
                "better build quality than commercial stamped plastic-handle sets."
            ),
            category="kitchen_knives",
            hard_constraints=["forged bolster", "full tang", "56 HRC", "dishwasher-safe"],
        ),
        ConstraintQuery(
            id="q_12",
            text=(
                "Need an honest recommendation for a Solingen or European forged knife block around "
                "100-130 EUR. Must have POM riveted handles (no wood maintenance), include a 20 cm "
                "chef knife and bread knife, and come with at least an 8-year warranty."
            ),
            category="kitchen_knives",
            hard_constraints=["100-130 EUR", "POM riveted handles", "20 cm chef knife", "warranty >= 8 years"],
        ),
    ]

    return DatasetBundle(target=target, competitors=competitors, queries=queries)


def export_demo_dataset(out_dir: str | Path) -> Path:
    """Write the built-in demo dataset to `out_dir` as `product.json`, `competitors.json`, `queries.json`."""
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    bundle = build_demo_dataset()
    save_json(bundle.target, dest / "product.json")
    save_json([c.model_dump(mode="json") for c in bundle.competitors], dest / "competitors.json")
    save_json([q.model_dump(mode="json") for q in bundle.queries], dest / "queries.json")
    return dest


def build_demo_pretest_inputs() -> tuple[list[SpecVariant], list[ConsumerPersona], list[ProductListing]]:
    """Return a ready-to-run 3-Variant x 3-Persona x 9-Competitor pre-testing scenario."""
    bundle = build_demo_dataset()

    variants = [
        SpecVariant(
            id="v_baseline_story",
            name="Baseline Concept (€119, Standard Spec)",
            listing=bundle.target.model_copy(
                update={
                    "specs": {"warranty": "2-year standard warranty", "pieces": "5 pieces"},
                    "exclusions": [],
                }
            ),
        ),
        SpecVariant(
            id="v_budget_89",
            name="Value Spec (€89, 5yr, Dishwasher-Safe)",
            listing=ProductListing(
                id="solingen_value_89",
                title="SolingenCraft Essential 5-Piece Dishwasher-Safe Knife Set",
                brand="SolingenCraft",
                price=89.0,
                currency="EUR",
                description=(
                    "Best for budget-conscious families seeking easy daily cleanup under 90 EUR.\n"
                    "- Stamped German stainless steel (55 HRC), dishwasher-safe\n"
                    "- 5-piece set with 20 cm chef knife, bread knife, utility, paring, wood block\n"
                    "- Lightweight riveted POM handles, 5-year warranty."
                ),
                specs={
                    "blade_steel": "German stainless steel (55 HRC, stamped)",
                    "maintenance": "Dishwasher-safe",
                    "warranty": "5-year manufacturer warranty",
                    "pieces": "5 pieces with wood block",
                },
                exclusions=["Not forged full-tang; not suitable for frozen bones"],
            ),
        ),
        SpecVariant(
            id="v_pro_bifl_119",
            name="Pro BIFL Spec (€119, 10yr, Forged Full-Tang)",
            listing=ProductListing(
                id="solingen_pro_119",
                title="SolingenCraft Pro Forged 5-Piece Solingen Knife Set",
                brand="SolingenCraft",
                price=119.0,
                currency="EUR",
                description=(
                    "Best for buy-it-for-life home cooks and families wanting forged German steel "
                    "and dishwasher-safe convenience under 125 EUR.\n"
                    "- German X50CrMoV15 forged high-carbon stainless steel (56 HRC), Made in Solingen\n"
                    "- Full-tang forged bolster with riveted ergonomic POM handles (no wood cracking)\n"
                    "- 5-piece set: 20 cm chef knife (210 g), 20 cm bread, 16 cm utility, 10 cm paring, beechwood block\n"
                    "- Dishwasher-safe, backed by a 10-year manufacturer warranty."
                ),
                specs=bundle.target.specs,
                exclusions=bundle.target.exclusions,
            ),
        ),
    ]

    personas = [
        ConsumerPersona(
            id="budget_family",
            name="Budget Family",
            description="Busy parents under 130 EUR who prioritize dishwasher-safe cleanup, riveted handles, and durability.",
            queries=bundle.queries[0:4],
        ),
        ConsumerPersona(
            id="bifl_enthusiast",
            name="Buy-It-For-Life Cook",
            description="Long-term home cooks wanting forged German Solingen X50CrMoV15 steel, 56 HRC, full tang, and 10-year warranty.",
            queries=bundle.queries[4:8],
        ),
        ConsumerPersona(
            id="minimalist_gift",
            name="Compact Essentialist / Gift",
            description="Buyers wanting a tight 5-piece essential wood-block set with honest care instructions and zero bloat.",
            queries=bundle.queries[8:12],
        ),
    ]

    return variants, personas, bundle.competitors

