import sys

sys.path.insert(0, "app")

from common import client

s3 = client("s3")

BUCKET_NAME = "microblog-media"

# Check whether the bucket already exists
buckets = s3.list_buckets()["Buckets"]

if not any(bucket["Name"] == BUCKET_NAME for bucket in buckets):

    s3.create_bucket(Bucket=BUCKET_NAME)
    print("Created bucket:", BUCKET_NAME)

else:
    print("Bucket already exists:", BUCKET_NAME)


# Allow the local frontend to upload and retrieve images
s3.put_bucket_cors(
    Bucket=BUCKET_NAME,
    CORSConfiguration={
        "CORSRules": [
            {
                "AllowedOrigins": ["http://localhost:5500", "http://127.0.0.1:5500"],
                "AllowedMethods": ["GET", "PUT", "HEAD"],
                "AllowedHeaders": ["*"],
                "ExposeHeaders": ["ETag"],
                "MaxAgeSeconds": 3000,
            }
        ]
    },
)

print("S3 CORS configured.")
print("Media bucket setup completed.")
