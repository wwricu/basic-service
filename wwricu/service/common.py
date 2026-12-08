import asyncio
import base64
import functools
import os
import signal
import uuid
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import bcrypt
from anyio import open_file
from loguru import logger as log

from wwricu.component import database as database_manager
from wwricu.component.cache import sys_cache
from wwricu.component.storage import storage
from wwricu.config import app_config, env
from wwricu.database import conf_db
from wwricu.domain.common import SiteVO
from wwricu.domain.constant import ObjectPrefix
from wwricu.domain.enum import CacheKeyEnum, ConfigKeyEnum


async def set_config(key: ConfigKeyEnum, value: str):
    await conf_db.upsert(key, value)
    await sys_cache.delete(CacheKeyEnum.CONFIG.format(key=key))


async def delete_config(keys: list[ConfigKeyEnum]):
    await conf_db.remove(keys)
    for key in keys:
        await sys_cache.delete(CacheKeyEnum.CONFIG.format(key=key))


async def get_config(key: ConfigKeyEnum) -> str | None:
    if (value := await sys_cache.get(CacheKeyEnum.CONFIG.format(key=key))) is not None:
        return value
    if (value := await conf_db.get(key)) is not None:
        await sys_cache.set(CacheKeyEnum.CONFIG.format(key=key), value)
    return value


async def get_site() -> SiteVO:
    return SiteVO(
        title=await get_config(ConfigKeyEnum.SITE_TITLE) or '',
        tagline=await get_config(ConfigKeyEnum.SITE_TAGLINE) or '',
        content=await get_config(ConfigKeyEnum.ABOUT_CONTENT) or '',
        post_count=await sys_cache.get(CacheKeyEnum.POST_COUNT) or 0,
        category_count=await sys_cache.get(CacheKeyEnum.CATEGORY_COUNT) or 0,
        tag_count=await sys_cache.get(CacheKeyEnum.TAG_COUNT) or 0
    )


async def hash_password(plain: str) -> str:
    return base64.b64encode(await asyncio.to_thread(bcrypt.hashpw, plain.encode()[:72], bcrypt.gensalt())).decode()


async def verify_password(plain: str, credential: str) -> bool:
    return await asyncio.to_thread(bcrypt.checkpw, plain.encode()[:72], base64.b64decode(credential))


async def download_database(path: str = app_config.database.name):
    if Path(path).exists():
        return
    if not (data := await storage.get(app_config.database.name)):
        raise FileNotFoundError(f'Cloud database {app_config.database.name} not found')
    log.info(f'Download database as {path}')
    async with await open_file(path, mode='wb+') as f:
        await f.write(data)


def lock_database(func: Callable) -> Callable:
    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        async with database_lock:
            return await func(*args, **kwargs)
    return wrapper


async def backup_database():
    if env.is_dev:
        return
    now = datetime.now()
    await upload_database(key := f'{ObjectPrefix.BACKUP}/{now:%Y%m%d%H%M%S}.sqlite3')
    log.info(f'Backup database to {key} success')


@lock_database
async def upload_database(key: str = app_config.database.name):
    if env.is_dev:
        return
    await database_manager.backup(backup_path := uuid.uuid4().hex)
    try:
        async with await open_file(backup_path, mode='rb') as f:
            await storage.put(key, await f.read())
            log.info(f'Upload database to {key} success')
    finally:
        Path(backup_path).unlink(missing_ok=True)


@lock_database
async def restore_database():
    if env.is_dev:
        return
    file = Path(backup_path := uuid.uuid4().hex)
    try:
        await download_database(backup_path)
        await database_manager.close()
        file.replace(app_config.database.name)
    finally:
        file.unlink(missing_ok=True)
    log.info(f'Database restored from {app_config.database.name}, restarting')
    await restart_service()


async def restart_service():
    if env.is_dev:
        return
    log.info('Restart requested, shutting down gracefully')
    os.kill(os.getpid(), signal.SIGTERM)


database_lock = asyncio.Lock()
