import boto3
import json

dynamodb = boto3.resource('dynamodb')
subscriptions_table = dynamodb.Table('subscription')

def lambda_handler(event, context):
    try:
        claims = event.get('requestContext', {}).get('authorizer', {}).get('claims', {})
        email = claims.get('email')  # Get email from Cognito

        if not email:
            return {
                "statusCode": 403,
                "body": json.dumps({"message": "Unable to subscribe"})
            }

        default_tags = ["cat", "dog", "car"]

        subscriptions_table.put_item(
            Item={
                'email': email,
                'tags': default_tags
            }
        )

        return {
            "statusCode": 200,
            "body": json.dumps({"message": f"User {email} subscribed with tags: {default_tags}"})
        }
    
    except Exception as e:
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)})
        }