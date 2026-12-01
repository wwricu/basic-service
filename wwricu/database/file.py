from datetime import datetime

from sqlalchemy import delete, select, update

from wwricu.component.database import get_session
from wwricu.domain.entity import FileShare


async def find(key: str, now: datetime | None = None) -> FileShare | None:
    stmt = select(FileShare).where(FileShare.key == key)
    if now is not None:
        stmt = stmt.where(FileShare.expire_time > now)
    async with get_session() as s:
        return await s.scalar(stmt)


async def list_active(now: datetime) -> list[FileShare]:
    stmt = select(FileShare).where(FileShare.expire_time > now).order_by(FileShare.create_time.desc())
    async with get_session() as s:
        return list(await s.scalars(stmt))


async def consume(key: str, now: datetime) -> FileShare | None:
    stmt = (
        update(FileShare)
        .where(FileShare.key == key, FileShare.expire_time > now)
        .where(FileShare.downloads.is_(None) | (FileShare.downloads > 0))
        .values(downloads=FileShare.downloads - 1)
        .returning(FileShare)
    )
    async with get_session() as s:
        return (await s.execute(stmt)).scalars().first()


async def delete_expired(now: datetime):
    stmt = delete(FileShare).where(FileShare.expire_time <= now)
    async with get_session() as s:
        await s.execute(stmt)


async def remove(key: str):
    stmt = delete(FileShare).where(FileShare.key == key)
    async with get_session() as s:
        await s.execute(stmt)
