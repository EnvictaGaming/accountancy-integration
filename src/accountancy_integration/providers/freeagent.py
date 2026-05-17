from accountancy_integration.domain.models import ProviderId
from accountancy_integration.providers.base import StubAccountingProvider


class FreeAgentProvider(StubAccountingProvider):
    id = ProviderId.FREEAGENT
    display_name = "FreeAgent"
    description = "UK cloud accounting for freelancers and small businesses."
    oauth_scopes = ["full_access"]
    configuration_fields = ["bankAccountId", "salesAccountCode", "feesAccountCode"]
