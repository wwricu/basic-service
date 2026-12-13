import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from loguru import logger as log

from wwricu.component.storage import storage
from wwricu.config import env
from wwricu.database import common_db, share_db
from wwricu.domain.common import UploadTicketVO
from wwricu.domain.constant import ObjectPrefix, TimeConst
from wwricu.domain.entity import Share
from wwricu.domain.share import ShareFileRO, ShareInfoVO, ShareKeyVO, ShareTextRO
from wwricu.service.common import hash_password


async def create_file(request: ShareFileRO) -> UploadTicketVO:
    key = secrets.token_urlsafe(6)
    share = Share(
        key=key,
        filename=request.filename,
        size=request.size,
        password=await hash_password(request.password) if request.password else None,
        expire_time=(datetime.now() + timedelta(seconds=request.expire_seconds)).replace(microsecond=0),
        remaining=request.max_reads
    )
    await common_db.insert(share)
    log.info(f'file share created key={key} size={request.size} expire_seconds={request.expire_seconds}')
    return UploadTicketVO(
        key=key,
        put_url=storage.generate_put_url(f'{ObjectPrefix.FILE}/{key}', request.size, 3 * TimeConst.ONE_HOUR_SECONDS)
    )


async def create_text(request: ShareTextRO) -> ShareKeyVO:
    key = secrets.token_urlsafe(6)
    share = Share(
        key=key,
        content=request.content,
        password=await hash_password(request.password) if request.password else None,
        expire_time=(datetime.now() + timedelta(seconds=request.expire_seconds)).replace(microsecond=0),
        remaining=request.max_reads
    )
    await common_db.insert(share)
    log.info(f'text share created key={key} length={len(request.content)} expire_seconds={request.expire_seconds}')
    return ShareKeyVO(key=key)


async def get_info(key: str) -> ShareInfoVO:
    if (share := await share_db.find(key)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return ShareInfoVO.model_validate(share)


async def delete(key: str):
    if (share := await share_db.find(key)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    if share.content is None:
        await storage.hard_delete(f'{ObjectPrefix.FILE}/{key}')
    await common_db.hard_delete(Share, share.id)


async def delete_dead():
    if env.is_dev:
        return
    all_dead = await share_db.find_all_dead()
    for dead in all_dead:
        if dead.content is None:
            await storage.hard_delete(f'{ObjectPrefix.FILE}/{dead.key}')
        await common_db.hard_delete(Share, dead.id)
    log.info(f'delete {len(all_dead)} dead shares')
