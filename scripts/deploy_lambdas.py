import os
import sys
import json
import zipfile
import shutil
from pathlib import Path

sys.path.insert(0, "app")

from common import client

# Project and build directories
ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
BUILD.mkdir(exist_ok=True)

lambda_client = client("lambda")

# Endpoint used inside Lambda containers
LAMBDA_ENDPOINT = "http://floci:4566"

# Load notification resource configuration
with open(ROOT / ".notification-config.json") as f:
    notification_config = json.load(f)

queue_url = notification_config["queue_url"].replace(
    "http://localhost:4566", LAMBDA_ENDPOINT
)

# Lambda function names, modules and handlers
functions = {
    "microblog-users": ("users", "users.lambda_handler"),
    "microblog-posts": ("posts", "posts.lambda_handler"),
    "microblog-social": ("social", "social.lambda_handler"),
    "microblog-feed": ("feed", "feed.lambda_handler"),
    "microblog-notifications": ("notifications", "notifications.lambda_handler"),
    "microblog-media": ("media", "media.lambda_handler"),
}


# Package each Lambda with its shared helper
def package(module):

    folder = BUILD / module

    if folder.exists():
        shutil.rmtree(folder)

    folder.mkdir()

    shutil.copy(ROOT / "app" / f"{module}.py", folder)
    shutil.copy(ROOT / "app" / "common.py", folder)

    zip_path = BUILD / f"{module}.zip"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:

        for file in folder.iterdir():
            z.write(file, file.name)

    return zip_path


# Deploy all five Lambda functions
for name, (module, handler) in functions.items():

    zip_path = package(module)

    code = {"ZipFile": zip_path.read_bytes()}

    environment = {
        "Variables": {
            "FLOCI_ENDPOINT": LAMBDA_ENDPOINT,
            "NOTIFICATION_QUEUE_URL": queue_url,
            "NOTIFICATION_TOPIC_ARN": notification_config["topic_arn"],
            "MEDIA_PUBLIC_ENDPOINT": "http://localhost:4566",
        }
    }

    try:
        # Update an existing Lambda
        lambda_client.get_function(FunctionName=name)

        lambda_client.update_function_code(FunctionName=name, **code)

        lambda_client.update_function_configuration(
            FunctionName=name,
            Handler=handler,
            Runtime="python3.12",
            Environment=environment,
        )

        print("Updated:", name)

    except lambda_client.exceptions.ResourceNotFoundException:

        # Create a new Lambda
        lambda_client.create_function(
            FunctionName=name,
            Runtime="python3.12",
            Role="arn:aws:iam::000000000000:role/lambda-basic-role",
            Handler=handler,
            Code=code,
            Timeout=30,
            MemorySize=256,
            Environment=environment,
        )

        print("Created:", name)

print("Lambda deployment complete.")
