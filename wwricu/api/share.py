from datetime import datetime

from fastapi import APIRouter, Body, Depends, HTTPException, status

from wwricu.component.storage import storage
from wwricu.database import share_db
from wwricu.domain.constant import ObjectPrefix, TimeConst
from wwricu.domain.entity import Share
from wwricu.domain.share import ShareAdminInfoVO, ShareCompleteRO, ShareInfoVO, ShareReadVO, ShareRO, ShareUploadVO
from wwricu.service import common_service, security_service, share_service

share_api = APIRouter(prefix='/share')
share_admin_api = APIRouter(prefix='/share', dependencies=[Depends(security_service.require_admin)])


def _file_url(share: Share, now: datetime) -> str | None:
    if share.filename is None:
        return None
    ttl = max(1, min(TimeConst.ONE_HOUR_SECONDS, int((share.expire_time - now).total_seconds())))
    return storage.generate_get_url(
        f'{ObjectPrefix.FILE}/{share.key}',
        expires=ttl,
        filename=share.filename
    )


@share_api.post('/create', response_model=ShareUploadVO, dependencies=[Depends(security_service.require_admin)])
async def share_create_api(request: ShareRO) -> ShareUploadVO:
    return await share_service.create(request)


@share_api.get('/info/{key}', response_model=ShareInfoVO)
async def share_info_api(key: str) -> ShareInfoVO:
    if (share := await share_db.find(key)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return ShareInfoVO.model_validate(share)


@share_api.post('/{key}/complete', status_code=status.HTTP_204_NO_CONTENT, response_model=None, dependencies=[Depends(security_service.require_admin)])
async def share_complete_api(key: str, request: ShareCompleteRO):
    await share_service.complete_upload(key, request)


@share_admin_api.get('/list', response_model=list[ShareAdminInfoVO])
async def share_list_api() -> list[ShareAdminInfoVO]:
    return [ShareAdminInfoVO.model_validate(row) for row in await share_db.list_active(datetime.now())]


@share_api.post('/{key}')
async def share_read_api(
        key: str,
        password: str | None = Body(default=None, embed=True)) -> ShareReadVO:
    now = datetime.now()
    if (share := await share_db.find(key, now)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    if share.password and not await common_service.verify_password(password or '', share.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    content = share.content
    if content is not None and share.burn and not await share_db.wipe_text(key):
        content = None
    return ShareReadVO(content=content, url=_file_url(share, now))


@share_admin_api.post('/{key}')
async def share_admin_read_api(key: str) -> ShareReadVO:
    now = datetime.now()
    if (share := await share_db.find(key, now)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return ShareReadVO(content=share.content, url=_file_url(share, now))


@share_admin_api.delete('/{key}', response_model=None)
async def share_delete_api(key: str):
    await share_service.delete(key)
