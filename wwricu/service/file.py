import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from loguru import logger as log

from wwricu.component.storage import storage
from wwricu.config import env
from wwricu.database import common_db, file_db
from wwricu.domain.common import FileUploadVO
from wwricu.domain.constant import ObjectPrefix, TimeConst
from wwricu.domain.entity import FileShare
from wwricu.domain.file import FileInfoVO, FileUploadRO
from wwricu.service.common import hash_password


async def create(request: FileUploadRO) -> FileUploadVO:
    key = secrets.token_hex(4)
    file = FileShare(
        key=key,
        filename=request.filename,
        size=request.size,
        password=await hash_password(request.password) if request.password else None,
        expire_time=(datetime.now() + timedelta(seconds=request.expire_seconds)).replace(microsecond=0),
        downloads=request.max_downloads
    )
    await common_db.insert(file)
    log.info(f'file share created key={key} size={request.size} expire_seconds={request.expire_seconds}')
    return FileUploadVO(
        key=key,
        put_url=storage.generate_put_url(f'{ObjectPrefix.FILE}/{key}', request.size, 3 * TimeConst.ONE_HOUR_SECONDS)
    )


async def get_info(key: str) -> FileInfoVO:
    if (file := await file_db.find(key)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return FileInfoVO.model_validate(file)


async def delete(key: str):
    if (file := await file_db.find(key)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    await storage.hard_delete(f'{ObjectPrefix.FILE}/{key}')
    await common_db.hard_delete(FileShare, file.id)


async def delete_dead():
    if env.is_dev:
        return
    all_dead_files = await file_db.find_all_dead()
    for dead in all_dead_files:
        await storage.hard_delete(f'{ObjectPrefix.FILE}/{dead.key}')
        await common_db.hard_delete(FileShare, dead.id)
    log.info(f'delete {len(all_dead_files)} dead files')
