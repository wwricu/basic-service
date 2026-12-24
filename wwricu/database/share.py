from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import defer

from wwricu.component.database import db
from wwricu.domain.entity import Share
from wwricu.domain.share import ShareInfoVO


async def find(key: str) -> Share | None:
    async with db.get_session() as s:
        return await s.scalar(select(Share).where(Share.key == key))


async def page_list(page_index: int, page_size: int) -> list[ShareInfoVO]:
    stmt = select(Share).options(
        defer(Share.text, raiseload=True)).order_by(
        Share.create_time.desc(), Share.id.desc()).limit(
        page_size).offset(
        (page_index - 1) * page_size)
    result = []
    async with db.get_session() as s:
        for share in await s.scalars(stmt):
            info = ShareInfoVO.model_validate(share)
            info.has_password = share.password is not None
            result.append(info)
    return result


async def count() -> int:
    async with db.get_session() as s:
        return await s.scalar(select(func.count()).select_from(Share)) or 0


async def wipe_text(key: str) -> bool:
    stmt = update(Share).where(
        Share.key == key).where(
        Share.text.is_not(None)).values(
        text=None).returning(
        Share.id)
    async with db.get_session() as s:
        return (await s.execute(stmt)).first() is not None


async def find_all_dead(now: datetime) -> list[Share]:
    stmt = select(Share).where(Share.expire_time <= now)
    async with db.get_session() as s:
        return list(await s.scalars(stmt))
