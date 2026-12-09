from datetime import datetime

from fastapi import APIRouter, Depends

from wwricu.database import file_db
from wwricu.domain.file import FileInfoVO, FileShareCreateVO, FileUploadRO, FileUrlVO
from wwricu.service import file_service, security_service

file_api = APIRouter(prefix='/file')
file_admin_api = APIRouter(prefix='/file', dependencies=[Depends(security_service.require_admin)])


@file_api.post('/upload', response_model=FileShareCreateVO, dependencies=[Depends(security_service.require_admin)])
async def file_upload_api(request: FileUploadRO) -> FileShareCreateVO:
    return await file_service.create(request)


@file_api.get('/info/{key}', response_model=FileInfoVO)
async def file_info_api(key: str) -> FileInfoVO:
    return await file_service.get_info(key)


@file_admin_api.get('/list', response_model=list[FileInfoVO])
async def file_list_api() -> list[FileInfoVO]:
    return [FileInfoVO.model_validate(row) for row in await file_db.list_active(datetime.now())]


# registered after /list so the literal path keeps precedence over /{key}
@file_api.post('/{key}', response_model=FileUrlVO)
async def file_link_api(url: str = Depends(file_service.download)) -> FileUrlVO:
    return FileUrlVO(url=url)


@file_admin_api.delete('/{key}', response_model=None)
async def file_delete_api(key: str):
    await file_service.delete(key)
