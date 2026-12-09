from datetime import datetime

from pydantic import Field

from wwricu.config import app_config
from wwricu.domain.common import BaseModel


class FileUploadRO(BaseModel):
    filename: str
    size: int = Field(gt=0, le=app_config.file_drop.max_file_size)
    expire_days: int = Field(default=7, ge=1, le=app_config.file_drop.max_expire_days)
    max_downloads: int | None = Field(default=None, ge=1)
    password: str | None = Field(default=None, min_length=1, max_length=72)


class FileShareCreateVO(BaseModel):
    key: str
    put_url: str


class FileAccessRO(BaseModel):
    password: str | None = None


class FileUrlVO(BaseModel):
    url: str


class FileInfoVO(BaseModel):
    key: str
    filename: str
    size: int
    has_password: bool
    expire_time: datetime
    downloads: int | None
    create_time: datetime
