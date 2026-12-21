from sqlalchemy import select, update

from wwricu.component.database import db
from wwricu.domain.entity import BlogPost, PostResource


async def delete_by_keys(keys: list[str]):
    stmt = update(PostResource).where(PostResource.key.in_(keys)).values(deleted=True)
    async with db.get_session() as s:
        await s.execute(stmt)


async def find_by_post_id(post_id: int) -> list[PostResource]:
    stmt = select(PostResource).where(PostResource.post_id == post_id).where(PostResource.deleted == False)
    async with db.get_session() as s:
        return list((await s.scalars(stmt)).all())


async def find_posts_cover(post_list: list[BlogPost]) -> dict[int, PostResource]:
    if not (cover_ids := {post.cover_id for post in post_list if post.cover_id is not None}):
        return {}
    stmt = select(PostResource).where(PostResource.deleted == False).where(PostResource.id.in_(cover_ids))
    async with db.get_session() as s:
        covers = {cover.id: cover for cover in await s.scalars(stmt)}
    return {post.id: cover for post in post_list if (cover := covers.get(post.cover_id or 0)) is not None}


async def find_deleted() -> list[PostResource]:
    stmt = select(PostResource).where(PostResource.deleted == True)
    async with db.get_session() as s:
        return list((await s.scalars(stmt)).all())


async def find_all_keys() -> set[str]:
    stmt = select(PostResource.key)
    async with db.get_session() as s:
        return set((await s.scalars(stmt)).all())
