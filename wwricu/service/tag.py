from fastapi import HTTPException
from fastapi import status as http_status

from wwricu.component.cache import query_cache
from wwricu.database import common_db, tag_db
from wwricu.domain.common import TrashBinRO
from wwricu.domain.entity import PostTag
from wwricu.domain.enum import CacheKeyEnum, TagTypeEnum
from wwricu.domain.tag import TagQueryDTO, TagRO, TagVO


async def create(tag_create: TagRO) -> TagVO:
    if await tag_db.count(TagQueryDTO(name=tag_create.name, type=tag_create.type)) > 0:
        raise HTTPException(http_status.HTTP_409_CONFLICT, f'{tag_create.type} {tag_create.name} already exists')
    tag = PostTag(name=tag_create.name, type=tag_create.type)
    await common_db.insert(tag)
    return TagVO.model_validate(tag)


async def update(tag_update: TagRO) -> TagVO:
    if tag_update.id is None:
        raise HTTPException(http_status.HTTP_400_BAD_REQUEST)
    if not (tags := await tag_db.find_by_criteria(TagQueryDTO(tag_ids=[tag_update.id]))):
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail=f'{tag_update.type} not found')
    tag = tags[0]
    if tag.name == tag_update.name:
        return TagVO.model_validate(tag)
    if await tag_db.count(TagQueryDTO(name=tag_update.name, type=TagTypeEnum(tag.type))) > 0:
        raise HTTPException(http_status.HTTP_409_CONFLICT, f'{tag.type} {tag_update.name} already exists')
    tag.name = tag_update.name
    await tag_db.update_selective(tag_update.id, name=tag_update.name)
    return TagVO.model_validate(tag)


async def list_tags(tag_type: TagTypeEnum) -> list[TagVO]:
    cache_key = CacheKeyEnum.ALL_TAGS.format(type=tag_type)
    if (cached := await query_cache.get(cache_key)) is not None:
        return cached
    result = [TagVO.model_validate(tag) for tag in await tag_db.find_by_criteria(TagQueryDTO(type=tag_type))]
    await query_cache.set(cache_key, result)
    return result


async def delete(tag_id: int):
    await tag_db.update_selective(tag_id, deleted=True)


async def process_trash(trash_bin: TrashBinRO):
    if not await tag_db.find_by_criteria(TagQueryDTO(tag_ids=[trash_bin.id], deleted=True)):
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail=f'{trash_bin.type} not found')
    if trash_bin.delete:
        await common_db.hard_delete(PostTag, trash_bin.id)
    else:
        await common_db.recover(PostTag, trash_bin.id)
