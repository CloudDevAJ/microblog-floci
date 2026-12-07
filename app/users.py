from common import resource, response, body_of, path_params, now

# Connect to the users table
TABLE = resource("dynamodb").Table("MicroUsers")


def lambda_handler(event, context):

    # Identify the HTTP method and path parameters
    method = event.get("httpMethod", "GET")
    params = path_params(event)

    # Handle browser CORS preflight requests
    if method == "OPTIONS":
        return response(200, {})

    # Register a new user
    if method == "POST":
        data = body_of(event)

        user_id = data.get("user_id")
        username = data.get("username")
        display_name = data.get("display_name", username)

        # Validate required fields
        if not user_id or not username:
            return response(400, {"error": "user_id and username are required"})

        item = {
            "user_id": user_id,
            "username": username,
            "display_name": display_name,
            "bio": data.get("bio", ""),
            "created_at": now(),
        }

        # Store user and prevent duplicate IDs
        TABLE.put_item(Item=item, ConditionExpression="attribute_not_exists(user_id)")

        return response(201, item)

    # Retrieve an existing user
    if method == "GET":
        user_id = params.get("user_id")

        if not user_id:
            return response(400, {"error": "user_id path parameter is required"})

        result = TABLE.get_item(Key={"user_id": user_id})
        item = result.get("Item")

        if not item:
            return response(404, {"error": "User not found"})

        return response(200, item)

    return response(405, {"error": "Method not allowed"})
