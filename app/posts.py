import json
import os

from common import client, resource, response, body_of, path_params, now, new_id

# Connect to DynamoDB and SQS
ddb = resource("dynamodb")
POSTS = ddb.Table("MicroPosts")
sqs = client("sqs")

QUEUE_URL = os.getenv("NOTIFICATION_QUEUE_URL")


def lambda_handler(event, context):

    method = event.get("httpMethod", "GET")
    params = path_params(event)

    # Publish a new post
    if method == "POST":
        data = body_of(event)

        author_id = data.get("author_id")
        content = (data.get("content") or "").strip()

        # Validate required fields
        if not author_id or not content:
            return response(400, {"error": "author_id and content are required"})

        # Limit posts to 280 characters
        if len(content) > 280:
            return response(400, {"error": "Post must be 280 characters or fewer"})

        # Create the post
        post = {
            "post_id": new_id(),
            "author_id": author_id,
            "content": content,
            "created_at": now(),
            "like_count": 0,
        }

        POSTS.put_item(Item=post)

        # Send an asynchronous activity event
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

        return response(201, post)

    # Retrieve an existing post
    if method == "GET":
        post_id = params.get("post_id")

        if not post_id:
            return response(400, {"error": "post_id path parameter is required"})

        result = POSTS.get_item(Key={"post_id": post_id})
        post = result.get("Item")

        if not post:
            return response(404, {"error": "Post not found"})

        return response(200, post)

    return response(405, {"error": "Method not allowed"})
