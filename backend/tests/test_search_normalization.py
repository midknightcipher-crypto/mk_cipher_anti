"""Unit tests for punctuation-insensitive, alias-aware catalog search normalization."""

from app.repositories.catalog_repository import (
    compact_search_text,
    expand_search_token,
    tokenize_search_query,
)


def test_compact_search_text_strips_hyphens_spaces_and_case() -> None:
    assert compact_search_text("T-Shirt") == "tshirt"
    assert compact_search_text("tshirt") == "tshirt"
    assert compact_search_text("T-SHIRTS") == "tshirts"
    assert compact_search_text("MC-TS-001") == "mcts001"
    assert compact_search_text("V-Neck!") == "vneck"


def test_tokenize_joins_common_hyphenated_and_spaced_garment_phrases() -> None:
    assert tokenize_search_query("t shirt") == ["tshirt"]
    assert tokenize_search_query("T-Shirts") == ["tshirt"]
    assert tokenize_search_query("black v neck") == ["black", "vneck"]
    assert tokenize_search_query("oversized round neck tee") == ["oversized", "roundneck", "tee"]
    assert tokenize_search_query("MC-TS-001") == ["mcts001"]


def test_expand_search_token_handles_aliases_and_plural_singular() -> None:
    tshirt_terms = set(expand_search_token("tshirt"))
    assert {"tshirt", "tshirts", "tee", "tees"}.issubset(tshirt_terms)

    tees_terms = set(expand_search_token("tees"))
    assert {"tshirt", "tshirts", "tee", "tees"}.issubset(tees_terms)

    # Shirts must not bleed into t-shirts
    shirt_terms = set(expand_search_token("shirt"))
    assert "shirt" in shirt_terms
    assert "shirts" in shirt_terms
    assert "tee" not in shirt_terms
    assert "tshirt" not in shirt_terms

    jeans_terms = set(expand_search_token("jean"))
    assert {"jean", "jeans", "denim"}.issubset(jeans_terms)

    vneck_terms = set(expand_search_token("vneck"))
    assert {"vneck", "vnecks"}.issubset(vneck_terms)

    oversize_terms = set(expand_search_token("oversize"))
    assert {"oversize", "oversized"}.issubset(oversize_terms)
