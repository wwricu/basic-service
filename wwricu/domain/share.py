from datetime import datetime

from pydantic import ConfigDict, Field

from wwricu.domain.common import BaseModel
from wwricu.domain.constant import TimeConst


class ShareFileRO(BaseModel):
    model_config = ConfigDict(extra='forbid')
    filename: str
    size: int = Field(gt=0, le=3 * 1024 ** 3)
    expire_seconds: int = Field(default=7 * TimeConst.ONE_DAY_SECONDS, ge=1, le=30 * TimeConst.ONE_DAY_SECONDS)
    max_reads: int | None = Field(default=None, ge=1, le=100)
    password: str | None = Field(default=None, min_length=1, max_length=64, pattern=r'^[\x21-\x7e]+$')


class ShareTextRO(BaseModel):
    model_config = ConfigDict(extra='forbid')
    content: str = Field(min_length=1, max_length=20000)
    expire_seconds: int = Field(default=TimeConst.ONE_DAY_SECONDS, ge=1, le=30 * TimeConst.ONE_DAY_SECONDS)
    max_reads: int | None = Field(default=None, ge=1, le=100)
    password: str | None = Field(default=None, min_length=1, max_length=64, pattern=r'^[\x21-\x7e]+$')


class ShareCreatedVO(BaseModel):
    key: str
    put_url: str | None = None


class ShareInfoVO(BaseModel):
    key: str
    is_text: bool
    filename: str | None
    size: int | None
    has_password: bool
    expire_time: datetime
    remaining: int | None
    create_time: datetime
