import asyncio
from urllib.parse import quote

import boto3
from mypy_boto3_s3 import S3Client
from mypy_boto3_s3.type_defs import (
    CompletedMultipartUploadTypeDef,
    CompletedPartTypeDef,
    CompleteMultipartUploadRequestTypeDef,
    CopySourceTypeDef,
    CreateMultipartUploadRequestTypeDef,
    GetObjectRequestTypeDef,
    PutObjectRequestTypeDef,
    UploadPartRequestTypeDef,
)

from wwricu.config import StorageConfig, app_config, env
from wwricu.domain.constant import ObjectPrefix
from wwricu.domain.third import (
    AWSS3CompleteMultipartUploadResponse,
    AWSS3CreateMultipartUploadResponse,
    AWSS3ListResponse,
    AWSS3Object,
    AWSS3Response,
    CloudflareConst,
)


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
        await asyncio.to_thread(self.s3_client.put_object, Bucket=self.bucket, Key=key, Body=data)

    async def all(self, prefix: str) -> list[AWSS3Object]:
        def fetch() -> list[AWSS3Object]:
            paginator = self.s3_client.get_paginator(CloudflareConst.LIST_OBJECTS_V2)
            pages = paginator.paginate(Bucket=self.bucket, Prefix=prefix)
            return [obj for page in pages for obj in AWSS3ListResponse.model_validate(page).Contents]

        return await asyncio.to_thread(fetch)

    async def delete(self, key: str):
        def remove():
            try:
                self.s3_client.copy_object(
                    Bucket=self.bucket,
                    CopySource=CopySourceTypeDef(Bucket=self.bucket, Key=key),
                    Key=f'{ObjectPrefix.TRASH}/{key}'
                )
            except self.s3_client.exceptions.NoSuchKey:
                return
            self.s3_client.delete_object(Bucket=self.bucket, Key=key)

        await asyncio.to_thread(remove)

    async def hard_delete(self, key: str):
        await asyncio.to_thread(self.s3_client.delete_object, Bucket=self.bucket, Key=key)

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

    def generate_put_url(self, key: str, content_length: int, expires: int) -> str:
        return self.s3_client.generate_presigned_url(
            CloudflareConst.PUT_OBJECT,
            Params=PutObjectRequestTypeDef(
                Bucket=self.bucket,
                Key=key,
                ContentLength=content_length
            ),
            ExpiresIn=expires
        )

    async def create_multipart_upload(self, key: str) -> AWSS3CreateMultipartUploadResponse:
        request = CreateMultipartUploadRequestTypeDef(Bucket=self.bucket, Key=key)
        response = await asyncio.to_thread(self.s3_client.create_multipart_upload, **request)
        return AWSS3CreateMultipartUploadResponse.model_validate(response)

    def generate_part_url(self, key: str, upload_id: str, part_number: int, content_length: int, expires: int) -> str:
        return self.s3_client.generate_presigned_url(
            CloudflareConst.UPLOAD_PART,
            Params=UploadPartRequestTypeDef(
                Bucket=self.bucket,
                Key=key,
                UploadId=upload_id,
                PartNumber=part_number,
                ContentLength=content_length
            ),
            ExpiresIn=expires
        )

    async def complete_multipart_upload(self, key: str, upload_id: str, etags: list[str]) -> AWSS3CompleteMultipartUploadResponse:
        request = CompleteMultipartUploadRequestTypeDef(
            Bucket=self.bucket,
            Key=key,
            UploadId=upload_id,
            MultipartUpload=CompletedMultipartUploadTypeDef(
                Parts=[CompletedPartTypeDef(PartNumber=i, ETag=etag) for i, etag in enumerate(etags, 1)]
            )
        )
        response = await asyncio.to_thread(self.s3_client.complete_multipart_upload, **request)
        return AWSS3CompleteMultipartUploadResponse.model_validate(response)


storage = R2Storage(app_config.storage)
