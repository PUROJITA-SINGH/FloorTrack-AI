from datetime import UTC, datetime
import json
from pathlib import Path
import re
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Alert, Asset, AssetType, AuditLog, ParLevel, WebhookLog, Zone
from app.schemas import (
    ConfirmedDraft,
    InventoryRow,
    TransferDraft,
    TransferRecommendation,
)
from app.services.status_sweep import run_status_expiry_sweep

router = APIRouter(tags=["inventory"])

ACTIVE_PAR_ALERT_STATUSES = ("open", "acknowledged", "dismissed")

PROHIBITED_ALERT_TERMS = tuple(
    json.loads(
        Path(__file__).resolve().parents[1]
        .joinpath("prohibited_alert_terms.json")
        .read_text(encoding="utf-8")
    )
)
PROHIBITED_ALERT_PATTERN = re.compile(
    r"\b(?:" + "|".join(re.escape(term) for term in PROHIBITED_ALERT_TERMS) + r")\b",
    re.IGNORECASE,
)
TITLE_PERSON_PATTERN = re.compile(
    r"\b(?:Dr\.?|Doctor|Nurse|Mr\.?|Mrs\.?|Ms\.?)\s+[A-Z][a-z]{1,30}\b"
)
PERSON_NAME_PATTERN = re.compile(r"\b[A-Z][a-z]{1,30}\s+[A-Z][a-z]{1,30}\b")

BASE_ALLOWED_TITLE_CASE_PHRASES = {
    "infusion pump",
    "nurse station",
    "critical care",
    "emergency department",
    "ward alpha",
    "ward beta",
    "ward a",
    "ward b",
    "city hospital",
    "central supply",
    "operating room",
    "intensive care",
    "corridor 1",
    "storage room",
    "maintenance room",
    "par deficit",
    "location review",
    "surplus notice",
    "operational notice",
    "transfer recommendation",
}


COMMON_ALERT_WORDS = {
    "deficit", "surplus", "notice", "alert", "warning", "update", "report",
    "request", "record", "rebalance", "recommended", "transfer", "review",
    "required", "available", "storage", "inventory", "operational", "location",
    "care", "central", "supply", "room", "department", "unit", "floor",
    "ward", "station", "pump", "infusion", "critical", "equipment", "emergency",
    "operating", "general", "biomedical", "engineering", "maintenance",
    "patient", "status", "par", "needed", "level", "levels", "check"
}


def _get_allowed_phrases(db: Session | None = None) -> set[str]:
    phrases = set(BASE_ALLOWED_TITLE_CASE_PHRASES)
    if db is not None:
        try:
            for name in db.scalars(select(Zone.name)).all():
                phrases.add(name.casefold())
            for name in db.scalars(select(AssetType.name)).all():
                phrases.add(name.casefold())
        except Exception:
            pass
    return phrases


def validate_alert_text(title: str, message: str, db: Session | None = None) -> None:
    text = f"{title}. {message}"
    if PROHIBITED_ALERT_PATTERN.search(text):
        raise ValueError("Alert text contains a prohibited term")

    allowed = _get_allowed_phrases(db)

    # Check title prefixes: Dr. Rao, Nurse Priya, Mr. Smith, etc.
    for match in TITLE_PERSON_PATTERN.finditer(text):
        matched_str = match.group(0).casefold()
        if matched_str in allowed:
            continue
        words = matched_str.split()
        if len(words) == 2 and words[1] in COMMON_ALERT_WORDS:
            continue
        raise ValueError("Alert text must not contain an individual's name")

    # Check two Title-Case words (e.g. John Smith)
    for match in PERSON_NAME_PATTERN.finditer(text):
        matched_str = match.group(0).casefold()
        if matched_str in allowed:
            continue
        words = matched_str.split()
        if len(words) == 2 and (words[0] in COMMON_ALERT_WORDS or words[1] in COMMON_ALERT_WORDS):
            continue
        raise ValueError("Alert text must not contain an individual's name")


def _usable(now: datetime) -> Any:
    """The one definition of a usable asset: available and not expired."""
    return and_(
        Asset.operational_status == "available",
        (Asset.status_stale_after > now) | (Asset.status_stale_after.is_(None)),
    )


def _inventory_query(db: Session, now: datetime) -> list[Any]:
    usable_count = func.count(Asset.id).filter(_usable(now))
    in_use_count = func.count(Asset.id).filter(
        Asset.operational_status == "in_use",
        (Asset.status_stale_after > now) | Asset.status_stale_after.is_(None),
    )
    maintenance_count = func.count(Asset.id).filter(
        Asset.operational_status == "maintenance",
        (Asset.status_stale_after > now) | Asset.status_stale_after.is_(None),
    )
    status_unknown_count = func.count(Asset.id).filter(
        Asset.operational_status == "status_unknown"
    )
    return db.execute(
        select(
            Zone.id.label("zone_id"),
            Zone.name.label("zone_name"),
            AssetType.id.label("asset_type_id"),
            AssetType.name.label("asset_type_name"),
            usable_count.label("usable_count"),
            in_use_count.label("in_use_count"),
            maintenance_count.label("maintenance_count"),
            status_unknown_count.label("status_unknown_count"),
            ParLevel.par_count.label("par_count"),
        )
        .select_from(ParLevel)
        .join(Zone, Zone.id == ParLevel.zone_id)
        .join(AssetType, AssetType.id == ParLevel.asset_type_id)
        .outerjoin(
            Asset,
            and_(
                Asset.current_zone_id == ParLevel.zone_id,
                Asset.asset_type_id == ParLevel.asset_type_id,
            ),
        )
        .group_by(
            Zone.id,
            Zone.name,
            AssetType.id,
            AssetType.name,
            ParLevel.par_count,
        )
        .order_by(Zone.name, AssetType.name)
    ).all()


