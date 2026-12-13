from datetime import datetime

from fastapi import APIRouter, Body, Depends, HTTPException, status

from wwricu.component.storage import storage
from wwricu.database import share_db
from wwricu.domain.common import UploadTicketVO
from wwricu.domain.constant import ObjectPrefix, TimeConst
from wwricu.domain.share import ShareFileRO, ShareInfoVO, ShareKeyVO, ShareTextRO
from wwricu.service import common_service, security_service, share_service

share_api = APIRouter(prefix='/share')
share_admin_api = APIRouter(prefix='/share', dependencies=[Depends(security_service.require_admin)])


@share_api.post('/upload', response_model=UploadTicketVO, dependencies=[Depends(security_service.require_admin)])
async def share_upload_api(request: ShareFileRO) -> UploadTicketVO:
    return await share_service.create_file(request)


@share_api.post('/text', response_model=ShareKeyVO, dependencies=[Depends(security_service.require_admin)])
async def share_text_api(request: ShareTextRO) -> ShareKeyVO:
    return await share_service.create_text(request)


@share_api.get('/info/{key}', response_model=ShareInfoVO)
async def share_info_api(key: str) -> ShareInfoVO:
    return await share_service.get_info(key)


@share_admin_api.get('/list', response_model=list[ShareInfoVO])
async def share_list_api() -> list[ShareInfoVO]:
    return [ShareInfoVO.model_validate(row) for row in await share_db.list_active_files(datetime.now())]


@share_api.post('/{key}')
@share_admin_api.post('/{key}')
async def share_read_api(
        key: str,
        password: str | None = Body(default=None, embed=True),
        admin: bool = Depends(security_service.is_admin)) -> str:
    now = datetime.now()
    if (share := await share_db.find(key, now)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    if not admin and share.password and not await common_service.verify_password(password or '', share.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    if not admin and await share_db.consume(key, now) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    if share.content is not None:
        return share.content
    return storage.generate_get_url(
        f'{ObjectPrefix.FILE}/{key}',
        expires=TimeConst.ONE_HOUR_SECONDS,
        filename=share.filename
    )


@share_admin_api.delete('/{key}', response_model=None)
async def share_delete_api(key: str):
    await share_service.delete(key)
