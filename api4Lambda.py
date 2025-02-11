import json
import boto3
import os

dynamodb = boto3.resource('dynamodb')

TABLE_NAME = os.environ['TABLE_NAME']
table = dynamodb.Table(TABLE_NAME)

def update_tags(urls, tags, update_type):
    for url in urls:
        # Query the database for the image record
        response = table.scan(FilterExpression="thumbnail_url = :url", ExpressionAttributeValues={":url": url})
        if not response['Items']:
            print(f"No matching record found for {url}")
            continue
        
        item = response['Items'][0]
        image_id = item['image_id']
        existing_tags = set(item.get('detected_labels', []))

        # Ensure tags are strings
        tags = [str(tag) for tag in tags]  # Force the tags to be strings

        # Add or remove tags based on update_type
        if update_type == 1:
            existing_tags.update(tags)
        elif update_type == 0:
            existing_tags.difference_update(tags)

        # Update the DynamoDB table with the tags as a list of strings
        table.update_item(
            Key={'image_id': image_id},
            UpdateExpression="SET detected_labels = :newtags",
            ExpressionAttributeValues={":newtags": list(existing_tags)}
        )

def lambda_handler(event, context):
    try:
        body = json.loads(event['body'])
        urls = body['url']  # Should be a list of URLs
        update_type = body.get("type")
        tags = body.get("tags", [])

        if not urls or update_type not in [0, 1] or not tags:
            return {
                'statusCode': 400,
                'body': json.dumps("Invalid request format")
            }
        
        update_tags(urls, tags, update_type)  # Pass the URLs as a list

        return {
            'statusCode': 200,
            'body': json.dumps("Tags updated successfully")
        }

    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps(str(e))
        }
