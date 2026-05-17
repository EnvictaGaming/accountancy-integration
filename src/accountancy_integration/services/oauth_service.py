import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from accountancy_integration.config import settings
from accountancy_integration.db.models import OAuthStateRow, ProviderConnectionRow
from accountancy_integration.domain.models import ProviderId
from accountancy_integration.providers.registry import get_provider
from accountancy_integration.services import connection_repository as repo


class OAuthService:
    def start_oauth(
        self, db: Session, connection: ProviderConnectionRow, provider: ProviderId
    ) -> str:
        state = str(uuid.uuid4())
        connection.oauth_state = state
        db.add(
            OAuthStateRow(
                state=state,
                connection_id=connection.id,
                provider=provider.value,
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
            )
        )
        db.commit()
        return get_provider(provider).get_authorization_url(state)

    def resolve_state(self, db: Session, state: str) -> OAuthStateRow | None:
        row = db.get(OAuthStateRow, state)
        if row is None:
            return None
        if row.expires_at < datetime.now(timezone.utc):
            return None
        return row

    async def complete_oauth(
        self, db: Session, state: str, code: str
    ) -> ProviderConnectionRow:
        oauth_row = self.resolve_state(db, state)
        if oauth_row is None:
            raise ValueError("Invalid or expired OAuth state")

        connection = repo.get_connection(db, oauth_row.connection_id)
        if connection is None:
            raise ValueError("Connection not found")

        provider = ProviderId(oauth_row.provider)
        tokens = await get_provider(provider).exchange_code_for_tokens(code)
        repo.save_tokens(db, connection, tokens)

        db.delete(oauth_row)
        db.commit()
        db.refresh(connection)
        return connection

    def demo_authorize_url(self, connection_id: str, provider: ProviderId) -> str:
        """Dev shortcut when provider credentials are not registered."""
        return (
            f"{settings.app_base_url}/api/oauth/{provider.value}/callback"
            f"?code=demo-{connection_id}&state=demo"
        )
