import json
import os
import time
import uuid
import boto3
from decimal import Decimal
from botocore.config import Config

# Local AWS connection settings
ENDPOINT = os.getenv("FLOCI_ENDPOINT", "http://localhost:4566")
REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-1")


# Create a low-level Boto3 client
def client(service):
    return boto3.client(
        service,
        endpoint_url=ENDPOINT,
        region_name=REGION,
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID", "test"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY", "test"),
    )


# Create a high-level Boto3 resource
def resource(service):
    return boto3.resource(
        service,
        endpoint_url=ENDPOINT,
        region_name=REGION,
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID", "test"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY", "test"),
    )


# Generate a standard API response
def response(status, body):
    return {
        "statusCode": status,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "GET,POST,DELETE,OPTIONS",
        },
        "body": json.dumps(body, default=decimal_default),
    }


# Convert DynamoDB Decimal values into JSON-compatible numbers
def decimal_default(value):
    if isinstance(value, Decimal):
        return float(value)
    raise TypeError(f"Cannot serialize {type(value)}")


# Extract the request body
def body_of(event):
    raw = event.get("body")

    if not raw:
        return {}

    if isinstance(raw, dict):
        return raw

    return json.loads(raw)


# Extract URL path parameters
def path_params(event):
    return event.get("pathParameters") or {}


# Generate a Unix timestamp
def now():
    return int(time.time())


# Generate a unique identifier
def new_id():
    return str(uuid.uuid4())


# Media configuration
MEDIA_BUCKET = "microblog-media"

MEDIA_PUBLIC_ENDPOINT = os.getenv("MEDIA_PUBLIC_ENDPOINT", "http://localhost:4566")


# Generate a temporary URL to view an image
def media_view_url(media_key):

    s3 = boto3.client(
        "s3",
        endpoint_url=MEDIA_PUBLIC_ENDPOINT,
        region_name=REGION,
        aws_access_key_id="test",
        aws_secret_access_key="test",
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )

    return s3.generate_presigned_url(
        "get_object", Params={"Bucket": MEDIA_BUCKET, "Key": media_key}, ExpiresIn=3600
    )


# Attach a temporary viewing URL to a post response
def attach_media_url(post):

    if post.get("media_key"):
        post["media_url"] = media_view_url(post["media_key"])

    return post
