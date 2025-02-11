#forms a list of tags from the detected objects table
#saves the specific tags to the subscription table 

import boto3
import json
import re 

dynamodb = boto3.resource("dynamodb")
detected_objects_table = dynamodb.Table("DetectedObjects")
subscriptions_table = dynamodb.Table("subscription")

def lambda_handler(event, context):
    http_method = event.get("httpMethod")
    
    if http_method == "GET":
        return get_available_tags()
    elif http_method == "POST":
        return save_user_tags(event)
    else:
        return {
            "statusCode": 400,
            "body": json.dumps("Invalid request method. Use GET to fetch tags or POST to save tags.")
        }

def get_available_tags():
    response = detected_objects_table.scan(ProjectionExpression="Label")

    all_tags = set()
    for item in response.get("Items", []):
        raw_labels = item.get("Label", "") 

        # remove numbers using regex
        tags = [tag.strip() for tag in raw_labels.split(",") if not re.match(r"^\d+$", tag.strip())]
        all_tags.update(tags) 

    return {
        "statusCode": 200,
        "body": json.dumps(list(all_tags))
    }

def save_user_tags(event):
    """Save user-selected tags to the subscription table."""
    body = json.loads(event.get("body", "{}"))
    email = body.get("email")
    tags = body.get("tags", [])

    if not email or not isinstance(tags, list):
        return {
            "statusCode": 400,
            "body": json.dumps("Invalid request: Please enter your email and a list of tags.")
        }

    subscriptions_table.put_item(
        Item={
            "email": email,
            "tags": tags
        }
    )

    return {
        "statusCode": 200,
        "body": json.dumps(f"Tags updated for {email}: {tags}")
    }
