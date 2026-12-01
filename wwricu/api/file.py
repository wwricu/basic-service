from fastapi import APIRouter, Depends, status
from fastapi.responses import RedirectResponse

from wwricu.domain.file import FileInfoVO, FileShareCreateVO, FileUploadRO
from wwricu.service import file_service, security_service

file_api = APIRouter(prefix='/file')
file_admin_api = APIRouter(prefix='/file', dependencies=[Depends(security_service.require_admin)])


@file_api.post('/upload', response_model=FileShareCreateVO, dependencies=[Depends(security_service.require_admin)])
async def file_upload_api(request: FileUploadRO) -> FileShareCreateVO:
    return await file_service.create_share(request)


@file_api.get('/info/{key}', response_model=FileInfoVO)
async def file_info_api(key: str) -> FileInfoVO:
    return await file_service.get_info(key)


@file_admin_api.get('/list', response_model=list[FileInfoVO])
async def file_list_api() -> list[FileInfoVO]:
    return await file_service.list_shares()


@file_api.get('/{key}')
async def file_link_api(url: str = Depends(file_service.download)) -> RedirectResponse:
    return RedirectResponse(url=url, status_code=status.HTTP_302_FOUND)


# registered after /list so the literal path keeps precedence over /{key}
@file_admin_api.get('/{key}')
async def file_admin_link_api(url: str = Depends(file_service.download)) -> RedirectResponse:
    return RedirectResponse(url=url, status_code=status.HTTP_302_FOUND)


@file_admin_api.delete('/{key}', response_model=None)
async def file_delete_api(key: str):
    await file_service.delete_share(key)
