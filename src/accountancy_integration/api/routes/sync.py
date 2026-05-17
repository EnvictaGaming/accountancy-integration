from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from accountancy_integration.db.session import get_db
from accountancy_integration.domain.models import ProviderId
from accountancy_integration.services.transaction_push import TransactionPushService

router = APIRouter(prefix="/api/sync", tags=["sync"])
push_service = TransactionPushService()


@router.post("/merchants/{merchant_id}/transactions")
async def sync_merchant_transactions(
    merchant_id: str,
    provider: ProviderId | None = None,
    connection_id: str | None = None,
    db: Session = Depends(get_db),
) -> dict:
    try:
        summaries = await push_service.push_for_merchant(
            db, merchant_id, provider=provider, connection_id=connection_id
        )
        return {
            "summaries": [s.model_dump(by_alias=True) for s in summaries],
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/run-all")
async def sync_all_active(db: Session = Depends(get_db)) -> dict:
    """Trigger 24-hour transaction push for every active merchant connection."""
    summaries = await push_service.push_all_active_merchants(db)
    return {
        "count": len(summaries),
        "summaries": [s.model_dump(by_alias=True) for s in summaries],
    }
