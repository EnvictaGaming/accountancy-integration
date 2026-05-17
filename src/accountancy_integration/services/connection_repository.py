import json
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from accountancy_integration.db.models import MerchantRow, ProviderConnectionRow
from accountancy_integration.domain.models import (
    ConnectionStatus,
    JourneyStep,
    ProviderConfiguration,
    ProviderId,
)
from accountancy_integration.providers.credentials import ProviderCredentials


def ensure_merchant(db: Session, merchant_id: str, name: str = "") -> MerchantRow:
    merchant = db.get(MerchantRow, merchant_id)
    if merchant is None:
        merchant = MerchantRow(id=merchant_id, name=name or merchant_id)
        db.add(merchant)
        db.commit()
        db.refresh(merchant)
    return merchant


def get_connection(db: Session, connection_id: str) -> ProviderConnectionRow | None:
    return db.get(ProviderConnectionRow, connection_id)


def get_active_connection(
    db: Session, merchant_id: str, provider: ProviderId
) -> ProviderConnectionRow | None:
    return (
        db.query(ProviderConnectionRow)
        .filter_by(
            merchant_id=merchant_id,
            provider=provider.value,
            status=ConnectionStatus.ACTIVE.value,
        )
        .order_by(ProviderConnectionRow.updated_at.desc())
        .first()
    )


def create_connection(
    db: Session, merchant_id: str, provider: ProviderId
) -> ProviderConnectionRow:
    ensure_merchant(db, merchant_id)
    connection = ProviderConnectionRow(
        id=str(uuid.uuid4()),
        merchant_id=merchant_id,
        provider=provider.value,
        status=ConnectionStatus.PENDING_OAUTH.value,
        journey_step=JourneyStep.OAUTH.value,
    )
    db.add(connection)
    db.commit()
    db.refresh(connection)
    return connection


def list_connections(db: Session, merchant_id: str) -> list[ProviderConnectionRow]:
    return (
        db.query(ProviderConnectionRow)
        .filter_by(merchant_id=merchant_id)
        .order_by(ProviderConnectionRow.updated_at.desc())
        .all()
    )


def connection_to_credentials(row: ProviderConnectionRow) -> ProviderCredentials:
    return ProviderCredentials(
        accessToken=row.access_token or "",
        refreshToken=row.refresh_token,
        tenantId=row.provider_tenant_id,
        expiresAt=row.token_expires_at,
    )


def load_configuration(row: ProviderConnectionRow) -> ProviderConfiguration:
    data = json.loads(row.configuration_json or "{}")
    return ProviderConfiguration.model_validate(data)


def save_configuration(db: Session, row: ProviderConnectionRow, config: ProviderConfiguration) -> None:
    row.configuration_json = config.model_dump_json(by_alias=True)
    row.status = ConnectionStatus.ACTIVE.value
    row.journey_step = JourneyStep.COMPLETE.value
    row.updated_at = datetime.now(timezone.utc)
    db.commit()


def save_tokens(
    db: Session,
    row: ProviderConnectionRow,
    tokens: ProviderCredentials,
    *,
    next_step: JourneyStep = JourneyStep.CONFIGURE,
) -> None:
    row.access_token = tokens.access_token
    row.refresh_token = tokens.refresh_token
    if tokens.tenant_id:
        row.provider_tenant_id = tokens.tenant_id
    row.token_expires_at = tokens.expires_at
    row.status = ConnectionStatus.PENDING_CONFIG.value
    row.journey_step = next_step.value
    row.oauth_state = None
    row.updated_at = datetime.now(timezone.utc)
    db.commit()


def update_tokens(db: Session, row: ProviderConnectionRow, tokens: ProviderCredentials) -> None:
    row.access_token = tokens.access_token
    if tokens.refresh_token:
        row.refresh_token = tokens.refresh_token
    row.token_expires_at = tokens.expires_at
    row.updated_at = datetime.now(timezone.utc)
    db.commit()


def connection_dict(row: ProviderConnectionRow) -> dict:
    return {
        "connectionId": row.id,
        "merchantId": row.merchant_id,
        "provider": row.provider,
        "status": row.status,
        "journeyStep": row.journey_step,
        "configuration": json.loads(row.configuration_json or "{}"),
        "updatedAt": row.updated_at.isoformat() if row.updated_at else None,
    }
