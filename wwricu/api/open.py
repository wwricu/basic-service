from fastapi import APIRouter, Query

from wwricu.domain.common import PageVO, SiteVO
from wwricu.domain.enum import TagTypeEnum
from wwricu.domain.post import PostDetailVO, PostPreviewVO, PostRequestRO, PostSearchVO
from wwricu.domain.tag import TagVO
from wwricu.service import common_service, post_service, tag_service

open_api = APIRouter(prefix='/open')


@open_api.post('/post/all', response_model=PageVO[PostPreviewVO])
async def open_get_posts_api(post_request: PostRequestRO) -> PageVO[PostPreviewVO]:
    return await post_service.list_published(post_request)


@open_api.get('/post/search', response_model=list[PostSearchVO])
async def open_search_posts_api(keyword: str = Query(min_length=1, max_length=128)) -> list[PostSearchVO]:
    return await post_service.search(keyword)


@open_api.get('/post/detail/{post_id}', response_model=PostDetailVO)
async def open_get_post_api(post_id: int) -> PostDetailVO:
    return await post_service.get_published_detail(post_id)


@open_api.get('/tags/{tag_type}', response_model=list[TagVO])
async def open_get_tags_api(tag_type: TagTypeEnum) -> list[TagVO]:
    return await tag_service.list_tags(tag_type)


@open_api.get('/about', response_model=SiteVO)
async def open_get_about_api() -> SiteVO:
    return await common_service.get_site()
