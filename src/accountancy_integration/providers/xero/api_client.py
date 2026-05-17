import logging
from datetime import datetime, timezone
from typing import Any

import httpx

from accountancy_integration.domain.models import FinancialTransaction, ProviderConfiguration
from accountancy_integration.providers.credentials import ProviderCredentials
from accountancy_integration.providers.xero.constants import (
    ACCOUNTING_API_BASE,
    RECONCILIATION_CONTACT_NAME,
)
from accountancy_integration.providers.xero.oauth_client import XeroOAuthClient, XeroOAuthError

logger = logging.getLogger(__name__)


class XeroApiError(Exception):
    def __init__(self, message: str, status_code: int | None = None, body: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


class XeroApiClient:
    def __init__(self) -> None:
        self._oauth = XeroOAuthClient()

    async def ensure_valid_credentials(
        self, credentials: ProviderCredentials
    ) -> ProviderCredentials:
        if not credentials.expires_at:
            return credentials
        # Refresh 2 minutes before expiry (Xero access tokens last ~30 minutes).
        if credentials.expires_at <= datetime.now(timezone.utc):
            return await self._oauth.refresh(credentials)
        return credentials

    def _tenant_headers(self, credentials: ProviderCredentials) -> dict[str, str]:
        if not credentials.tenant_id:
            raise XeroApiError("Xero organisation (tenantId) is not selected")
        return {
            "Authorization": f"Bearer {credentials.access_token}",
            "xero-tenant-id": credentials.tenant_id,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    async def list_bank_accounts(self, credentials: ProviderCredentials) -> list[dict[str, str]]:
        credentials = await self.ensure_valid_credentials(credentials)
        data = await self._get(credentials, "/Accounts", params={"where": 'Type=="BANK"'})
        accounts = data.get("Accounts", [])
        return [
            {
                "id": acc["AccountID"],
                "name": acc.get("Name", ""),
                "code": acc.get("Code", ""),
            }
            for acc in accounts
            if acc.get("Status") == "ACTIVE"
        ]

    async def list_expense_and_revenue_accounts(
        self, credentials: ProviderCredentials
    ) -> list[dict[str, str]]:
        """Nominal accounts for line items (must differ from the bank account)."""
        credentials = await self.ensure_valid_credentials(credentials)
        data = await self._get(credentials, "/Accounts")
        accounts = data.get("Accounts", [])
        allowed_types = {"REVENUE", "EXPENSE", "DIRECTCOSTS", "OVERHEADS"}
        return [
            {
                "id": acc["AccountID"],
                "name": acc.get("Name", ""),
                "code": acc.get("Code", ""),
                "type": acc.get("Type", ""),
            }
            for acc in accounts
            if acc.get("Status") == "ACTIVE" and acc.get("Class") in allowed_types
        ]

    async def ensure_reconciliation_contact(
        self, credentials: ProviderCredentials, contact_id: str | None
    ) -> str:
        if contact_id:
            return contact_id
        credentials = await self.ensure_valid_credentials(credentials)
        where = f'Name=="{RECONCILIATION_CONTACT_NAME}"'
        data = await self._get(credentials, "/Contacts", params={"where": where})
        contacts = data.get("Contacts", [])
        if contacts:
            return contacts[0]["ContactID"]

        created = await self._post(
            credentials,
            "/Contacts",
            {"Contacts": [{"Name": RECONCILIATION_CONTACT_NAME}]},
        )
        new_contacts = created.get("Contacts", [])
        if not new_contacts:
            raise XeroApiError("Failed to create reconciliation contact in Xero")
        return new_contacts[0]["ContactID"]

    async def create_bank_transaction(
        self,
        credentials: ProviderCredentials,
        configuration: ProviderConfiguration,
        transaction: FinancialTransaction,
        contact_id: str,
        *,
        idempotency_key: str,
    ) -> dict[str, Any]:
        credentials = await self.ensure_valid_credentials(credentials)
        xero_type, line_account = self._map_transaction(transaction, configuration)
        amount = abs(transaction.amount.amount)

        payload = {
            "BankTransactions": [
                {
                    "Type": xero_type,
                    "Contact": {"ContactID": contact_id},
                    "Date": transaction.occurred_at.strftime("%Y-%m-%d"),
                    "Reference": transaction.reference or transaction.id,
                    "LineItems": [
                        {
                            "Description": transaction.description[:4000],
                            "Quantity": 1,
                            "UnitAmount": amount,
                            "AccountCode": line_account,
                        }
                    ],
                    "BankAccount": {"AccountID": configuration.bank_account_id},
                }
            ]
        }

        headers = self._tenant_headers(credentials)
        headers["Idempotency-Key"] = idempotency_key

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{ACCOUNTING_API_BASE}/BankTransactions",
                json=payload,
                headers=headers,
                params={"summarizeErrors": "false"},
            )

        if response.status_code >= 400:
            raise XeroApiError(
                f"Create bank transaction failed: {response.text}",
                status_code=response.status_code,
                body=response.text,
            )

        body = response.json()
        created = body.get("BankTransactions", [])
        if not created:
            errors = body.get("Elements", [])
            if errors:
                raise XeroApiError(f"Xero validation error: {errors}")
            raise XeroApiError("No bank transaction returned from Xero")
        return created[0]

    def _map_transaction(
        self, transaction: FinancialTransaction, configuration: ProviderConfiguration
    ) -> tuple[str, str]:
        amount = transaction.amount.amount
        fees_code = configuration.fees_account_code or configuration.sales_account_code

        if transaction.type in ("sale",) or amount > 0:
            if not configuration.sales_account_code:
                raise XeroApiError("salesAccountCode is required for sales transactions")
            return "RECEIVE", configuration.sales_account_code

        if transaction.type in ("fee",):
            if not fees_code:
                raise XeroApiError("feesAccountCode is required for fee transactions")
            return "SPEND", fees_code

        # refunds, payouts, adjustments — money out of the bank
        if not fees_code:
            raise XeroApiError("feesAccountCode or salesAccountCode required for payouts/refunds")
        return "SPEND", fees_code

    async def _get(
        self, credentials: ProviderCredentials, path: str, params: dict | None = None
    ) -> dict:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{ACCOUNTING_API_BASE}{path}",
                headers=self._tenant_headers(credentials),
                params=params,
            )
        if response.status_code >= 400:
            raise XeroApiError(
                f"GET {path} failed: {response.text}",
                status_code=response.status_code,
                body=response.text,
            )
        return response.json()

    async def _post(
        self, credentials: ProviderCredentials, path: str, json_body: dict
    ) -> dict:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{ACCOUNTING_API_BASE}{path}",
                json=json_body,
                headers=self._tenant_headers(credentials),
            )
        if response.status_code >= 400:
            raise XeroApiError(
                f"POST {path} failed: {response.text}",
                status_code=response.status_code,
                body=response.text,
            )
        return response.json()
