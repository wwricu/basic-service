from fastapi import APIRouter, Depends

from wwricu.domain.tag import TagRequestRO, TagRO, TagVO
from wwricu.service import post_service, security_service, tag_service

tag_api = APIRouter(prefix='/tag', dependencies=[Depends(security_service.require_admin)])


@tag_api.post('/create', dependencies=[Depends(post_service.refresh_after_change)], response_model=TagVO)
async def create_tag_api(tag_create: TagRO) -> TagVO:
    return await tag_service.create(tag_create)


@tag_api.post('/all', response_model=list[TagVO])
async def get_tags_api(get_tag: TagRequestRO) -> list[TagVO]:
    return await tag_service.list_tags(get_tag.type)


@tag_api.post('/update', dependencies=[Depends(post_service.refresh_after_change)], response_model=TagVO)
async def update_tag_api(tag_update: TagRO) -> TagVO:
    return await tag_service.update(tag_update)


@tag_api.delete('/delete/{tag_id}', dependencies=[Depends(post_service.refresh_after_change)], response_model=None)
async def delete_tag_api(tag_id: int):
    await tag_service.delete(tag_id)
