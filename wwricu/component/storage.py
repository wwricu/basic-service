import asyncio
from datetime import datetime
from urllib.parse import quote

import boto3
from mypy_boto3_s3 import S3Client
from mypy_boto3_s3.type_defs import CopySourceTypeDef, GetObjectRequestTypeDef, PutObjectRequestTypeDef

from wwricu.config import StorageConfig, app_config, env
from wwricu.domain.third import AWSS3Response, CloudflareConst


class R2Storage:
    bucket: str
    s3_client: S3Client

    def __init__(self, config: StorageConfig):
        self.bucket = config.bucket
        self.s3_client = boto3.client(
            CloudflareConst.R2,
            endpoint_url=(CloudflareConst.R2_ENDPOINT.format(account_id=env.CF_ACCOUNT_ID)),
            region_name=CloudflareConst.R2_REGION,
            aws_access_key_id=config.access_key_id or None,
            aws_secret_access_key=config.secret_access_key or None,
        )

    async def get(self, key: str) -> bytes:
        def fetch() -> bytes:
            response = self.s3_client.get_object(Bucket=self.bucket, Key=key)
            s3_resp = AWSS3Response.model_validate(response)
            with s3_resp.Body:
                return s3_resp.Body.read()

        return await asyncio.to_thread(fetch)

    async def put(self, key: str, data: bytes):
        def upload():
            self.s3_client.put_object(Bucket=self.bucket, Key=key, Body=data)

        await asyncio.to_thread(upload)

    async def list_objects(self, prefix: str) -> list[tuple[str, datetime]]:
        def fetch() -> list[tuple[str, datetime]]:
            paginator = self.s3_client.get_paginator('list_objects_v2')
            return [
                (obj['Key'], obj['LastModified'])
                for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix)
                for obj in page.get('Contents', [])
            ]

        return await asyncio.to_thread(fetch)

    async def delete(self, key: str):
        def remove():
            try:
                self.s3_client.copy_object(
                    Bucket=self.bucket,
                    CopySource=CopySourceTypeDef(Bucket=self.bucket, Key=key),
                    Key=f'trash/{key}'
                )
            except self.s3_client.exceptions.NoSuchKey:
                return
            self.s3_client.delete_object(Bucket=self.bucket, Key=key)

        await asyncio.to_thread(remove)

    async def hard_delete(self, key: str):
        def remove():
            self.s3_client.delete_object(Bucket=self.bucket, Key=key)

        await asyncio.to_thread(remove)

    def generate_get_url(self, key: str, expires: int, filename: str | None = None) -> str:
        return self.s3_client.generate_presigned_url(
            CloudflareConst.GET_OBJECT,
            Params=GetObjectRequestTypeDef(
                Bucket=self.bucket,
                Key=key,
                ResponseContentDisposition=f"attachment;filename*=UTF-8''{quote(filename, safe='')}" if filename else ''
            ),
            ExpiresIn=expires
        )

    def generate_put_url(self, key: str, content_type: str, content_length: int, expires: int) -> str:
        return self.s3_client.generate_presigned_url(
            CloudflareConst.PUT_OBJECT,
            Params=PutObjectRequestTypeDef(
                Bucket=self.bucket,
                Key=key,
                ContentType=content_type,
                ContentLength=content_length
            ),
            ExpiresIn=expires
        )


storage = R2Storage(app_config.storage)
