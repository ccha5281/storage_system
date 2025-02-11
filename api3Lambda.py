import json
import boto3
import os
from botocore.exceptions import BotoCoreError, NoCredentialsError

# Initialize AWS clients
rekognition = boto3.client('rekognition')
dynamodb = boto3.resource('dynamodb')

# DynamoDB table from environment variable
TABLE_NAME = os.environ['TABLE_NAME']
table = dynamodb.Table(TABLE_NAME)
S3_BUCKET = os.environ['S3_BUCKET']


def extract_tags_from_image(bucket_name, object_key):
# Extracts tags from an image using AWS Rekognition 
    try:
        response = rekognition.detect_labels(
            Image={'S3Object': {'Bucket': bucket_name, 'Name': object_key}},
            MaxLabels=10,
            MinConfidence=75
        )
        tags = [label['Name'].lower() for label in response['Labels']]
        return list(set(tags))
    except BotoCoreError as e:
        print(f"Rekognition error: {e}")
        return []

def search_table_by_tags(tags):
    # Queries DynamoDB to find images that have matching detected labels
    matching_thumbnails = set()

    # Scan table 
    response = table.scan()

    for item in response.get('Items', []):
        stored_tags = item.get('detected_labels', [])
        if any(tag in stored_tags for tag in tags):
            matching_thumbnails.add(item['thumbnail_url'])

    return list(matching_thumbnails)

def lambda_handler(event, context):
    try:
        body = json.loads(event['body'])
        bucket_name = body['bucket_name']
        object_key = body['object_key']

        # Extract tags from uploaded image
        tags = extract_tags_from_image(S3_BUCKET, object_key)  # Fixed function call

        if not tags:
            return {'statusCode': 400, 'body': json.dumps({'error': 'No tags found'})}

        # Search database for matching images
        matching_images = search_table_by_tags(tags)

        if not matching_images:
            return {'statusCode': 400, 'body': json.dumps({'error': 'No matching tags found'})}

        return {
            'statusCode': 200,
            'body': json.dumps({'thumbnail url': matching_images})
        }

    except (KeyError, json.JSONDecodeError) as e:
        return {'statusCode': 400, 'body': json.dumps({'error': f'Invalid request: {e}'})}
