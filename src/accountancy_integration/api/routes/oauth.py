from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from accountancy_integration.config import settings
from accountancy_integration.db.session import get_db
from accountancy_integration.domain.models import ProviderId
from accountancy_integration.providers.registry import get_provider
from accountancy_integration.services import connection_repository as repo
from accountancy_integration.services.oauth_service import OAuthService
from accountancy_integration.services.xero_connection import list_xero_organisations, select_xero_organisation

router = APIRouter(prefix="/api/oauth", tags=["oauth"])
oauth_service = OAuthService()


@router.get("/{provider_id}/callback")
async def oauth_callback(
    provider_id: ProviderId,
    code: str,
    state: str,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    try:
        if state == "demo" and code.startswith("demo-"):
            connection_id = code.replace("demo-", "", 1)
            connection = repo.get_connection(db, connection_id)
            if connection is None:
                raise ValueError("Connection not found")
            tokens = await get_provider(provider_id).exchange_code_for_tokens(code)
            repo.save_tokens(db, connection, tokens)
        else:
            connection = await oauth_service.complete_oauth(db, state, code)

        if provider_id == ProviderId.XERO:
            orgs = await list_xero_organisations(db, connection.id)
            if len(orgs) == 1:
                org = orgs[0]
                select_xero_organisation(
                    db, connection.id, org["tenantId"], org.get("tenantName", "")
                )
                next_step = "configure"
            elif len(orgs) == 0:
                raise ValueError("No Xero organisations returned — authorisation may have been declined")
            else:
                next_step = "organisation"
            return RedirectResponse(
                url=f"{settings.app_base_url}/connect?connectionId={connection.id}&step={next_step}"
            )

        return RedirectResponse(
            url=f"{settings.app_base_url}/connect?connectionId={connection.id}&step=configure"
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
