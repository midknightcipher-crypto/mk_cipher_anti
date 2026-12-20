"""End-to-end integration tests for Module 6 Search, Filtering, and Sorting."""

from collections.abc import Generator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.main import create_app
from app.models.catalog import Product, ProductVariant
from app.models.shopping import RecentSearch


@pytest.fixture
def live_client() -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as client:
        yield client


def test_search_by_name_sku_category_description_and_no_results(
    live_client: TestClient,
) -> None:
    # By name
    by_name = live_client.get("/api/v1/products?q=Nocturne")
    assert by_name.status_code == 200
    assert any(p["slug"] == "nocturne-poplin-relaxed-shirt" for p in by_name.json()["items"])

    # By exact variant SKU
    with SessionLocal() as db:
        var = db.scalar(
            select(ProductVariant)
            .join(Product, Product.id == ProductVariant.product_id)
            .where(Product.slug == "cipher-heavyweight-boxy-tee-obsidian")
            .limit(1)
        )
        assert var is not None
        sku = var.sku

    by_sku = live_client.get(f"/api/v1/products?q={sku}")
    assert by_sku.status_code == 200
    assert any(p["slug"] == "cipher-heavyweight-boxy-tee-obsidian" for p in by_sku.json()["items"])

    # By description keyword
    by_desc = live_client.get("/api/v1/products?q=Pima")
    assert by_desc.status_code == 200
    assert any(p["slug"] == "minimal-v-neck-essential-tee" for p in by_desc.json()["items"])

    # By parent category name
    by_cat = live_client.get("/api/v1/products?q=Jeans")
    assert by_cat.status_code == 200
    assert by_cat.json()["meta"]["total_items"] >= 4

    # No-result state
    empty = live_client.get("/api/v1/products?q=nonexistent-garment-xyz-98765")
    assert empty.status_code == 200
    assert empty.json()["items"] == []
    assert empty.json()["meta"]["total_items"] == 0

    # Draft/deleted never leak even with availability=all or out_of_stock
    all_avail = live_client.get("/api/v1/products?availability=all&limit=48")
    assert all_avail.status_code == 200
    all_slugs = {p["slug"] for p in all_avail.json()["items"]}
    assert "draft-archive-shirt-hidden" not in all_slugs
    assert "sold-out-archive-tee" in all_slugs

    oos_only = live_client.get("/api/v1/products?availability=out_of_stock")
    assert oos_only.status_code == 200
    oos_slugs = {p["slug"] for p in oos_only.json()["items"]}
    assert "sold-out-archive-tee" in oos_slugs
    assert "draft-archive-shirt-hidden" not in oos_slugs


def test_combined_fit_pattern_size_color_price_and_all_sorts(
    live_client: TestClient,
) -> None:
    res = live_client.get(
        "/api/v1/products?category=t-shirts&pattern=Printed&size=L&color=obsidian-black"
    )
    assert res.status_code == 200
    body = res.json()
    assert body["meta"]["total_items"] >= 1
    assert any(p["slug"] == "cipher-edition-printed-tee" for p in body["items"])
    assert body["applied_filters"]["patterns"] == ["Printed"]

    fit_res = live_client.get("/api/v1/products?fit=Straight%20Fit")
    assert fit_res.status_code == 200
    assert fit_res.json()["meta"]["total_items"] >= 1

    # Verify all 6 sort modes return 200 and accurate price ordering
    for sort_mode in ("newest", "price_asc", "price_desc", "popularity", "best_selling", "rating"):
        sr = live_client.get(f"/api/v1/products?sort_by={sort_mode}&limit=10")
        assert sr.status_code == 200, f"Sort mode {sort_mode} failed"
        prices = [p["base_price_minor"] for p in sr.json()["items"]]
        if sort_mode == "price_asc":
            assert prices == sorted(prices)
        elif sort_mode == "price_desc":
            assert prices == sorted(prices, reverse=True)


def test_search_suggestions_and_recent_search_history(live_client: TestClient) -> None:
    q1 = f"Selvedge-{uuid4().hex[:4]}"
    q2 = "Oxford"

    sug = live_client.get("/api/v1/search/suggestions?q=oxford")
    assert sug.status_code == 200
    sug_body = sug.json()
    assert len(sug_body["products"]) >= 1
    assert len(sug_body["popular_terms"]) >= 1

    try:
        r1 = live_client.post("/api/v1/search/recent", json={"query": q1})
        assert r1.status_code == 204
        assert "mc_visitor_id" in live_client.cookies

        r2 = live_client.post("/api/v1/search/recent", json={"query": q2})
        assert r2.status_code == 204

        hist = live_client.get("/api/v1/search/recent")
        assert hist.status_code == 200
        queries = [item["query"] for item in hist.json()]
        assert queries[0] == q2
        assert q1 in queries

        # Delete single entry
        del_one = live_client.delete(f"/api/v1/search/recent?q={q1}")
        assert del_one.status_code == 204
        hist2 = live_client.get("/api/v1/search/recent").json()
        assert all(item["query"] != q1 for item in hist2)

        # Clear all
        del_all = live_client.delete("/api/v1/search/recent")
        assert del_all.status_code == 204
        assert live_client.get("/api/v1/search/recent").json() == []
    finally:
        visitor = live_client.cookies.get("mc_visitor_id")
        if visitor:
            with SessionLocal() as db:
                db.execute(delete(RecentSearch).where(RecentSearch.visitor_token == visitor))
                db.commit()
