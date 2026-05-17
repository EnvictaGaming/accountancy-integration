from abc import ABC, abstractmethod
from urllib.parse import urlencode

from accountancy_integration.config import settings
from accountancy_integration.domain.models import (
    FinancialTransaction,
    ProviderConfiguration,
    ProviderId,
    ProviderInfo,
    PushResult,
)
from accountancy_integration.providers.credentials import ProviderCredentials


class AccountingProvider(ABC):
    id: ProviderId
    display_name: str
    description: str
    oauth_scopes: list[str]
    configuration_fields: list[str]

    def info(self) -> ProviderInfo:
        return ProviderInfo(
            id=self.id,
            displayName=self.display_name,
            description=self.description,
            oauthScopes=self.oauth_scopes,
            configurationFields=self.configuration_fields,
        )

    @abstractmethod
    def get_authorization_url(self, state: str) -> str: ...

    @abstractmethod
    async def exchange_code_for_tokens(self, code: str) -> ProviderCredentials: ...

    async def refresh_tokens(self, credentials: ProviderCredentials) -> ProviderCredentials:
        return credentials.model_copy(
            update={"access_token": f"refreshed-{self.id.value}-{credentials.access_token[:8]}"}
        )

    @abstractmethod
    async def list_bank_accounts(
        self, credentials: ProviderCredentials
    ) -> list[dict[str, str]]: ...

    @abstractmethod
    async def push_financial_transactions(
        self,
        credentials: ProviderCredentials,
        configuration: ProviderConfiguration,
        transactions: list[FinancialTransaction],
    ) -> list[PushResult]: ...

    def _redirect_uri(self) -> str:
        return settings.oauth_redirect_uri(self.id)


class StubAccountingProvider(AccountingProvider):
    """Stub adapter — swap HTTP calls for real provider SDKs in production."""

    def get_authorization_url(self, state: str) -> str:
        params = urlencode(
            {
                "response_type": "code",
                "client_id": "stub",
                "redirect_uri": self._redirect_uri(),
                "state": state,
                "scope": " ".join(self.oauth_scopes),
            }
        )
        return f"https://auth.example.com/{self.id.value}/authorize?{params}"

    async def exchange_code_for_tokens(self, code: str) -> ProviderCredentials:
        return ProviderCredentials(
            accessToken=f"{self.id.value}-access-{code[:8]}",
            refreshToken=f"{self.id.value}-refresh",
            tenantId=f"{self.id.value}-tenant-demo",
        )

    async def list_bank_accounts(
        self, credentials: ProviderCredentials
    ) -> list[dict[str, str]]:
        return [
            {"id": f"{self.id.value}-bank-1", "name": "Business Current Account"},
            {"id": f"{self.id.value}-bank-2", "name": "Merchant Settlement Account"},
        ]

    async def push_financial_transactions(
        self,
        credentials: ProviderCredentials,
        configuration: ProviderConfiguration,
        transactions: list[FinancialTransaction],
    ) -> list[PushResult]:
        results: list[PushResult] = []
        for tx in transactions:
            if not configuration.bank_account_id:
                results.append(
                    PushResult(
                        transactionId=tx.id,
                        status="failed",
                        message="bankAccountId not configured",
                    )
                )
                continue
            results.append(
                PushResult(
                    transactionId=tx.id,
                    externalId=f"{self.id.value}-{tx.id}",
                    status="created",
                    message=f"Pushed to {self.display_name}",
                )
            )
        return results
