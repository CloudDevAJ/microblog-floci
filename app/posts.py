import json
import os

from botocore.exceptions import ClientError

from common import (
    client,
    resource,
    response,
    body_of,
    path_params,
    now,
    new_id,
    attach_media_url,
    MEDIA_BUCKET,
)

# Connect to AWS services
ddb = resource("dynamodb")
POSTS = ddb.Table("MicroPosts")
USERS = ddb.Table("MicroUsers")

sqs = client("sqs")
s3 = client("s3")

QUEUE_URL = os.getenv("NOTIFICATION_QUEUE_URL")

MAX_FILE_SIZE = 5 * 1024 * 1024

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


# Validate the uploaded S3 object
def validate_media(media_key):

    if not isinstance(media_key, str):
        return "Invalid media key"

    if not media_key.startswith("uploads/"):
        return "Invalid media key"

    try:
        metadata = s3.head_object(Bucket=MEDIA_BUCKET, Key=media_key)

    except ClientError as error:

        code = error.response["Error"]["Code"]

        if code in ("404", "NoSuchKey", "NotFound"):
            return "Uploaded image not found"

        raise

    # Check actual stored object size
    if not 0 < metadata["ContentLength"] <= MAX_FILE_SIZE:
        return "Image exceeds the allowed size"

    # Check stored content-type metadata
    if metadata.get("ContentType") not in ALLOWED_TYPES:
        return "Unsupported image format"

    return None


def lambda_handler(event, context):

    method = event.get("httpMethod", "GET")
    params = path_params(event)

    # Publish a new post
    if method == "POST":

        data = body_of(event)

        author_id = data.get("author_id")
        content = (data.get("content") or "").strip()
        media_key = data.get("media_key")

        # Validate required fields
        if not author_id:
            return response(400, {"error": "author_id is required"})

        if not content and not media_key:
            return response(400, {"error": "Post must contain text or an image"})

        if len(content) > 280:
            return response(400, {"error": "Post must be 280 characters or fewer"})

        # Verify that the author exists
        user = USERS.get_item(Key={"user_id": author_id}).get("Item")

        if not user:
            return response(404, {"error": "Author not found"})

        # Validate image attachment if provided
        if media_key:

            error = validate_media(media_key)

            if error:
                return response(400, {"error": error})

        # Create the post
        post = {
            "post_id": new_id(),
            "author_id": author_id,
            "content": content,
            "created_at": now(),
            "like_count": 0,
        }

        if media_key:
            post["media_key"] = media_key

        # Save post information in DynamoDB
        POSTS.put_item(Item=post)

        # Publish an asynchronous activity event
        if QUEUE_URL:

            sqs.send_message(
                QueueUrl=QUEUE_URL,
                MessageBody=json.dumps(
                    {
                        "event_type": "post_created",
                        "post_id": post["post_id"],
                        "author_id": author_id,
                        "created_at": post["created_at"],
                    }
                ),
            )

        return response(201, attach_media_url(post))

    # Retrieve an existing post
    if method == "GET":

        post_id = params.get("post_id")

        if not post_id:
            return response(400, {"error": "post_id path parameter is required"})

        result = POSTS.get_item(Key={"post_id": post_id})

        post = result.get("Item")

        if not post:
            return response(404, {"error": "Post not found"})

        return response(200, attach_media_url(post))

    return response(405, {"error": "Method not allowed"})
