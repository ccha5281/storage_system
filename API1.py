import boto3
from boto3.dynamodb.conditions import Attr
import json

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table("DetectedObjects")

def lambda_handler(event, context):
    try:
        tags_set = set()
        http_method = event.get("httpMethod")

        if http_method == "GET":
            query_params = event.get("queryStringParameters", {}) or {}
            for key, value in query_params.items():
                tag_name = value.strip()
                if tag_name:
                    tags_set.add(tag_name)

        elif http_method == "POST":
            if "body" in event and event["body"]:
                try:
                    body = json.loads(event["body"])
                    if "tags" in body and isinstance(body["tags"], list):
                        for tag in body["tags"]:
                            if isinstance(tag, str):
                                tag_name = tag.strip()
                                if tag_name:
                                    tags_set.add(tag_name)
                            else:
                                return {
                                    "statusCode": 400,
                                    "body": json.dumps({"error": "Tags must be strings."})
                                }
                    else:
                        return {
                            "statusCode": 400,
                            "body": json.dumps({"error": "Invalid JSON format. 'tags' must be a list."})
                        }
                except json.JSONDecodeError:
                    return {
                        "statusCode": 400,
                        "body": json.dumps({"error": "Invalid JSON format."})
                    }

        if not tags_set:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "No tags provided."})
            }

        print(f"Searching for images with tags: {tags_set}") 

        matched_images = {}

        filter_conditions = None
        for tag in tags_set:
            condition = Attr("Label.S").contains(tag)  
            filter_conditions = condition if filter_conditions is None else filter_conditions | condition

        print(f"Generated FilterExpression: {filter_conditions}") 

        # Scan the table
        response = table.scan(FilterExpression=filter_conditions)
        print(f"DynamoDB response: {response}") 

        for item in response.get("Items", []):
            raw_labels = item.get("Label", [])  # Extract tag name
            labels = [label["S"] for label in raw_labels if "S" in label]  

            image_key = item.get("image_key")
            thumbnail_url = item.get("thumbnail_url")
            original_url = item.get("original_url")

            #match tags
            if any(tag in labels for tag in tags_set) and thumbnail_url and original_url:
                matched_images[image_key] = {"thumbnail": thumbnail_url, "full": original_url}

        if not matched_images:
            return {
                "statusCode": 404,
                "headers": {"Content-Type": "text/html"},
                "body": "<html><body><h3>No matching images found.</h3></body></html>"
            }

        # Generate image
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
