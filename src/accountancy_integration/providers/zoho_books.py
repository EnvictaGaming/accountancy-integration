from accountancy_integration.domain.models import ProviderId
from accountancy_integration.providers.base import StubAccountingProvider


class ZohoBooksProvider(StubAccountingProvider):
    id = ProviderId.ZOHO_BOOKS
    display_name = "Zoho Books"
    description = "Zoho cloud accounting with multi-region support."
    oauth_scopes = ["ZohoBooks.fullaccess.all"]
    configuration_fields = ["bankAccountId", "salesAccountCode", "taxType", "organisationId"]
