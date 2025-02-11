import boto3
from boto3.dynamodb.conditions import Attr
import json
import os

dynamodb = boto3.resource("dynamodb")
TABLE_NAME = os.environ.get("DYNAMODB_TABLE")
url_table = dynamodb.Table(TABLE_NAME)

def lambda_handler(event, context):
    try:
        
        if isinstance(event["body"], str):
            body = json.loads(event["body"])
        else:
            body = event["body"]
            
        print("Parsed Body:", json.dumps(body)) 
            
        tags = body.get("tags", [])

        if not tags:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "No tags provided."})
            }

        # count occurrences of each tag
        tag_counts = {}
        for tag in tags:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1

        thumbnails = []
        response = url_table.scan()
        
        for item in response.get("Items", []):
            detected_labels = item.get("detected_labels", [])
            thumbnail_url = item.get("thumbnail_url")

            if not thumbnail_url:
                continue

            # num occurrences of each detected label
            detected_counts = {label: detected_labels.count(label) for label in detected_labels}

            # make sure db item contains min num. tags
            if all(detected_counts.get(tag, 0) >= count for tag, count in tag_counts.items()):
                thumbnails.append(thumbnail_url)

        return {
            "statusCode": 200,
            "body": json.dumps({"links": thumbnails})
        }

    except Exception as e:
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)})
        }
