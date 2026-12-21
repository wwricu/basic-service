from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from loguru import logger as log

from wwricu.domain.common import LoginRO, SessionVO
from wwricu.domain.constant import CommonConst, ObjectPrefix
from wwricu.domain.enum import LoginStatusEnum, PostStatusEnum
from wwricu.service import post_service, security_service

common_api = APIRouter()
image_api = APIRouter(prefix=CommonConst.IMAGE_API_PATH)


@common_api.post('/login', response_model=LoginStatusEnum)
async def login_api(login_request: LoginRO, request: Request, response: Response) -> LoginStatusEnum:
    return await security_service.authenticate(login_request, request, response)


@common_api.post('/logout', dependencies=[Depends(security_service.require_admin)], response_model=None)
async def logout_api(request: Request, response: Response):
    await security_service.logout(request, response)


@common_api.get('/info', dependencies=[Depends(security_service.require_admin)], response_model=list[SessionVO])
async def info_api() -> list[SessionVO]:
    return await security_service.list_sessions()


@image_api.get(f'/{ObjectPrefix.POST}/{{post_id}}/{{key}}')
async def post_image_api(post_id: int, key: str, is_admin: bool = Depends(security_service.is_admin)):
    if (private := await post_service.get_status(post_id) != PostStatusEnum.PUBLISHED) and not is_admin:
        log.warning(f'{post_id=} {key=}')
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

    return RedirectResponse(
        url=await post_service.get_image_url(f'{ObjectPrefix.POST}/{post_id}/{key}'),
        status_code=status.HTTP_302_FOUND,
        headers={'Cache-Control': 'private,no-store' if private else 'public,max-age=1800,s-maxage=1200,must-revalidate'}
    )
