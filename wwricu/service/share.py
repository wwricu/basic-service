import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from loguru import logger as log

from wwricu.component.storage import storage
from wwricu.config import env
from wwricu.database import common_db, share_db
from wwricu.domain.constant import ObjectPrefix, TimeConst
from wwricu.domain.entity import Share
from wwricu.domain.share import ShareCreatedVO, ShareRO
from wwricu.service.common import hash_password


async def create(request: ShareRO) -> ShareCreatedVO:
    key = secrets.token_urlsafe(6)
    payload = request.model_dump(exclude={'expire_seconds', 'file_reads', 'text_reads', 'password'})
    share = Share(
        key=key,
        password=await hash_password(request.password) if request.password else None,
        expire_time=(datetime.now() + timedelta(seconds=request.expire_seconds)).replace(microsecond=0),
        file_reads=request.file_reads,
        text_reads=request.text_reads,
        **payload
    )
    await common_db.insert(share)
    put_url = None
    if request.size is not None:
        put_url = storage.generate_put_url(f'{ObjectPrefix.FILE}/{key}', request.size, 3 * TimeConst.ONE_HOUR_SECONDS)
    log.info(f'share created key={key} file={request.size is not None} text={request.content is not None} expire_seconds={request.expire_seconds}')
    return ShareCreatedVO(key=key, put_url=put_url)


async def delete(key: str):
    if (share := await share_db.find(key)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    if share.filename is not None:
        await storage.hard_delete(f'{ObjectPrefix.FILE}/{key}')
    await common_db.hard_delete(Share, share.id)


async def delete_dead():
    if env.is_dev:
        return
    all_dead = await share_db.find_all_dead()
    for dead in all_dead:
        if dead.filename is not None:
            await storage.hard_delete(f'{ObjectPrefix.FILE}/{dead.key}')
        await common_db.hard_delete(Share, dead.id)
    log.info(f'delete {len(all_dead)} dead shares')
