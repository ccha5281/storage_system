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

def search_images_by_tags(tags):
    """Search DynamoDB for images that match any of the provided tags."""
    matching_images = []

    # Scan table for matching tags
    response = table.scan()
    for item in response.get('Items', []):
        stored_labels = item.get('Label', [])
        
        # Here we're checking if any of the tags match stored labels
        if any(tag.lower() in stored_labels for tag in tags):
            matching_images.append(item['thumbnail_url'])

    return matching_images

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

        # Search for matching images in DynamoDB
        matching_images = search_images_by_tags(detected_tags)

        if not matching_images:
            return {
                "statusCode": 404,
                "body": json.dumps({"error": "No matching images found"})
            }

        # Return the list of matching thumbnail URLs
        return {
            "statusCode": 200,
            "body": json.dumps({"matching_thumbnails": matching_images})
        }

    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            "statusCode": 500,
            "body": json.dumps({"error": str(e)})
        }
