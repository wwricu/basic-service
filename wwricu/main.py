from contextlib import asynccontextmanager
from datetime import UTC

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI
from loguru import logger as log

from wwricu.api import api_router
from wwricu.component import database as database_manager
from wwricu.component.cache import LocalCache
from wwricu.component.middleware import middlewares
from wwricu.config import env
from wwricu.database import tag_db
from wwricu.service import common_service, post_service, share_service


@asynccontextmanager
async def lifespan(context: FastAPI):
    scheduler = AsyncIOScheduler(timezone=UTC)

    try:
        await common_service.download_database()
        await database_manager.init()
        LocalCache.init()

        scheduler.add_job(tag_db.delete_unlink_relation, trigger=CronTrigger(day_of_week=0, hour=19))
        scheduler.add_job(common_service.backup_database, trigger=CronTrigger(day_of_week=0, hour=20))
        scheduler.add_job(share_service.delete_dead, trigger=CronTrigger(hour=21))
        scheduler.add_job(post_service.delete_orphan_images, trigger=CronTrigger(day=1, hour=22))
        scheduler.start()

        await post_service.refresh_counts()

        log.info(f'{context.title} {env.VERSION} startup')
        yield
    finally:
        scheduler.shutdown()
        await LocalCache.shutdown()
        await common_service.upload_database()
        await database_manager.close()
        log.info(f'{context.title} {env.VERSION} exit')
        await log.complete()


app = FastAPI(
    title=env.BASE_DOMAIN,
    lifespan=lifespan,
    middleware=middlewares,
    docs_url=None,
    redoc_url=None,
    debug=env.is_dev
)

app.include_router(api_router)
