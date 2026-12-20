"""Create shipment_webhook_events table for idempotent Shiprocket webhook processing.

Revision ID: 0007_shipment_webhook_events
Revises: 0006_order_idempotency
Create Date: 2026-12-20 03:15:00+00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007_shipment_webhook_events"
down_revision: str | None = "0006_order_idempotency"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE shipment_webhook_events (
            id UUID PRIMARY KEY,
            shipment_id UUID NULL REFERENCES shipments(id) ON DELETE SET NULL,
            provider VARCHAR(30) NOT NULL DEFAULT 'shiprocket',
            external_event_id VARCHAR(150) NOT NULL,
            awb_code VARCHAR(80) NULL,
            event_type VARCHAR(120) NOT NULL,
            signature_verified BOOLEAN NOT NULL DEFAULT false,
            processing_status VARCHAR(20) NOT NULL DEFAULT 'received',
            payload_json JSONB NOT NULL,
            error_message TEXT NULL,
            processed_at TIMESTAMPTZ NULL,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT shipment_webhook_events_provider_event
                UNIQUE (provider, external_event_id),
            CONSTRAINT ck_shipment_webhook_events_status_valid
                CHECK (processing_status IN ('received', 'processed', 'ignored', 'failed'))
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_shipment_webhook_events_shipment_id "
        "ON shipment_webhook_events (shipment_id)"
    )
    op.execute(
        "CREATE INDEX ix_shipment_webhook_events_awb ON shipment_webhook_events (awb_code)"
    )
    op.execute(
        "CREATE INDEX ix_shipment_webhook_events_type ON shipment_webhook_events (event_type)"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS shipment_webhook_events")
