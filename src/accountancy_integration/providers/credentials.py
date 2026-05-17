from datetime import datetime

from pydantic import BaseModel, Field


class ProviderCredentials(BaseModel):
    access_token: str = Field(alias="accessToken")
    refresh_token: str | None = Field(default=None, alias="refreshToken")
    tenant_id: str | None = Field(default=None, alias="tenantId")
    expires_at: datetime | None = Field(default=None, alias="expiresAt")

    model_config = {"populate_by_name": True}
