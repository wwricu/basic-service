import secrets
from datetime import datetime, timedelta

from fastapi import Depends, HTTPException, status
from loguru import logger as log

import wwricu.service.security as security_service
from wwricu.component.storage import storage
from wwricu.config import app_config
from wwricu.database import common_db, file_db
from wwricu.domain.constant import ObjectPrefix, TimeConst
from wwricu.domain.entity import FileShare
from wwricu.domain.file import FileInfoVO, FileShareCreateVO, FileUploadRO


async def create_share(request: FileUploadRO) -> FileShareCreateVO:
    if request.size <= 0 or request.size > app_config.file_drop.max_file_size:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Invalid file size')
    if not 1 <= request.expire_days <= app_config.file_drop.max_expire_days:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Invalid expire days')
    if request.max_downloads is not None and request.max_downloads < 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail='Invalid max downloads')

    key = secrets.token_urlsafe(9)
    file = FileShare(
        key=key,
        filename=request.filename,
        size=request.size,
        expire_time=datetime.now() + timedelta(days=request.expire_days),
        downloads=request.max_downloads
    )
    await common_db.insert(file)
    log.info(f'file share created key={key} size={request.size} expire_days={request.expire_days}')
    return FileShareCreateVO(
        key=key,
        put_url=storage.generate_put_url(f'{ObjectPrefix.FILE}/{key}', 3 * TimeConst.ONE_HOUR_SECONDS)
    )


async def get_info(key: str) -> FileInfoVO:
    if (file := await file_db.find(key)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return FileInfoVO.model_validate(file)


async def download(key: str, admin: bool = Depends(security_service.is_admin)) -> str:
    now = datetime.now()
    if (file := await (file_db.find(key, now) if admin else file_db.consume(key, now))) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return storage.generate_get_url(f'{ObjectPrefix.FILE}/{key}', expires=2 * TimeConst.ONE_HOUR_SECONDS, filename=file.filename)


async def list_shares() -> list[FileInfoVO]:
    return [FileInfoVO.model_validate(row) for row in await file_db.list_active(datetime.now())]


async def delete_share(key: str):
    if await file_db.find(key) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    await storage.hard_delete(f'{ObjectPrefix.FILE}/{key}')
    await file_db.remove(key)
