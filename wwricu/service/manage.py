import re
import time
from collections.abc import Awaitable, Callable

import pyotp
from fastapi import HTTPException
from fastapi import status as http_status

from wwricu.component.cache import session_cache
from wwricu.database import post_db, res_db, tag_db
from wwricu.domain.common import TrashBinVO
from wwricu.domain.constant import CommonConst, HttpErrorDetail
from wwricu.domain.enum import (
    ConfigKeyEnum,
    EntityTypeEnum,
    ManageCommandEnum,
    TagTypeEnum,
)
from wwricu.domain.post import PostQueryDTO
from wwricu.domain.tag import TagQueryDTO
from wwricu.service.common import (
    backup_database,
    delete_config,
    get_config,
    hash_password,
    restart_service,
    restore_database,
    set_config,
)
from wwricu.service.post import image_url


async def list_trash() -> list[TrashBinVO]:
    deleted_post = [TrashBinVO(
        id=post.id,
        name=post.title,
        info=post.preview,
        type=EntityTypeEnum.BLOG_POST,
        delete_time=post.update_time
    ) for post in await post_db.find_by_criteria(PostQueryDTO(deleted=True))]

    deleted_tag = [TrashBinVO(
        id=tag.id,
        name=tag.name,
        type=EntityTypeEnum.POST_TAG if tag.type == TagTypeEnum.POST_TAG else EntityTypeEnum.POST_CAT,
        delete_time=tag.update_time
    ) for tag in await tag_db.find_by_criteria(TagQueryDTO(deleted=True))]

    deleted_res = [TrashBinVO(
        id=res.id,
        name=res.name,
        info=image_url(res.key),
        type=EntityTypeEnum.POST_IMAGE,
        delete_time=res.update_time
    ) for res in await res_db.find_deleted()]

    result = deleted_post + deleted_tag + deleted_res
    result.sort(key=lambda item: item.delete_time, reverse=True)
    return result


async def set_username(value: str) -> None:
    if not re.fullmatch(CommonConst.USERNAME_PATTERN, value):
        raise HTTPException(status_code=http_status.HTTP_422_UNPROCESSABLE_CONTENT, detail=HttpErrorDetail.INVALID_INPUT)
    await set_config(ConfigKeyEnum.USERNAME, value)


async def set_password(value: str) -> None:
    if not re.fullmatch(CommonConst.PASSWORD_PATTERN, value):
        raise HTTPException(status_code=http_status.HTTP_422_UNPROCESSABLE_CONTENT, detail=HttpErrorDetail.INVALID_INPUT)
    await set_config(ConfigKeyEnum.PASSWORD, await hash_password(value))


async def enroll_totp(_: str) -> str:
    secret = pyotp.random_base32()
    await set_config(ConfigKeyEnum.TOTP_SECRET, secret)
    return secret


async def confirm_totp(value: str) -> None:
    if (secret := await get_config(ConfigKeyEnum.TOTP_SECRET)) is None:
        raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST)
    if not pyotp.TOTP(secret).verify(value, valid_window=1):
        raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail=HttpErrorDetail.WRONG_TOTP)
    await set_config(ConfigKeyEnum.TOTP_ENFORCE, str(int(time.time())))


async def rebuild_search_index():
    for post in await post_db.find_by_criteria(PostQueryDTO(deleted=None, defer=False)):
        await post_db.sync_search_index(post)


async def write(cmd: ManageCommandEnum, value: str):
    return await write_commands[cmd](value)


async def read(key: ConfigKeyEnum) -> str | None:
    if key not in readable_config:
        raise HTTPException(status_code=http_status.HTTP_403_FORBIDDEN)
    return await get_config(key)


write_commands: dict[ManageCommandEnum, Callable[[str], Awaitable[str | None]]] = {
    ManageCommandEnum.SET_ABOUT: lambda value: set_config(ConfigKeyEnum.ABOUT_CONTENT, value),
    ManageCommandEnum.SET_SITE_TITLE: lambda value: set_config(ConfigKeyEnum.SITE_TITLE, value),
    ManageCommandEnum.SET_SITE_TAGLINE: lambda value: set_config(ConfigKeyEnum.SITE_TAGLINE, value),
    ManageCommandEnum.SET_USERNAME: set_username,
    ManageCommandEnum.SET_PASSWORD: set_password,
    ManageCommandEnum.RESET_LOGIN: lambda value: delete_config([ConfigKeyEnum.USERNAME, ConfigKeyEnum.PASSWORD]),
    ManageCommandEnum.LOGOUT: lambda value: session_cache.delete(value),
    ManageCommandEnum.ENROLL_TOTP: enroll_totp,
    ManageCommandEnum.CONFIRM_TOTP: confirm_totp,
    ManageCommandEnum.DISABLE_TOTP: lambda value: delete_config([ConfigKeyEnum.TOTP_ENFORCE, ConfigKeyEnum.TOTP_SECRET]),
    ManageCommandEnum.REBUILD_SEARCH_INDEX: lambda value: rebuild_search_index(),
    ManageCommandEnum.BACKUP: lambda value: backup_database(),
    ManageCommandEnum.RESTORE: lambda value: restore_database(),
    ManageCommandEnum.RESTART: lambda value: restart_service()
}


readable_config: set[ConfigKeyEnum] = {
    ConfigKeyEnum.ABOUT_CONTENT,
    ConfigKeyEnum.SITE_TITLE,
    ConfigKeyEnum.SITE_TAGLINE,
    ConfigKeyEnum.USERNAME,
    ConfigKeyEnum.TOTP_ENFORCE
}
