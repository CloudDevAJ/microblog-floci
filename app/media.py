import os
import boto3

from botocore.config import Config
from common import response, body_of, new_id

BUCKET_NAME = "microblog-media"
MAX_FILE_SIZE = 5 * 1024 * 1024

# Browser-accessible endpoint for signing URLs
PUBLIC_ENDPOINT = os.getenv("MEDIA_PUBLIC_ENDPOINT", "http://localhost:4566")

# Create an S3 client for generating presigned URLs
s3 = boto3.client(
    "s3",
    endpoint_url=PUBLIC_ENDPOINT,
    region_name="us-east-1",
    aws_access_key_id="test",
    aws_secret_access_key="test",
    config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
)

# Supported image formats
ALLOWED_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
}


def lambda_handler(event, context):

    method = event.get("httpMethod", "POST")

    if method != "POST":
        return response(405, {"error": "Method not allowed"})

    data = body_of(event)

    content_type = data.get("content_type")
    file_size = data.get("file_size")

    # Validate image format
    if content_type not in ALLOWED_TYPES:
        return response(400, {"error": "Unsupported image format"})

    # Validate declared image size
    if type(file_size) is not int or file_size <= 0 or file_size > MAX_FILE_SIZE:
        return response(400, {"error": "Image must be between 1 byte and 5 MB"})

    # Generate a unique object key
    extension = ALLOWED_TYPES[content_type]

    object_key = f"uploads/{new_id()}.{extension}"

    # Generate a temporary upload URL
    upload_url = s3.generate_presigned_url(
        "put_object",
        Params={"Bucket": BUCKET_NAME, "Key": object_key, "ContentType": content_type},
        ExpiresIn=300,
    )

    return response(
        200, {"upload_url": upload_url, "media_key": object_key, "expires_in": 300}
    )
