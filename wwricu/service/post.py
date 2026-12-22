import secrets
import uuid

from bs4 import BeautifulSoup
from fastapi import HTTPException
from fastapi import status as http_status
from loguru import logger as log

from wwricu.component.cache import (
    image_cache,
    post_cache,
    post_status_cache,
    query_cache,
    sys_cache,
)
from wwricu.component.database import transaction
from wwricu.component.storage import storage
from wwricu.component.tokenize import build_match, extract_text, highlight
from wwricu.config import env
from wwricu.database import common_db, post_db, res_db, tag_db
from wwricu.domain.common import PageVO, TrashBinRO
from wwricu.domain.constant import CommonConst, HttpErrorDetail, ObjectPrefix, TimeConst
from wwricu.domain.entity import BlogPost, EntityRelation, PostResource, PostTag
from wwricu.domain.enum import (
    CacheKeyEnum,
    PostStatusEnum,
    RelationTypeEnum,
    TagTypeEnum,
)
from wwricu.domain.post import (
    PostDetailVO,
    PostFileUploadVO,
    PostPreviewVO,
    PostQueryDTO,
    PostRequestRO,
    PostResourceVO,
    PostSearchVO,
    PostUpdateRO,
    PostUploadRO,
)
from wwricu.domain.tag import TagQueryDTO, TagUpdateDTO, TagVO


async def build_query(post: PostRequestRO) -> PostQueryDTO:
    query = PostQueryDTO(
        status=post.status,
        deleted=post.deleted,
        page_size=post.page_size,
        page_index=post.page_index,
        post_ids=await post_db.find_by_ids_by_tags(post.tag_list) if post.tag_list else None
    )
    if post.category and (category := await tag_db.find_category(name=post.category)):
        query.category_id = category.id
    return query


async def list_by_query(query: PostQueryDTO) -> PageVO[PostPreviewVO]:
    posts = await post_db.find_by_criteria(query)
    count = await post_db.count(query)
    return PageVO[PostPreviewVO](
        page_size=query.page_size or count,
        page_index=query.page_index or 1,
        count=count,
        data=await get_preview(posts)
    )


async def list_published(request: PostRequestRO) -> PageVO[PostPreviewVO]:
    cache_key = CacheKeyEnum.ALL_POSTS.format(
        page_index=request.page_index,
        page_size=request.page_size,
        category=request.category,
        tag_list=sorted(request.tag_list) if request.tag_list else None
    )
    if (cached := await query_cache.get(cache_key)) is not None:
        return cached
    request.status = PostStatusEnum.PUBLISHED
    request.deleted = False
    response = await list_by_query(await build_query(request))
    await query_cache.set(cache_key, response)
    return response


async def get_detail(blog_post: BlogPost | None) -> PostDetailVO:
    if blog_post is None:
        raise ValueError
    category = await tag_db.find_category(category_id=blog_post.category_id)
    tags = await get_tags(blog_post)
    cover = await res_db.find_by_id(blog_post.cover_id)
    post_detail = PostDetailVO.model_validate(blog_post)
    post_detail.tag_list = list(map(TagVO.model_validate, tags))

    if category is not None:
        post_detail.category = TagVO.model_validate(category)
    if cover is not None:
        post_detail.cover = PostResourceVO.model_validate(cover)
        post_detail.cover.url = image_url(cover.key)
    return post_detail


async def create() -> PostDetailVO:
    blog_post = BlogPost(id=1_000_000_000 + secrets.randbelow(9_000_000_000), status=PostStatusEnum.DRAFT)
    await common_db.insert(blog_post)
    return PostDetailVO.model_validate(blog_post)


async def get_detail_by_id(post_id: int) -> PostDetailVO | None:
    if (post := await post_db.find_by_id(post_id)) is None:
        return None
    return await get_detail(post)


async def get_published_detail(post_id: int) -> PostDetailVO:
    cache_key = CacheKeyEnum.POST.format(id=post_id)
    if cached_post := await post_cache.get(cache_key):
        return await get_detail(cached_post)
    if (post := await post_db.find_published(post_id)) is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail=HttpErrorDetail.NOT_FOUND)
    await post_cache.set(cache_key, post)
    return await get_detail(post)


