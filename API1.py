import boto3
from boto3.dynamodb.conditions import Attr
import json

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table("DetectedObjects")

def lambda_handler(event, context):
    try:
        tags_with_counts = {}
        http_method = event.get("httpMethod")

        if http_method == "GET":
            query_params = event.get("queryStringParameters", {})
            for key, value in query_params.items():
                tag_name = value.strip()
                if tag_name:
                    tags_with_counts[tag_name] = 1  

        elif http_method == "POST":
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
                        "body": json.dumps({"error": "Invalid JSON format."})
                    }

        if not tags_with_counts:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "No tags provided."})
            }

        matched_images = {}

        # Scanning any tag that exists in "Label" field
        filter_conditions = None
        for tag in tags_with_counts:
            condition = Attr("Label").contains(tag)
            filter_conditions = condition if filter_conditions is None else filter_conditions | condition

        response = table.scan(FilterExpression=filter_conditions)

        for item in response.get("Items", []):
            labels = item.get("Label", [])
            image_key = item["image_key"]
            thumbnail_url = item.get("thumbnail_url")
            original_url = item.get("original_url")  # Full-size image

            if thumbnail_url and original_url:
                matched_images[image_key] = {
                    "thumbnail": thumbnail_url,
                    "full": original_url
                }

        if not matched_images:
            return {
                "statusCode": 404,
                "headers": {"Content-Type": "text/html"},
                "body": "<html><body><h3>No matching images found.</h3></body></html>"
            }

        # Generate HTML content
        image_html = "".join(
            f'<a href="{data["full"]}" target="_blank">'
            f'<img src="{data["thumbnail"]}" alt="Thumbnail" style="max-width: 150px; height: auto; margin: 5px;"></a>'
            for _, data in matched_images.items()
        )

        return {
            "statusCode": 200,
            "headers": {"Content-Type": "text/html"},
            "body": f"""
            <html>
            <body>
                <h3>Detected Thumbnails</h3>
                {image_html}
            </body>
            </html>
            """
        }

    except Exception as e:
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)})
        }
