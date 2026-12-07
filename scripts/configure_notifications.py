import json
import sys

sys.path.insert(0, "app")

from common import client

# Connect to SQS and SNS
sqs = client("sqs")
sns = client("sns")

# Create the notification queue
queue_name = "microblog-notifications"

queue_response = sqs.create_queue(QueueName=queue_name)

queue_url = queue_response["QueueUrl"]

print("SQS queue URL:", queue_url)


# Create the SNS notification topic
topic_response = sns.create_topic(Name="microblog-notification-topic")

topic_arn = topic_response["TopicArn"]

print("SNS topic ARN:", topic_arn)


# Save resource identifiers for Lambda deployment
with open(".notification-config.json", "w") as f:
    json.dump({"queue_url": queue_url, "topic_arn": topic_arn}, f, indent=2)

print("Saved .notification-config.json")