async def delete(post_id: int):
    if (post := await post_db.find_by_id(post_id)) is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND)
    if post.status == PostStatusEnum.PUBLISHED:
        raise HTTPException(status_code=http_status.HTTP_403_FORBIDDEN)
    await post_db.update_selective(post_id, deleted=True)


async def get_preview(post_list: list[BlogPost]) -> list[PostPreviewVO]:
    """Generate post preview from BlogPost list"""
    categories = await batch_get_category(post_list)
    tags = await tag_db.find_tags_by_posts(post_list)
    covers = await res_db.find_posts_cover(post_list)

    def generator(post: BlogPost) -> PostPreviewVO:
        detail = PostPreviewVO.model_validate(post)
        detail.tag_list = [TagVO.model_validate(tag) for tag in tags.get(post.id, [])]
        if category := categories.get(post.id):
            detail.category = TagVO.model_validate(category)
        if cover := covers.get(post.id):
            detail.cover = PostResourceVO.model_validate(cover)
            detail.cover.url = image_url(cover.key)
        return detail

    return list(map(generator, post_list))


@transaction
async def update(new_post: PostUpdateRO) -> PostDetailVO:
    if (post := await post_db.find_by_id(new_post.id)) is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail=HttpErrorDetail.NOT_FOUND)

    resources = await res_db.find_by_post_id(post.id)
    soup = BeautifulSoup(new_post.content, CommonConst.HTML_PARSER)
    srcs = {src for img in soup.find_all('img') if isinstance(src := img.get('src'), str)}
    delete_keys = [res.key for res in resources if res.id != new_post.cover_id and image_url(res.key) not in srcs]

    if delete_keys:
        await res_db.delete_by_keys(delete_keys)
        log.info(f'delete resource {delete_keys}')

    tag_update = TagUpdateDTO(category_id=new_post.category_id, tag_id_list=new_post.tag_id_list, status=PostStatusEnum(post.status))
    await update_category(post, tag_update)
    await update_tags(post, tag_update)

    await post_db.update_selective(
        new_post.id,
        title=new_post.title,
        content=new_post.content,
        preview=new_post.preview,
        cover_id=new_post.cover_id
    )
    await post_db.sync_search_index(post)

    post = await post_db.find_by_id(new_post.id)
    return await get_detail(post)


@transaction
async def update_status(post_id: int, status: PostStatusEnum):
    if (blog_post := await post_db.find_by_id(post_id)) is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail=HttpErrorDetail.NOT_FOUND)

    tag_update = TagUpdateDTO(
        category_id=blog_post.category_id,
        tag_id_list=await tag_db.find_ids_by_post_id(blog_post.id),
        status=status
    )

    await update_category(blog_post, tag_update)
    await update_tags(blog_post, tag_update)
    await post_db.update_selective(blog_post.id, status=tag_update.status)
    await post_db.sync_search_index(blog_post)


async def update_tags(post: BlogPost, tag_update: TagUpdateDTO):
    tags = await tag_db.find_by_criteria(TagQueryDTO(tag_ids=tag_update.tag_id_list, type=TagTypeEnum.POST_TAG))
    tag_ids, update_tag_ids = {tag.id for tag in await get_tags(post)}, {tag.id for tag in tags}

    if tag_ids != update_tag_ids:
        await post_db.delete_tags(post.id)
        relations = [EntityRelation(src_id=post.id, dst_id=t.id, type=RelationTypeEnum.POST_TAG) for t in tags]
        await common_db.insert_all(relations)


async def get_tags(post: BlogPost) -> list[PostTag]:
    tag_ids = await tag_db.find_ids_by_post_id(post.id)
    return await tag_db.find_by_criteria(TagQueryDTO(tag_ids=tag_ids, type=TagTypeEnum.POST_TAG))


async def update_category(post: BlogPost, tag_update: TagUpdateDTO):
    if post.category_id != tag_update.category_id:
        category = await tag_db.find_category(category_id=tag_update.category_id)
        await post_db.update_selective(post.id, category_id=category.id if category else None)


async def batch_get_category(post_list: list[BlogPost]) -> dict[int, PostTag]:
    if not (category_ids := [post.category_id for post in post_list if post.category_id is not None]):
        return {}
    categories = await tag_db.find_by_criteria(TagQueryDTO(tag_ids=category_ids, type=TagTypeEnum.POST_CAT))
    category_dict = {cat.id: cat for cat in categories}
    return {post.id: tag for post in post_list if (tag := category_dict.get(post.category_id or 0)) is not None}


