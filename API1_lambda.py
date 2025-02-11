import boto3
from boto3.dynamodb.conditions import Attr
import json

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table("DetectedObjects")

def lambda_handler(event, context):
    try:
        tags_with_counts = {}

        if event["Method"] == "GET":
            if " " in event and event["queryStringParameters"]:
                for key, value in event["queryStringParameters"].items():
                    tag_name = value.strip()
                    if tag_name:
                        tags_with_counts[tag_name] = 1  

        elif event["Method"] == "POST":
            if "body" in event and event["body"]:
                try:
                    body = json.loads(event["body"])
                    if "tags" in body and isinstance(body["tags"], list):
                        for tag in body["tags"]:
                            if isinstance(tag, str):
                                tag_name = tag.strip()
                                if tag_name:
                                    tags_with_counts[tag_name] = 1  
                            else:
                                return {
                                    "statusCode": 400,
                                    "body": json.dumps({"error": "Tags must be strings."})
                                }
                    else:
                        return {
                            "statusCode": 400,
                            "body": json.dumps({"error": "Invalid JSON format."})
                        }
                except json.JSONDecodeError:
                    return {
                        "statusCode": 400,
                        "body": json.dumps({"error": "Invalid JSON format in request body."})
                    }

        if not tags_with_counts:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "No tags provided."})
            }

        matched_images = {}

        for tag, min_count in tags_with_counts.items():
            # Scan DynamoDB to match tag
            response = table.scan(FilterExpression=Attr("Label").contains(tag)) 
            for item in response.get("Items", []):
                label = item["Label"]
                tag_name, count = label.split(",")  #dynamotable has 'tag, count' as a string
                count = int(count.strip())  # Convert the count to an integer

                # Check if the count is greater than or equal to the minimum count
                if count >= min_count:
                    image_key = item["image_key"]
                    thumbnail_url = item.get("thumbnail_url")

                    if thumbnail_url:
                        if image_key not in matched_images:
                            matched_images[image_key] = {"thumbnail_url": thumbnail_url, "matched_tags": 0}
                        matched_images[image_key]["matched_tags"] += 1  

        final_images = [
            item["thumbnail_url"] 
            for item in matched_images.values() 
            if item["matched_tags"] == len(tags_with_counts)
        ]

        return {
            "statusCode": 200,
            "body": json.dumps({"links": final_images})
        }

    except Exception as e:
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)})
        }
