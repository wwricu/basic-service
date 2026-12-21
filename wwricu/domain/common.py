import time
from datetime import datetime

from pydantic import BaseModel as PydanticBaseModel
from pydantic import ConfigDict, Field

from wwricu.domain.enum import EntityTypeEnum


class BaseModel(PydanticBaseModel):
    model_config = ConfigDict(from_attributes=True)


class LoginRO(BaseModel):
    username: str = Field(min_length=3, pattern='^[a-zA-Z][a-zA-Z0-9_]*$')
    password: str = Field(min_length=8, max_length=64, pattern=r'^[\x21-\x7e]+$')
    totp: str | None = None


class PageRequestRO(BaseModel):
    page_index: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)


class PageVO[T](BaseModel):
    page_index: int
    page_size: int
    count: int
    data: list[T] = Field(default_factory=list)


class UploadTicketVO(BaseModel):
    key: str
    put_url: str | None = None


class SiteVO(BaseModel):
    title: str
    tagline: str
    content: str
    post_count: int
    category_count: int
    tag_count: int


class TrashBinRO(BaseModel):
    id: int
    type: EntityTypeEnum
    delete: bool = False


class TrashBinVO(BaseModel):
    id: int
    name: str | None = None
    info: str | None = None
    type: EntityTypeEnum
    delete_time: datetime


class LoginVO(BaseModel):
    detail: str | None = None


class SessionVO(BaseModel):
    id: str
    ua: str = ''
    last_active: datetime = Field(default_factory=datetime.now)
    issue_time: int = Field(default_factory=lambda: int(time.time()))


class AccountVO(BaseModel):
    username: str
    totp_enforced: bool
    sessions: list[SessionVO] = Field(default_factory=list)
