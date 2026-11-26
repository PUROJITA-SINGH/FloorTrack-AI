"""Remove status_confirmed_at server default and clean up status_unknown rows.

Revision ID: 0002_status_confirmed_at
Revises: 0001_initial_postgresql
"""

from alembic import op
import sqlalchemy as sa


revision = "0002_status_confirmed_at"
down_revision = "0001_initial_postgresql"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "assets",
        "status_confirmed_at",
        existing_type=sa.DateTime(timezone=True),
        existing_nullable=True,
        server_default=None,
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION validate_asset_status_provenance()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $function$
        BEGIN
            IF NEW.operational_status = 'status_unknown' AND TG_OP = 'INSERT' THEN
                RETURN NEW;
            END IF;

            IF TG_OP = 'UPDATE'
               AND NEW.operational_status = 'status_unknown'
               AND OLD.operational_status = 'status_unknown'
               AND NEW.status_source IS NOT DISTINCT FROM OLD.status_source
               AND NEW.status_actor IS NOT DISTINCT FROM OLD.status_actor
               AND NEW.status_adapter_name IS NOT DISTINCT FROM OLD.status_adapter_name
               AND NEW.status_reason IS NOT DISTINCT FROM OLD.status_reason
               AND (
                   NEW.status_confirmed_at IS NOT DISTINCT FROM OLD.status_confirmed_at
                   OR NEW.status_confirmed_at IS NULL
               ) THEN
                RETURN NEW;
            END IF;

            IF NEW.status_source = 'user' THEN
                IF NULLIF(BTRIM(COALESCE(NEW.status_actor, '')), '') IS NULL
                   OR NULLIF(BTRIM(COALESCE(NEW.status_reason, '')), '') IS NULL
                   OR (NEW.operational_status <> 'status_unknown' AND NEW.status_confirmed_at IS NULL) THEN
                    IF TG_OP = 'UPDATE' THEN
                        RAISE EXCEPTION 'Operational status changes require valid provenance' USING ERRCODE = '23514';
                    END IF;
                    RAISE EXCEPTION 'Invalid operational status provenance' USING ERRCODE = '23514';
                END IF;
            ELSIF NEW.status_source = 'workflow_adapter' THEN
                IF NULLIF(BTRIM(COALESCE(NEW.status_adapter_name, NEW.status_actor, '')), '') IS NULL
                   OR NULLIF(BTRIM(COALESCE(NEW.status_reason, '')), '') IS NULL
                   OR (NEW.operational_status <> 'status_unknown' AND NEW.status_confirmed_at IS NULL) THEN
                    IF TG_OP = 'UPDATE' THEN
                        RAISE EXCEPTION 'Operational status changes require valid provenance' USING ERRCODE = '23514';
                    END IF;
                    RAISE EXCEPTION 'Invalid operational status provenance' USING ERRCODE = '23514';
                END IF;
            ELSE
                IF TG_OP = 'UPDATE' THEN
                    RAISE EXCEPTION 'Operational status changes require valid provenance' USING ERRCODE = '23514';
                END IF;
                RAISE EXCEPTION 'Invalid operational status provenance' USING ERRCODE = '23514';
            END IF;

            IF NEW.operational_status = 'available' AND NEW.status_stale_after IS NULL THEN
                RAISE EXCEPTION 'Invalid operational status provenance' USING ERRCODE = '23514';
            END IF;
            IF TG_OP = 'UPDATE'
               AND NEW.operational_status IS DISTINCT FROM OLD.operational_status
               AND NEW.status_source IS NOT DISTINCT FROM OLD.status_source
               AND NEW.status_actor IS NOT DISTINCT FROM OLD.status_actor
               AND NEW.status_adapter_name IS NOT DISTINCT FROM OLD.status_adapter_name
               AND NEW.status_reason IS NOT DISTINCT FROM OLD.status_reason
               AND NEW.status_confirmed_at IS NOT DISTINCT FROM OLD.status_confirmed_at THEN
                RAISE EXCEPTION 'Operational status changes require valid provenance' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $function$;
        """
    )

    op.execute(
        "UPDATE assets SET status_confirmed_at = NULL WHERE operational_status = 'status_unknown' AND status_confirmed_at IS NOT NULL"
    )


def downgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION validate_asset_status_provenance()
        RETURNS trigger
        LANGUAGE plpgsql
        AS $function$
        BEGIN
            IF NEW.operational_status = 'status_unknown' AND TG_OP = 'INSERT' THEN
                RETURN NEW;
            END IF;

            IF TG_OP = 'UPDATE'
               AND NEW.operational_status = 'status_unknown'
               AND OLD.operational_status = 'status_unknown'
               AND NEW.status_source IS NOT DISTINCT FROM OLD.status_source
               AND NEW.status_actor IS NOT DISTINCT FROM OLD.status_actor
               AND NEW.status_adapter_name IS NOT DISTINCT FROM OLD.status_adapter_name
               AND NEW.status_reason IS NOT DISTINCT FROM OLD.status_reason
               AND NEW.status_confirmed_at IS NOT DISTINCT FROM OLD.status_confirmed_at THEN
                RETURN NEW;
            END IF;

            IF NEW.status_source = 'user' THEN
                IF NULLIF(BTRIM(COALESCE(NEW.status_actor, '')), '') IS NULL
                   OR NULLIF(BTRIM(COALESCE(NEW.status_reason, '')), '') IS NULL
                   OR NEW.status_confirmed_at IS NULL THEN
                    IF TG_OP = 'UPDATE' THEN
                        RAISE EXCEPTION 'Operational status changes require valid provenance' USING ERRCODE = '23514';
                    END IF;
                    RAISE EXCEPTION 'Invalid operational status provenance' USING ERRCODE = '23514';
                END IF;
            ELSIF NEW.status_source = 'workflow_adapter' THEN
                IF NULLIF(BTRIM(COALESCE(NEW.status_adapter_name, NEW.status_actor, '')), '') IS NULL
                   OR NULLIF(BTRIM(COALESCE(NEW.status_reason, '')), '') IS NULL
                   OR NEW.status_confirmed_at IS NULL THEN
                    IF TG_OP = 'UPDATE' THEN
                        RAISE EXCEPTION 'Operational status changes require valid provenance' USING ERRCODE = '23514';
                    END IF;
                    RAISE EXCEPTION 'Invalid operational status provenance' USING ERRCODE = '23514';
                END IF;
            ELSE
                IF TG_OP = 'UPDATE' THEN
                    RAISE EXCEPTION 'Operational status changes require valid provenance' USING ERRCODE = '23514';
                END IF;
                RAISE EXCEPTION 'Invalid operational status provenance' USING ERRCODE = '23514';
            END IF;

            IF NEW.operational_status = 'available' AND NEW.status_stale_after IS NULL THEN
                RAISE EXCEPTION 'Invalid operational status provenance' USING ERRCODE = '23514';
            END IF;
            IF TG_OP = 'UPDATE'
               AND NEW.operational_status IS DISTINCT FROM OLD.operational_status
               AND NEW.status_source IS NOT DISTINCT FROM OLD.status_source
               AND NEW.status_actor IS NOT DISTINCT FROM OLD.status_actor
               AND NEW.status_adapter_name IS NOT DISTINCT FROM OLD.status_adapter_name
               AND NEW.status_reason IS NOT DISTINCT FROM OLD.status_reason
               AND NEW.status_confirmed_at IS NOT DISTINCT FROM OLD.status_confirmed_at THEN
                RAISE EXCEPTION 'Operational status changes require valid provenance' USING ERRCODE = '23514';
            END IF;
            RETURN NEW;
        END;
        $function$;
        """
    )
    op.alter_column(
        "assets",
        "status_confirmed_at",
        existing_type=sa.DateTime(timezone=True),
        existing_nullable=True,
        server_default=sa.text("CURRENT_TIMESTAMP"),
    )
