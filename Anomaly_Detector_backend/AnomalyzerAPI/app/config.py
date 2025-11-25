import os

READ_FROM_S3 = os.getenv("READ_FROM_S3", "true").lower() == "true"
REALTIME_FROM_S3 = os.getenv("REALTIME_FROM_S3", "true").lower() == "true"

S3_BUCKET = os.getenv("S3_BUCKET", "your-bucket")
S3_HIST_PREFIX = os.getenv("S3_HIST_PREFIX", "metrics/historical/")
S3_REALTIME_PREFIX = os.getenv("S3_REALTIME_PREFIX", "metrics/realtime/")

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")

# How many recent hours to load for realtime reads from S3
REALTIME_HOURS = int(os.getenv("REALTIME_HOURS", "3"))


