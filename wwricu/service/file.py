import secrets
from datetime import datetime, timedelta

from fastapi import Depends, HTTPException, status
from loguru import logger as log

import wwricu.service.manage as manage_service
import wwricu.service.security as security_service
from wwricu.component.storage import storage
from wwricu.database import common_db, file_db
from wwricu.domain.constant import ObjectPrefix, TimeConst
from wwricu.domain.entity import FileShare
from wwricu.domain.file import FileAccessRO, FileInfoVO, FileShareCreateVO, FileUploadRO


async def create(request: FileUploadRO) -> FileShareCreateVO:
    key = secrets.token_hex(4)
    file = FileShare(
        key=key,
        filename=request.filename,
        size=request.size,
        password=await manage_service.hash_password(request.password) if request.password else None,
        expire_time=(datetime.now() + timedelta(days=request.expire_days)).replace(microsecond=0),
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


async def download(key: str, request: FileAccessRO, admin: bool = Depends(security_service.is_admin)) -> str:
    now = datetime.now()
    if (file := await file_db.find(key, now)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    if not admin and file.password and not await manage_service.verify_password(request.password or '', file.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    if not admin and await file_db.consume(key, now) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return storage.generate_get_url(f'{ObjectPrefix.FILE}/{key}', expires=2 * TimeConst.ONE_HOUR_SECONDS, filename=file.filename)


async def delete(key: str):
    if (file := await file_db.find(key)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    await storage.hard_delete(f'{ObjectPrefix.FILE}/{key}')
    await common_db.hard_delete(FileShare, file.id)
