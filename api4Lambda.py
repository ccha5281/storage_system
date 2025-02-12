import boto3
import cv2
import numpy as np
import os
import json

s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('uploadedimages-a2g3')

S3_BUCKET_NAME = 'config.yolo'
YOLO_FILES = {
    'weights': 'yolov3-tiny.weights',
    'cfg': 'yolov3-tiny.cfg',
    'names': 'coco.names',
}

def download_yolo_files():
    for filename in YOLO_FILES.values():
        local_path = f"/tmp/{filename}"
        s3_client.download_file(S3_BUCKET_NAME, filename, local_path)
        print(f"Downloaded {filename} to {local_path}")

def load_yolo():
    net = cv2.dnn.readNet(f"/tmp/{YOLO_FILES['weights']}", f"/tmp/{YOLO_FILES['cfg']}")
    with open(f"/tmp/{YOLO_FILES['names']}", 'r') as f:
        classes = [line.strip() for line in f.readlines()]
    return net, classes

def process_image(bucket_name, image_s3_key):
    image_local_path = f"/tmp/{image_s3_key}"
    s3_client.download_file(bucket_name, image_s3_key, image_local_path)
    print(f"Downloaded image {image_s3_key} to {image_local_path}")
    
    image = cv2.imread(image_local_path)
    if image is None:
        raise ValueError(f"Failed to read image from {image_local_path}")
    
    print(f"Image {image_s3_key} successfully read")
    return image

def detect_objects(image, net, classes):
    height, width, _ = image.shape
    blob = cv2.dnn.blobFromImage(image, 0.00392, (416, 416), (0, 0, 0), True, crop=False)
    net.setInput(blob)
    
    layer_names = net.getLayerNames()
    output_layers = [layer_names[i - 1] for i in net.getUnconnectedOutLayers()]
    detections = net.forward(output_layers)

    detected_objects = []
    for layer in detections:
        for obj in layer:
            scores = obj[5:]
            class_id = np.argmax(scores)
            confidence = scores[class_id]
            
            if confidence > 0.6:  # Filter objects based on confidence
                detected_objects.append(classes[class_id])

    print(f"Detected {len(detected_objects)} objects.")
    return list(set(detected_objects))  # Return unique tags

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
        # Download YOLO files and load model
        download_yolo_files()
        net, classes = load_yolo()

        # Get the image from the API request
        body = json.loads(event['body'])
        image_s3_key = body['object_key']
        bucket_name = body['bucket_name']

        # Process the image and detect objects (tags)
        image = process_image(bucket_name, image_s3_key)
        detected_tags = detect_objects(image, net, classes)

        if not detected_tags:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "No tags found in the image"})
            }

        # Get URL list and operation type (add/remove) from the request body
        urls = body.get('url', [])
        update_type = body.get("type")
        if urls:
            # Update tags in DynamoDB
            update_tags(urls, detected_tags, update_type)
        
        return {
            "statusCode": 200,
            "body": json.dumps({"message": "Tags updated successfully"})
        }

    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)})
        }
