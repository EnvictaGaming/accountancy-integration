from accountancy_integration.domain.models import ProviderId, ProviderInfo
from accountancy_integration.providers.base import AccountingProvider
from accountancy_integration.providers.freeagent import FreeAgentProvider
from accountancy_integration.providers.quickbooks import QuickBooksProvider
from accountancy_integration.providers.sage import SageProvider
from accountancy_integration.providers.xero.provider import XeroProvider
from accountancy_integration.providers.zoho_books import ZohoBooksProvider

_PROVIDERS: dict[ProviderId, AccountingProvider] = {
    ProviderId.FREEAGENT: FreeAgentProvider(),
    ProviderId.XERO: XeroProvider(),
    ProviderId.QUICKBOOKS: QuickBooksProvider(),
    ProviderId.SAGE: SageProvider(),
    ProviderId.ZOHO_BOOKS: ZohoBooksProvider(),
}


def get_provider(provider_id: ProviderId) -> AccountingProvider:
    provider = _PROVIDERS.get(provider_id)
    if provider is None:
        raise ValueError(f"Unknown provider: {provider_id}")
    return provider


def list_provider_info() -> list[ProviderInfo]:
    return [p.info() for p in _PROVIDERS.values()]
