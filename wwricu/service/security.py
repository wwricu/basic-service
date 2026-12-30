import asyncio
import base64
import hashlib
import hmac
import uuid
from datetime import datetime
from weakref import WeakValueDictionary

import pyotp
from fastapi import HTTPException, Request, Response, status
from loguru import logger as log

from wwricu.component.cache import session_cache, sys_cache
from wwricu.config import app_config, env
from wwricu.domain.common import LoginRO, SessionVO
from wwricu.domain.constant import CacheKey, CommonConst, HttpErrorDetail, TimeConst
from wwricu.domain.enum import ConfigKeyEnum, LoginStatusEnum
from wwricu.service.common import get_config, verify_password


login_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()


def login_failure_limit(func):
    async def wrapper(login_request, request, response):
        async with login_locks.setdefault(login_request.username, asyncio.Lock()):
            if (await sys_cache.get(CacheKey.LOGIN_FAIL) or 0) >= app_config.security.login_max_failures:
                raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, HttpErrorDetail.TOO_MANY_ATTEMPTS)
            if (result := await func(login_request, request, response)) == LoginStatusEnum.OK:
                await sys_cache.delete(CacheKey.LOGIN_FAIL)
            return result
    return wrapper


@login_failure_limit
async def authenticate(login_request: LoginRO, request: Request, response: Response) -> LoginStatusEnum:
    session_id = uuid.uuid4().hex
    session_2fa_id = request.cookies.get(CommonConst.SESSION_ID_2FA)
    session_2fa_key = CacheKey.NEED_2FA.format(session_2fa_id)

    secret = await get_config(ConfigKeyEnum.TOTP_SECRET)
    enforce = await get_config(ConfigKeyEnum.TOTP_ENFORCE)

    if session_2fa_id and (enforce is None or not login_request.totp):
        await sys_cache.delete(session_2fa_key)
        response.delete_cookie(CommonConst.SESSION_ID_2FA)
    elif session_2fa_id and enforce is not None and secret and login_request.totp and await sys_cache.get(session_2fa_key) == login_request.username:
        if not pyotp.TOTP(secret).verify(login_request.totp, valid_window=1):
            log.warning(f'{login_request.username} wrong totp')
            await sys_cache.set(CacheKey.LOGIN_FAIL, (await sys_cache.get(CacheKey.LOGIN_FAIL) or 0) + 1, second=app_config.security.login_lock_seconds)
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=HttpErrorDetail.WRONG_TOTP)
        await sys_cache.delete(session_2fa_key)
        response.delete_cookie(CommonConst.SESSION_ID_2FA)
        await login(session_id, response, login_request.trust)
        return LoginStatusEnum.OK

    username = await get_config(ConfigKeyEnum.USERNAME) or app_config.security.username
    password = await get_config(ConfigKeyEnum.PASSWORD) or app_config.security.password
    if not await verify_password(login_request.password, password) or login_request.username != username:
        log.warning(f'{login_request.username} login failure')
        if login_request.username == username:
            await sys_cache.set(CacheKey.LOGIN_FAIL, (await sys_cache.get(CacheKey.LOGIN_FAIL) or 0) + 1, second=app_config.security.login_lock_seconds)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=HttpErrorDetail.WRONG_PASSWORD)

    if enforce is not None:
        await sys_cache.set(CacheKey.NEED_2FA.format(session_id), username, TimeConst.TOTP_EXPIRATION)
        response.set_cookie(CommonConst.SESSION_ID_2FA, session_id, max_age=TimeConst.TOTP_EXPIRATION, secure=True, httponly=True, samesite='strict')
        return LoginStatusEnum.NEED_TOTP

    await login(session_id, response, login_request.trust)
    return LoginStatusEnum.OK


async def require_admin(request: Request, response: Response):
    if not await is_admin(request, response):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)


async def is_admin(request: Request, response: Response) -> bool:
    session_id = request.cookies.get(CommonConst.SESSION_ID)
    cookie_sign = request.cookies.get(CommonConst.COOKIE_SIGN)
    if session_id is None or cookie_sign is None:
        return False

    session: SessionVO | None = await session_cache.get(session_id)
    if session is None or not hmac.compare_digest(hmac_sign(session_id), cookie_sign):
        log.warning(f'Unauthorized access to {request.url.path}')
        return False

    now = datetime.now()
    session.last_active = now
    session.ua = request.headers.get('user-agent', '')
    # only trusted devices slide: an untrusted cookie keeps counting down to force re-login
    if session.trust and session.issue_time + TimeConst.ONE_DAY_SECONDS < now.timestamp():
        session.issue_time = int(now.timestamp())
        await login(session_id, response, session.trust)
    return True


def hmac_sign(plain: str) -> str:
    return hmac.new(base64.b64decode(app_config.security.secret_key), plain.encode(), hashlib.sha256).hexdigest()


async def login(session_id: str, response: Response, trust: bool = False):
    # reuse the stored record so fields the caller just refreshed survive renewal
    session: SessionVO = await session_cache.get(session_id) or SessionVO(id=session_id)
    session.trust = trust
    max_age = TimeConst.ONE_YEAR_SECONDS if session.trust else 7 * TimeConst.ONE_DAY_SECONDS
    await session_cache.set(session_id, session, max_age)
    login_sessions = await session_cache.get(CacheKey.SESSION_IDS) or []
    if session_id not in login_sessions:
        login_sessions = [sid for sid in login_sessions if await session_cache.get(sid) is not None]
        login_sessions.append(session_id)
        await session_cache.set(CacheKey.SESSION_IDS, login_sessions, None)
    response.set_cookie(CommonConst.SESSION_ID, session_id, max_age, domain=env.BASE_DOMAIN, secure=True, httponly=True, samesite='strict')
    response.set_cookie(CommonConst.COOKIE_SIGN, hmac_sign(session_id), max_age, domain=env.BASE_DOMAIN, secure=True, httponly=True, samesite='strict')


async def logout(request: Request, response: Response):
    if (session_id := request.cookies.get(CommonConst.SESSION_ID)) is None:
        return
    response.delete_cookie(CommonConst.SESSION_ID, domain=env.BASE_DOMAIN)
    response.delete_cookie(CommonConst.COOKIE_SIGN, domain=env.BASE_DOMAIN)
    await session_cache.delete(session_id)


async def list_sessions() -> list[SessionVO]:
    return [
        session
        for sid in await session_cache.get(CacheKey.SESSION_IDS) or []
        if (session := await session_cache.get(sid)) is not None
    ]
