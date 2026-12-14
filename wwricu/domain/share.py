from datetime import datetime

from pydantic import ConfigDict, Field, model_validator

from wwricu.domain.common import BaseModel
from wwricu.domain.constant import TimeConst


class ShareRO(BaseModel):
    model_config = ConfigDict(extra='forbid')
    filename: str | None = None
    size: int | None = Field(default=None, gt=0, le=3 * 1024 ** 3)
    content: str | None = Field(default=None, min_length=1, max_length=30000)
    expire_seconds: int = Field(default=7 * TimeConst.ONE_DAY_SECONDS, ge=1, le=30 * TimeConst.ONE_DAY_SECONDS)
    file_reads: int | None = Field(default=None, ge=1, le=100)
    text_reads: int | None = Field(default=None, ge=1, le=100)
    password: str | None = Field(default=None, min_length=1, max_length=64, pattern=r'^[\x21-\x7e]+$')

    @model_validator(mode='after')
    def check_payload(self) -> ShareRO:
        if (self.filename is None) != (self.size is None):
            raise ValueError('filename and size must be given together')
        if self.filename is None and self.content is None:
            raise ValueError('filename or content is required')
        return self


class ShareCreatedVO(BaseModel):
    key: str
    put_url: str | None = None


class ShareInfoVO(BaseModel):
    key: str
    filename: str | None
    size: int | None
    has_text: bool
    has_password: bool
    expire_time: datetime
    file_reads: int | None
    text_reads: int | None
    create_time: datetime
