from datetime import datetime

from pydantic import Field

from wwricu.domain.common import BaseModel
from wwricu.domain.constant import TimeConst


class FileUploadRO(BaseModel):
    filename: str
    size: int = Field(gt=0, le=3 * 1024 ** 3)
    expire_seconds: int = Field(default=7 * TimeConst.ONE_DAY_SECONDS, ge=1, le=30 * TimeConst.ONE_DAY_SECONDS)
    max_downloads: int | None = Field(default=None, ge=1)
    password: str | None = Field(default=None, min_length=1, max_length=64, pattern=r'^[\x21-\x7e]+$')


class FileShareCreateVO(BaseModel):
    key: str
    put_url: str


class FileInfoVO(BaseModel):
    key: str
    filename: str
    size: int
    has_password: bool
    expire_time: datetime
    downloads: int | None
    create_time: datetime
