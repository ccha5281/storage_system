#SNS topic lambda function
#sends notification to user by scanning for any new image uploads based on the subscribed tags or new tags

import boto3
import json


dynamodb = boto3.resource('dynamodb')
sns = boto3.client('sns')
detected_objects_table = dynamodb.Table('DetectedObjects')
subscriptions_table = dynamodb.Table('subscription')

SNS_TOPIC_ARN = "arn:aws:sns:ap-southeast-2:891612566718:SNS:dc6d2705-5f62-419e-a57d-638edcb87da0"

def lambda_handler(event, context):
    # Extract image ID from s3 bucket when an image is uploaded
    image_id = event['Records'][0]['s3']['object']['key']
    
    detected_response = detected_objects_table.get_item(Key={'image_key': image_id})
    if 'Item' not in detected_response:
        print(f"No detected objects found for image {image_id}")
        return {'statusCode': 404, 'body': "No detected objects found"}
    
    detected_tags = set(detected_response['Item'].get('Label', "").split(", ")) 
    thumbnail_url = detected_response['Item']['thumbnail_url']

    print(f"Detected tags: {detected_tags}")

    # Scan the subscription table for users subscribed to these tags
    subscriptions_response = subscriptions_table.scan()
    matching_users = []

    for item in subscriptions_response.get('Items', []):
        subscribed_tags = set(item.get('tags', [])) 
        
        # If any detected tag matches user-subscribed tags
        if detected_tags.intersection(subscribed_tags):
            user_email = item.get('email')
            if user_email:
                matching_users.append(user_email)

    print(f"Users to notify: {matching_users}")

    # Send email to user
    for user_email in matching_users:
        message = f"New image detected with tags: {', '.join(detected_tags)}. View here: {thumbnail_url}"
        
        sns.publish(
            TopicArn=SNS_TOPIC_ARN,
            Message=message,
            Subject="New Image Alert",
            MessageAttributes={
                'email': {'DataType': 'String', 'StringValue': user_email}
            }
        )

    return {
        'statusCode': 200,
        'body': json.dumps(f"Notifications sent to {len(matching_users)} users.")
    }
