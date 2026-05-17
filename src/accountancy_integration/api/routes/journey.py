from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from accountancy_integration.db.session import get_db
from accountancy_integration.domain.models import ProviderConfiguration, ProviderId
from accountancy_integration.providers.xero.oauth_client import XeroOAuthError
from accountancy_integration.providers.registry import get_provider, list_provider_info
from accountancy_integration.services import connection_repository as repo
from accountancy_integration.services.oauth_service import OAuthService

router = APIRouter(prefix="/api/journey", tags=["journey"])
oauth_service = OAuthService()


class StartJourneyBody(BaseModel):
    merchant_id: str = Field(alias="merchantId")
    provider: ProviderId


class ConfigureBody(BaseModel):
    configuration: ProviderConfiguration


@router.get("/providers")
def list_providers() -> dict:
    return {"providers": [p.model_dump(by_alias=True) for p in list_provider_info()]}


@router.get("/merchants/{merchant_id}")
def get_merchant_journey(merchant_id: str, db: Session = Depends(get_db)) -> dict:
    repo.ensure_merchant(db, merchant_id)
    connections = [repo.connection_dict(c) for c in repo.list_connections(db, merchant_id)]
    return {"merchantId": merchant_id, "connections": connections}


@router.post("/merchants/{merchant_id}/start")
def start_journey(
    merchant_id: str,
    body: StartJourneyBody,
    db: Session = Depends(get_db),
) -> dict:
    if body.merchant_id != merchant_id:
        raise HTTPException(status_code=400, detail="merchantId mismatch")

    existing = repo.get_active_connection(db, merchant_id, body.provider)
    if existing:
        return {
            "connection": repo.connection_dict(existing),
            "authorizationUrl": None,
            "message": "Already connected to this provider",
        }

    connection = repo.create_connection(db, merchant_id, body.provider)
    auth_url: str | None = None
    oauth_setup_required = False
    message: str | None = None
    try:
        auth_url = oauth_service.start_oauth(db, connection, body.provider)
    except XeroOAuthError as exc:
        oauth_setup_required = True
        message = str(exc)

    return {
        "connection": repo.connection_dict(connection),
        "authorizationUrl": auth_url,
        "oauthSetupRequired": oauth_setup_required,
        "message": message,
    }


@router.get("/connections/{connection_id}")
def get_connection(connection_id: str, db: Session = Depends(get_db)) -> dict:
    connection = repo.get_connection(db, connection_id)
    if connection is None:
        raise HTTPException(status_code=404, detail="Connection not found")
    return {"connection": repo.connection_dict(connection)}


@router.get("/connections/{connection_id}/bank-accounts")
async def list_bank_accounts(connection_id: str, db: Session = Depends(get_db)) -> dict:
    connection = repo.get_connection(db, connection_id)
    if connection is None:
        raise HTTPException(status_code=404, detail="Connection not found")
    if not connection.access_token:
        raise HTTPException(status_code=400, detail="Complete OAuth before configuration")
    if connection.provider == ProviderId.XERO.value and not connection.provider_tenant_id:
        raise HTTPException(status_code=400, detail="Select your Xero organisation first")

    provider = get_provider(ProviderId(connection.provider))
    accounts = await provider.list_bank_accounts(repo.connection_to_credentials(connection))
    return {"bankAccounts": accounts}


@router.post("/connections/{connection_id}/configure")
def configure_connection(
    connection_id: str,
    body: ConfigureBody,
    db: Session = Depends(get_db),
) -> dict:
    connection = repo.get_connection(db, connection_id)
    if connection is None:
        raise HTTPException(status_code=404, detail="Connection not found")
    if not body.configuration.bank_account_id:
        raise HTTPException(status_code=400, detail="bankAccountId is required")
    if connection.provider == ProviderId.XERO.value and not connection.provider_tenant_id:
        raise HTTPException(status_code=400, detail="Select your Xero organisation first")
    if connection.provider == ProviderId.XERO.value and not body.configuration.sales_account_code:
        raise HTTPException(status_code=400, detail="salesAccountCode is required for Xero reconciliation")

    repo.save_configuration(db, connection, body.configuration)
    db.refresh(connection)
    return {"connection": repo.connection_dict(connection)}


@router.post("/connections/{connection_id}/demo-oauth")
def demo_oauth(connection_id: str, db: Session = Depends(get_db)) -> dict:
    """Complete OAuth in development without real provider credentials."""
    connection = repo.get_connection(db, connection_id)
    if connection is None:
        raise HTTPException(status_code=404, detail="Connection not found")
    provider = ProviderId(connection.provider)
    url = oauth_service.demo_authorize_url(connection_id, provider)
    return {"demoCallbackUrl": url}
