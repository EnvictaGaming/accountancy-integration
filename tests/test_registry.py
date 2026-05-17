import pytest

from accountancy_integration.domain.models import ProviderId
from accountancy_integration.providers.registry import get_provider, list_provider_info


def test_list_all_providers():
    providers = list_provider_info()
    assert len(providers) == 5
    ids = {p.id for p in providers}
    assert ids == {
        ProviderId.FREEAGENT,
        ProviderId.XERO,
        ProviderId.QUICKBOOKS,
        ProviderId.SAGE,
        ProviderId.ZOHO_BOOKS,
    }


@pytest.mark.asyncio
async def test_push_transactions_stub():
    from accountancy_integration.domain.models import FinancialTransaction, Money, ProviderConfiguration
    from datetime import datetime, timezone

    quickbooks = get_provider(ProviderId.QUICKBOOKS)
    from accountancy_integration.providers.credentials import ProviderCredentials

    tx = FinancialTransaction(
        id="tx-1",
        merchantId="m1",
        occurredAt=datetime.now(timezone.utc),
        description="Test sale",
        amount=Money(amount=10.0, currency="GBP"),
        type="sale",
    )
    config = ProviderConfiguration(bankAccountId="bank-1", salesAccountCode="200")
    results = await quickbooks.push_financial_transactions(
        ProviderCredentials(accessToken="tok"),
        config,
        [tx],
    )
    assert results[0].status == "created"
