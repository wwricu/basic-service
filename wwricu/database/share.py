from datetime import datetime, timedelta

from sqlalchemy import select, update

from wwricu.component.database import get_session
from wwricu.domain.entity import Share


async def find(key: str, now: datetime | None = None) -> Share | None:
    stmt = select(Share).where(Share.key == key)
    if now is not None:
        stmt = stmt.where(Share.expire_time > now)
    async with get_session() as s:
        return await s.scalar(stmt)


async def list_active(now: datetime) -> list[Share]:
    stmt = select(Share).where(Share.expire_time > now).order_by(Share.create_time.desc())
    async with get_session() as s:
        return list(await s.scalars(stmt))


async def consume_file(key: str, now: datetime) -> bool:
    stmt = update(Share).where(
        Share.key == key).where(
        Share.expire_time > now).where(
        (Share.file_reads == None) | (Share.file_reads > 0)).values(
        file_reads=Share.file_reads - 1).returning(
        Share.id)
    async with get_session() as s:
        return (await s.execute(stmt)).first() is not None


async def take_text(key: str, now: datetime) -> str | None:
    async with get_session() as s:
        content = await s.scalar(select(Share.content).where(
            Share.key == key).where(
            Share.expire_time > now).where(
            Share.content != None))
        if content is None:
            return None
        stmt = update(Share).where(
            Share.key == key).where(
            (Share.text_reads == None) | (Share.text_reads > 0)).values(
            text_reads=Share.text_reads - 1).returning(
            Share.text_reads)
        row = (await s.execute(stmt)).first()
        if row is None:
            return None
        if row[0] == 0:
            await s.execute(update(Share).where(Share.key == key).values(content=None))
        return content


async def find_all_dead() -> list[Share]:
    before = datetime.now() - timedelta(days=7)
    spent = ((Share.content == None) | (Share.text_reads == 0)) & (
            (Share.filename == None) | (Share.file_reads == 0))
    stmt = select(Share).where(
        (Share.expire_time <= before) | (spent & (Share.update_time <= before))
    )
    async with get_session() as s:
        return list(await s.scalars(stmt))
