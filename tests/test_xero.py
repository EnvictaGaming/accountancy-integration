from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest

from accountancy_integration.domain.models import FinancialTransaction, Money, ProviderConfiguration
from accountancy_integration.providers.credentials import ProviderCredentials
from accountancy_integration.providers.xero.oauth_client import XeroOAuthClient
from accountancy_integration.providers.xero.provider import XeroProvider


def test_authorization_url_contains_xero_login(monkeypatch):
    monkeypatch.setenv("XERO_CLIENT_ID", "test-client")
    monkeypatch.setenv("XERO_CLIENT_SECRET", "test-secret")
    from accountancy_integration.config import settings

    settings.xero_client_id = "test-client"
    settings.xero_client_secret = "test-secret"

    client = XeroOAuthClient()
    url = client.build_authorization_url("state-123")
    assert "login.xero.com/identity/connect/authorize" in url
    assert "client_id=test-client" in url
    assert "state=state-123" in url
    assert "accounting.transactions" in url


@pytest.mark.asyncio
async def test_push_maps_sale_to_receive():
    provider = XeroProvider()
    credentials = ProviderCredentials(
        accessToken="token",
        tenantId="tenant-uuid",
    )
    config = ProviderConfiguration(
        bankAccountId="bank-uuid",
        salesAccountCode="200",
        feesAccountCode="404",
        reconciliationContactId="contact-uuid",
    )
    tx = FinancialTransaction(
        id="tx-1",
        merchantId="m1",
        occurredAt=datetime(2026, 5, 17, 12, 0, tzinfo=timezone.utc),
        description="Card payment",
        amount=Money(amount=50.0, currency="GBP"),
        type="sale",
    )

    with patch.object(
        provider._api,
        "ensure_valid_credentials",
        AsyncMock(return_value=credentials),
    ), patch.object(
        provider._api,
        "ensure_reconciliation_contact",
        AsyncMock(return_value="contact-uuid"),
    ), patch.object(
        provider._api,
        "create_bank_transaction",
        AsyncMock(return_value={"BankTransactionID": "xero-bt-1"}),
    ) as create_mock:
        results = await provider.push_financial_transactions(credentials, config, [tx])

    assert results[0].status == "created"
    assert results[0].external_id == "xero-bt-1"
    assert create_mock.await_args.kwargs["idempotency_key"] == "tx-1"
