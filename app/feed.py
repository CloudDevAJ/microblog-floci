from boto3.dynamodb.conditions import Key
from common import resource, response, path_params, attach_media_url

# Connect to DynamoDB tables
ddb = resource("dynamodb")
FOLLOWS = ddb.Table("MicroFollows")
POSTS = ddb.Table("MicroPosts")


def lambda_handler(event, context):

    # Extract the current user's ID
    user_id = path_params(event).get("user_id")

    if not user_id:
        return response(400, {"error": "user_id is required"})

    # Retrieve users followed by the current user
    follow_result = FOLLOWS.query(KeyConditionExpression=Key("follower_id").eq(user_id))

    followed_ids = [item["followee_id"] for item in follow_result.get("Items", [])]

    # Include the current user's own posts
    author_ids = list(set(followed_ids + [user_id]))

    timeline = []

    # Retrieve recent posts from each author
    for author_id in author_ids:

        result = POSTS.query(
            IndexName="AuthorCreatedIndex",
            KeyConditionExpression=Key("author_id").eq(author_id),
            ScanIndexForward=False,
            Limit=50,
        )

        timeline.extend(result.get("Items", []))

    # Sort all collected posts from newest to oldest
    timeline.sort(key=lambda item: int(item["created_at"]), reverse=True)

    # Generate image viewing URLs for the latest posts
    latest_posts = [attach_media_url(post) for post in timeline[:50]]

    return response(
        200,
        {
            "user_id": user_id,
            "count": len(latest_posts),
            "posts": latest_posts,
        },
    )
