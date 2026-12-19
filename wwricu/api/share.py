from fastapi import APIRouter, Body, Depends

from wwricu.database import share_db
from wwricu.domain.common import UploadTicketVO
from wwricu.domain.share import ShareInfoVO, ShareReadVO, ShareRO
from wwricu.service import security_service, share_service

share_api = APIRouter(prefix='/share')
share_admin_api = APIRouter(prefix='/share', dependencies=[Depends(security_service.require_admin)])


@share_api.post('/create', response_model=UploadTicketVO, dependencies=[Depends(security_service.require_admin)])
async def share_create_api(request: ShareRO) -> UploadTicketVO:
    return await share_service.create(request)


@share_admin_api.get('/list', response_model=list[ShareInfoVO])
async def share_list_api() -> list[ShareInfoVO]:
    return [ShareInfoVO.model_validate(row) for row in await share_db.list_all()]


@share_api.post('/{key}', response_model=ShareReadVO)
@share_admin_api.post('/{key}', response_model=ShareReadVO)
async def share_read_api(
        key: str,
        admin: bool = Depends(security_service.is_admin),
        password: str | None = Body(default=None, embed=True)
) -> ShareReadVO:
    return await share_service.admin_read(key) if admin else await share_service.read(key, password)


@share_admin_api.delete('/{key}', response_model=None)
async def share_delete_api(key: str):
    await share_service.delete(key)
