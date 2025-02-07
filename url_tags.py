import json
import boto3

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table("Dynamotable name")  # Replace with actual table name

def lambda_handler(event, context):
    try:
        json_input = json.loads(event["body"])
        tags = json_input.get("tags", [])

        if not tags or not isinstance(tags, list):
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "Tags cannot be empty"})
            }

        # change to a set to remove duplicate tags 
        tags = list(set(tags))

        query_object = []
        object= {}

        for index, tag in enumerate(tags):
            tag_value = tag.strip()
            query_object.append(f"tag = :tag{index}")
            object[f":tag{index}"] = tag_value

        parameters = {
            "TableName": "Dynamotable name",  # Replace with actual table name
            "KeyConditionExpression": " AND ".join(query_object),
            "ExpressionAttributeValues": object
        }

        response = table.query(**parameters)

        # Extract URLs
        urls = [item.get("thumbnail_url", "") for item in response.get("Items", []) if "thumbnail_url" in item] #replace with the actual url name"

        return {
            "statusCode": 200,
            "body": json.dumps({"links": urls})
        }

    except Exception as e:
        return {
            "statusCode": 500,
            "body": json.dumps({"error": "server error"})
        }
