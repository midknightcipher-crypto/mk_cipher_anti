"""Seed configurable CMS pages, size guide, and draft-for-review legal policies.

Revision ID: 0010_cms_pages_and_policies
Revises: 0009_returns_policy_exchanges
Create Date: 2026-12-20 05:20:00+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0010_cms_pages_and_policies"
down_revision: str | None = "0009_returns_policy_exchanges"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO site_settings (id, setting_key, value_json, group_name, description, is_public)
        VALUES
        (
            gen_random_uuid(),
            'page.about',
            '{
                "eyebrow": "About MIDKNIGHT CIPHER",
                "headline": "Quiet architecture for the modern wardrobe.",
                "lead": "MIDKNIGHT CIPHER was built around a singular belief: contemporary menswear does not need loud graphics or fleeting trends to command presence.",
                "body": "Our foundational capsule concentrates on three pillars — T-shirts, shirts, and jeans — developed with disciplined attention to heavyweight natural textiles, collar recovery, shoulder drop, drape, and wash longevity.",
                "seo_title": "About Us",
                "seo_description": "Discover the design philosophy, monochrome palette, and fabric craftsmanship behind MIDKNIGHT CIPHER."
            }'::jsonb,
            'content',
            'Admin-editable About Us page content.',
            true
        ),
        (
            gen_random_uuid(),
            'page.size_guide',
            '{
                "title": "Size Guide",
                "note": "All garment measurements are listed in inches and may vary by ±0.5 in due to natural fabric wash shrinkage.",
                "categories": [
                    {
                        "name": "T-Shirts (Chest / Length / Shoulder)",
                        "rows": [
                            {"size": "XS", "col1": "38", "col2": "26.5", "col3": "17.5"},
                            {"size": "S", "col1": "40", "col2": "27.5", "col3": "18.5"},
                            {"size": "M", "col1": "42", "col2": "28.5", "col3": "19.5"},
                            {"size": "L", "col1": "44", "col2": "29.5", "col3": "20.5"},
                            {"size": "XL", "col1": "46", "col2": "30.5", "col3": "21.5"},
                            {"size": "XXL", "col1": "48", "col2": "31.5", "col3": "22.5"}
                        ],
                        "headers": ["Size", "Chest (in)", "Length (in)", "Shoulder (in)"]
                    },
                    {
                        "name": "Shirts (Chest / Length / Sleeve)",
                        "rows": [
                            {"size": "S", "col1": "40", "col2": "28.5", "col3": "24.5"},
                            {"size": "M", "col1": "42", "col2": "29.5", "col3": "25.0"},
                            {"size": "L", "col1": "44", "col2": "30.5", "col3": "25.5"},
                            {"size": "XL", "col1": "46", "col2": "31.0", "col3": "26.0"},
                            {"size": "XXL", "col1": "48", "col2": "31.5", "col3": "26.5"}
                        ],
                        "headers": ["Size", "Chest (in)", "Length (in)", "Sleeve (in)"]
                    },
                    {
                        "name": "Jeans (Waist / Hip / Inseam)",
                        "rows": [
                            {"size": "28", "col1": "29", "col2": "37", "col3": "30"},
                            {"size": "30", "col1": "31", "col2": "39", "col3": "30.5"},
                            {"size": "32", "col1": "33", "col2": "41", "col3": "31"},
                            {"size": "34", "col1": "35", "col2": "43", "col3": "31.5"},
                            {"size": "36", "col1": "37", "col2": "45", "col3": "32"}
                        ],
                        "headers": ["Size", "Waist (in)", "Hip (in)", "Inseam (in)"]
                    }
                ]
            }'::jsonb,
            'content',
            'Admin-editable measurement guide for T-shirts, shirts, and jeans.',
            true
        ),
        (
            gen_random_uuid(),
            'policy.shipping',
            '{
                "title": "Shipping Policy",
                "review_status": "draft_for_review",
                "last_reviewed": "Pending legal & business review",
                "seo_description": "Estimated dispatch timelines, shipping thresholds, and courier tracking details for MIDKNIGHT CIPHER.",
                "sections": [
                    {"heading": "Dispatch & Couriers", "body": "Orders are processed within configured business-day windows and dispatched via courier partners integrated through Shiprocket across serviceable Indian pincodes."},
                    {"heading": "Shipping Charges", "body": "Shipping fees and complimentary shipping thresholds are calculated dynamically on the backend during checkout and displayed prior to payment confirmation."}
                ]
            }'::jsonb,
            'policies',
            'Draft shipping policy — review and finalize before live launch.',
            true
        ),
        (
            gen_random_uuid(),
            'policy.returns',
            '{
                "title": "Return and Refund Policy",
                "review_status": "draft_for_review",
                "last_reviewed": "Pending legal & business review",
                "seo_description": "Eligibility criteria, inspection steps, exchanges, and refund processing details.",
                "sections": [
                    {"heading": "Eligibility & Window", "body": "Return and exchange windows are governed by the active store returns policy (currently configurable from Admin Settings). Items must be unworn, unwashed, with original tags intact."},
                    {"heading": "Inspection & Refunds", "body": "Refunds are never triggered automatically upon request submission. Eligible refunds are issued to the original payment method only after approval, receipt, and inspection."}
                ]
            }'::jsonb,
            'policies',
            'Draft return and refund policy — review before live launch.',
            true
        ),
        (
            gen_random_uuid(),
            'policy.privacy',
            '{
                "title": "Privacy Policy",
                "review_status": "draft_for_review",
                "last_reviewed": "Pending legal & business review",
                "seo_description": "How MIDKNIGHT CIPHER handles customer data, sessions, and third-party payment processing.",
                "sections": [
                    {"heading": "Information We Process", "body": "We process only the account, shipping, order, and browsing data required to fulfill orders and deliver requested storefront features. Replace this draft with legal-counsel-approved text before production launch."},
                    {"heading": "Payments & Security", "body": "Card credentials are collected directly by Stripe and are never stored on MIDKNIGHT CIPHER servers."}
                ]
            }'::jsonb,
            'policies',
            'Draft privacy policy — replace with counsel-approved text before launch.',
            true
        ),
        (
            gen_random_uuid(),
            'policy.terms',
            '{
                "title": "Terms and Conditions",
                "review_status": "draft_for_review",
                "last_reviewed": "Pending legal & business review",
                "seo_description": "Storefront usage terms, server-verified pricing, and order acceptance policy.",
                "sections": [
                    {"heading": "Pricing & Orders", "body": "All prices, discounts, taxes, and stock availability are verified server-side at checkout. Final legal jurisdiction and governing-law clauses must be inserted by business counsel before live launch."},
                    {"heading": "Accounts", "body": "Customers are responsible for safeguarding account credentials and reporting suspected unauthorized access promptly."}
                ]
            }'::jsonb,
            'policies',
            'Draft terms and conditions — review before live launch.',
            true
        ),
        (
            gen_random_uuid(),
            'policy.cancellation',
            '{
                "title": "Cancellation Policy",
                "review_status": "draft_for_review",
                "last_reviewed": "Pending legal & business review",
                "seo_description": "When and how customer orders may be cancelled prior to shipment dispatch.",
                "sections": [
                    {"heading": "Pre-Dispatch Cancellation", "body": "Orders in pending payment, confirmed, or processing status may be cancelled directly from your Order Details page prior to courier dispatch."},
                    {"heading": "Inventory & Refunds", "body": "Cancelling an eligible order immediately releases reserved inventory. Paid orders cancelled before dispatch are refunded to the original payment method according to final business policy."}
                ]
            }'::jsonb,
            'policies',
            'Draft cancellation policy — review before live launch.',
            true
        )
        ON CONFLICT (setting_key) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM site_settings
        WHERE setting_key IN (
            'page.about',
            'page.size_guide',
            'policy.shipping',
            'policy.returns',
            'policy.privacy',
            'policy.terms',
            'policy.cancellation'
        )
        """
    )
