from fastapi import APIRouter, Depends

from wwricu.domain.common import PageVO
from wwricu.domain.enum import PostStatusEnum
from wwricu.domain.post import (
    PostDetailVO,
    PostFileUploadVO,
    PostPreviewVO,
    PostRequestRO,
    PostUpdateRO,
    PostUploadRO,
)
from wwricu.service import post_service, security_service

post_api = APIRouter(prefix='/post', dependencies=[Depends(security_service.require_admin)])


@post_api.post('/create', response_model=PostDetailVO)
async def create_post_api() -> PostDetailVO:
    return await post_service.create()


@post_api.post('/all', response_model=PageVO[PostPreviewVO])
async def get_posts(post: PostRequestRO) -> PageVO[PostPreviewVO]:
    if (query := await post_service.build_query(post)) is None:
        return PageVO(page_index=post.page_index, page_size=post.page_size, count=0)
    return await post_service.list_by_query(query)


@post_api.get('/detail/{post_id}', response_model=PostDetailVO | None)
async def get_post(post_id: int) -> PostDetailVO | None:
    return await post_service.get_detail_by_id(post_id)


@post_api.post('/update', dependencies=[Depends(post_service.refresh_after_change)], response_model=PostDetailVO)
async def update_post_api(post_update: PostUpdateRO) -> PostDetailVO:
    return await post_service.update(post_update)


@post_api.post('/status/{post_id}/{status}', dependencies=[Depends(post_service.refresh_after_change)], response_model=None)
async def update_post_status_api(post_id: int, status: PostStatusEnum):
    await post_service.update_status(post_id, status=status)


@post_api.delete('/delete/{post_id}', dependencies=[Depends(post_service.refresh_after_change)], response_model=None)
async def delete_post_draft_api(post_id: int):
    await post_service.delete(post_id)


@post_api.post('/upload', response_model=PostFileUploadVO)
async def upload_post_file_api(request: PostUploadRO) -> PostFileUploadVO:
    return await post_service.create_upload(request)
