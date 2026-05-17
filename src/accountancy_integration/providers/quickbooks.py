from accountancy_integration.domain.models import ProviderId
from accountancy_integration.providers.base import StubAccountingProvider


class QuickBooksProvider(StubAccountingProvider):
    id = ProviderId.QUICKBOOKS
    display_name = "QuickBooks Online"
    description = "Intuit cloud accounting widely used in the US and UK."
    oauth_scopes = ["com.intuit.quickbooks.accounting"]
    configuration_fields = ["bankAccountId", "salesAccountCode", "feesAccountCode"]
