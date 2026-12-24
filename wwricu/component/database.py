import contextlib
import functools
import os
from asyncio import current_task
from collections.abc import AsyncGenerator, Callable

import aiosqlite
from loguru import logger as log
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_scoped_session,
    async_sessionmaker,
    create_async_engine,
)

from wwricu.config import DatabaseConfig, app_config, env


class DatabaseManager:
    engine: AsyncEngine
    scoped_session: async_scoped_session
    config: DatabaseConfig

    def __init__(self, config: DatabaseConfig):
        self.config = config

    async def init(self):
        if not os.path.exists(self.config.name):
            raise FileNotFoundError(f'Database file {self.config.name} not found')
        self.engine = create_async_engine(self.config.url, echo=env.is_dev, pool_size=1, max_overflow=0)
        session_maker = async_sessionmaker(bind=self.engine, expire_on_commit=False)
        self.scoped_session = async_scoped_session(session_maker, scopefunc=current_task)

    async def backup(self, path: str):
        if os.path.exists(path):
            raise FileExistsError(f'Backup file {path} already exists')
        if not os.path.exists(self.config.name):
            raise FileNotFoundError(f'Database file {self.config.name} not found')
        log.info(f'Backup database {self.config.name} begin')
        async with aiosqlite.connect(self.config.name) as source:
            await source.execute('VACUUM INTO ?', (path,))
        log.info(f'Backup database {self.config.name} success')

    async def close(self):
        await self.engine.dispose()

    @contextlib.asynccontextmanager
    async def get_session(self) -> AsyncGenerator[AsyncSession]:
        current_session: AsyncSession = self.scoped_session()
        if current_session.is_active and current_session.in_transaction():
            yield current_session
        else:
            try:
                async with self.scoped_session.begin():
                    yield self.scoped_session()
            finally:
                await self.scoped_session.remove()

    def transaction(self, func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            async with self.get_session():
                return await func(*args, **kwargs)
        return wrapper


db = DatabaseManager(app_config.database)
