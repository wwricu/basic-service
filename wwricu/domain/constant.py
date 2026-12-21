from enum import IntEnum, StrEnum


class HttpErrorDetail(StrEnum):
    WRONG_PASSWORD = 'Wrong Username or Password'
    WRONG_TOTP = 'Wrong TOTP'
    INVALID_INPUT = 'Invalid Input'
    NOT_FOUND = 'Not Found'
    ALREADY_EXISTS = 'Name already exists'
    TOO_MANY_ATTEMPTS = 'Too many attempts. Try again later.'


class CommonConst(StrEnum):
    SESSION_ID_2FA = '2fa_session_id'
    SESSION_ID = 'session_id'
    COOKIE_SIGN = 'sign'
    HTML_PARSER = 'html.parser'
    TOKEN_SEPARATOR = '\x01'
    IMAGE_API_PATH = '/image'
    USERNAME_PATTERN = r'^[a-zA-Z][a-zA-Z0-9_]{2,}$'
    PASSWORD_PATTERN = r'^[\x21-\x7e]{8,64}$'


class ObjectPrefix(StrEnum):
    POST = 'post'
    FILE = 'file'
    TRASH = 'trash'
    BACKUP = 'backup'


class CacheKey(StrEnum):
    POST_COUNT = 'post_count'
    CATEGORY_COUNT = 'category_count'
    TAG_COUNT = 'tag_count'
    CONFIG = 'config:{key}'
    POST = 'post:{id}'
    ALL_POSTS = 'all_posts:{page_index}:{page_size}:{category!r}:{tag_list}'
    ALL_TAGS = 'all_tags:{type}'
    SESSION_IDS = 'login_sessions'
    NEED_2FA = 'need_2fa:session_id:{}'
    LOGIN_FAIL = 'login_fail:{}'


class TimeConst(IntEnum):
    ONE_MIN_SECONDS = 60
    ONE_HOUR_SECONDS = 60 * ONE_MIN_SECONDS
    ONE_DAY_SECONDS = 24 * ONE_HOUR_SECONDS
    ONE_YEAR_SECONDS = 365 * ONE_DAY_SECONDS
    TOTP_EXPIRATION = 5 * ONE_MIN_SECONDS
    CACHE_EXPIRATION = 10 * ONE_MIN_SECONDS
