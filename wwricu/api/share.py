from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Body, Depends, HTTPException, status

from wwricu.component.storage import storage
from wwricu.database import share_db
from wwricu.domain.constant import ObjectPrefix, TimeConst
from wwricu.domain.share import ShareCreatedVO, ShareInfoVO, ShareRO
from wwricu.service import common_service, security_service, share_service

share_api = APIRouter(prefix='/share')
share_admin_api = APIRouter(prefix='/share', dependencies=[Depends(security_service.require_admin)])


@share_api.post('/create', response_model=ShareCreatedVO, dependencies=[Depends(security_service.require_admin)])
async def share_create_api(request: ShareRO) -> ShareCreatedVO:
    return await share_service.create(request)


@share_api.get('/info/{key}', response_model=ShareInfoVO)
async def share_info_api(key: str) -> ShareInfoVO:
    if (share := await share_db.find(key)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return ShareInfoVO.model_validate(share)


@share_admin_api.get('/list', response_model=list[ShareInfoVO])
async def share_list_api() -> list[ShareInfoVO]:
    return [ShareInfoVO.model_validate(row) for row in await share_db.list_active(datetime.now())]


@share_api.post('/{key}')
@share_admin_api.post('/{key}')
async def share_read_api(
        key: str,
        read: Literal['text', 'file'] = Body(embed=True),
        password: str | None = Body(default=None, embed=True),
        admin: bool = Depends(security_service.is_admin)) -> str:
    now = datetime.now()
    if (share := await share_db.find(key, now)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    if not admin and share.password and not await common_service.verify_password(password or '', share.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    if read == 'text':
        if admin:
            if share.content is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
            return share.content
        if (content := await share_db.take_text(key, now)) is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
        return content
    if share.filename is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    if not admin and not await share_db.consume_file(key, now):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return storage.generate_get_url(
        f'{ObjectPrefix.FILE}/{key}',
        expires=TimeConst.ONE_HOUR_SECONDS,
        filename=share.filename
    )


@share_admin_api.delete('/{key}', response_model=None)
async def share_delete_api(key: str):
    await share_service.delete(key)
