import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AppConfig:
    """Application configuration loaded from environment variables.

    Defaults are chosen to run out-of-the-box in AWS Lambda with minimal setup.
    """

    # Use the Lambda runtime region; default to us-east-1 if missing
    aws_region: str = os.environ.get("AWS_REGION", "us-east-1")
    s3_bucket_name: str = os.environ.get("S3_BUCKET", "")
    bedrock_model_id: str = os.environ.get("BEDROCK_MODEL_ID", "meta.llama3-1-8b-instruct-v1:0")
    bedrock_inference_profile_arn: str = os.environ.get("BEDROCK_INFERENCE_PROFILE_ARN", "")
    bedrock_use_converse: bool = (os.environ.get("BEDROCK_USE_CONVERSE", "false").lower() == "true")
    cors_allowed_origins: str = os.environ.get("ALLOWED_ORIGINS", "*")


CONFIG = AppConfig()


