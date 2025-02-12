#get tags from DetectedObjects table
#post user selected tags in subscription table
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
        label_str = item.get("Label", "")

        if isinstance(label_str, str):
            parts = label_str.split(",")  # Split "tag, count"
            if len(parts) == 2:
                tag = parts[0].strip()  # Extract only the tag
                if not re.match(r"^\d+$", tag): 
                    all_tags.add(tag)

    return {
        "statusCode": 200,
        "body": json.dumps(list(all_tags))
    }

def save_user_tags(event):
    # Save specific tags to the subscription table
    try:
        body = json.loads(event.get("body", "{}"))
        email = body.get("email")
        tags = body.get("tags", [])

        if not email or not isinstance(tags, list):
            return {
                "statusCode": 400,
                "body": json.dumps("Invalid request: Please enter your email and a list of tags.")
            }

        # Store each (email, tag) pair separately
        for tag in tags:
            subscriptions_table.put_item(
                Item={
                    "email": email,
                    "tag": tag.strip()  # Store tag
                }
            )

        return {
            "statusCode": 200,
            "body": json.dumps(f"Tags updated for {email}: {tags}")
        }
    
    except json.JSONDecodeError:
        return {
            "statusCode": 400,
            "body": json.dumps("Invalid JSON format in request body.")
        }
