from fastapi import APIRouter, Depends, Header

from wwricu.domain.common import PageRequestRO, PageVO
from wwricu.domain.share import ShareCreateVO, ShareInfoVO, ShareReadVO, ShareRO
from wwricu.service import security_service, share_service

share_api = APIRouter(prefix='/share')
share_admin_api = APIRouter(prefix='/share', dependencies=[Depends(security_service.require_admin)])


@share_api.post('/create', response_model=ShareCreateVO, dependencies=[Depends(security_service.require_admin)])
async def share_create_api(request: ShareRO) -> ShareCreateVO:
    return await share_service.create(request)


@share_admin_api.post('/list', response_model=PageVO[ShareInfoVO])
async def share_list_api(request: PageRequestRO) -> PageVO[ShareInfoVO]:
    return await share_service.page_list(request)


@share_api.post('/{key}', response_model=ShareReadVO)
@share_admin_api.post('/{key}', response_model=ShareReadVO)
async def share_read_api(
    key: str,
    admin: bool = Depends(security_service.is_admin),
    x_share_password: str | None = Header(default=None)
) -> ShareReadVO:
    return await share_service.admin_read(key) if admin else await share_service.read(key, x_share_password)


@share_admin_api.delete('/{key}', response_model=None)
async def share_delete_api(key: str):
    await share_service.delete(key)
