from datetime import datetime

from pydantic import ConfigDict, Field, model_validator

from wwricu.domain.common import BaseModel
from wwricu.domain.constant import TimeConst


class ShareRO(BaseModel):
    model_config = ConfigDict(extra='forbid')
    filename: str | None = Field(default=None, min_length=1)
    size: int | None = Field(default=None, gt=0, le=100 * 1024 ** 3)
    content: str | None = Field(default=None, min_length=1, max_length=90000)
    burn: bool = True
    encrypted: bool = False
    expire_seconds: int = Field(default=7 * TimeConst.ONE_DAY_SECONDS, ge=1, le=30 * TimeConst.ONE_DAY_SECONDS)
    password: str | None = Field(default=None, min_length=1, max_length=64, pattern=r'^[\x21-\x7e]+$')

    @model_validator(mode='after')
    def check_payload(self) -> ShareRO:
        if (self.filename is None) != (self.size is None):
            raise ValueError('filename and size must be given together')
        if self.filename is None and self.content is None:
            raise ValueError('filename or content is required')
        return self


class ShareUploadVO(BaseModel):
    key: str
    upload_id: str | None = None
    part_size: int | None = None
    part_urls: list[str] = Field(default_factory=list)


class ShareCompleteRO(BaseModel):
    upload_id: str
    etags: list[str] = Field(min_length=1)


class ShareInfoVO(BaseModel):
    key: str
    filename: str | None
    size: int | None
    has_text: bool
    has_password: bool
    expire_time: datetime
    create_time: datetime


class ShareAdminInfoVO(ShareInfoVO):
    encrypted: bool


class ShareReadVO(BaseModel):
    content: str | None = None
    url: str | None = None
