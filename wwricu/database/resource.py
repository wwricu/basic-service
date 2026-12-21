from sqlalchemy import select, update

from wwricu.component.database import get_session
from wwricu.domain.entity import BlogPost, PostResource
from wwricu.domain.enum import PostResourceTypeEnum


async def find_by_id(resource_id: int | None, resource_type: PostResourceTypeEnum | None = None, deleted: bool = False) -> PostResource | None:
    if resource_id is None:
        return None
    stmt = select(PostResource).where(PostResource.deleted == deleted).where(PostResource.id == resource_id)
    if resource_type is not None:
        stmt = stmt.where(PostResource.type == resource_type)
    async with get_session() as s:
        return await s.scalar(stmt)


async def delete_by_keys(keys: list[str]):
    stmt = update(PostResource).where(PostResource.key.in_(keys)).values(deleted=True)
    async with get_session() as s:
        await s.execute(stmt)


async def find_by_post_id(post_id: int) -> list[PostResource]:
    stmt = select(PostResource).where(PostResource.post_id == post_id).where(PostResource.deleted == False)
    async with get_session() as s:
        return list((await s.scalars(stmt)).all())


async def find_posts_cover(post_list: list[BlogPost]) -> dict[int, PostResource]:
    if not post_list:
        return {}
    stmt = select(PostResource, BlogPost.id).join(
        BlogPost, PostResource.id == BlogPost.cover_id).where(
        PostResource.deleted == False).where(
        PostResource.type == PostResourceTypeEnum.COVER_IMAGE).where(
        BlogPost.deleted == False).where(
        BlogPost.id.in_(post.id for post in post_list)
    )
    async with get_session() as s:
        result = await s.execute(stmt)
    return {post_id: cover for cover, post_id in result.all()}


async def find_deleted() -> list[PostResource]:
    stmt = select(PostResource).where(PostResource.deleted == True)
    async with get_session() as s:
        return list((await s.scalars(stmt)).all())


async def find_all_keys() -> set[str]:
    stmt = select(PostResource.key)
    async with get_session() as s:
        return set((await s.scalars(stmt)).all())
