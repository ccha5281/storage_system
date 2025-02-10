import boto3
from boto3.dynamodb.conditions import Attr
import json

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table("Detectedobjects")
url_table = dynamodb.Table("url_table")

def lambda_handler(event, context):
    try:

        if event["httpMethod"] == "GET":
            tags = []
            if "queryStringParameters" in event and event["queryStringParameters"]:
                tags = [event["queryStringParameters"][key] for key in event["queryStringParameters"]]
        
        elif event["httpMethod"] == "POST":
            if "body" in event and event["body"]:
                try:
                    body = json.loads(event["body"])
                    tags = body.get("tags", [])
                except json.JSONDecodeError:
                    return {
                        "statusCode": 400,
                        "body": json.dumps({"error": "Invalid JSON format in request body."})
                    }
            else:
                return {
                    "statusCode": 400,
                    "body": json.dumps({"error": "Missing request body."})
                }


        tags = list(set(tags))
        if not tags:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "No tags provided."})
            }

    
        matched_images = set()
        for tag in tags:
            response = table.scan(FilterExpression=Attr("Label").eq(tag))
            image_ids = {item["image_id"] for item in response.get("Items", [])}

            if not matched_images:
                matched_images = image_ids
            else:
                matched_images &= image_ids  

       
        thumbnails = []
        for image_id in matched_images:
            response = url_table.get_item(Key={"image_id": image_id})
            if "Item" in response and "thumbnail_url" in response["Item"]:
                thumbnails.append(response["Item"]["thumbnail_url"])

        return {
            "statusCode": 200,
            "body": json.dumps({"links": thumbnails})
        }

    except Exception as e:
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)})
        }
