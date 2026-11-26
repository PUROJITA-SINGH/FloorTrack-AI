"""Create FloorTrack PostgreSQL schema.

Revision ID: 0001_initial_postgresql
Revises: None
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0001_initial_postgresql"
down_revision = None
branch_labels = None
depends_on = None


uuid = postgresql.UUID(as_uuid=True)
jsonb = postgresql.JSONB()
dt = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS pgcrypto')

    # Operational values and confidence/decision values are TEXT plus named CHECK constraints.

    op.create_table(
        "facilities",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "floors",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("facility_id", uuid, sa.ForeignKey("facilities.id"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("floor_number", sa.Integer(), nullable=False),
        sa.Column("svg_path", sa.Text()),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "zones",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("floor_id", uuid, sa.ForeignKey("floors.id"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("zone_type", sa.Text(), nullable=False),
        sa.Column("polygon_json", jsonb, nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "asset_types",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "users",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "assets",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("code", sa.Text(), nullable=False, unique=True),
        sa.Column("serial_number", sa.Text()),
        sa.Column("qr_code", sa.Text()),
        sa.Column("asset_type_id", uuid, sa.ForeignKey("asset_types.id"), nullable=False),
        sa.Column("floor_id", uuid, sa.ForeignKey("floors.id"), nullable=False),
        sa.Column("current_zone_id", uuid, sa.ForeignKey("zones.id")),
        sa.Column("operational_status", sa.Text(), nullable=False),
        sa.Column("status_source", sa.Text()),
        sa.Column("status_actor", sa.Text()),
        sa.Column("status_adapter_name", sa.Text()),
        sa.Column("status_reason", sa.Text()),
        sa.Column("status_confirmed_at", dt, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("status_stale_after", dt),
        sa.Column("last_fusion_at", dt),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.CheckConstraint("operational_status IN ('available', 'in_use', 'maintenance', 'status_unknown')", name="ck_assets_operational_status"),
    )
    op.create_table(
        "asset_identifiers",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("asset_id", uuid, sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("identifier_type", sa.Text(), nullable=False),
        sa.Column("identifier_value", sa.Text(), nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("identifier_type", "identifier_value", name="uq_asset_identifiers_type_value"),
    )
    op.create_table(
        "tags",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("asset_id", uuid, sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("tag_type", sa.Text(), nullable=False),
        sa.Column("tag_value", sa.Text(), nullable=False, unique=True),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "gateways",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("floor_id", uuid, sa.ForeignKey("floors.id"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("x", sa.Float(), nullable=False),
        sa.Column("y", sa.Float(), nullable=False),
        sa.Column("heartbeat_timeout_s", sa.Integer(), nullable=False),
        sa.Column("capabilities", jsonb, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("last_heartbeat_at", dt),
        sa.Column("last_seen_at", dt),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "cameras",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("floor_id", uuid, sa.ForeignKey("floors.id"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("coverage_zone_ids", jsonb, nullable=False),
        sa.Column("heartbeat_timeout_s", sa.Integer(), nullable=False),
        sa.Column("last_heartbeat_at", dt),
        sa.Column("last_seen_at", dt),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "camera_events",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("camera_id", uuid, sa.ForeignKey("cameras.id"), nullable=False),
        sa.Column("asset_id", uuid, sa.ForeignKey("assets.id")),
        sa.Column("event_id", sa.Text(), nullable=False, unique=True),
        sa.Column("timestamp", dt, nullable=False),
        sa.Column("zone_id", uuid, sa.ForeignKey("zones.id")),
        sa.Column("confidence", sa.Float()),
        sa.Column("raw_payload", jsonb, nullable=False),
        sa.Column("unknown_asset", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "ble_events",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("tag_id", uuid, sa.ForeignKey("tags.id")),
        sa.Column("asset_id", uuid, sa.ForeignKey("assets.id")),
        sa.Column("event_id", sa.Text(), nullable=False, unique=True),
        sa.Column("timestamp", dt, nullable=False),
        sa.Column("readings", jsonb, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("raw_payload", jsonb, nullable=False),
        sa.Column("unknown_asset", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.UniqueConstraint("tag_id", "timestamp", name="uq_ble_events_tag_timestamp"),
    )
    op.create_table(
        "ble_readings",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("ble_event_id", uuid, sa.ForeignKey("ble_events.id"), nullable=False),
        sa.Column("gateway_id", uuid, sa.ForeignKey("gateways.id"), nullable=False),
        sa.Column("rssi", sa.Float(), nullable=False),
        sa.Column("raw_payload", jsonb, nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "fusion_decisions",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("asset_id", uuid, sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("decision_status", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("confidence_band", sa.Text(), nullable=False),
        sa.Column("confidence_breakdown", jsonb, nullable=False),
        sa.Column("calibration_info", jsonb, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("evidence_links", jsonb, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("camera_zone_id", uuid, sa.ForeignKey("zones.id")),
        sa.Column("ble_zone_id", uuid, sa.ForeignKey("zones.id")),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("evidence_window_start", dt, nullable=False),
        sa.Column("evidence_window_end", dt, nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.CheckConstraint("decision_status IN ('confirmed', 'sensor_disagreement', 'stale', 'unknown')", name="ck_fusion_decisions_decision_status"),
        sa.CheckConstraint("confidence_band IN ('high', 'medium', 'low', 'stale')", name="ck_fusion_decisions_confidence_band"),
    )
    op.create_table(
        "location_estimates",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("asset_id", uuid, sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("fusion_decision_id", uuid, sa.ForeignKey("fusion_decisions.id")),
        sa.Column("x", sa.Float(), nullable=False),
        sa.Column("y", sa.Float(), nullable=False),
        sa.Column("zone_id", uuid, sa.ForeignKey("zones.id"), nullable=False),
        sa.Column("gateway_count", sa.Integer(), nullable=False),
        sa.Column("ble_quality", sa.Float(), nullable=False),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "fusion_evidence",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("fusion_decision_id", uuid, sa.ForeignKey("fusion_decisions.id"), nullable=False),
        sa.Column("source_type", sa.Text(), nullable=False),
        sa.Column("source_id", uuid, nullable=False),
        sa.Column("payload", jsonb, nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "asset_status_history",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("asset_id", uuid, sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("actor", sa.Text()),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("adapter_name", sa.Text()),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "asset_current_state",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("asset_id", uuid, sa.ForeignKey("assets.id"), nullable=False, unique=True),
        sa.Column("zone_id", uuid, sa.ForeignKey("zones.id")),
        sa.Column("confidence_band", sa.Text(), nullable=False),
        sa.Column("decision_status", sa.Text(), nullable=False),
        sa.Column("last_fusion_decision_id", uuid, sa.ForeignKey("fusion_decisions.id")),
        sa.Column("updated_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.CheckConstraint("confidence_band IN ('high', 'medium', 'low', 'stale')", name="ck_asset_current_state_confidence_band"),
        sa.CheckConstraint("decision_status IN ('confirmed', 'sensor_disagreement', 'stale', 'unknown')", name="ck_asset_current_state_decision_status"),
    )
    op.create_table(
        "asset_location_history",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("asset_id", uuid, sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("zone_id", uuid, sa.ForeignKey("zones.id")),
        sa.Column("fusion_decision_id", uuid, sa.ForeignKey("fusion_decisions.id"), nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "par_levels",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("zone_id", uuid, sa.ForeignKey("zones.id"), nullable=False),
        sa.Column("asset_type_id", uuid, sa.ForeignKey("asset_types.id"), nullable=False),
        sa.Column("par_count", sa.Integer(), nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "inventory_snapshots",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("zone_id", uuid, sa.ForeignKey("zones.id"), nullable=False),
        sa.Column("asset_type_id", uuid, sa.ForeignKey("asset_types.id"), nullable=False),
        sa.Column("usable_count", sa.Integer(), nullable=False),
        sa.Column("par_count", sa.Integer(), nullable=False),
        sa.Column("snapshot_at", dt, nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "alerts",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("alert_type", sa.Text(), nullable=False),
        sa.Column("asset_id", uuid, sa.ForeignKey("assets.id")),
        sa.Column("zone_id", uuid, sa.ForeignKey("zones.id"), nullable=False),
        sa.Column("asset_type_id", uuid, sa.ForeignKey("asset_types.id"), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("par_count", sa.Integer(), nullable=False),
        sa.Column("severity", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default=sa.text("'open'")),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("acknowledged_at", dt),
        sa.Column("acknowledged_by", sa.Text()),
    )
    op.create_table(
        "alert_actions",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("alert_id", uuid, sa.ForeignKey("alerts.id"), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("actor", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text()),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "demand_events",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("zone_id", uuid, sa.ForeignKey("zones.id"), nullable=False),
        sa.Column("asset_type_id", uuid, sa.ForeignKey("asset_types.id"), nullable=False),
        sa.Column("demand_count", sa.Integer(), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "forecast_snapshots",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("zone_id", uuid, sa.ForeignKey("zones.id")),
        sa.Column("asset_type_id", uuid, sa.ForeignKey("asset_types.id"), nullable=False),
        sa.Column("horizon_days", sa.Integer(), nullable=False),
        sa.Column("demand", sa.Integer(), nullable=False),
        sa.Column("usable_inventory", sa.Integer(), nullable=False),
        sa.Column("shortfall_units", sa.Integer(), nullable=False),
        sa.Column("shortage_indicator", sa.Float(), nullable=False),
        sa.Column("band", sa.Text(), nullable=False),
        sa.Column("assumptions", jsonb, nullable=False),
        sa.Column("calibrated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "audit_logs",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.Text(), nullable=False),
        sa.Column("entity_id", sa.Text(), nullable=False),
        sa.Column("actor", sa.Text(), nullable=False),
        sa.Column("details", jsonb, nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )

    op.create_table(
        "movement_history",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("asset_id", uuid, sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("from_zone_id", uuid, sa.ForeignKey("zones.id")),
        sa.Column("to_zone_id", uuid, sa.ForeignKey("zones.id")),
        sa.Column("fusion_decision_id", uuid, sa.ForeignKey("fusion_decisions.id"), nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "sensor_heartbeats",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("sensor_type", sa.Text(), nullable=False),
        sa.Column("sensor_id", sa.Text(), nullable=False),
        sa.Column("timestamp", dt, nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "floor_plans",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("floor_id", uuid, sa.ForeignKey("floors.id"), nullable=False),
        sa.Column("svg_content", sa.Text(), nullable=False),
        sa.Column("zone_json", jsonb, nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "coverage_figures",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("camera_id", uuid, sa.ForeignKey("cameras.id")),
        sa.Column("zone_id", uuid, sa.ForeignKey("zones.id"), nullable=False),
        sa.Column("coverage_percent", sa.Float(), nullable=False),
        sa.Column("computed_at", dt, nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "retention_policies",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("table_name", sa.Text(), nullable=False),
        sa.Column("retention_days", sa.Integer(), nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "webhook_log",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("webhook_type", sa.Text(), nullable=False),
        sa.Column("payload", jsonb, nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "scenario_runs",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("scenario_name", sa.Text(), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("inputs", jsonb, nullable=False),
        sa.Column("outputs", jsonb, nullable=False),
        sa.Column("created_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )
    op.create_table(
        "system_config",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("key", sa.Text(), nullable=False, unique=True),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column("updated_at", dt, nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
    )

    op.create_index("ix_assets_code", "assets", ["code"])
    op.create_index("ix_assets_asset_type_id", "assets", ["asset_type_id"])
    op.create_index("ix_assets_current_zone_id", "assets", ["current_zone_id"])
    op.create_index("ix_camera_events_camera_id_timestamp", "camera_events", ["camera_id", "timestamp"])
    op.create_index("ix_camera_events_asset_id", "camera_events", ["asset_id"])
    op.create_index("ix_ble_events_tag_id_timestamp", "ble_events", ["tag_id", "timestamp"])
    op.create_index("ix_ble_events_asset_id", "ble_events", ["asset_id"])
    op.create_index("ix_fusion_decisions_asset_id_created_at", "fusion_decisions", ["asset_id", "created_at"])
    op.create_index("ix_gateways_last_heartbeat_at", "gateways", ["last_heartbeat_at"])
    op.create_index("ix_cameras_last_heartbeat_at", "cameras", ["last_heartbeat_at"])
    op.create_index("ix_alerts_zone_id_status", "alerts", ["zone_id", "status"])
    op.create_index("ix_demand_events_zone_id_asset_type_id", "demand_events", ["zone_id", "asset_type_id"])
    op.create_index(
        "uq_alerts_active_par_deficit_zone_asset_type",
        "alerts",
        ["zone_id", "asset_type_id"],
        unique=True,
        postgresql_where=sa.text("alert_type = 'par_deficit' AND status IN ('open', 'acknowledged', 'dismissed')"),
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
    op.execute(
        """
        CREATE TRIGGER validate_asset_status_insert
        BEFORE INSERT ON assets
        FOR EACH ROW EXECUTE FUNCTION validate_asset_status_provenance()
        """
    )
    op.execute(
        """
        CREATE TRIGGER validate_asset_status_update
        BEFORE UPDATE ON assets
        FOR EACH ROW EXECUTE FUNCTION validate_asset_status_provenance()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS validate_asset_status_update ON assets")
    op.execute("DROP TRIGGER IF EXISTS validate_asset_status_insert ON assets")
    op.execute("DROP FUNCTION IF EXISTS validate_asset_status_provenance()")

    for table in (
        "system_config", "scenario_runs", "webhook_log", "retention_policies",
        "coverage_figures", "floor_plans", "sensor_heartbeats", "movement_history",
        "audit_logs", "forecast_snapshots", "demand_events", "alert_actions",
        "alerts", "inventory_snapshots", "par_levels", "asset_location_history",
        "asset_current_state", "asset_status_history", "fusion_evidence",
        "location_estimates", "fusion_decisions", "ble_readings", "ble_events",
        "camera_events", "cameras", "gateways", "tags", "asset_identifiers",
        "assets", "users", "asset_types", "zones", "floors", "facilities",
    ):
        op.drop_table(table)


