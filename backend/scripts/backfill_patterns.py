"""Idempotent backfill assigning real pattern attributes to seeded products."""

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.catalog import Product

PATTERN_MAP = {
    "cipher-heavyweight-boxy-tee-obsidian": "Solid",
    "atelier-crew-neck-tee-charcoal": "Garment-Dyed",
    "monolith-drop-shoulder-tee": "Solid",
    "minimal-v-neck-essential-tee": "Solid",
    "mercerized-knit-polo-obsidian": "Textured",
    "cipher-edition-printed-tee": "Printed",
    "foundation-plain-cotton-tee": "Solid",
    "nocturne-poplin-relaxed-shirt": "Solid",
    "architectural-oxford-overshirt": "Textured",
    "studio-linen-blend-shirt": "Solid",
    "micro-geo-printed-shirt": "Printed",
    "draped-oversized-poplin-shirt": "Solid",
    "selvedge-straight-jean-raw-indigo": "Raw Selvedge",
    "obsidian-slim-tapered-jean": "Solid",
    "wide-relaxed-washed-denim": "Washed",
    "mid-rise-regular-denim-charcoal": "Washed",
    "sold-out-archive-tee": "Solid",
}


def main() -> None:
    updated = 0
    with SessionLocal() as db:
        for slug, pattern in PATTERN_MAP.items():
            prod = db.scalar(select(Product).where(Product.slug == slug))
            if prod is None:
                continue
            attrs = dict(prod.attributes_json or {})
            if attrs.get("pattern") != pattern:
                attrs["pattern"] = pattern
                prod.attributes_json = attrs
                updated += 1
        db.commit()
    print(f"Pattern attributes backfilled: updated={updated}")


if __name__ == "__main__":
    main()
