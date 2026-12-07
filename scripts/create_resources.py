import sys

sys.path.insert(0, "app")

from app.common import client

ddb = client("dynamodb")


# Reusable function to create DynamoDB tables
def create_table(name, key_schema, attributes, indexes=None):

    # Avoid creating duplicate tables
    existing = ddb.list_tables()["TableNames"]

    if name in existing:
        print(f"{name} already exists")
        return

    args = {
        "TableName": name,
        "KeySchema": key_schema,
        "AttributeDefinitions": attributes,
        "BillingMode": "PAY_PER_REQUEST",
    }

    # Include secondary indexes if required
    if indexes:
        args["GlobalSecondaryIndexes"] = indexes

    ddb.create_table(**args)
    print(f"Created {name}")


# Users table
create_table(
    "MicroUsers",
    [{"AttributeName": "user_id", "KeyType": "HASH"}],
    [{"AttributeName": "user_id", "AttributeType": "S"}],
)


# Posts table with a Global Secondary Index
create_table(
    "MicroPosts",
    [{"AttributeName": "post_id", "KeyType": "HASH"}],
    [
        {"AttributeName": "post_id", "AttributeType": "S"},
        {"AttributeName": "author_id", "AttributeType": "S"},
        {"AttributeName": "created_at", "AttributeType": "N"},
    ],
    [
        {
            "IndexName": "AuthorCreatedIndex",
            "KeySchema": [
                {"AttributeName": "author_id", "KeyType": "HASH"},
                {"AttributeName": "created_at", "KeyType": "RANGE"},
            ],
            "Projection": {"ProjectionType": "ALL"},
        }
    ],
)


# Following relationships with a composite key
create_table(
    "MicroFollows",
    [
        {"AttributeName": "follower_id", "KeyType": "HASH"},
        {"AttributeName": "followee_id", "KeyType": "RANGE"},
    ],
    [
        {"AttributeName": "follower_id", "AttributeType": "S"},
        {"AttributeName": "followee_id", "AttributeType": "S"},
    ],
)


# Post likes with a composite key
create_table(
    "MicroLikes",
    [
        {"AttributeName": "post_id", "KeyType": "HASH"},
        {"AttributeName": "user_id", "KeyType": "RANGE"},
    ],
    [
        {"AttributeName": "post_id", "AttributeType": "S"},
        {"AttributeName": "user_id", "AttributeType": "S"},
    ],
)

print("DynamoDB setup completed.")
