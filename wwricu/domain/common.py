import time
from datetime import datetime

from pydantic import BaseModel as PydanticBaseModel
from pydantic import ConfigDict, Field

from wwricu.domain.constant import CommonConst
from wwricu.domain.enum import EntityTypeEnum, ManageCommandEnum


class BaseModel(PydanticBaseModel):
    model_config = ConfigDict(from_attributes=True)


class LoginRO(BaseModel):
    username: str = Field(pattern=CommonConst.USERNAME_PATTERN)
    password: str = Field(pattern=CommonConst.PASSWORD_PATTERN)
    totp: str | None = None
    trust: bool = False


class PageRequestRO(BaseModel):
    page_index: int = Field(ge=1, le=10000)
    page_size: int = Field(ge=1, le=100)


class PageVO[T](BaseModel):
    page_index: int
    page_size: int
    count: int
    data: list[T] = Field(default_factory=list)


class SiteVO(BaseModel):
    title: str
    tagline: str
    content: str
    post_count: int
    category_count: int
    tag_count: int


class ManageCommandRO(BaseModel):
    command: ManageCommandEnum
    value: str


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


class SessionVO(BaseModel):
    id: str
    ua: str = ''
    trust: bool = False
    last_active: datetime = Field(default_factory=datetime.now)
    issue_time: int = Field(default_factory=lambda: int(time.time()))
