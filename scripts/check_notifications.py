import json
import sys

sys.path.insert(0, "app")

from common import client

sqs = client("sqs")


def check_notifications():

    # Retrieve subscriber queue URL
    queue_url = sqs.get_queue_url(QueueName="microblog-activity-inbox")["QueueUrl"]

    # Receive available notifications
    result = sqs.receive_message(
        QueueUrl=queue_url,
        MaxNumberOfMessages=10,
        WaitTimeSeconds=5,
        VisibilityTimeout=120,
    )

    messages = result.get("Messages", [])

    if not messages:
        print("No notifications available.")
        return

    for message in messages:

        # Extract the SNS message
        event = json.loads(message["Body"])

        if "Message" in event:
            event = json.loads(event["Message"])

        print("\n===== ACTIVITY NOTIFICATION =====")
        print(json.dumps(event, indent=4))
        print("=================================")

        # Delete after inspection
        choice = input("Delete notification? (y/n): ")

        if choice.strip().lower() == "y":

            sqs.delete_message(
                QueueUrl=queue_url, ReceiptHandle=message["ReceiptHandle"]
            )

            print("Notification deleted.")

        else:
            print("Notification retained.")


if __name__ == "__main__":
    check_notifications()
