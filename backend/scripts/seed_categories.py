"""Idempotent seed for Module 4 canonical categories, subcategories, and products.

All category hierarchy, images, SEO fields, and product-to-subcategory mappings
live strictly in PostgreSQL. Safe to run repeatedly.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.catalog import (
    Category,
    Collection,
    Color,
    Department,
    Inventory,
    Product,
    ProductCollection,
    ProductImage,
    ProductTag,
    ProductVariant,
    Size,
    Tag,
)
from app.models.media import MediaAsset

LEGACY_SUBCATEGORY_SLUGS = {
    "oversized-t-shirts": "oversized",
    "essential-crew-necks": "round-neck",
    "graphic-t-shirts": "printed",
    "oxford-shirts": "casual-shirts",
    "linen-shirts": "plain-shirts",
    "slim-fit-jeans": "slim-fit",
    "straight-fit-jeans": "straight-fit",
    "relaxed-fit-jeans": "baggy-fit",
}

PARENT_META = {
    "t-shirts": {
        "name": "T-Shirts",
        "description": (
            "Heavyweight combed cotton tees across round neck, V-neck, polo, "
            "oversized, printed, and plain silhouettes."
        ),
        "image_key": "mc-local/cat-tshirts",
        "seo_title": "Men's T-Shirts — MIDKNIGHT CIPHER",
        "seo_description": "Explore minimalist men's T-shirts in monochrome tones.",
    },
    "shirts": {
        "name": "Shirts",
        "description": (
            "Structured woven shirts spanning casual, formal, printed, plain, "
            "and relaxed oversized cuts."
        ),
        "image_key": "mc-local/prod-shirt-obsidian",
        "seo_title": "Men's Shirts — MIDKNIGHT CIPHER",
        "seo_description": (
            "Contemporary tailored men's shirts crafted in natural cotton and linen."
        ),
    },
    "jeans": {
        "name": "Jeans",
        "description": (
            "Architectural denim across slim, straight, regular, and baggy fits "
            "cut from structured cotton."
        ),
        "image_key": "mc-local/prod-jeans-indigo",
        "seo_title": "Men's Jeans — MIDKNIGHT CIPHER",
        "seo_description": "Raw selvedge and washed denim silhouettes built for longevity.",
    },
}

SUBCATEGORIES_SPEC = {
    "t-shirts": [
        (
            "round-neck",
            "Round Neck",
            "Classic ribbed crew and round-neck tees.",
            "mc-local/cat-tshirts",
            1,
        ),
        (
            "v-neck",
            "V-Neck",
            "Clean tailored V-neck silhouettes in compact cotton.",
            "mc-local/prod-tee-obsidian",
            2,
        ),
        (
            "polo-neck",
            "Polo Neck",
            "Structured knit polo collars with matte buttons.",
            "mc-local/cat-tshirts",
            3,
        ),
        (
            "oversized",
            "Oversized",
            "Boxy dropped-shoulder heavyweight jersey.",
            "mc-local/prod-tee-obsidian",
            4,
        ),
        (
            "printed",
            "Printed",
            "Restrained monochrome typographic and tonal prints.",
            "mc-local/cat-tshirts",
            5,
        ),
        (
            "plain",
            "Plain",
            "Pure unbranded everyday monochrome essentials.",
            "mc-local/prod-tee-obsidian",
            6,
        ),
    ],
    "shirts": [
        (
            "casual-shirts",
            "Casual Shirts",
            "Relaxed oxford and weekend woven shirts.",
            "mc-local/prod-shirt-obsidian",
            1,
        ),
        (
            "formal-shirts",
            "Formal Shirts",
            "Crisp poplin dress shirts with structured collars.",
            "mc-local/prod-shirt-obsidian",
            2,
        ),
        (
            "printed-shirts",
            "Printed Shirts",
            "Subtle micro-geometric and tonal printed shirts.",
            "mc-local/brand-story",
            3,
        ),
        (
            "plain-shirts",
            "Plain Shirts",
            "Solid monochrome cotton and linen-blend shirts.",
            "mc-local/brand-story",
            4,
        ),
        (
            "oversized-shirts",
            "Oversized Shirts",
            "Boxy architectural overshirts and draped fits.",
            "mc-local/prod-shirt-obsidian",
            5,
        ),
    ],
    "jeans": [
        (
            "slim-fit",
            "Slim Fit",
            "Tapered clean-line denim with recovery stretch.",
            "mc-local/prod-jeans-indigo",
            1,
        ),
        (
            "straight-fit",
            "Straight Fit",
            "Timeless straight-column selvedge denim.",
            "mc-local/prod-jeans-indigo",
            2,
        ),
        (
            "regular-fit",
            "Regular Fit",
            "Balanced mid-rise everyday denim block.",
            "mc-local/prod-jeans-indigo",
            3,
        ),
        (
            "baggy-fit",
            "Baggy Fit",
            "Roomy wide-leg contemporary silhouettes.",
            "mc-local/prod-jeans-indigo",
            4,
        ),
    ],
}

ADDITIONAL_PRODUCTS = [
    {
        "slug": "minimal-v-neck-essential-tee",
        "name": "Minimal V-Neck Essential Tee",
        "category_slug": "v-neck",
        "sku_prefix": "MC-TS-004",
        "short_description": "Refined shallow V-neck tee cut from 220 GSM compact Pima cotton.",
        "description": (
            "Tailored close at the shoulder with a clean straight hem and subtle mitered V collar."
        ),
        "fabric_composition": "100% Compact Pima Cotton, 220 GSM",
        "fit_type": "Regular Tailored Fit",
        "base_price_minor": 169900,
        "compare_at_price_minor": 199900,
        "is_featured": False,
        "is_new_arrival": True,
        "images": ["mc-local/prod-tee-obsidian", "mc-local/cat-tshirts"],
        "colors": ["obsidian-black", "pure-white", "slate-grey"],
        "sizes": ["S", "M", "L", "XL"],
        "tags": ["minimalist", "trending"],
    },
    {
        "slug": "mercerized-knit-polo-obsidian",
        "name": "Mercerized Knit Polo Tee",
        "category_slug": "polo-neck",
        "sku_prefix": "MC-TS-005",
        "short_description": "Fine-gauge cotton polo featuring a sleek concealed button placket.",
        "description": (
            "Elevated knitwear structure combining T-shirt comfort with tailored collar precision."
        ),
        "fabric_composition": "100% Mercerized Cotton Pique, 240 GSM",
        "fit_type": "Tailored Fit",
        "base_price_minor": 269900,
        "compare_at_price_minor": None,
        "is_featured": True,
        "is_new_arrival": True,
        "images": ["mc-local/cat-tshirts", "mc-local/prod-tee-obsidian"],
        "colors": ["obsidian-black", "charcoal", "stone"],
        "sizes": ["S", "M", "L", "XL", "XXL"],
        "tags": ["minimalist", "heavyweight"],
    },
    {
        "slug": "cipher-edition-printed-tee",
        "name": "Cipher Edition Printed Tee",
        "category_slug": "printed",
        "sku_prefix": "MC-TS-006",
        "short_description": (
            "Tonal water-based back graphic printed on 260 GSM heavyweight jersey."
        ),
        "description": (
            "Restrained monochrome artwork engineered to soften naturally without cracking."
        ),
        "fabric_composition": "100% Organic Cotton, 260 GSM",
        "fit_type": "Relaxed Fit",
        "base_price_minor": 219900,
        "compare_at_price_minor": None,
        "is_featured": False,
        "is_new_arrival": True,
        "images": ["mc-local/prod-tee-obsidian", "mc-local/cat-tshirts"],
        "colors": ["obsidian-black", "off-white"],
        "sizes": ["XS", "S", "M", "L", "XL"],
        "tags": ["trending", "heavyweight"],
    },
    {
        "slug": "foundation-plain-cotton-tee",
        "name": "Foundation Plain Cotton Tee",
        "category_slug": "plain",
        "sku_prefix": "MC-TS-007",
        "short_description": "Unbranded everyday plain tee pre-shrunk for consistent sizing.",
        "description": (
            "Zero visible branding, tight ribbed neckline, and soft enzyme-washed finish."
        ),
        "fabric_composition": "100% Combed Cotton, 210 GSM",
        "fit_type": "Regular Fit",
        "base_price_minor": 129900,
        "compare_at_price_minor": None,
        "is_featured": False,
        "is_new_arrival": False,
        "images": ["mc-local/cat-tshirts", "mc-local/prod-tee-obsidian"],
        "colors": ["pure-white", "obsidian-black", "charcoal", "stone"],
        "sizes": ["XS", "S", "M", "L", "XL", "XXL"],
        "tags": ["minimalist"],
    },
    {
        "slug": "micro-geo-printed-shirt",
        "name": "Tonal Micro-Print Shirt",
        "category_slug": "printed-shirts",
        "sku_prefix": "MC-SH-004",
        "short_description": (
            "Subtle charcoal-on-black geometric print in fluid woven viscose-cotton."
        ),
        "description": (
            "Refined pattern depth that reads minimalist from afar and intricate up close."
        ),
        "fabric_composition": "65% Cotton, 35% Viscose",
        "fit_type": "Relaxed Fit",
        "base_price_minor": 339900,
        "compare_at_price_minor": 389900,
        "is_featured": False,
        "is_new_arrival": True,
        "images": ["mc-local/prod-shirt-obsidian", "mc-local/brand-story"],
        "colors": ["obsidian-black", "charcoal"],
        "sizes": ["S", "M", "L", "XL"],
        "tags": ["trending"],
    },
    {
        "slug": "draped-oversized-poplin-shirt",
        "name": "Draped Oversized Poplin Shirt",
        "category_slug": "oversized-shirts",
        "sku_prefix": "MC-SH-005",
        "short_description": (
            "Extended shoulder silhouette designed to wear buttoned or layered open."
        ),
        "description": "Constructed from crisp compact poplin with deep box pleat back volume.",
        "fabric_composition": "100% Cotton Poplin",
        "fit_type": "Oversized Fit",
        "base_price_minor": 389900,
        "compare_at_price_minor": None,
        "is_featured": True,
        "is_new_arrival": True,
        "images": ["mc-local/brand-story", "mc-local/prod-shirt-obsidian"],
        "colors": ["obsidian-black", "off-white", "slate-grey"],
        "sizes": ["S", "M", "L", "XL"],
        "tags": ["heavyweight", "minimalist"],
    },
    {
        "slug": "mid-rise-regular-denim-charcoal",
        "name": "Mid-Rise Regular Fit Jean",
        "category_slug": "regular-fit",
        "sku_prefix": "MC-DN-004",
        "short_description": "Clean mid-rise regular cut finished in matte washed charcoal denim.",
        "description": "Reliable everyday silhouette engineered between slim and straight blocks.",
        "fabric_composition": "99% Cotton, 1% Elastane, 13 oz",
        "fit_type": "Regular Fit",
        "base_price_minor": 429900,
        "compare_at_price_minor": None,
        "is_featured": False,
        "is_new_arrival": True,
        "images": ["mc-local/prod-jeans-indigo"],
        "colors": ["charcoal", "raw-indigo"],
        "sizes": ["S", "M", "L", "XL", "XXL"],
        "tags": ["minimalist"],
    },
]


def _ensure_canonical_categories(db: Session, media: dict[str, MediaAsset]) -> dict[str, Category]:
    dept = db.scalar(select(Department).where(Department.slug == "men"))
    cats: dict[str, Category] = {}

    for slug, meta in PARENT_META.items():
        parent = db.scalar(select(Category).where(Category.slug == slug))
        if parent is None:
            parent = Category(
                department_id=dept.id if dept else None,
                name=meta["name"],
                slug=slug,
                is_active=True,
            )
            db.add(parent)
            db.flush()
        parent.description = meta["description"]
        parent.seo_title = meta["seo_title"]
        parent.seo_description = meta["seo_description"]
        parent.is_active = True
        if meta["image_key"] in media:
            parent.image_asset_id = media[meta["image_key"]].id
        cats[slug] = parent

    for parent_slug, subs in SUBCATEGORIES_SPEC.items():
        parent = cats[parent_slug]
        for slug, name, desc, media_key, sort_order in subs:
            sub = db.scalar(select(Category).where(Category.slug == slug))
            if sub is None:
                sub = Category(
                    department_id=parent.department_id,
                    parent_id=parent.id,
                    name=name,
                    slug=slug,
                    description=desc,
                    image_asset_id=media[media_key].id if media_key in media else None,
                    seo_title=f"{name} {parent.name} — MIDKNIGHT CIPHER",
                    seo_description=desc,
                    sort_order=sort_order,
                    is_active=True,
                )
                db.add(sub)
                db.flush()
            else:
                sub.parent_id = parent.id
                sub.name = name
                sub.description = desc
                sub.sort_order = sort_order
                sub.is_active = True
                if media_key in media and sub.image_asset_id is None:
                    sub.image_asset_id = media[media_key].id
            cats[slug] = sub

    # Remap products from legacy Module 1 subcategory slugs and deactivate legacy rows
    for old_slug, new_slug in LEGACY_SUBCATEGORY_SLUGS.items():
        old_cat = db.scalar(select(Category).where(Category.slug == old_slug))
        if old_cat is None:
            continue
        target = cats[new_slug]
        for prod in db.scalars(select(Product).where(Product.category_id == old_cat.id)).all():
            prod.category_id = target.id
        old_cat.is_active = False

    db.flush()
    return cats


def _ensure_additional_products(
    db: Session,
    cats: dict[str, Category],
    media: dict[str, MediaAsset],
) -> None:
    dept = db.scalar(select(Department).where(Department.slug == "men"))
    sizes = {s.code: s for s in db.scalars(select(Size)).all()}
    colors = {c.slug: c for c in db.scalars(select(Color)).all()}
    tags = {t.slug: t for t in db.scalars(select(Tag)).all()}
    collections = {c.slug: c for c in db.scalars(select(Collection)).all()}
    now = datetime.now(UTC)

    for idx, spec in enumerate(ADDITIONAL_PRODUCTS):
        if db.scalar(select(Product).where(Product.slug == spec["slug"])) is not None:
            continue
        cat = cats[spec["category_slug"]]
        prod = Product(
            department_id=dept.id if dept else None,
            category_id=cat.id,
            name=spec["name"],
            slug=spec["slug"],
            sku_prefix=spec["sku_prefix"],
            short_description=spec["short_description"],
            description=spec["description"],
            fabric_composition=spec["fabric_composition"],
            fit_type=spec["fit_type"],
            currency="INR",
            base_price_minor=spec["base_price_minor"],
            compare_at_price_minor=spec["compare_at_price_minor"],
            tax_rate_bps=1200,
            status="active",
            is_featured=spec["is_featured"],
            is_new_arrival=spec["is_new_arrival"],
            published_at=now,
        )
        db.add(prod)
        db.flush()

        for img_idx, mkey in enumerate(spec["images"]):
            if mkey in media:
                db.add(
                    ProductImage(
                        product_id=prod.id,
                        media_asset_id=media[mkey].id,
                        alt_text=spec["name"],
                        is_primary=(img_idx == 0),
                        sort_order=img_idx,
                    )
                )

        for tslug in spec["tags"]:
            if tslug in tags:
                db.add(ProductTag(product_id=prod.id, tag_id=tags[tslug].id))

        col_slug = (
            "architectural-denim"
            if spec["sku_prefix"].startswith("MC-DN")
            else "monochrome-essentials"
        )
        if col_slug in collections:
            db.add(
                ProductCollection(
                    product_id=prod.id,
                    collection_id=collections[col_slug].id,
                    sort_order=20 + idx,
                )
            )

        for color_slug in spec["colors"]:
            color = colors.get(color_slug)
            if color is None:
                continue
            for size_code in spec["sizes"]:
                size = sizes.get(size_code)
                if size is None:
                    continue
                variant = ProductVariant(
                    product_id=prod.id,
                    size_id=size.id,
                    color_id=color.id,
                    sku=f"{spec['sku_prefix']}-{color_slug[:3].upper()}-{size_code}",
                    is_active=True,
                )
                db.add(variant)
                db.flush()
                db.add(
                    Inventory(
                        variant_id=variant.id,
                        quantity_on_hand=12,
                        quantity_reserved=0,
                        low_stock_threshold=4,
                        allow_backorder=False,
                    )
                )
    db.flush()


def main() -> None:
    with SessionLocal() as db:
        media = {m.public_id: m for m in db.scalars(select(MediaAsset)).all()}
        cats = _ensure_canonical_categories(db, media)
        _ensure_additional_products(db, cats, media)
        db.commit()

        active_parents = db.scalars(
            select(Category).where(Category.parent_id.is_(None), Category.is_active.is_(True))
        ).all()
        active_subs = db.scalars(
            select(Category).where(Category.parent_id.is_not(None), Category.is_active.is_(True))
        ).all()
        active_prods = db.scalars(
            select(Product).where(Product.status == "active", Product.deleted_at.is_(None))
        ).all()
        print(
            f"Categories seeded: parents={len(active_parents)}, "
            f"active_subcategories={len(active_subs)}, active_products={len(active_prods)}"
        )


if __name__ == "__main__":
    main()