def ensure_par_deficit_alerts(db: Session) -> None:
    rows = _inventory_query(db, datetime.now(UTC))
    existing = db.execute(
        select(Alert.zone_id, Alert.asset_type_id, Alert.status).where(
            Alert.alert_type == "par_deficit",
        )
    ).all()
    alerts_by_pair: dict[tuple[Any, Any], list[str]] = {}
    for zone_id, asset_type_id, status in existing:
        alerts_by_pair.setdefault((zone_id, asset_type_id), []).append(status)
    created = False
    changed = False
    for row in rows:
        usable = row.usable_count or 0
        deficit = max(0, row.par_count - usable)
        key = (row.zone_id, row.asset_type_id)
        existing_statuses = alerts_by_pair.get(key, [])
        if deficit == 0:
            for alert in db.scalars(
                select(Alert).where(
                    Alert.zone_id == row.zone_id,
                    Alert.asset_type_id == row.asset_type_id,
                    Alert.alert_type == "par_deficit",
                    Alert.status.in_(ACTIVE_PAR_ALERT_STATUSES),
                )
            ):
                alert.status = "resolved"
                changed = True
            continue
        generated_title = "PAR deficit"
        figures = {
            "count": usable,
            "par_count": row.par_count,
            "severity": "high" if usable == 0 else "medium",
            "message": (
                f"Usable count ({usable}) is below PAR ({row.par_count}). "
                f"{deficit} additional units recommended."
            ),
        }
        validate_alert_text(generated_title, figures["message"], db)
        if any(status in ACTIVE_PAR_ALERT_STATUSES for status in existing_statuses):
            # An open alert follows the current figures. Acknowledged and
            # dismissed alerts keep the figures that a person acted on.
            for alert in db.scalars(
                select(Alert).where(
                    Alert.zone_id == row.zone_id,
                    Alert.asset_type_id == row.asset_type_id,
                    Alert.alert_type == "par_deficit",
                    Alert.status == "open",
                )
            ):
                if (alert.count, alert.par_count) != (usable, row.par_count):
                    for field, value in figures.items():
                        setattr(alert, field, value)
                    changed = True
            continue

        # A concurrent request may be creating this alert right now. The unique
        # index allows one active alert per pair, so the later insert is skipped.
        db.execute(
            insert(Alert)
            .values(
                alert_type="par_deficit",
                zone_id=row.zone_id,
                asset_type_id=row.asset_type_id,
                title=generated_title,
                status="open",
                **figures,
            )
            .on_conflict_do_nothing()
        )
        created = True
        alerts_by_pair.setdefault(key, []).append("open")

    if created or changed:
        db.commit()


