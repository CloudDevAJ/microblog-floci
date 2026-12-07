import sys

from botocore.exceptions import ClientError

sys.path.insert(0, "app")

from common import client

# Connect to API Gateway and Lambda
apigw = client("apigateway")
lam = client("lambda")

API_NAME = "MicroblogAPI"
STAGE = "dev"


# Create or reuse the REST API
apis = apigw.get_rest_apis()["items"]

existing_api = next((api for api in apis if api["name"] == API_NAME), None)

if existing_api:
    api_id = existing_api["id"]
    print("Using existing API:", api_id)

else:
    api = apigw.create_rest_api(
        name=API_NAME,
        description="Serverless microblogging platform",
        endpointConfiguration={"types": ["REGIONAL"]},
    )

    api_id = api["id"]
    print("Created API:", api_id)


# Retrieve the root resource
root_id = next(
    item["id"]
    for item in apigw.get_resources(restApiId=api_id)["items"]
    if item["path"] == "/"
)


# Create or reuse an API resource
def add_resource(parent_id, path_part):

    resources = apigw.get_resources(restApiId=api_id)["items"]

    for item in resources:

        if item.get("parentId") == parent_id and item.get("pathPart") == path_part:
            return item["id"]

    result = apigw.create_resource(
        restApiId=api_id, parentId=parent_id, pathPart=path_part
    )

    return result["id"]


# Configure an HTTP method and Lambda integration
def add_method(resource_id, method, function_name):

    try:
        apigw.put_method(
            restApiId=api_id,
            resourceId=resource_id,
            httpMethod=method,
            authorizationType="NONE",
        )

    except ClientError as error:

        if error.response["Error"]["Code"] != "ConflictException":
            raise

    # Retrieve the actual Lambda ARN
    function = lam.get_function(FunctionName=function_name)

    function_arn = function["Configuration"]["FunctionArn"]

    region = function_arn.split(":")[3]
    account_id = function_arn.split(":")[4]

    # Build the Lambda proxy integration URI
    uri = (
        f"arn:aws:apigateway:{region}:lambda:"
        f"path/2015-03-31/functions/"
        f"{function_arn}/invocations"
    )

    apigw.put_integration(
        restApiId=api_id,
        resourceId=resource_id,
        httpMethod=method,
        type="AWS_PROXY",
        integrationHttpMethod="POST",
        uri=uri,
    )

    # Allow API Gateway to invoke Lambda
    try:
        lam.add_permission(
            FunctionName=function_name,
            StatementId=f"apigw-{api_id}-{resource_id}-{method}",
            Action="lambda:InvokeFunction",
            Principal="apigateway.amazonaws.com",
            SourceArn=(
                f"arn:aws:execute-api:{region}:{account_id}:" f"{api_id}/*/{method}/*"
            ),
        )

    except ClientError as error:

        if error.response["Error"]["Code"] != "ResourceConflictException":
            raise

    print(f"Configured {method} -> {function_name}")


# User registration
users_id = add_resource(root_id, "users")

add_method(users_id, "POST", "microblog-users")


# Retrieve user profile
user_id = add_resource(users_id, "{user_id}")

add_method(user_id, "GET", "microblog-users")


# Follow a user
follow_id = add_resource(user_id, "follow")

add_method(follow_id, "POST", "microblog-social")


# Unfollow a user
followee_id = add_resource(follow_id, "{followee_id}")

add_method(followee_id, "DELETE", "microblog-social")


# Retrieve home timeline
timeline_id = add_resource(user_id, "timeline")

add_method(timeline_id, "GET", "microblog-feed")


# Publish a post
posts_id = add_resource(root_id, "posts")

add_method(posts_id, "POST", "microblog-posts")


# Retrieve a post
post_id = add_resource(posts_id, "{post_id}")

add_method(post_id, "GET", "microblog-posts")


# Like a post
like_id = add_resource(post_id, "like")

add_method(like_id, "POST", "microblog-social")

# Configure CORS preflight for all application routes
cors_resources = [
    users_id,
    user_id,
    follow_id,
    followee_id,
    timeline_id,
    posts_id,
    post_id,
    like_id,
]

for resource_id in cors_resources:
    add_method(resource_id, "OPTIONS", "microblog-users")

# Generate presigned media upload URLs
media_id = add_resource(root_id, "media")

upload_id = add_resource(media_id, "upload-url")

add_method(upload_id, "POST", "microblog-media")

# Deploy API Gateway
apigw.create_deployment(restApiId=api_id, stageName=STAGE)

print("\nAPI Gateway deployment complete.")
print("API ID:", api_id)

print("Base URL:", f"http://localhost:4566/restapis/{api_id}/{STAGE}/_user_request_")
