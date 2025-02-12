#SNS topic lambda function
#sends notification to user by scanning for any new image uploads based on the subscribed tags or new tags

import boto3
import json
from boto3.dynamodb.conditions import Key, Attr

dynamodb = boto3.resource("dynamodb")
sns = boto3.client("sns")
detected_objects_table = dynamodb.Table("DetectedObjects")
subscriptions_table = dynamodb.Table("subscription")

SNS_TOPIC_ARN = "arn:aws:sns:ap-southeast-2:891612566718:SNS:dc6d2705-5f62-419e-a57d-638edcb87da0"

def lambda_handler(event, context):
    try:
        image_id = event["Records"][0]["s3"]["object"]["key"]

        # Query detected objects
        detected_response = detected_objects_table.query(
            KeyConditionExpression=Key("image_key").eq(image_id)
        )
        #if the image is not there anymore
        detected_items = detected_response.get("Items", [])
        assert detected_items, "Unexpected: No detected objects found" 

        detected_tags = set()
        for item in detected_response["Items"]:
            labels = item.get("Label", [])  #separate the list of "tag, count" strings
            for label in labels:
                parts = label.split(",")
                if len(parts) == 2:
                    tag = parts[0].strip()  # Extract tag name
                    detected_tags.add(tag)

        thumbnail_url = detected_response["Items"][0].get("thumbnail_url")

        print(f"Detected tags: {detected_tags}")

        # Scan subscriptions table to find users subscribed to any of these tags
        subscription_response = subscriptions_table.scan(
            FilterExpression=Attr("tags").is_in(list(detected_tags))
        )

        matching_users = {item["email"] for item in subscription_response.get("Items", [])}

        print(f"Users to notify: {matching_users}")

        if not matching_users:
            return {
                "statusCode": 200,
                "body": json.dumps("No users subscribed to these tags."),
            }

        # Send notifications via SNS
        message = f"New image detected with tags: {', '.join(detected_tags)}.\nView here: {thumbnail_url}"

        for email in matching_users:
            response = sns.publish(
                TopicArn=SNS_TOPIC_ARN, 
                Message=message,
                Subject="New Image Alert"
            )
            print(f"Sent notification to {email}: {response}")

        return {
            "statusCode": 200,
            "body": json.dumps(f"Notifications sent to {len(matching_users)} users."),
        }

    except Exception as e:
        print(f"Error: {e}")
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}
