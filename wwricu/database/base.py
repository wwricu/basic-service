from collections.abc import Sequence

from sqlalchemy import delete, select, update

from wwricu.component.database import db
from wwricu.domain.entity import Base


async def find_by_id[T: Base](table: type[T], primary_id: int | None, deleted: bool = False) -> T | None:
    if primary_id is None:
        return None
    stmt = select(table).where(table.id == primary_id).where(table.deleted == deleted)
    async with db.get_session() as s:
        return await s.scalar(stmt)


async def insert[T: Base](entity: T) -> T:
    async with db.get_session() as s:
        s.add(entity)
        await s.flush()
        await s.refresh(entity)
    return entity


async def insert_all[T: Base](entities: Sequence[T]) -> list[T]:
    async with db.get_session() as s:
        s.add_all(entities)
        await s.flush()
        for entity in entities:
            await s.refresh(entity)
    return list(entities)


async def hard_delete[T: Base](table: type[T], primary_id: int):
    stmt = delete(table).where(table.id == primary_id)
    async with db.get_session() as s:
        await s.execute(stmt)


async def recover[T: Base](table: type[T], primary_id: int):
    stmt = update(table).where(table.id == primary_id).values(deleted=False)
    async with db.get_session() as s:
        await s.execute(stmt)
