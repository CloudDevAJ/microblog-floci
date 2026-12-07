import json
import os

from common import client

# Connect to SNS
sns = client("sns")

# Retrieve the topic ARN from environment variables
TOPIC_ARN = os.getenv("NOTIFICATION_TOPIC_ARN")


def lambda_handler(event, context):

    processed = 0

    # Process each SQS message
    for record in event.get("Records", []):

        message = json.loads(record["body"])

        event_type = message.get("event_type", "activity")

        # Publish the activity notification
        if TOPIC_ARN:
            sns.publish(
                TopicArn=TOPIC_ARN,
                Subject=f"Microblog activity: {event_type}",
                Message=json.dumps(message),
            )

        processed += 1

    # Return the number of processed messages
    return {
        "statusCode": 200,
        "body": json.dumps({"processed": processed}),
    }
