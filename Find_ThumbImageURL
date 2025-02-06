import json
import boto3

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('uploadedimages-a2g3')  

def lambda_handler(event, context):
    try:

        body = json.loads(event["body"])
        thumbnail_url = body.get("thumbnail_url")

        if not thumbnail_url:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "Missing thumbnail_url"})
            }

        response = table.scan(
            FilterExpression="thumbnail_url = :thumb", 
            ExpressionAttributeValues={":thumb": thumbnail_url}
        )
       
        if "Items" not in response or len(response["Items"]) == 0:
            return {
                "statusCode": 404,
                "body": json.dumps({"error": "Image not found"})
            }

        original_url = response["Items"][0]["original_url"]

        return {
            "statusCode": 200,
            "body": json.dumps({"original_url": original_url})
        }

    except Exception as e:
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)})
        }

#Test case
#{
#  "body": "{\"thumbnail_url\": \"https://your-bucket.s3.amazonaws.com/thumb1.png\"}"
#}
