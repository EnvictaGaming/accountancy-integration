from pydantic_settings import BaseSettings, SettingsConfigDict

from accountancy_integration.domain.models import ProviderId


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    port: int = 3000
    app_base_url: str = "http://localhost:3000"
    node_env: str = "development"
    database_url: str = "sqlite:///./data/accountancy.db"
    transaction_lookback_hours: int = 24
    scheduler_enabled: bool = True
    scheduler_cron_minutes: int = 15

    # OAuth — register redirect URIs with each provider (see README)
    freeagent_client_id: str = ""
    freeagent_client_secret: str = ""
    freeagent_redirect_uri: str = "http://localhost:3000/api/oauth/freeagent/callback"

    xero_client_id: str = ""
    xero_client_secret: str = ""
    xero_redirect_uri: str = "http://localhost:3000/api/oauth/xero/callback"

    quickbooks_client_id: str = ""
    quickbooks_client_secret: str = ""
    quickbooks_redirect_uri: str = "http://localhost:3000/api/oauth/quickbooks/callback"
    quickbooks_environment: str = "sandbox"

    sage_client_id: str = ""
    sage_client_secret: str = ""
    sage_redirect_uri: str = "http://localhost:3000/api/oauth/sage/callback"

    zoho_books_client_id: str = ""
    zoho_books_client_secret: str = ""
    zoho_books_redirect_uri: str = "http://localhost:3000/api/oauth/zoho_books/callback"
    zoho_books_accounts_server: str = "https://accounts.zoho.eu"

    def oauth_redirect_uri(self, provider: ProviderId) -> str:
        mapping = {
            ProviderId.FREEAGENT: self.freeagent_redirect_uri,
            ProviderId.XERO: self.xero_redirect_uri,
            ProviderId.QUICKBOOKS: self.quickbooks_redirect_uri,
            ProviderId.SAGE: self.sage_redirect_uri,
            ProviderId.ZOHO_BOOKS: self.zoho_books_redirect_uri,
        }
        return mapping[provider]


settings = Settings()
