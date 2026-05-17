from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class ProviderId(StrEnum):
    FREEAGENT = "freeagent"
    XERO = "xero"
    QUICKBOOKS = "quickbooks"
    SAGE = "sage"
    ZOHO_BOOKS = "zoho_books"


class JourneyStep(StrEnum):
    SELECT_PROVIDER = "select_provider"
    OAUTH = "oauth"
    SELECT_ORGANISATION = "organisation"
    CONFIGURE = "configure"
    COMPLETE = "complete"


class ConnectionStatus(StrEnum):
    PENDING_OAUTH = "pending_oauth"
    PENDING_CONFIG = "pending_config"
    ACTIVE = "active"
    ERROR = "error"


class Money(BaseModel):
    amount: float
    currency: str


class FinancialTransaction(BaseModel):
    """Merchant financial transaction to push to an accounting provider."""

    id: str
    merchant_id: str = Field(alias="merchantId")
    occurred_at: datetime = Field(alias="occurredAt")
    description: str
    amount: Money
    type: Literal["sale", "refund", "fee", "payout", "adjustment"]
    reference: str | None = None
    metadata: dict[str, str] = Field(default_factory=dict)

    model_config = {"populate_by_name": True}


class ProviderConfiguration(BaseModel):
    """Customer mapping settings for a connected provider."""

    bank_account_id: str | None = Field(default=None, alias="bankAccountId")
    sales_account_code: str | None = Field(default=None, alias="salesAccountCode")
    fees_account_code: str | None = Field(default=None, alias="feesAccountCode")
    tax_type: str | None = Field(default=None, alias="taxType")
    organisation_id: str | None = Field(default=None, alias="organisationId")
    organisation_name: str | None = Field(default=None, alias="organisationName")
    reconciliation_contact_id: str | None = Field(
        default=None, alias="reconciliationContactId"
    )

    model_config = {"populate_by_name": True}


class PushResult(BaseModel):
    transaction_id: str = Field(alias="transactionId")
    external_id: str | None = Field(default=None, alias="externalId")
    status: Literal["created", "skipped", "failed"]
    message: str | None = None

    model_config = {"populate_by_name": True}


class TransactionPushSummary(BaseModel):
    merchant_id: str = Field(alias="merchantId")
    provider: ProviderId
    window_start: datetime = Field(alias="windowStart")
    window_end: datetime = Field(alias="windowEnd")
    pulled: int
    pushed: int
    failed: int
    results: list[PushResult]

    model_config = {"populate_by_name": True}


class ProviderInfo(BaseModel):
    id: ProviderId
    display_name: str = Field(alias="displayName")
    description: str
    oauth_scopes: list[str] = Field(alias="oauthScopes")
    configuration_fields: list[str] = Field(alias="configurationFields")

    model_config = {"populate_by_name": True}
