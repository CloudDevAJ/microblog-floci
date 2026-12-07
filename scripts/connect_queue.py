import sys

sys.path.insert(0, "app")

from common import client

# Connect to AWS services
sqs = client("sqs")
lambda_client = client("lambda")

# Retrieve the notification queue URL
queue_url = sqs.get_queue_url(QueueName="microblog-notifications")["QueueUrl"]

# Retrieve the queue ARN
queue_arn = sqs.get_queue_attributes(QueueUrl=queue_url, AttributeNames=["QueueArn"])[
    "Attributes"
]["QueueArn"]

function_name = "microblog-notifications"

# Check whether the mapping already exists
existing = lambda_client.list_event_source_mappings(
    EventSourceArn=queue_arn, FunctionName=function_name
)

if existing.get("EventSourceMappings"):

    print("Event source mapping already exists.")

else:

    mapping = lambda_client.create_event_source_mapping(
        EventSourceArn=queue_arn, FunctionName=function_name, BatchSize=1, Enabled=True
    )

    print("Event source mapping created.")
    print("Mapping UUID:", mapping["UUID"])
