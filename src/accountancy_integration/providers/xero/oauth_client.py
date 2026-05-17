import base64
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx

from accountancy_integration.config import settings
from accountancy_integration.providers.credentials import ProviderCredentials
from accountancy_integration.providers.xero.constants import AUTHORIZE_URL, CONNECTIONS_URL, DEFAULT_SCOPES, TOKEN_URL


class XeroOAuthError(Exception):
    pass


class XeroOAuthClient:
    def __init__(self) -> None:
        self._client_id = settings.xero_client_id
        self._client_secret = settings.xero_client_secret
        self._redirect_uri = settings.xero_redirect_uri

    def is_configured(self) -> bool:
        return bool(self._client_id and self._client_secret)

    def build_authorization_url(self, state: str) -> str:
        if not self.is_configured():
            raise XeroOAuthError(
                "Xero OAuth is not configured. Set XERO_CLIENT_ID and XERO_CLIENT_SECRET in .env"
            )
        params = urlencode(
            {
                "response_type": "code",
                "client_id": self._client_id,
                "redirect_uri": self._redirect_uri,
                "scope": " ".join(DEFAULT_SCOPES),
                "state": state,
            }
        )
        return f"{AUTHORIZE_URL}?{params}"

    def _basic_auth_header(self) -> str:
        raw = f"{self._client_id}:{self._client_secret}".encode()
        return "Basic " + base64.b64encode(raw).decode()

    async def exchange_code(self, code: str) -> ProviderCredentials:
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self._redirect_uri,
        }
        return await self._token_request(data)

    async def refresh(self, credentials: ProviderCredentials) -> ProviderCredentials:
        if not credentials.refresh_token:
            raise XeroOAuthError("No refresh token available")
        data = {"grant_type": "refresh_token", "refresh_token": credentials.refresh_token}
        return await self._token_request(data)

    async def _token_request(self, data: dict[str, str]) -> ProviderCredentials:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                TOKEN_URL,
                data=data,
                headers={
                    "Authorization": self._basic_auth_header(),
                    "Content-Type": "application/x-www-form-urlencoded",
                },
            )
        if response.status_code >= 400:
            raise XeroOAuthError(f"Token request failed: {response.text}")

        payload = response.json()
        expires_at = None
        if "expires_in" in payload:
            expires_at = datetime.now(timezone.utc) + timedelta(seconds=int(payload["expires_in"]))

        return ProviderCredentials(
            accessToken=payload["access_token"],
            refreshToken=payload.get("refresh_token"),
            expiresAt=expires_at,
        )

    async def list_connections(self, access_token: str) -> list[dict]:
        """Return organisations the user authorised (pick tenantId for API calls)."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                CONNECTIONS_URL,
                headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
            )
        if response.status_code >= 400:
            raise XeroOAuthError(f"Failed to load Xero organisations: {response.text}")
        return response.json()
