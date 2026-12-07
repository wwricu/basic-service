from datetime import datetime
from typing import Literal

from botocore.response import StreamingBody
from pydantic import ConfigDict, Field

from wwricu.domain.common import BaseModel


class CloudflareConst:
    R2: Literal['s3'] = 's3'
    R2_REGION: str = 'auto'
    R2_ENDPOINT: str = 'https://{account_id}.r2.cloudflarestorage.com'
    KV_ENDPOINT: str = 'https://api.cloudflare.com/client/v4/accounts/{account_id}/storage/kv/namespaces/ab3a78fdfc804cbc86e53af6cf96e5e4/values/{key}'
    GET_OBJECT: str = 'get_object'
    PUT_OBJECT: str = 'put_object'
    LIST_OBJECTS_V2: Literal['list_objects_v2'] = 'list_objects_v2'


class AWSResponseMetaData(BaseModel):
    RequestId: str = ''  # Cloudflare R2 omits RequestId in ResponseMetadata on some operations
    HTTPStatusCode: int
    HTTPHeaders: dict[str, str]
    HostId: str | None = None  # S3
    RetryAttempts: int | None = None # SSM


class AWSResponseBase(BaseModel):
    ResponseMetadata: AWSResponseMetaData


class AWSS3Response(AWSResponseBase):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    AcceptRanges: str
    LastModified: datetime
    Body: StreamingBody


class AWSS3Object(BaseModel):
    Key: str
    LastModified: datetime


class AWSS3ListResponse(AWSResponseBase):
    Contents: list[AWSS3Object] = Field(default_factory=list)
