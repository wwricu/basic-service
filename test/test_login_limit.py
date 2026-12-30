import asyncio

import pyotp
import pytest
from fastapi import HTTPException, status
from starlette.requests import Request
from starlette.responses import Response

from wwricu.component.cache import sys_cache
from wwricu.config import app_config
from wwricu.domain.common import LoginRO
from wwricu.domain.constant import CommonConst
from wwricu.domain.enum import ConfigKeyEnum, LoginStatusEnum
from wwricu.service import security

USERNAME = 'login_limit_user'
PASSWORD = 'Correct#Password123'
SECRET = pyotp.random_base32()


def _request(cookies: dict[str, str] | None = None) -> Request:
    cookie_header = '; '.join(f'{k}={v}' for k, v in (cookies or {}).items())
    scope = {
        'type': 'http',
        'method': 'POST',
        'path': '/admin/login',
        'headers': [(b'cookie', cookie_header.encode())] if cookie_header else [],
    }
    return Request(scope)


async def _login(password: str = PASSWORD, *, totp: str | None = None, cookies: dict[str, str] | None = None) -> LoginStatusEnum:
    return await security.authenticate(
        LoginRO(username=USERNAME, password=password, totp=totp),
        _request(cookies),
        Response(),
    )


async def _login_as(username: str, password: str = PASSWORD, *, totp: str | None = None, cookies: dict[str, str] | None = None) -> LoginStatusEnum:
    return await security.authenticate(
        LoginRO(username=username, password=password, totp=totp),
        _request(cookies),
        Response(),
    )


async def _new_challenge() -> str:
    response = Response()
    assert await security.authenticate(LoginRO(username=USERNAME, password=PASSWORD), _request(), response) == LoginStatusEnum.NEED_TOTP
    return response.headers.getlist('set-cookie')[0].split(';')[0].split('=', 1)[1]


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    configs = {
        ConfigKeyEnum.USERNAME: USERNAME,
        ConfigKeyEnum.PASSWORD: 'hash',
        ConfigKeyEnum.TOTP_SECRET: SECRET,
        ConfigKeyEnum.TOTP_ENFORCE: None,
    }

    async def get_config(key):
        return configs.get(key)

    async def verify_password(plain, credential):
        return plain == PASSWORD

    monkeypatch.setattr(security, 'get_config', get_config)
    monkeypatch.setattr(security, 'verify_password', verify_password)
    asyncio.run(sys_cache.delete_all())
    yield configs
    asyncio.run(sys_cache.delete_all())


@pytest.mark.asyncio
async def test_password_failures_lock_account():
    for _ in range(app_config.security.login_max_failures):
        with pytest.raises(HTTPException) as exc:
            await _login(password='Wrong#Password123')
        assert exc.value.status_code == status.HTTP_401_UNAUTHORIZED

    with pytest.raises(HTTPException) as exc:
        await _login()  # even the correct password is blocked while locked
    assert exc.value.status_code == status.HTTP_429_TOO_MANY_REQUESTS


@pytest.mark.asyncio
async def test_success_resets_failure_count():
    with pytest.raises(HTTPException) as exc:
        await _login(password='Wrong#Password123')
    assert exc.value.status_code == status.HTTP_401_UNAUTHORIZED
    assert await _login() == LoginStatusEnum.OK
    assert await _login() == LoginStatusEnum.OK


@pytest.mark.asyncio
async def test_totp_and_password_share_limit(setup):
    setup[ConfigKeyEnum.TOTP_ENFORCE] = 'enabled'
    session_2fa_id = await _new_challenge()
    cookies = {CommonConst.SESSION_ID_2FA: session_2fa_id}

    for _ in range(app_config.security.login_max_failures):
        with pytest.raises(HTTPException) as exc:
            await _login(totp='000000', cookies=cookies)
        assert exc.value.status_code == status.HTTP_401_UNAUTHORIZED

    # Once the shared quota is exhausted, neither a new challenge nor a valid TOTP works
    with pytest.raises(HTTPException) as exc:
        await _new_challenge()
    assert exc.value.status_code == status.HTTP_429_TOO_MANY_REQUESTS
    with pytest.raises(HTTPException) as exc:
        await _login(totp=pyotp.TOTP(SECRET).now(), cookies=cookies)
    assert exc.value.status_code == status.HTTP_429_TOO_MANY_REQUESTS

    await sys_cache.delete_all()
    session_2fa_id = await _new_challenge()
    assert await _login(totp=pyotp.TOTP(SECRET).now(), cookies={CommonConst.SESSION_ID_2FA: session_2fa_id}) == LoginStatusEnum.OK


@pytest.mark.asyncio
async def test_wrong_usernames_do_not_lock_account():
    for i in range(app_config.security.login_max_failures):
        with pytest.raises(HTTPException) as exc:
            await _login_as(f'fake_user_{i}', password='Wrong#Password123')
        assert exc.value.status_code == status.HTTP_401_UNAUTHORIZED

    assert await _login() == LoginStatusEnum.OK


@pytest.mark.asyncio
async def test_totp_challenge_cannot_be_used_with_forged_username(setup):
    setup[ConfigKeyEnum.TOTP_ENFORCE] = 'enabled'
    cookies = {CommonConst.SESSION_ID_2FA: await _new_challenge()}
    with pytest.raises(HTTPException) as exc:
        await _login_as('forged_user', totp=pyotp.TOTP(SECRET).now(), cookies=cookies)
    assert exc.value.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.asyncio
async def test_limits_and_window_come_from_config(monkeypatch):
    monkeypatch.setattr(app_config.security, 'login_max_failures', 2)
    monkeypatch.setattr(app_config.security, 'login_lock_seconds', 60)
    for _ in range(2):
        with pytest.raises(HTTPException) as exc:
            await _login(password='Wrong#Password123')
        assert exc.value.status_code == status.HTTP_401_UNAUTHORIZED

    with pytest.raises(HTTPException) as exc:
        await _login()
    assert exc.value.status_code == status.HTTP_429_TOO_MANY_REQUESTS
