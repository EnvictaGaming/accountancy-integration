from accountancy_integration.domain.models import ProviderId
from accountancy_integration.providers.base import StubAccountingProvider


class SageProvider(StubAccountingProvider):
    id = ProviderId.SAGE
    display_name = "Sage Business Cloud"
    description = "Sage cloud accounting for SMBs."
    oauth_scopes = ["full_access"]
    configuration_fields = ["bankAccountId", "salesAccountCode", "organisationId"]
