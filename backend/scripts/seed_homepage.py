"""Idempotent seed script for MIDKNIGHT CIPHER Module 3 Homepage & Storefront catalog.

Uses real generated monochrome studio photography stored under /frontend/public/images/.
Safe to run multiple times without creating duplicate rows.
Does NOT insert fake customer orders so Best Sellers stays strictly tied to real sales.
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
from app.models.content_ops import Banner, HomepageSection, SiteSetting
from app.models.media import MediaAsset

MEDIA_ASSETS = [
    {
        "public_id": "mc-local/hero-banner",
        "url": "/images/hero-banner.jpg",
        "alt_text": "MIDKNIGHT CIPHER minimalist menswear campaign in concrete studio",
        "folder": "banners",
        "width": 1600,
        "height": 900,
    },
    {
        "public_id": "mc-local/brand-story",
        "url": "/images/brand-story.jpg",
        "alt_text": "MIDKNIGHT CIPHER monochrome tailored garments in architectural atelier",
        "folder": "banners",
        "width": 900,
        "height": 1200,
    },
    {
        "public_id": "mc-local/cat-tshirts",
        "url": "/images/cat-tshirts.jpg",
        "alt_text": "Men's heavyweight obsidian oversized T-shirt",
        "folder": "categories",
        "width": 900,
        "height": 1200,
    },
    {
        "public_id": "mc-local/prod-tee-obsidian",
        "url": "/images/prod-tee-obsidian.jpg",
        "alt_text": "Heavyweight Obsidian Boxy T-Shirt",
        "folder": "products",
        "width": 900,
        "height": 1200,
    },
    {
        "public_id": "mc-local/prod-shirt-obsidian",
        "url": "/images/prod-shirt-obsidian.jpg",
        "alt_text": "Tailored Obsidian Poplin Shirt",
        "folder": "products",
        "width": 900,
        "height": 1200,
    },
    {
        "public_id": "mc-local/prod-jeans-indigo",
        "url": "/images/prod-jeans-indigo.jpg",
        "alt_text": "Raw Indigo Straight Selvedge Jeans",
        "folder": "products",
        "width": 900,
        "height": 1200,
    },
]

PRODUCTS = [
    # T-Shirts
    {
        "slug": "cipher-heavyweight-boxy-tee-obsidian",
        "name": "Cipher Heavyweight Boxy Tee",
        "category_slug": "oversized-t-shirts",
        "sku_prefix": "MC-TS-001",
        "short_description": (
            "280 GSM combed cotton jersey cut in a dropped-shoulder architectural block."
        ),
        "description": (
            "Engineered for drape and permanence. Cut from 280 GSM long-staple combed cotton "
            "with a dense ribbed crew collar that holds its structure wear after wear."
        ),
        "fabric_composition": "100% Combed Organic Cotton, 280 GSM",
        "care_instructions": "Machine wash cold inside out. Dry flat in shade. Do not bleach.",
        "fit_type": "Oversized Boxy Fit",
        "model_info": "Model is 6'1\" wearing size L",
        "base_price_minor": 199900,
        "compare_at_price_minor": 249900,
        "status": "active",
        "is_featured": True,
        "is_new_arrival": True,
        "images": ["mc-local/prod-tee-obsidian", "mc-local/cat-tshirts"],
        "colors": ["obsidian-black", "charcoal", "off-white"],
        "sizes": ["S", "M", "L", "XL"],
        "stock_per_variant": 14,
        "tags": ["trending", "heavyweight"],
        "collections": ["monochrome-essentials"],
    },
    {
        "slug": "atelier-crew-neck-tee-charcoal",
        "name": "Atelier Essential Crew Tee",
        "category_slug": "essential-crew-necks",
        "sku_prefix": "MC-TS-002",
        "short_description": "Clean-line everyday cotton crew neck with garment-dyed matte finish.",
        "description": (
            "Our refined daily foundation. Tailored shoulder seam, straight hem, and pre-shrunk "
            "compact cotton yarn for a composed matte surface."
        ),
        "fabric_composition": "100% Compact Cotton, 220 GSM",
        "care_instructions": "Gentle cold wash with like colors. Steam lightly.",
        "fit_type": "Relaxed Regular Fit",
        "model_info": "Model is 6'0\" wearing size M",
        "base_price_minor": 149900,
        "compare_at_price_minor": None,
        "status": "active",
        "is_featured": False,
        "is_new_arrival": True,
        "images": ["mc-local/cat-tshirts", "mc-local/prod-tee-obsidian"],
        "colors": ["charcoal", "stone", "pure-white"],
        "sizes": ["XS", "S", "M", "L", "XL"],
        "stock_per_variant": 18,
        "tags": ["trending", "minimalist"],
        "collections": ["monochrome-essentials"],
    },
    {
        "slug": "monolith-drop-shoulder-tee",
        "name": "Monolith Drop-Shoulder Tee",
        "category_slug": "oversized-t-shirts",
        "sku_prefix": "MC-TS-003",
        "short_description": "Structured double-knit cotton tee with elongated half sleeves.",
        "description": (
            "A heavier silhouette designed to layer effortlessly beneath woven shirts or stand "
            "solo with straight-leg denim."
        ),
        "fabric_composition": "100% Interlock Cotton, 300 GSM",
        "care_instructions": "Machine wash cold delicate cycle. Lay flat to dry.",
        "fit_type": "Relaxed Drop-Shoulder",
        "model_info": "Model is 6'2\" wearing size L",
        "base_price_minor": 229900,
        "compare_at_price_minor": None,
        "status": "active",
        "is_featured": True,
        "is_new_arrival": False,
        "images": ["mc-local/prod-tee-obsidian", "mc-local/cat-tshirts"],
        "colors": ["obsidian-black", "graphite"],
        "sizes": ["S", "M", "L", "XL"],
        "stock_per_variant": 10,
        "tags": ["heavyweight", "minimalist"],
        "collections": ["monochrome-essentials"],
    },
    # Shirts
    {
        "slug": "nocturne-poplin-relaxed-shirt",
        "name": "Nocturne Poplin Relaxed Shirt",
        "category_slug": "formal-shirts",
        "sku_prefix": "MC-SH-001",
        "short_description": (
            "Crisp matte cotton poplin button-down with tonal mother-of-pearl buttons."
        ),
        "description": (
            "Minimalist shirting refined down to the millimeter. Hidden placket option, French "
            "side seams, and a sharp architectural collar engineered to stand cleanly."
        ),
        "fabric_composition": "100% Long-Staple Cotton Poplin",
        "care_instructions": "Cold gentle wash. Warm iron on reverse.",
        "fit_type": "Relaxed Tailored Fit",
        "model_info": "Model is 6'1\" wearing size M",
        "base_price_minor": 349900,
        "compare_at_price_minor": 399900,
        "status": "active",
        "is_featured": True,
        "is_new_arrival": True,
        "images": ["mc-local/prod-shirt-obsidian", "mc-local/brand-story"],
        "colors": ["obsidian-black", "pure-white"],
        "sizes": ["S", "M", "L", "XL"],
        "stock_per_variant": 12,
        "tags": ["trending", "minimalist"],
        "collections": ["monochrome-essentials"],
    },
    {
        "slug": "architectural-oxford-overshirt",
        "name": "Architectural Oxford Shirt",
        "category_slug": "oxford-shirts",
        "sku_prefix": "MC-SH-002",
        "short_description": "Structured heavyweight oxford weave with tonal matte buttons.",
        "description": (
            "Designed for effortless transition from studio desk to evening wear. Crafted in a "
            "breathable yet substantial oxford cotton weave."
        ),
        "fabric_composition": "100% Brushed Cotton Oxford",
        "care_instructions": "Machine wash cold. Hang dry.",
        "fit_type": "Tailored Fit",
        "model_info": "Model is 6'0\" wearing size L",
        "base_price_minor": 319900,
        "compare_at_price_minor": None,
        "status": "active",
        "is_featured": True,
        "is_new_arrival": True,
        "images": ["mc-local/prod-shirt-obsidian", "mc-local/brand-story"],
        "colors": ["obsidian-black", "slate-grey", "off-white"],
        "sizes": ["S", "M", "L", "XL", "XXL"],
        "stock_per_variant": 9,
        "tags": ["trending"],
        "collections": ["monochrome-essentials"],
    },
    {
        "slug": "studio-linen-blend-shirt",
        "name": "Studio Linen-Cotton Shirt",
        "category_slug": "linen-shirts",
        "sku_prefix": "MC-SH-003",
        "short_description": "Airy neutral linen-cotton blend tailored with a softly curved hem.",
        "description": (
            "Breathable comfort rendered in restrained monochrome shades. Ideal for humid climates "
            "without sacrificing tailored structure."
        ),
        "fabric_composition": "55% European Linen, 45% Cotton",
        "care_instructions": "Gentle cold wash. Dry in shade.",
        "fit_type": "Relaxed Fit",
        "model_info": "Model is 6'1\" wearing size M",
        "base_price_minor": 369900,
        "compare_at_price_minor": None,
        "status": "active",
        "is_featured": False,
        "is_new_arrival": False,
        "images": ["mc-local/brand-story", "mc-local/prod-shirt-obsidian"],
        "colors": ["sand", "off-white", "obsidian-black"],
        "sizes": ["S", "M", "L", "XL"],
        "stock_per_variant": 8,
        "tags": ["minimalist"],
        "collections": ["monochrome-essentials"],
    },
    # Jeans
    {
        "slug": "selvedge-straight-jean-raw-indigo",
        "name": "Raw Indigo Straight Selvedge Jean",
        "category_slug": "straight-fit-jeans",
        "sku_prefix": "MC-DN-001",
        "short_description": (
            "14 oz raw Japanese-inspired selvedge denim in a clean straight column."
        ),
        "description": (
            "Cut high-to-mid rise with a crisp straight leg from knee to ankle. Finished with "
            "matte oxidized hardware and subtle tonal bar-tack stitching."
        ),
        "fabric_composition": "100% Cotton Raw Selvedge Denim, 14 oz",
        "care_instructions": "Wash sparingly in cold water inside out. Hang dry.",
        "fit_type": "Straight Fit",
        "model_info": "Model is 6'1\" wearing size L",
        "base_price_minor": 499900,
        "compare_at_price_minor": 569900,
        "status": "active",
        "is_featured": True,
        "is_new_arrival": True,
        "images": ["mc-local/prod-jeans-indigo"],
        "colors": ["raw-indigo", "obsidian-black"],
        "sizes": ["S", "M", "L", "XL"],
        "stock_per_variant": 11,
        "tags": ["trending", "heavyweight"],
        "collections": ["architectural-denim"],
    },
    {
        "slug": "obsidian-slim-tapered-jean",
        "name": "Obsidian Slim-Tapered Jean",
        "category_slug": "slim-fit-jeans",
        "sku_prefix": "MC-DN-002",
        "short_description": (
            "Structured jet-black comfort stretch denim engineered for sharp lines."
        ),
        "description": (
            "Color-locked deep obsidian black denim with 1.5% elastane recovery so knees never "
            "bag out through long days."
        ),
        "fabric_composition": "98.5% Cotton, 1.5% Elastane, 12.5 oz",
        "care_instructions": "Cold wash inside out with dark detergent.",
        "fit_type": "Slim Tapered Fit",
        "model_info": "Model is 6'0\" wearing size M",
        "base_price_minor": 449900,
        "compare_at_price_minor": None,
        "status": "active",
        "is_featured": True,
        "is_new_arrival": True,
        "images": ["mc-local/prod-jeans-indigo"],
        "colors": ["obsidian-black", "charcoal"],
        "sizes": ["S", "M", "L", "XL", "XXL"],
        "stock_per_variant": 10,
        "tags": ["minimalist"],
        "collections": ["architectural-denim"],
    },
    {
        "slug": "wide-relaxed-washed-denim",
        "name": "Cipher Relaxed Straight Jean",
        "category_slug": "relaxed-fit-jeans",
        "sku_prefix": "MC-DN-003",
        "short_description": "Roomy contemporary denim cut in a soft washed slate-indigo finish.",
        "description": (
            "An elevated everyday drape pairing heritage denim durability with modern relaxed "
            "proportions."
        ),
        "fabric_composition": "100% Organic Cotton Denim, 13.5 oz",
        "care_instructions": "Machine wash cold. Tumble dry low or line dry.",
        "fit_type": "Relaxed Fit",
        "model_info": "Model is 6'2\" wearing size L",
        "base_price_minor": 479900,
        "compare_at_price_minor": None,
        "status": "active",
        "is_featured": False,
        "is_new_arrival": True,
        "images": ["mc-local/prod-jeans-indigo"],
        "colors": ["washed-indigo", "raw-indigo"],
        "sizes": ["S", "M", "L", "XL"],
        "stock_per_variant": 7,
        "tags": ["trending"],
        "collections": ["architectural-denim"],
    },
    # Deliberate non-visible safety fixtures (never shown publicly on homepage)
    {
        "slug": "draft-archive-shirt-hidden",
        "name": "Internal Draft Archive Shirt",
        "category_slug": "shirts",
        "sku_prefix": "MC-DR-999",
        "short_description": "Unpublished draft garment that must never appear on storefront.",
        "description": "Internal draft fixture.",
        "fabric_composition": "100% Cotton",
        "care_instructions": "Draft only.",
        "fit_type": "Regular",
        "model_info": None,
        "base_price_minor": 299900,
        "compare_at_price_minor": None,
        "status": "draft",
        "is_featured": True,
        "is_new_arrival": True,
        "images": ["mc-local/prod-shirt-obsidian"],
        "colors": ["obsidian-black"],
        "sizes": ["M"],
        "stock_per_variant": 5,
        "tags": ["trending"],
        "collections": [],
    },
    {
        "slug": "sold-out-archive-tee",
        "name": "Sold Out Archive Tee",
        "category_slug": "t-shirts",
        "sku_prefix": "MC-SO-998",
        "short_description": "Out-of-stock active garment hidden from homepage product shelves.",
        "description": "Zero inventory fixture.",
        "fabric_composition": "100% Cotton",
        "care_instructions": "Standard wash.",
        "fit_type": "Boxy",
        "model_info": None,
        "base_price_minor": 189900,
        "compare_at_price_minor": None,
        "status": "active",
        "is_featured": True,
        "is_new_arrival": True,
        "images": ["mc-local/prod-tee-obsidian"],
        "colors": ["obsidian-black"],
        "sizes": ["M"],
        "stock_per_variant": 0,
        "tags": ["trending"],
        "collections": [],
    },
]


def _get_or_create_media(db: Session) -> dict[str, MediaAsset]:
    assets: dict[str, MediaAsset] = {}
    for spec in MEDIA_ASSETS:
        existing = db.scalar(select(MediaAsset).where(MediaAsset.public_id == spec["public_id"]))
        if existing is None:
            existing = MediaAsset(
                public_id=spec["public_id"],
                url=spec["url"],
                secure_url=spec["url"],
                resource_type="image",
                file_format="jpg",
                mime_type="image/jpeg",
                width=spec["width"],
                height=spec["height"],
                folder=spec["folder"],
                alt_text=spec["alt_text"],
            )
            db.add(existing)
            db.flush()
        assets[spec["public_id"]] = existing
    return assets


def _ensure_site_settings(db: Session) -> None:
    defaults = [
        (
            "storefront.announcement",
            {
                "enabled": True,
                "message": "Complimentary express shipping across India on orders above ₹2,999.",
                "cta_label": "Shop New Arrivals",
                "cta_url": "/collections/new-arrivals",
            },
            "storefront",
            "Homepage announcement bar copy and CTA.",
        ),
        (
            "storefront.footer",
            {
                "description": (
                    "Contemporary menswear crafted in disciplined silhouettes, heavyweight natural "
                    "fabrics, and timeless monochrome tones."
                ),
                "socials": [
                    {"platform": "Instagram", "url": "https://instagram.com/midknightcipher"},
                    {"platform": "X", "url": "https://x.com/midknightcipher"},
                    {"platform": "Pinterest", "url": "https://pinterest.com/midknightcipher"},
                ],
            },
            "storefront",
            "Public footer description and social profiles.",
        ),
    ]
    for key, val, group, desc in defaults:
        if db.scalar(select(SiteSetting).where(SiteSetting.setting_key == key)) is None:
            db.add(
                SiteSetting(
                    setting_key=key,
                    value_json=val,
                    group_name=group,
                    description=desc,
                    is_public=True,
                )
            )
    db.flush()


def _ensure_tags(db: Session) -> dict[str, Tag]:
    out: dict[str, Tag] = {}
    for slug, name in [
        ("trending", "Trending"),
        ("heavyweight", "Heavyweight"),
        ("minimalist", "Minimalist"),
    ]:
        tag = db.scalar(select(Tag).where(Tag.slug == slug))
        if tag is None:
            tag = Tag(slug=slug, name=name)
            db.add(tag)
            db.flush()
        out[slug] = tag
    return out


def _ensure_collections(
    db: Session, dept: Department | None, media: dict[str, MediaAsset]
) -> dict[str, Collection]:
    specs = [
        (
            "monochrome-essentials",
            "Monochrome Essentials",
            "Heavyweight tees and crisp tailored shirting engineered in restrained neutral tones.",
            "mc-local/brand-story",
            1,
        ),
        (
            "architectural-denim",
            "Architectural Denim",
            "Raw selvedge and washed indigo silhouettes cut for enduring daily structure.",
            "mc-local/prod-jeans-indigo",
            2,
        ),
    ]
    out: dict[str, Collection] = {}
    for slug, name, desc, media_key, sort_order in specs:
        col = db.scalar(select(Collection).where(Collection.slug == slug))
        if col is None:
            col = Collection(
                department_id=dept.id if dept else None,
                banner_asset_id=media[media_key].id,
                name=name,
                slug=slug,
                description=desc,
                is_featured=True,
                is_active=True,
                sort_order=sort_order,
            )
            db.add(col)
            db.flush()
        out[slug] = col
    return out


def _ensure_category_images(db: Session, media: dict[str, MediaAsset]) -> dict[str, Category]:
    cats = {c.slug: c for c in db.scalars(select(Category)).all()}
    image_map = {
        "t-shirts": "mc-local/cat-tshirts",
        "shirts": "mc-local/prod-shirt-obsidian",
        "jeans": "mc-local/prod-jeans-indigo",
    }
    for slug, mkey in image_map.items():
        if slug in cats and cats[slug].image_asset_id is None:
            cats[slug].image_asset_id = media[mkey].id
    db.flush()
    return cats


def _ensure_banners(db: Session, media: dict[str, MediaAsset]) -> tuple[Banner, Banner]:
    hero = db.scalar(select(Banner).where(Banner.placement == "hero"))
    if hero is None:
        hero = Banner(
            title="Monochrome, Engineered.",
            subtitle=(
                "Contemporary menswear silhouettes defined by heavyweight cotton, tailored poplin, "
                "and architectural raw denim."
            ),
            cta_label="Shop New Arrivals",
            cta_url="/collections/new-arrivals",
            desktop_media_id=media["mc-local/hero-banner"].id,
            mobile_media_id=media["mc-local/hero-banner"].id,
            placement="hero",
            sort_order=1,
            is_active=True,
        )
        db.add(hero)
        db.flush()

    story = db.scalar(select(Banner).where(Banner.placement == "mid_page"))
    if story is None:
        story = Banner(
            title="Disciplined Design. Built for Permanence.",
            subtitle=(
                "Every MIDKNIGHT CIPHER garment strips away seasonal noise in favor of precision "
                "pattern-making, dense natural textiles, and a quiet monochrome palette."
            ),
            cta_label="Read Our Story",
            cta_url="/about",
            desktop_media_id=media["mc-local/brand-story"].id,
            mobile_media_id=media["mc-local/brand-story"].id,
            placement="mid_page",
            sort_order=1,
            is_active=True,
        )
        db.add(story)
        db.flush()
    return hero, story


def _ensure_products(
    db: Session,
    *,
    dept: Department | None,
    cats: dict[str, Category],
    media: dict[str, MediaAsset],
    tags: dict[str, Tag],
    collections: dict[str, Collection],
) -> None:
    sizes = {s.code: s for s in db.scalars(select(Size)).all()}
    colors = {c.slug: c for c in db.scalars(select(Color)).all()}
    now = datetime.now(UTC)

    for idx, spec in enumerate(PRODUCTS):
        existing = db.scalar(select(Product).where(Product.slug == spec["slug"]))
        if existing is not None:
            continue

        cat = cats.get(spec["category_slug"])
        if cat is None:
            continue

        product = Product(
            department_id=dept.id if dept else None,
            category_id=cat.id,
            name=spec["name"],
            slug=spec["slug"],
            sku_prefix=spec["sku_prefix"],
            short_description=spec["short_description"],
            description=spec["description"],
            fabric_composition=spec["fabric_composition"],
            care_instructions=spec["care_instructions"],
            fit_type=spec["fit_type"],
            model_info=spec["model_info"],
            currency="INR",
            base_price_minor=spec["base_price_minor"],
            compare_at_price_minor=spec["compare_at_price_minor"],
            tax_rate_bps=1200,
            status=spec["status"],
            is_featured=spec["is_featured"],
            is_new_arrival=spec["is_new_arrival"],
            published_at=now if spec["status"] == "active" else None,
        )
        db.add(product)
        db.flush()

        for img_idx, mkey in enumerate(spec["images"]):
            db.add(
                ProductImage(
                    product_id=product.id,
                    media_asset_id=media[mkey].id,
                    alt_text=spec["name"],
                    is_primary=(img_idx == 0),
                    sort_order=img_idx,
                )
            )

        for tslug in spec["tags"]:
            if tslug in tags:
                db.add(ProductTag(product_id=product.id, tag_id=tags[tslug].id))

        for cslug in spec["collections"]:
            if cslug in collections:
                db.add(
                    ProductCollection(
                        product_id=product.id,
                        collection_id=collections[cslug].id,
                        sort_order=idx,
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
                sku = f"{spec['sku_prefix']}-{color_slug[:3].upper()}-{size_code}"
                variant = ProductVariant(
                    product_id=product.id,
                    size_id=size.id,
                    color_id=color.id,
                    sku=sku,
                    is_active=True,
                )
                db.add(variant)
                db.flush()
                db.add(
                    Inventory(
                        variant_id=variant.id,
                        quantity_on_hand=spec["stock_per_variant"],
                        quantity_reserved=0,
                        low_stock_threshold=4,
                        allow_backorder=False,
                    )
                )
    db.flush()


def _ensure_homepage_sections(db: Session, hero: Banner, story: Banner) -> None:
    # Retire legacy placeholder keys from initial Module 1 seed so no duplicate sections appear.
    for legacy_key in ("featured-collection", "editorial"):
        legacy = db.scalar(select(HomepageSection).where(HomepageSection.section_key == legacy_key))
        if legacy is not None:
            legacy.is_active = False

    sections_spec = [
        (
            "announcement",
            "Complimentary express shipping across India on orders above ₹2,999.",
            None,
            "announcement_bar",
            None,
            {"cta_label": "Shop New Arrivals", "cta_url": "/collections/new-arrivals"},
            1,
        ),
        (
            "hero",
            "Monochrome, Engineered.",
            (
                "Contemporary menswear silhouettes defined by heavyweight cotton, "
                "tailored poplin, and architectural raw denim."
            ),
            "hero_banner",
            hero.id,
            {
                "eyebrow": "Season 01 — Men's Edit",
                "cta_label": "Shop New Arrivals",
                "cta_url": "/collections/new-arrivals",
            },
            2,
        ),
        (
            "new-arrivals",
            "New Arrivals",
            "Latest silhouettes added to the permanent collection.",
            "new_arrivals",
            None,
            {"limit": 4, "cta_label": "View All", "cta_url": "/collections/new-arrivals"},
            3,
        ),
        (
            "trending-products",
            "Trending Now",
            "Pieces drawing the most attention across our studio edit.",
            "trending_products",
            None,
            {"limit": 4, "cta_label": "Explore Trending", "cta_url": "/collections/trending"},
            4,
        ),
        (
            "core-categories",
            "Shop by Category",
            "Foundational menswear pillars crafted in neutral tones.",
            "category_grid",
            None,
            {"slugs": ["t-shirts", "shirts", "jeans"]},
            5,
        ),
        (
            "featured-collections",
            "Featured Collections",
            "Curated seasonal capsules uniting form, texture, and longevity.",
            "featured_collections",
            None,
            {"limit": 2, "cta_label": "View All Collections", "cta_url": "/collections/all"},
            6,
        ),
        (
            "best-sellers",
            "Best Sellers",
            "Ranked dynamically from verified customer orders.",
            "best_sellers",
            None,
            {"limit": 4, "cta_label": "View Best Sellers", "cta_url": "/collections/best-sellers"},
            7,
        ),
        (
            "recently-viewed",
            "Recently Viewed",
            "Continue exploring garments from your browsing history.",
            "recently_viewed",
            None,
            {"limit": 4},
            8,
        ),
        (
            "featured-products",
            "Featured Products",
            "Selected by our design team for everyday refinement.",
            "featured_products",
            None,
            {"limit": 4, "cta_label": "View All Featured", "cta_url": "/collections/featured"},
            9,
        ),
        (
            "brand-story",
            "About MIDKNIGHT CIPHER",
            "Restrained geometry, heavyweight natural fabrics, and zero visual noise.",
            "brand_story",
            story.id,
            {
                "eyebrow": "Brand Story",
                "body": (
                    "Founded on the conviction that a modern wardrobe needs fewer, better "
                    "garments, MIDKNIGHT CIPHER strips menswear back to proportion, textile "
                    "weight, and tonal precision. Every T-shirt, shirt, and pair of jeans is "
                    "developed as a permanent building block rather than a disposable trend."
                ),
                "cta_label": "Discover Our Story",
                "cta_url": "/about",
                "highlights": [
                    {"value": "280+", "label": "GSM Heavyweight Cotton"},
                    {"value": "14 oz", "label": "Structured Raw Denim"},
                    {"value": "Small", "label": "Batch Production"},
                ],
            },
            10,
        ),
        (
            "services-benefits",
            "Services & Guarantees",
            "Built for confidence from checkout to doorstep.",
            "services_benefits",
            None,
            {
                "items": [
                    {
                        "icon": "shield",
                        "title": "Secure Payments",
                        "description": (
                            "Encrypted checkout protected by verified Stripe payment processing."
                        ),
                    },
                    {
                        "icon": "truck",
                        "title": "Pan-India Shipping",
                        "description": (
                            "Express dispatch with real-time courier tracking via Shiprocket."
                        ),
                    },
                    {
                        "icon": "refresh",
                        "title": "Easy Returns",
                        "description": (
                            "Hassle-free 14-day size exchanges and returns on unworn items."
                        ),
                    },
                    {
                        "icon": "headphones",
                        "title": "Dedicated Support",
                        "description": (
                            "Personal assistance Mon–Sat, 10:00–18:00 IST from our studio team."
                        ),
                    },
                ]
            },
            11,
        ),
        (
            "newsletter",
            "Private Releases",
            "Join the dispatch list for early access to limited drops and archive restocks.",
            "newsletter",
            None,
            {"placeholder": "Enter your email address", "button_label": "Subscribe"},
            12,
        ),
    ]

    for key, title, subtitle, sec_type, banner_id, cfg, sort_order in sections_spec:
        existing = db.scalar(select(HomepageSection).where(HomepageSection.section_key == key))
        if existing is None:
            db.add(
                HomepageSection(
                    section_key=key,
                    title=title,
                    subtitle=subtitle,
                    section_type=sec_type,
                    banner_id=banner_id,
                    config_json=cfg,
                    sort_order=sort_order,
                    is_active=True,
                )
            )
        else:
            existing.title = title
            existing.subtitle = subtitle
            existing.section_type = sec_type
            existing.banner_id = banner_id
            existing.config_json = cfg
            existing.sort_order = sort_order
    db.flush()


def main() -> None:
    with SessionLocal() as db:
        dept = db.scalar(select(Department).where(Department.slug == "men"))
        media = _get_or_create_media(db)
        _ensure_site_settings(db)
        tags = _ensure_tags(db)
        collections = _ensure_collections(db, dept, media)
        cats = _ensure_category_images(db, media)
        hero, story = _ensure_banners(db, media)
        _ensure_products(
            db,
            dept=dept,
            cats=cats,
            media=media,
            tags=tags,
            collections=collections,
        )
        _ensure_homepage_sections(db, hero, story)
        db.commit()

        product_count = len(db.scalars(select(Product)).all())
        active_count = len(db.scalars(select(Product).where(Product.status == "active")).all())
        section_count = len(db.scalars(select(HomepageSection)).all())
        print(
            f"Homepage seed complete: products_total={product_count}, "
            f"active={active_count}, sections={section_count}"
        )


if __name__ == "__main__":
    main()
