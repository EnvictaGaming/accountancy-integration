from accountancy_integration.domain.models import (
    FinancialTransaction,
    ProviderConfiguration,
    ProviderId,
    ProviderInfo,
    PushResult,
)
from accountancy_integration.providers.base import AccountingProvider
from accountancy_integration.providers.credentials import ProviderCredentials
from accountancy_integration.providers.xero.api_client import XeroApiClient, XeroApiError
from accountancy_integration.providers.xero.constants import DEFAULT_SCOPES
from accountancy_integration.providers.xero.oauth_client import XeroOAuthClient, XeroOAuthError


class XeroProvider(AccountingProvider):
    id = ProviderId.XERO
    display_name = "Xero"
    description = (
        "Connect Xero to post card and settlement transactions as bank transactions "
        "ready for reconciliation in your Xero bank account."
    )
    oauth_scopes = DEFAULT_SCOPES
    configuration_fields = [
        "organisationId",
        "bankAccountId",
        "salesAccountCode",
        "feesAccountCode",
        "reconciliationContactId",
    ]

    def __init__(self) -> None:
        self._oauth = XeroOAuthClient()
        self._api = XeroApiClient()

    def info(self) -> ProviderInfo:
        info = super().info()
        info.description = self.description
        return info

    def get_authorization_url(self, state: str) -> str:
        return self._oauth.build_authorization_url(state)

    async def exchange_code_for_tokens(self, code: str) -> ProviderCredentials:
        if code.startswith("demo-"):
            raise XeroOAuthError("Use real Xero OAuth; demo codes are not supported for Xero")
        return await self._oauth.exchange_code(code)

    async def refresh_tokens(self, credentials: ProviderCredentials) -> ProviderCredentials:
        return await self._oauth.refresh(credentials)

    async def list_organisations(self, credentials: ProviderCredentials) -> list[dict[str, str]]:
        connections = await self._oauth.list_connections(credentials.access_token)
        return [
            {
                "tenantId": conn["tenantId"],
                "tenantName": conn.get("tenantName", ""),
                "tenantType": conn.get("tenantType", ""),
            }
            for conn in connections
        ]

    async def list_bank_accounts(
        self, credentials: ProviderCredentials
    ) -> list[dict[str, str]]:
        return await self._api.list_bank_accounts(credentials)

    async def list_nominal_accounts(
        self, credentials: ProviderCredentials
    ) -> list[dict[str, str]]:
        return await self._api.list_expense_and_revenue_accounts(credentials)

    async def push_financial_transactions(
        self,
        credentials: ProviderCredentials,
        configuration: ProviderConfiguration,
        transactions: list[FinancialTransaction],
    ) -> list[PushResult]:
        results: list[PushResult] = []
        if not configuration.bank_account_id:
            return [
                PushResult(
                    transactionId=tx.id,
                    status="failed",
                    message="bankAccountId is required",
                )
                for tx in transactions
            ]

        try:
            credentials = await self._api.ensure_valid_credentials(credentials)
            contact_id = await self._api.ensure_reconciliation_contact(
                credentials, configuration.reconciliation_contact_id
            )
        except (XeroApiError, XeroOAuthError) as exc:
            return [
                PushResult(transactionId=tx.id, status="failed", message=str(exc))
                for tx in transactions
            ]

        for tx in transactions:
            try:
                created = await self._api.create_bank_transaction(
                    credentials,
                    configuration,
                    tx,
                    contact_id,
                    idempotency_key=tx.id,
                )
                results.append(
                    PushResult(
                        transactionId=tx.id,
                        externalId=created.get("BankTransactionID"),
                        status="created",
                        message="Posted to Xero for bank reconciliation",
                    )
                )
            except XeroApiError as exc:
                results.append(
                    PushResult(transactionId=tx.id, status="failed", message=str(exc))
                )
        return results
