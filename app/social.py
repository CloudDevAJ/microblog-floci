import json
import os

from botocore.exceptions import ClientError
from common import resource, client, response, body_of, path_params, now

# Connect to DynamoDB
ddb = resource("dynamodb")
USERS = ddb.Table("MicroUsers")
FOLLOWS = ddb.Table("MicroFollows")
LIKES = ddb.Table("MicroLikes")
POSTS = ddb.Table("MicroPosts")

# Low-level client for DynamoDB transactions
ddb_client = client("dynamodb")

# Connect to SQS
sqs = client("sqs")
QUEUE_URL = os.getenv("NOTIFICATION_QUEUE_URL")


# Check whether a user exists
def user_exists(user_id):
    result = USERS.get_item(Key={"user_id": user_id}, ConsistentRead=True)
    return "Item" in result


# Send activity events to SQS
def enqueue(event_data):
    if QUEUE_URL:
        sqs.send_message(QueueUrl=QUEUE_URL, MessageBody=json.dumps(event_data))


def lambda_handler(event, context):

    method = event.get("httpMethod", "POST")
    path = event.get("resource", "")
    params = path_params(event)
    data = body_of(event)

    # Follow a user
    if path.endswith("/follow") and method == "POST":

        follower = params.get("user_id")
        followee = data.get("followee_id")

        if not follower or not followee:
            return response(400, {"error": "Follower and followee IDs are required"})

        # Prevent self-following
        if follower == followee:
            return response(400, {"error": "A user cannot follow themselves"})

        # Validate both users
        if not user_exists(follower):
            return response(404, {"error": "Follower not found"})

        if not user_exists(followee):
            return response(404, {"error": "User to follow not found"})

        # Prevent duplicate follow relationships
        try:
            FOLLOWS.put_item(
                Item={
                    "follower_id": follower,
                    "followee_id": followee,
                    "created_at": now(),
                },
                ConditionExpression="attribute_not_exists(follower_id)",
            )

        except ClientError as error:
            if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return response(409, {"error": "Already following this user"})

            raise

        # Send notification only for a new follow
        enqueue(
            {
                "event_type": "follow",
                "actor_id": follower,
                "recipient_id": followee,
            }
        )

        return response(200, {"message": "Follow relationship created"})

    # Like a post
    if path.endswith("/like") and method == "POST":

        post_id = params.get("post_id")
        user_id = data.get("user_id")

        if not post_id or not user_id:
            return response(400, {"error": "post_id and user_id are required"})

        # Validate the user
        if not user_exists(user_id):
            return response(404, {"error": "User not found"})

        # Validate the post
        post = POSTS.get_item(Key={"post_id": post_id}, ConsistentRead=True).get("Item")

        if not post:
            return response(404, {"error": "Post not found"})

        # Create the like and increment the counter together
        try:
            ddb_client.transact_write_items(
                TransactItems=[
                    {
                        "Put": {
                            "TableName": "MicroLikes",
                            "Item": {
                                "post_id": {"S": post_id},
                                "user_id": {"S": user_id},
                                "created_at": {"N": str(now())},
                            },
                            "ConditionExpression": "attribute_not_exists(post_id)",
                        }
                    },
                    {
                        "Update": {
                            "TableName": "MicroPosts",
                            "Key": {"post_id": {"S": post_id}},
                            "UpdateExpression": "ADD like_count :increment",
                            "ConditionExpression": "attribute_exists(post_id)",
                            "ExpressionAttributeValues": {":increment": {"N": "1"}},
                        }
                    },
                ]
            )

        except ClientError as error:

            if error.response["Error"]["Code"] == "TransactionCanceledException":

                # Check whether the user already liked the post
                existing_like = LIKES.get_item(
                    Key={"post_id": post_id, "user_id": user_id}, ConsistentRead=True
                ).get("Item")

                if existing_like:
                    return response(409, {"error": "You already liked this post"})

            raise

        # Send notification only for a new like
        enqueue(
            {
                "event_type": "like",
                "actor_id": user_id,
                "recipient_id": post["author_id"],
                "post_id": post_id,
            }
        )

        return response(200, {"message": "Post liked"})

    # Unfollow a user
    if method == "DELETE" and "/follow/" in path:

        follower = params.get("user_id")
        followee = params.get("followee_id")

        if not follower or not followee:
            return response(400, {"error": "user_id and followee_id are required"})

        # Check and remove an existing follow relationship
        result = FOLLOWS.delete_item(
            Key={
                "follower_id": follower,
                "followee_id": followee,
            },
            ReturnValues="ALL_OLD",
        )

        if not result.get("Attributes"):
            return response(404, {"error": "Follow relationship not found"})

        return response(200, {"message": "Unfollowed"})

    return response(404, {"error": "Unknown social operation"})