def image_url(key: str) -> str:
    return f'https://{env.resource_domain}{CommonConst.IMAGE_API_PATH}/{key}'


async def get_image_url(key: str) -> str:
    if url := await image_cache.get(key):
        return url
    url = storage.generate_get_url(key, expires=2 * TimeConst.ONE_HOUR_SECONDS)
    await image_cache.set(key, url, second=TimeConst.ONE_HOUR_SECONDS)
    return url


async def create_upload(request: PostUploadRO) -> PostFileUploadVO:
    if (post := await post_db.find_by_id(request.post_id)) is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail=HttpErrorDetail.NOT_FOUND)

    key = f'{ObjectPrefix.POST}/{post.id}/{uuid.uuid4().hex}'
    url = image_url(key)
    resource = PostResource(name=request.filename, key=key, post_id=post.id)
    await common_db.insert(resource)
    log.info(f'create upload {request.filename} to {post.id=} {request.size=} {url=}')
    return PostFileUploadVO(
        id=resource.id,
        name=request.filename,
        key=key,
        location=url,
        put_url=storage.generate_put_url(key, request.size, TimeConst.ONE_HOUR_SECONDS)
    )


@transaction
async def process_trash(trash_bin: TrashBinRO):
    if not await post_db.find_by_criteria(PostQueryDTO(post_ids=[trash_bin.id], deleted=True)):
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail=HttpErrorDetail.NOT_FOUND)
    if trash_bin.delete:
        resources = await res_db.find_by_post_id(trash_bin.id)
        await res_db.delete_by_keys([res.key for res in resources])
        await common_db.hard_delete(BlogPost, trash_bin.id)
        await post_db.remove_search_index(trash_bin.id)
    else:
        await common_db.recover(BlogPost, trash_bin.id)


async def process_resource_trash(trash_bin: TrashBinRO):
    if not trash_bin.delete:
        raise HTTPException(status_code=http_status.HTTP_403_FORBIDDEN)

    if resource := await res_db.find_by_id(trash_bin.id, deleted=True):
        await storage.delete(resource.key)
        log.info(f'delete resource {resource.key}')
        await common_db.hard_delete(PostResource, trash_bin.id)


async def get_status(post_id: int) -> PostStatusEnum:
    if post_status := await post_status_cache.get(CacheKeyEnum.POST.format(id=post_id)):
        return post_status
    if (post := await post_db.find_by_id(post_id)) is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND)
    post_status = PostStatusEnum(post.status)
    await post_status_cache.set(CacheKeyEnum.POST.format(id=post_id), post_status, TimeConst.ONE_DAY_SECONDS)
    return post_status


async def search(keyword: str) -> list[PostSearchVO]:
    posts = await post_db.search(build_match(keyword))
    details = await get_preview(posts)
    result = []
    for post, detail in zip(posts, details):
        item = PostSearchVO.model_validate(detail)
        item.snippet = highlight(extract_text(post.content), keyword)
        result.append(item)
    return result


async def delete_orphan_images():
    if env.is_dev:
        return
    known_keys = await res_db.find_all_keys()
    orphans = [obj.Key for obj in await storage.all(f'{ObjectPrefix.POST}/') if obj.Key not in known_keys]
    for key in orphans:
        await storage.delete(key)
        log.info(f'delete orphan image {key}')


async def refresh_counts():
    post_count = await post_db.count(PostQueryDTO(status=PostStatusEnum.PUBLISHED))
    category_count = await tag_db.count(TagQueryDTO(type=TagTypeEnum.POST_CAT))
    tag_count = await tag_db.count(TagQueryDTO(type=TagTypeEnum.POST_TAG))
    log.info(f'{post_count=} {category_count=} {tag_count=}')
    await sys_cache.set(CacheKeyEnum.POST_COUNT, post_count, 0)
    await sys_cache.set(CacheKeyEnum.CATEGORY_COUNT, category_count, 0)
    await sys_cache.set(CacheKeyEnum.TAG_COUNT, tag_count, 0)


async def refresh_after_change():
    yield
    await post_cache.delete_all()
    await post_status_cache.delete_all()
    await query_cache.delete_all()
    await refresh_counts()
