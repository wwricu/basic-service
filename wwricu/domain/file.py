from datetime import datetime

from wwricu.domain.common import BaseModel


class FileUploadRO(BaseModel):
    filename: str
    size: int
    expire_days: int = 7
    max_downloads: int | None = None


class FileShareCreateVO(BaseModel):
    key: str
    put_url: str


class FileInfoVO(BaseModel):
    key: str
    filename: str
    size: int
    expire_time: datetime
    downloads: int | None
    create_time: datetime
