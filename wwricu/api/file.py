from datetime import datetime

from fastapi import APIRouter, Body, Depends, HTTPException, status

from wwricu.component.storage import storage
from wwricu.database import file_db
from wwricu.domain.constant import ObjectPrefix, TimeConst
from wwricu.domain.file import FileInfoVO, FileShareCreateVO, FileUploadRO
from wwricu.service import file_service, manage_service, security_service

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


@file_api.post('/{key}')
async def file_link_api(
        key: str,
        password: str | None = Body(default=None, embed=True),
        admin: bool = Depends(security_service.is_admin)) -> str:
    now = datetime.now()
    if (file := await file_db.find(key, now)) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    if not admin and file.password and not await manage_service.verify_password(password or '', file.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
    if not admin and await file_db.consume(key, now) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
    return storage.generate_get_url(f'{ObjectPrefix.FILE}/{key}', expires=2 * TimeConst.ONE_HOUR_SECONDS, filename=file.filename)


# admin-page reaches the backend through the /api -> /admin rewrite
file_admin_api.add_api_route('/{key}', file_link_api, methods=['POST'])


@file_admin_api.delete('/{key}', response_model=None)
async def file_delete_api(key: str):
    await file_service.delete(key)
