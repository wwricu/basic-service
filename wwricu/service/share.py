import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from loguru import logger as log

from wwricu.component.storage import storage
from wwricu.config import env
from wwricu.database import common_db, share_db
from wwricu.domain.constant import ObjectPrefix, TimeConst
from wwricu.domain.entity import Share
from wwricu.domain.share import ShareCompleteRO, ShareRO, ShareUploadVO
from wwricu.service.common import hash_password


async def create(request: ShareRO) -> ShareUploadVO:
    key = secrets.token_urlsafe(6)
    payload = request.model_dump(exclude={'expire_seconds', 'password'})
    share = Share(
        key=key,
        password=await hash_password(request.password) if request.password else None,
        expire_time=(datetime.now() + timedelta(seconds=request.expire_seconds)).replace(microsecond=0),
        **payload
    )
    await common_db.insert(share)
    upload_id = None
    part_size = None
    part_urls: list[str] = []
    if request.size is not None:
        object_key = f'{ObjectPrefix.FILE}/{key}'
        upload_id = await storage.create_multipart_upload(object_key)
        part_size = 64 * 1024 * 1024
        part_count = (request.size + part_size - 1) // part_size
        expires = 7 * TimeConst.ONE_DAY_SECONDS
        part_urls = [
            storage.generate_part_url(
                object_key,
                upload_id,
                number,
                part_size if number < part_count else request.size - part_size * (part_count - 1),
                expires
            )
            for number in range(1, part_count + 1)
        ]
    log.info(f'share created key={key} file={request.size is not None} text={request.content is not None} expire_seconds={request.expire_seconds}')
    return ShareUploadVO(key=key, upload_id=upload_id, part_size=part_size, part_urls=part_urls)


async def complete_upload(key: str, request: ShareCompleteRO):
    if await share_db.find(key) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    await storage.complete_multipart_upload(f'{ObjectPrefix.FILE}/{key}', request.upload_id, request.etags)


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
