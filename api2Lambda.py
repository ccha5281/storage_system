import json
import boto3
import os

dynamodb = boto3.resource("dynamodb")
TABLE_NAME = os.environ.get("DYNAMODB_TABLE")
table = dynamodb.Table(TABLE_NAME)

def lambda_handler(event, context):
    
    # Extract parameters from API Gateway request
    s3_url = event.get("s3_url")  # Non-proxy integration structured input

    # Validate input
    if not s3_url:
        return {
            "statusCode": 400,
            "body": json.dumps({"error": "Missing required parameter: s3_url"})
        }

    # Query DynamoDB
    response = table.scan(
        FilterExpression="thumbnail_url = :s3url",
        ExpressionAttributeValues={":s3url": s3_url}
    )

    # Check if match found
    items = response.get("Items", [])
    if not items:
        return {
            "statusCode": 404,
            "body": json.dumps({"error": "Image not found"})
        }

    # Return the first matched "original_url"
    original_url = items[0]["original_url"]
    return {
        "statusCode": 200,
        "body": json.dumps({"original_url": original_url})
    }
