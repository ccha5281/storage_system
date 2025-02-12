import boto3
import cv2
import numpy as np
import os
import json

s3_client = boto3.client('s3')
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('DetectedObjects')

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
            
            if confidence > 0.6: 
                center_x = int(obj[0] * width)
                center_y = int(obj[1] * height)
                w = int(obj[2] * width)
                h = int(obj[3] * height)

                x = int(center_x - w / 2)
                y = int(center_y - h / 2)

                detected_objects.append({
                    "label": classes[class_id],
                    "confidence": float(confidence),
                    "bbox": [x, y, x + w, y + h]
                })

    print(f"Detected {len(detected_objects)} objects.")
    return detected_objects

def generate_thumbnail(image, image_key):
    thumbnail_size = (100, 100)
    thumbnail = cv2.resize(image, thumbnail_size, interpolation=cv2.INTER_AREA)

    thumbnail_dir = "/tmp/thumbnails/"
    os.makedirs(thumbnail_dir, exist_ok=True)

    thumbnail_filename = f"{image_key}"
    thumbnail_path = os.path.join(thumbnail_dir, thumbnail_filename)

    cv2.imwrite(thumbnail_path, thumbnail)
    print(f"Thumbnail saved to {thumbnail_path}")

    return thumbnail_filename, thumbnail_path

def upload_thumbnail_to_s3(thumbnail_path, thumbnail_filename, bucket_name):
    s3_client.upload_file(thumbnail_path, bucket_name, thumbnail_filename)
    thumbnail_url = f"https://{bucket_name}.s3.amazonaws.com/{thumbnail_filename}"
    return thumbnail_url

def insert_detected_objects(image_key, detected_objects, thumbnail_url):
    if not detected_objects:
        print(f"No objects detected in {image_key}, skipping insertion.")
        return  

    label_count = {}
    for obj in detected_objects:
        label = obj['label']
        label_count[label] = label_count.get(label, 0) + 1

    # Store labels as "label, count" format
    labels_list = [f"{label}, {count}" for label, count in label_count.items()]
    
    item = {
        'image_key': image_key,  
        'Label': labels_list, 
        'thumbnail_url': thumbnail_url
    }

    try:
        table.put_item(Item=item)
        print(f"Inserted detected objects for image {image_key} into DynamoDB.")
    except Exception as e:
        print(f"Error inserting item into DynamoDB: {e}")


def lambda_handler(event, context):
    try:
        download_yolo_files()
        net, classes = load_yolo()
        
        s3_event = event['Records'][0]['s3']
        image_key = s3_event['object']['key']
        bucket_name = s3_event['bucket']['name'] 

        image = process_image(bucket_name, image_key)
        thumbnail_filename, thumbnail_path = generate_thumbnail(image, image_key)
        thumbnail_url = upload_thumbnail_to_s3(thumbnail_path, thumbnail_filename, bucket_name)

        detected_objects = detect_objects(image, net, classes)
        insert_detected_objects(image_key, detected_objects, thumbnail_url)

        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": "Detection completed and results stored in DynamoDB",
                "image_key": image_key,
                "detected_objects": detected_objects
            })
        }

    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            "statusCode": 500,
            "body": str(e)
        }
