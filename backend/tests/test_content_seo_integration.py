"""Integration tests for Module 14 Website Content, Draft Policies & Dynamic SEO Sitemap."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def live_client() -> Generator[TestClient, None, None]:
    app = create_app()
    with TestClient(app) as client:
        yield client


def test_public_content_pages_and_draft_policies(live_client: TestClient) -> None:
    about = live_client.get("/api/v1/content/pages/page.about")
    assert about.status_code == 200
    assert about.json()["data"]["headline"]

    guide = live_client.get("/api/v1/content/pages/page.size_guide")
    assert guide.status_code == 200
    assert len(guide.json()["data"]["categories"]) == 3

    for slug in ("shipping", "returns", "privacy", "terms", "cancellation"):
        res = live_client.get(f"/api/v1/content/pages/policy.{slug}")
        assert res.status_code == 200
        data = res.json()["data"]
        assert data["title"]
        assert data["review_status"] == "draft_for_review"
        assert len(data["sections"]) >= 1

    # Non-content site_settings keys must NOT be exposed via /content/pages/{key}
    assert live_client.get("/api/v1/content/pages/checkout.settings").status_code == 404
    assert live_client.get("/api/v1/content/pages/returns.policy").status_code == 404


def test_dynamic_sitemap_returns_live_active_entities(live_client: TestClient) -> None:
    res = live_client.get("/api/v1/seo/sitemap")
    assert res.status_code == 200
    body = res.json()
    assert len(body["products"]) >= 1
    assert len(body["categories"]) >= 3
    assert "collections" in body
    prod_slugs = {p["slug"] for p in body["products"]}
    assert "cipher-heavyweight-boxy-tee-obsidian" in prod_slugs