@router.get("", response_model=list[InventoryRow])
def get_inventory(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    expired = run_status_expiry_sweep(db)
    if expired:
        db.commit()
    ensure_par_deficit_alerts(db)
    now = datetime.now(UTC)
    rows = _inventory_query(db, now)
    inventory = []
    for row in rows:
        usable = row.usable_count or 0
        par = row.par_count
        deficit = max(0, par - usable)
        inventory.append(
            {
                "zone_name": row.zone_name,
                "asset_type_name": row.asset_type_name,
                "usable_count": usable,
                "available_count": usable,
                "in_use_count": row.in_use_count or 0,
                "maintenance_count": row.maintenance_count or 0,
                "status_unknown_count": row.status_unknown_count or 0,
                "par_count": par,
                "status": "ok" if usable >= par else "deficit",
                "deficit_count": deficit,
                "surplus_count": max(0, usable - par),
            }
        )

    return inventory


class RedistributionDraftPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_zone_id: str = Field(min_length=1)
    destination_zone_id: str = Field(min_length=1)
    asset_id: str = Field(min_length=1)
    created_by: str = Field(min_length=1)


class DraftConfirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor: str = Field(min_length=1)


@router.get("/recommendations", response_model=list[TransferRecommendation])
def redistribution_recommendations(
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    expired = run_status_expiry_sweep(db)
    if expired:
        db.commit()
    now = datetime.now(UTC)
    rows = _inventory_query(db, now)
    deficits = [row for row in rows if (row.usable_count or 0) < row.par_count]
    surpluses = sorted(
        (row for row in rows if (row.usable_count or 0) > row.par_count),
        key=lambda row: (-(row.usable_count - row.par_count), row.zone_name),
    )
    # Units each source can still give without falling below its own PAR.
    remaining_surplus = {
        (row.zone_id, row.asset_type_id): row.usable_count - row.par_count
        for row in surpluses
    }
    recommendations: list[dict[str, Any]] = []
    used_asset_ids: list[Any] = []
    for deficit in deficits:
        needed = deficit.par_count - (deficit.usable_count or 0)
        for surplus in surpluses:
            if surplus.asset_type_id != deficit.asset_type_id:
                continue
            source = (surplus.zone_id, surplus.asset_type_id)
            wanted = min(needed, remaining_surplus[source])
            if wanted <= 0:
                continue
            candidates = db.scalars(
                select(Asset)
                .where(
                    Asset.current_zone_id == surplus.zone_id,
                    Asset.asset_type_id == surplus.asset_type_id,
                    _usable(now),
                    Asset.id.not_in(used_asset_ids),
                )
                .order_by(Asset.code)
                .limit(wanted)
            ).all()
            for candidate in candidates:
                used_asset_ids.append(candidate.id)
                recommendations.append(
                    {
                        "source_zone": surplus.zone_name,
                        "destination_zone": deficit.zone_name,
                        "asset_id": str(candidate.id),
                        "asset_code": candidate.code,
                        "asset_type": deficit.asset_type_name,
                        "status": "draft",
                        "requires_human_confirmation": True,
                        "reason": (
                            "The source zone has a surplus of usable assets and "
                            "the destination zone has a deficit."
                        ),
                    }
                )
            remaining_surplus[source] -= len(candidates)
            needed -= len(candidates)
    return recommendations


def _check_transfer(
    db: Session,
    source_zone_id: UUID,
    destination_zone_id: UUID,
    asset_id: UUID,
) -> None:
    """Refuse a transfer that the current records do not support."""
    asset = db.get(Asset, asset_id)
    if (
        db.get(Zone, source_zone_id) is None
        or db.get(Zone, destination_zone_id) is None
        or asset is None
    ):
        raise HTTPException(
            status_code=404,
            detail="Draft source, destination, or asset not found",
        )
    if source_zone_id == destination_zone_id:
        raise HTTPException(
            status_code=422,
            detail="Source and destination must be different zones",
        )
    if asset.current_zone_id != source_zone_id:
        raise HTTPException(
            status_code=409,
            detail="The asset is not recorded in the source zone",
        )
    usable = db.scalar(
        select(Asset.id).where(Asset.id == asset_id, _usable(datetime.now(UTC)))
    )
    if usable is None:
        raise HTTPException(
            status_code=409,
            detail="Only an asset with a current 'available' status can be transferred",
        )


@router.post("/redistributions", response_model=TransferDraft)
def create_redistribution_draft(
    payload: RedistributionDraftPayload,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    actor = payload.created_by.strip()
    if not actor:
        raise HTTPException(status_code=422, detail="created_by is required")
    try:
        source_zone_id = UUID(payload.source_zone_id)
        destination_zone_id = UUID(payload.destination_zone_id)
        asset_id = UUID(payload.asset_id)
    except ValueError as error:
        raise HTTPException(status_code=422, detail="Draft IDs must be valid UUIDs") from error
    _check_transfer(db, source_zone_id, destination_zone_id, asset_id)
    draft_payload = {
        "source_zone_id": str(source_zone_id),
        "destination_zone_id": str(destination_zone_id),
        "asset_id": str(asset_id),
        "created_by": actor,
    }
    draft = WebhookLog(
        webhook_type="redistribution",
        payload=draft_payload,
        status="draft",
    )
    db.add(draft)
    db.commit()
    return {
        "id": str(draft.id),
        "status": draft.status,
        "requires_human_confirmation": True,
    }


@router.post("/redistributions/{draft_id}/confirm", response_model=ConfirmedDraft)
def confirm_redistribution_draft(
    draft_id: str,
    payload: DraftConfirmation,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        draft_uuid = UUID(draft_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Draft not found") from error
    draft = db.get(WebhookLog, draft_uuid)
    actor = payload.actor.strip()
    if draft is None or draft.webhook_type != "redistribution":
        raise HTTPException(status_code=404, detail="Draft not found")
    if not actor:
        raise HTTPException(status_code=422, detail="actor is required")
    if draft.status != "draft":
        raise HTTPException(status_code=409, detail="Draft is no longer pending")
    # The asset may have changed since the draft was written.
    _check_transfer(
        db,
        *(
            UUID(draft.payload[field])
            for field in ("source_zone_id", "destination_zone_id", "asset_id")
        ),
    )
    draft.status = "confirmed"
    db.add(
        AuditLog(
            action="redistribution_confirmed",
            entity_type="redistribution_draft",
            entity_id=str(draft.id),
            actor=actor,
            details=draft.payload,
        )
    )
    db.commit()
    return {"id": str(draft.id), "status": draft.status, "confirmed_by": actor}
