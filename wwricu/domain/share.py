from datetime import datetime

from pydantic import Field

from wwricu.domain.common import BaseModel
from wwricu.domain.constant import TimeConst


class ShareRO(BaseModel):
    filename: str | None = Field(default=None, min_length=1)
    size: int | None = Field(default=None, gt=0, le=5 * 1024 ** 3)
    text: str | None = Field(default=None, min_length=1, max_length=100_000)
    delete_on_read: bool = False
    encrypted: bool = False
    expire_seconds: int | None = Field(ge=TimeConst.ONE_HOUR_SECONDS, le=30 * TimeConst.ONE_DAY_SECONDS)
    password: str | None = Field(default=None, min_length=1, max_length=64, pattern=r'^[\x21-\x7e]+$')


class ShareCreateVO(BaseModel):
    key: str
    put_url: str | None = None


class ShareBaseVO(BaseModel):
    filename: str | None = None
    size: int | None = None
    encrypted: bool = False
    expire_time: datetime | None = None


class ShareInfoVO(ShareBaseVO):
    key: str
    has_password: bool = False
    create_time: datetime


class ShareReadVO(ShareBaseVO):
    delete_on_read: bool = False
    text: str | None = None
    url: str | None = None
