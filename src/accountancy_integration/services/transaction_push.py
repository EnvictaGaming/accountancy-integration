import json
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from accountancy_integration.db.models import ProviderConnectionRow, SyncRunRow
from accountancy_integration.domain.models import (
    ConnectionStatus,
    ProviderId,
    TransactionPushSummary,
)
from accountancy_integration.providers.credentials import ProviderCredentials
from accountancy_integration.providers.registry import get_provider
from accountancy_integration.services import connection_repository as repo
from accountancy_integration.services.merchant_transactions import MerchantTransactionService


class TransactionPushService:
    def __init__(self) -> None:
        self._merchant_tx = MerchantTransactionService()

    async def push_for_merchant(
        self,
        db: Session,
        merchant_id: str,
        *,
        provider: ProviderId | None = None,
        connection_id: str | None = None,
    ) -> list[TransactionPushSummary]:
        connections = self._resolve_connections(db, merchant_id, provider, connection_id)
        summaries: list[TransactionPushSummary] = []

        for connection in connections:
            summary = await self._push_connection(db, connection)
            summaries.append(summary)

        return summaries

    async def push_all_active_merchants(self, db: Session) -> list[TransactionPushSummary]:
        rows = (
            db.query(ProviderConnectionRow)
            .filter_by(status=ConnectionStatus.ACTIVE.value)
            .all()
        )
        summaries: list[TransactionPushSummary] = []
        for connection in rows:
            summaries.append(await self._push_connection(db, connection))
        return summaries

    def _resolve_connections(
        self,
        db: Session,
        merchant_id: str,
        provider: ProviderId | None,
        connection_id: str | None,
    ) -> list[ProviderConnectionRow]:
        if connection_id:
            row = repo.get_connection(db, connection_id)
            if row is None or row.merchant_id != merchant_id:
                raise ValueError("Connection not found for merchant")
            if row.status != ConnectionStatus.ACTIVE.value:
                raise ValueError("Connection is not active — complete OAuth and configuration first")
            return [row]

        if provider:
            row = repo.get_active_connection(db, merchant_id, provider)
            if row is None:
                raise ValueError(f"No active {provider.value} connection for merchant")
            return [row]

        rows = [
            c
            for c in repo.list_connections(db, merchant_id)
            if c.status == ConnectionStatus.ACTIVE.value
        ]
        if not rows:
            raise ValueError("No active provider connections for merchant")
        return rows

    async def _push_connection(
        self, db: Session, connection: ProviderConnectionRow
    ) -> TransactionPushSummary:
        provider_id = ProviderId(connection.provider)
        provider = get_provider(provider_id)
        credentials = repo.connection_to_credentials(connection)
        credentials = await self._ensure_fresh_credentials(db, connection, provider, credentials)
        configuration = repo.load_configuration(connection)

        transactions, window_start, window_end = self._merchant_tx.fetch_last_window(
            connection.merchant_id
        )

        sync_run = SyncRunRow(
            id=str(uuid.uuid4()),
            connection_id=connection.id,
            status="running",
        )
        db.add(sync_run)
        db.commit()

        results = await provider.push_financial_transactions(
            credentials, configuration, transactions
        )

        pushed = sum(1 for r in results if r.status == "created")
        failed = sum(1 for r in results if r.status == "failed")

        sync_run.status = "completed" if failed == 0 else "completed_with_errors"
        sync_run.finished_at = datetime.now(timezone.utc)
        sync_run.pulled_count = len(transactions)
        sync_run.pushed_count = pushed
        sync_run.failed_count = failed
        sync_run.detail_json = json.dumps([r.model_dump(by_alias=True) for r in results])
        db.commit()

        return TransactionPushSummary(
            merchantId=connection.merchant_id,
            provider=provider_id,
            windowStart=window_start,
            windowEnd=window_end,
            pulled=len(transactions),
            pushed=pushed,
            failed=failed,
            results=results,
        )

    @staticmethod
    def _token_expired(credentials: ProviderCredentials) -> bool:
        if credentials.expires_at is None:
            return False
        return credentials.expires_at <= datetime.now(timezone.utc)

    async def _ensure_fresh_credentials(
        self,
        db: Session,
        connection: ProviderConnectionRow,
        provider: object,
        credentials: ProviderCredentials,
    ) -> ProviderCredentials:
        if not self._token_expired(credentials):
            return credentials
        refreshed = await provider.refresh_tokens(credentials)
        repo.update_tokens(db, connection, refreshed)
        return refreshed
