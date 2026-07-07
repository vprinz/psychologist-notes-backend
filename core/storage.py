"""Presigned multipart upload: клиент грузит аудио напрямую в Object Storage,
backend только выдаёт scoped URL и финализирует (Architecture §2)."""

import boto3
from botocore.config import Config
from django.conf import settings


def _client(endpoint_url):
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        region_name=settings.S3_REGION,
        config=Config(signature_version="s3v4"),
    )


def create_multipart_upload(object_key: str) -> str:
    response = _client(settings.S3_ENDPOINT_URL).create_multipart_upload(
        Bucket=settings.S3_BUCKET, Key=object_key, ContentType="audio/webm"
    )
    return response["UploadId"]


def presign_upload_part(object_key: str, upload_id: str, part_number: int) -> str:
    # Подпись делается публичным эндпоинтом: URL пойдёт в браузер
    return _client(settings.S3_PUBLIC_ENDPOINT_URL).generate_presigned_url(
        "upload_part",
        Params={
            "Bucket": settings.S3_BUCKET,
            "Key": object_key,
            "UploadId": upload_id,
            "PartNumber": part_number,
        },
        ExpiresIn=settings.S3_PRESIGN_EXPIRY_SECONDS,
    )


def list_parts(object_key: str, upload_id: str) -> list[dict]:
    client = _client(settings.S3_ENDPOINT_URL)
    parts = []
    kwargs = {}
    while True:
        response = client.list_parts(
            Bucket=settings.S3_BUCKET, Key=object_key, UploadId=upload_id, **kwargs
        )
        parts += [
            {"PartNumber": p["PartNumber"], "ETag": p["ETag"]}
            for p in response.get("Parts", [])
        ]
        if not response.get("IsTruncated"):
            return parts
        kwargs["PartNumberMarker"] = response["NextPartNumberMarker"]


def complete_multipart_upload(object_key: str, upload_id: str, parts: list[dict]):
    _client(settings.S3_ENDPOINT_URL).complete_multipart_upload(
        Bucket=settings.S3_BUCKET,
        Key=object_key,
        UploadId=upload_id,
        MultipartUpload={"Parts": parts},
    )


def download_to_file(object_key: str, path: str):
    _client(settings.S3_ENDPOINT_URL).download_file(
        settings.S3_BUCKET, object_key, path
    )


def upload_file(path: str, object_key: str, content_type: str):
    _client(settings.S3_ENDPOINT_URL).upload_file(
        path,
        settings.S3_BUCKET,
        object_key,
        ExtraArgs={"ContentType": content_type},
    )


def presign_download(object_key: str) -> str:
    # Публичный эндпоинт: по этому URL аудио читает SpeechKit
    return _client(settings.S3_PUBLIC_ENDPOINT_URL).generate_presigned_url(
        "get_object",
        Params={"Bucket": settings.S3_BUCKET, "Key": object_key},
        ExpiresIn=settings.S3_PRESIGN_EXPIRY_SECONDS,
    )


def delete_object(object_key: str):
    _client(settings.S3_ENDPOINT_URL).delete_object(
        Bucket=settings.S3_BUCKET, Key=object_key
    )


def abort_multipart_upload(object_key: str, upload_id: str):
    _client(settings.S3_ENDPOINT_URL).abort_multipart_upload(
        Bucket=settings.S3_BUCKET, Key=object_key, UploadId=upload_id
    )


def put_bucket_cors(origins: list[str]):
    """CORS для браузерного presigned-upload с фронта. Yandex Object Storage
    не даёт это в консоли — ставим через S3 API (см. set_bucket_cors)."""
    _client(settings.S3_ENDPOINT_URL).put_bucket_cors(
        Bucket=settings.S3_BUCKET,
        CORSConfiguration={
            "CORSRules": [
                {
                    "AllowedMethods": ["GET", "PUT"],
                    "AllowedOrigins": list(origins),
                    "AllowedHeaders": ["*"],
                    "ExposeHeaders": ["ETag"],
                    "MaxAgeSeconds": 3600,
                }
            ]
        },
    )
