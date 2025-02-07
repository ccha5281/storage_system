import json
import boto3
import os
from urllib.parse import urlparse

dynamodb = boto3.resource("dynamodb")
s3 = boto3.client("s3")

TABLE_NAME = os.environ.get("DYNAMODB_TABLE")
table = dynamodb.Table(TABLE_NAME)

def delete_s3_object(s3_url):
    parsed_url = urlparse(s3_url)
    bucket_name = parsed_url.netloc
    object_key = parsed_url.path.lstrip("/")

    try:
        s3.delete_object(Bucket=bucket_name, Key=object_key)
        print(f"Deleted from S3: {s3_url}")
        return True
    except Exception as e:
        print(f"Error deleting {s3_url} from S3: {str(e)}")
        return False


def lambda_handler(event, context):

    print("Received Event:", json.dumps(event, indent=2))  # debugging

    try:

        body = event["body"] if isinstance(event["body"], dict) else json.loads(event["body"])

        thumbnail_urls = body.get("thumbnail_url", [])

        # validate input
        if not thumbnail_urls or not isinstance(thumbnail_urls, list):
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "Invalid or missing 'thumbnail_url' list"})
            }

        deleted_items = []

        for url in thumbnail_urls:
            # query dynamoDB for mathcing items
            response = table.scan(
                FilterExpression="thumbnail_url = :url",
                ExpressionAttributeValues={":url": url}
            )
            print(f"Query Response for {url}: {json.dumps(response, indent=2)}")  # debugging

            items = response.get("Items", [])

            # skip deletion if not matching items found
            if not items:
                print(f"No items found for {url}. Skipping deletion.")  # debugging
                continue

            # delete each matched item
            for item in items:
                image_id = item["image_id"]
                original_url = item.get("original_url")

                # delete item from DynamoDB
                table.delete_item(Key={"image_id": item["image_id"]})
                deleted_items.append(item["image_id"])

                # delete images from S3
                delete_s3_object(url)
                if original_url:
                    delete_s3_object(original_url)

        if not deleted_items:
            return {
                "statusCode": 404,
                "body": json.dumps({"message": "No matching items found for deletion"})
            }

        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": "Deleted items successfully",
                "deleted_image_ids": deleted_items
            })
        }

    except Exception as e:
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)})
        }
