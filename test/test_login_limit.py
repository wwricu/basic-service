import asyncio

import pyotp
import pytest
from fastapi import HTTPException, status
from starlette.requests import Request
from starlette.responses import Response

from wwricu.component.cache import sys_cache
from wwricu.domain.common import LoginRO
from wwricu.domain.constant import CommonConst
from wwricu.domain.enum import ConfigKeyEnum, LoginStatusEnum
from wwricu.service import security

USERNAME = 'login_limit_user'
PASSWORD = 'Correct#Password123'
SECRET = pyotp.random_base32()


def make_request(cookies: dict[str, str] | None = None) -> Request:
    cookie_header = '; '.join(f'{k}={v}' for k, v in (cookies or {}).items())
    scope = {
        'type': 'http',
        'method': 'POST',
        'path': '/admin/login',
        'headers': [(b'cookie', cookie_header.encode())] if cookie_header else [],
    }
    return Request(scope)


async def login(password: str = PASSWORD, *, totp: str | None = None, cookies: dict[str, str] | None = None, username: str = USERNAME) -> LoginStatusEnum:
    return await security.authenticate(LoginRO(username=username, password=password, totp=totp), make_request(cookies), Response())


async def new_challenge() -> str:
    response = Response()
    assert await security.authenticate(LoginRO(username=USERNAME, password=PASSWORD), make_request(), response) == LoginStatusEnum.NEED_TOTP
    return response.headers.getlist('set-cookie')[0].split(';')[0].split('=', 1)[1]


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    configs = {
        ConfigKeyEnum.USERNAME: USERNAME,
        ConfigKeyEnum.PASSWORD: 'hash',
        ConfigKeyEnum.TOTP_SECRET: SECRET,
        ConfigKeyEnum.TOTP_ENFORCE: 'enabled',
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
async def test_totp_failures_lock():
    cookies = {CommonConst.SESSION_ID_2FA: await new_challenge()}
    for _ in range(5):
        with pytest.raises(HTTPException) as exc:
            await login(totp='000000', cookies=cookies)
        assert exc.value.status_code == status.HTTP_401_UNAUTHORIZED

    # 次数用尽后，即使 TOTP 正确也返回 429
    with pytest.raises(HTTPException) as exc:
        await login(totp=pyotp.TOTP(SECRET).now(), cookies=cookies)
    assert exc.value.status_code == status.HTTP_429_TOO_MANY_REQUESTS


@pytest.mark.asyncio
async def test_totp_success_resets_counter():
    cookies = {CommonConst.SESSION_ID_2FA: await new_challenge()}
    for _ in range(4):
        with pytest.raises(HTTPException):
            await login(totp='000000', cookies=cookies)

    assert await login(totp=pyotp.TOTP(SECRET).now(), cookies=cookies) == LoginStatusEnum.OK

    # 成功登录清零计数，新挑战又能继续尝试
    cookies = {CommonConst.SESSION_ID_2FA: await new_challenge()}
    with pytest.raises(HTTPException) as exc:
        await login(totp='000000', cookies=cookies)
    assert exc.value.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.asyncio
async def test_password_failures_are_not_counted(setup):
    setup[ConfigKeyEnum.TOTP_ENFORCE] = None
    for _ in range(10):
        with pytest.raises(HTTPException) as exc:
            await login(password='Wrong#Password123')
        assert exc.value.status_code == status.HTTP_401_UNAUTHORIZED

    assert await login() == LoginStatusEnum.OK


@pytest.mark.asyncio
async def test_challenge_is_bound_to_the_session_not_the_username():
    # 挑战存在即说明密码那一步已通过，请求体里的用户名不再参与判断
    cookies = {CommonConst.SESSION_ID_2FA: await new_challenge()}
    assert await login(totp=pyotp.TOTP(SECRET).now(), cookies=cookies, username='forged_user') == LoginStatusEnum.OK
