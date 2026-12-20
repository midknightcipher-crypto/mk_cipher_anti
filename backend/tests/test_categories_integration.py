"""End-to-end integration tests for Module 4 Dynamic Category & Subcategory System."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def live_client() -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as client:
        yield client


def test_categories_tree_matches_postgresql_hierarchy(live_client: TestClient) -> None:
    res = live_client.get("/api/v1/categories")
    assert res.status_code == 200
    tree = res.json()

    parent_slugs = [c["slug"] for c in tree]
    assert parent_slugs == ["t-shirts", "shirts", "jeans"]

    by_slug = {c["slug"]: c for c in tree}
    assert [s["slug"] for s in by_slug["t-shirts"]["subcategories"]] == [
        "round-neck",
        "v-neck",
        "polo-neck",
        "oversized",
        "printed",
        "plain",
    ]
    assert [s["slug"] for s in by_slug["shirts"]["subcategories"]] == [
        "casual-shirts",
        "formal-shirts",
        "printed-shirts",
        "plain-shirts",
        "oversized-shirts",
    ]
    assert [s["slug"] for s in by_slug["jeans"]["subcategories"]] == [
        "slim-fit",
        "straight-fit",
        "regular-fit",
        "baggy-fit",
    ]


def test_category_detail_returns_subcategories_and_facets(live_client: TestClient) -> None:
    res = live_client.get("/api/v1/categories/t-shirts")
    assert res.status_code == 200
    body = res.json()
    assert body["slug"] == "t-shirts"
    assert len(body["subcategories"]) == 6
    assert body["product_count"] >= 7
    assert len(body["facets"]["sizes"]) > 0
    assert len(body["facets"]["colors"]) > 0
    assert body["facets"]["price_range"]["max_minor"] >= body["facets"]["price_range"]["min_minor"]

    # Missing category returns 404
    missing = live_client.get("/api/v1/categories/does-not-exist-cat")
    assert missing.status_code == 404


def test_subcategory_filtering_and_strict_parent_validation(live_client: TestClient) -> None:
    # Opening T-shirts returns all active in-stock T-shirts
    all_tees = live_client.get("/api/v1/products?category=t-shirts")
    assert all_tees.status_code == 200
    all_body = all_tees.json()
    assert all_body["category"]["slug"] == "t-shirts"
    assert all_body["active_subcategory"] is None
    assert all_body["meta"]["total_items"] >= 7
    assert all(p["slug"] != "sold-out-archive-tee" for p in all_body["items"])

    # Selecting V-Neck filters strictly to V-Neck T-shirts and updates count
    vneck = live_client.get(
        "/api/v1/products?category=t-shirts&subcategory=v-neck&sort_by=price_asc"
    )
    assert vneck.status_code == 200
    vneck_body = vneck.json()
    assert vneck_body["active_subcategory"]["slug"] == "v-neck"
    assert vneck_body["meta"]["total_items"] == 1
    assert vneck_body["items"][0]["slug"] == "minimal-v-neck-essential-tee"
    assert vneck_body["applied_filters"]["sort_by"] == "price_asc"
    assert vneck_body["applied_filters"]["subcategory"] == "v-neck"

    # Cross-parent subcategory MUST be rejected (jeans subcategory inside t-shirts)
    mismatch = live_client.get("/api/v1/products?category=t-shirts&subcategory=slim-fit")
    assert mismatch.status_code == 400
    assert mismatch.json()["error"]["code"] == "invalid_subcategory"


def test_combined_facets_price_validation_and_pagination(live_client: TestClient) -> None:
    # Invalid price range rejected
    bad_price = live_client.get("/api/v1/products?category=t-shirts&min_price=5000&max_price=1000")
    assert bad_price.status_code == 400
    assert bad_price.json()["error"]["code"] == "invalid_price_range"

    # Combined size, color, price, sort_by, page, limit
    filtered = live_client.get(
        "/api/v1/products?category=t-shirts&size=L&color=obsidian-black"
        "&min_price=1000&max_price=3000&sort_by=price_asc&page=1&limit=3"
    )
    assert filtered.status_code == 200
    body = filtered.json()
    assert len(body["items"]) <= 3
    assert body["meta"]["page"] == 1
    assert body["meta"]["page_size"] == 3
    prices = [p["base_price_minor"] for p in body["items"]]
    assert prices == sorted(prices)
    assert all(100000 <= price <= 300000 for price in prices)

    # Product type (tag) filter
    heavy = live_client.get("/api/v1/products?category=t-shirts&product_type=heavyweight")
    assert heavy.status_code == 200
    assert heavy.json()["meta"]["total_items"] >= 2
    assert heavy.json()["applied_filters"]["product_types"] == ["heavyweight"]
