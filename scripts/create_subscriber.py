import json
import sys

sys.path.insert(0, "app")

from common import client

sqs = client("sqs")
sns = client("sns")

# Retrieve the existing SNS topic
with open(".notification-config.json") as f:
    config = json.load(f)

topic_arn = config["topic_arn"]

# Create the subscriber queue
queue_url = sqs.create_queue(QueueName="microblog-activity-inbox")["QueueUrl"]

# Retrieve the queue ARN
queue_arn = sqs.get_queue_attributes(QueueUrl=queue_url, AttributeNames=["QueueArn"])[
    "Attributes"
]["QueueArn"]

# Allow SNS to send messages to the subscriber queue
policy = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Principal": {"Service": "sns.amazonaws.com"},
            "Action": "sqs:SendMessage",
            "Resource": queue_arn,
            "Condition": {"ArnEquals": {"aws:SourceArn": topic_arn}},
        }
    ],
}

sqs.set_queue_attributes(QueueUrl=queue_url, Attributes={"Policy": json.dumps(policy)})

# Subscribe the queue to SNS
subscription = sns.subscribe(TopicArn=topic_arn, Protocol="sqs", Endpoint=queue_arn)

print("Subscriber queue:", queue_url)
print("Subscription ARN:", subscription["SubscriptionArn"])
print("Notification subscriber configured.")
