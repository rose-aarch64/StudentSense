from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ClientWrite(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    client_id: str = Field(min_length=1)
    client_secret: str = Field(min_length=1)


class ConnectionPatch(BaseModel):
    auto_push: bool


class ConnectionStatus(BaseModel):
    """Never a secret: the client's and the sign-in's stay encrypted in the database."""

    connected: bool
    client_id: str | None = None
    signed_in: bool = False
    auto_push: bool = False
    pushed_at: datetime | None = None
    push_error: str | None = None
    # What the user registers in Google Cloud, shown before anything is saved.
    redirect_uri: str


class SignInStarted(BaseModel):
    authorization_url: str


class PushResultRead(BaseModel):
    pushed: int
    deleted: int
    error: str | None
