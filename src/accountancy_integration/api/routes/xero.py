from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from accountancy_integration.db.session import get_db
from accountancy_integration.domain.models import ProviderId
from accountancy_integration.providers.xero.provider import XeroProvider
from accountancy_integration.services import connection_repository as repo
from accountancy_integration.services.xero_connection import select_xero_organisation

router = APIRouter(prefix="/api/journey/xero", tags=["xero"])


class SelectOrganisationBody(BaseModel):
    tenant_id: str = Field(alias="tenantId")
    tenant_name: str = Field(alias="tenantName")


@router.get("/connections/{connection_id}/organisations")
async def list_organisations(connection_id: str, db: Session = Depends(get_db)) -> dict:
    connection = repo.get_connection(db, connection_id)
    if connection is None:
        raise HTTPException(status_code=404, detail="Connection not found")
    if connection.provider != ProviderId.XERO.value:
        raise HTTPException(status_code=400, detail="Not a Xero connection")
    if not connection.access_token:
        raise HTTPException(status_code=400, detail="Complete OAuth first")

    xero = XeroProvider()
    orgs = await xero.list_organisations(repo.connection_to_credentials(connection))
    return {"organisations": orgs}


@router.post("/connections/{connection_id}/organisations")
def choose_organisation(
    connection_id: str,
    body: SelectOrganisationBody,
    db: Session = Depends(get_db),
) -> dict:
    try:
        connection = select_xero_organisation(
            db, connection_id, body.tenant_id, body.tenant_name
        )
        return {"connection": repo.connection_dict(connection)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/connections/{connection_id}/nominal-accounts")
async def list_nominal_accounts(connection_id: str, db: Session = Depends(get_db)) -> dict:
    connection = repo.get_connection(db, connection_id)
    if connection is None:
        raise HTTPException(status_code=404, detail="Connection not found")
    if not connection.provider_tenant_id:
        raise HTTPException(status_code=400, detail="Select a Xero organisation first")

    xero = XeroProvider()
    accounts = await xero.list_nominal_accounts(repo.connection_to_credentials(connection))
    return {"accounts": accounts}
