import boto3
from boto3.dynamodb.conditions import Attr
import json

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table("DetectedObjects")

def lambda_handler(event, context):
    try:
        tags_with_limits = {}  
        http_method = event.get("httpMethod")

        if http_method == "POST":
            if "body" in event and event["body"]:
                try:
                    body = json.loads(event["body"])
                    if "tags" in body and isinstance(body["tags"], list):
                        for i in range(0, len(body["tags"]), 2):  
                            tag_name = body["tags"][i].strip()
                            if i + 1 < len(body["tags"]) and body["tags"][i + 1].isdigit():
                                max_count = int(body["tags"][i + 1])
                            else:
                                max_count = 1  
                            tags_with_limits[tag_name] = max_count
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

        if not tags_with_limits:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "No tags provided."})
            }

        matched_images = {}

        filter_conditions = None
        for tag in tags_with_limits:
            condition = Attr("Label").contains(tag)
            filter_conditions = condition if filter_conditions is None else filter_conditions | condition

        response = table.scan(FilterExpression=filter_conditions)

        for item in response.get("Items", []):
            tag_counts = {}

            raw_labels = item.get("Label", []) 
            for entry in raw_labels:
                parts = entry.split(",")  # Split "tag, count"
                if len(parts) == 2:
                    tag_name = parts[0].strip()
                    count = int(parts[1].strip())  
                    tag_counts[tag_name] = count  

    
            is_valid = all(tag_counts.get(tag, 0) <= limit for tag, limit in tags_with_limits.items())

            if is_valid:
                image_key = item["image_key"]
                thumbnail_url = item.get("thumbnail_url")
                original_url = item.get("original_url")

                if thumbnail_url and original_url:
                    matched_images[image_key] = {
                        "thumbnail": thumbnail_url,
                        "full": original_url,
                        "tags": tag_counts
                    }

        if not matched_images:
            return {
                "statusCode": 404,
                "headers": {"Content-Type": "text/html"},
                "body": "<html><body><h3>No matching images found.</h3></body></html>"
            }

        # Generate full size image
        image_html = "".join(
            f'<div style="margin-bottom: 10px;">'
            f'<a href="{data["full"]}" target="_blank">'
            f'<img src="{data["thumbnail"]}" alt="Thumbnail" style="max-width: 150px; height: auto; margin: 5px;"></a>'
            f'<p>Tags: {", ".join([f"{tag} ({count})" for tag, count in data["tags"].items()])}</p>'
            f'</div>'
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
