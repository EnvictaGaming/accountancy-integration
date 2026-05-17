import pytest
from datetime import datetime, timezone

from accountancy_integration.db.session import get_db, init_db
from accountancy_integration.domain.models import ProviderConfiguration, ProviderId
from accountancy_integration.providers.credentials import ProviderCredentials
from accountancy_integration.services import connection_repository as repo
from accountancy_integration.services.transaction_push import TransactionPushService


@pytest.fixture
def db_session(tmp_path, monkeypatch):
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file}")
    from accountancy_integration.config import settings

    settings.database_url = f"sqlite:///{db_file}"
    from accountancy_integration.db import session as db_session_mod

    db_session_mod._engine = None
    db_session_mod._SessionLocal = None
    init_db()
    yield from get_db()


@pytest.mark.asyncio
async def test_push_last_24h_for_merchant(db_session):
    db = db_session
    merchant_id = "merchant-test-001"
    connection = repo.create_connection(db, merchant_id, ProviderId.QUICKBOOKS)
    repo.save_tokens(db, connection, ProviderCredentials(accessToken="test-token"))
    repo.save_configuration(
        db,
        connection,
        ProviderConfiguration(bankAccountId="xero-bank-1", salesAccountCode="200"),
    )

    service = TransactionPushService()
    summaries = await service.push_for_merchant(db, merchant_id, connection_id=connection.id)

    assert len(summaries) == 1
    assert summaries[0].pulled >= 1
    assert summaries[0].pushed >= 1
    assert summaries[0].provider == ProviderId.QUICKBOOKS
