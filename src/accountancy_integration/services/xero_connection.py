from sqlalchemy.orm import Session

from accountancy_integration.providers.xero.provider import XeroProvider
from accountancy_integration.services import connection_repository as repo


async def list_xero_organisations(db: Session, connection_id: str) -> list[dict[str, str]]:
    connection = repo.get_connection(db, connection_id)
    if connection is None:
        raise ValueError("Connection not found")
    if not connection.access_token:
        raise ValueError("OAuth not completed")

    xero = XeroProvider()
    return await xero.list_organisations(repo.connection_to_credentials(connection))


def select_xero_organisation(
    db: Session,
    connection_id: str,
    tenant_id: str,
    tenant_name: str,
) -> object:
    connection = repo.get_connection(db, connection_id)
    if connection is None:
        raise ValueError("Connection not found")

    connection.provider_tenant_id = tenant_id
    config = repo.load_configuration(connection)
    updated = config.model_copy(
        update={"organisationId": tenant_id, "organisationName": tenant_name}
    )
    connection.configuration_json = updated.model_dump_json(by_alias=True)
    db.commit()
    db.refresh(connection)
    return connection
