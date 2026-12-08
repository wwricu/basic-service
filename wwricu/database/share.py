from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import defer

from wwricu.component.database import get_session
from wwricu.domain.entity import Share
from wwricu.domain.share import ShareInfoVO


async def find(key: str) -> Share | None:
    async with get_session() as s:
        return await s.scalar(select(Share).where(Share.key == key))


async def page_list(page_index: int, page_size: int) -> list[ShareInfoVO]:
    stmt = select(
        Share, Share.text.is_not(None)).options(
        defer(Share.text, raiseload=True)).order_by(
        Share.create_time.desc(), Share.id.desc()).limit(
        page_size).offset(
        (page_index - 1) * page_size)
    result = []
    async with get_session() as s:
        for row, has_text in (await s.execute(stmt)).all():
            info = ShareInfoVO.model_validate(row)
            info.has_password = row.password is not None
            info.has_text = has_text
            result.append(info)
    return result


async def count() -> int:
    async with get_session() as s:
        return await s.scalar(select(func.count()).select_from(Share)) or 0


async def wipe_text(key: str) -> bool:
    stmt = update(Share).where(
        Share.key == key).where(
        Share.text.is_not(None)).values(
        text=None).returning(
        Share.id)
    async with get_session() as s:
        return (await s.execute(stmt)).first() is not None


async def find_all_dead(now: datetime) -> list[Share]:
    stmt = select(Share).where(Share.expire_time <= now)
    async with get_session() as s:
        return list(await s.scalars(stmt))
