from datetime import datetime

from sqlalchemy import select, update

from wwricu.component.database import get_session
from wwricu.domain.entity import Share


async def find(key: str) -> Share | None:
    async with get_session() as s:
        return await s.scalar(select(Share).where(Share.key == key))


async def list_all() -> list[Share]:
    stmt = select(Share).order_by(Share.create_time.desc())
    async with get_session() as s:
        return list(await s.scalars(stmt))


async def wipe_text(key: str) -> bool:
    stmt = update(Share).where(
        Share.key == key).where(
        Share.content.is_not(None)).values(
        content=None).returning(
        Share.id)
    async with get_session() as s:
        return (await s.execute(stmt)).first() is not None


async def find_all_dead(now: datetime) -> list[Share]:
    stmt = select(Share).where(Share.expire_time <= now)
    async with get_session() as s:
        return list(await s.scalars(stmt))
