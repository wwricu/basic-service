import secrets
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from loguru import logger as log

from wwricu.component.storage import storage
from wwricu.config import env
from wwricu.database import common_db, share_db
from wwricu.domain.common import PageRequestRO, PageVO, UploadTicketVO
from wwricu.domain.constant import HttpErrorDetail, ObjectPrefix, TimeConst
from wwricu.domain.entity import Share
from wwricu.domain.share import ShareInfoVO, ShareReadVO, ShareRO
from wwricu.service.common import hash_password, verify_password


async def create(request: ShareRO) -> UploadTicketVO:
    if request.size is None and request.text is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=HttpErrorDetail.FILE_OR_TEXT_REQUIRED)
    if (request.filename is None) != (request.size is None):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=HttpErrorDetail.FILENAME_REQUIRED)
    key = secrets.token_hex(4)
    share = Share(
        key=key,
        filename=request.filename,
        size=request.size,
        text=request.text,
        delete_on_read=request.delete_on_read,
        encrypted=request.encrypted,
        password=await hash_password(request.password) if request.password else None,
        expire_time=(datetime.now() + timedelta(seconds=request.expire_seconds)).replace(microsecond=0)
        if request.expire_seconds is not None else None
    )
    await common_db.insert(share)
    log.info(f'share created key={key} file={request.size is not None} text={request.text is not None} expire_seconds={request.expire_seconds}')
    if request.size is None:
        return UploadTicketVO(key=key)
    return UploadTicketVO(
        key=key,
        put_url=storage.generate_put_url(
            f'{ObjectPrefix.FILE}/{key}',
            request.size,
            min(6 * TimeConst.ONE_HOUR_SECONDS, request.expire_seconds or 6 * TimeConst.ONE_HOUR_SECONDS)
        )
    )


async def page_list(request: PageRequestRO) -> PageVO[ShareInfoVO]:
    return PageVO[ShareInfoVO](
        page_index=request.page_index,
        page_size=request.page_size,
        count=await share_db.count(),
        data=await share_db.page_list(request.page_index, request.page_size)
    )


async def read(key: str, password: str | None = None) -> ShareReadVO:
    now = datetime.now()
    if (share := await share_db.find(key)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    if share.password is not None and (password is None or not await verify_password(password, share.password)):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    result = ShareReadVO.model_validate(share)
    if share.expire_time is not None and share.expire_time <= now:
        result.text = None
        return result
    if share.delete_on_read and result.text is not None and not await share_db.wipe_text(key):
        result.text = None
    if share.filename is None:
        return result
    ttl = TimeConst.ONE_HOUR_SECONDS if share.expire_time is None else max(1, min(TimeConst.ONE_HOUR_SECONDS, int((share.expire_time - now).total_seconds())))
    result.url = storage.generate_get_url(f'{ObjectPrefix.FILE}/{share.key}', expires=ttl, filename=share.filename)
    return result


async def admin_read(key: str) -> ShareReadVO:
    now = datetime.now()
    if (share := await share_db.find(key)) is None or (share.expire_time is not None and share.expire_time <= now):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    result = ShareReadVO.model_validate(share)
    if share.filename is None:
        return result
    ttl = TimeConst.ONE_HOUR_SECONDS if share.expire_time is None else max(1, min(TimeConst.ONE_HOUR_SECONDS, int((share.expire_time - now).total_seconds())))
    result.url = storage.generate_get_url(f'{ObjectPrefix.FILE}/{share.key}', expires=ttl, filename=share.filename)
    return result


async def delete(key: str):
    if (share := await share_db.find(key)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    if share.filename is not None:
        await storage.hard_delete(f'{ObjectPrefix.FILE}/{key}')
    await common_db.hard_delete(Share, share.id)


async def delete_dead():
    if env.is_dev:
        return
    dead_shares = await share_db.find_all_dead(datetime.now())
    for share in dead_shares:
        if share.filename is not None:
            await storage.hard_delete(f'{ObjectPrefix.FILE}/{share.key}')
        await common_db.hard_delete(Share, share.id)
    log.info(f'delete {len(dead_shares)} dead shares')
