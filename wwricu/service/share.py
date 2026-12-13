import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from loguru import logger as log

from wwricu.component.storage import storage
from wwricu.config import env
from wwricu.database import common_db, share_db
from wwricu.domain.constant import ObjectPrefix, TimeConst
from wwricu.domain.entity import Share
from wwricu.domain.share import ShareCreatedVO, ShareFileRO, ShareTextRO
from wwricu.service.common import hash_password


async def create(request: ShareFileRO | ShareTextRO) -> ShareCreatedVO:
    key = secrets.token_urlsafe(6)
    payload = request.model_dump(exclude={'expire_seconds', 'max_reads', 'password'})
    share = Share(
        key=key,
        password=await hash_password(request.password) if request.password else None,
        expire_time=(datetime.now() + timedelta(seconds=request.expire_seconds)).replace(microsecond=0),
        remaining=request.max_reads,
        **payload
    )
    await common_db.insert(share)
    put_url = None
    if isinstance(request, ShareFileRO):
        put_url = storage.generate_put_url(f'{ObjectPrefix.FILE}/{key}', request.size, 3 * TimeConst.ONE_HOUR_SECONDS)
    log.info(f'share created key={key} text={share.content is not None} expire_seconds={request.expire_seconds}')
    return ShareCreatedVO(key=key, put_url=put_url)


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
