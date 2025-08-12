from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Dict, Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import CONFIG
from app.models import RecommendationRecord
from app.utils.logging import get_logger


logger = get_logger(__name__)


class StorageService:
    def __init__(self, bucket_name: str | None = None) -> None:
        self.bucket_name = bucket_name or CONFIG.s3_bucket_name
        self.s3 = boto3.client("s3", region_name=CONFIG.aws_region)

    def save_record(self, record: RecommendationRecord) -> str:
        if not self.bucket_name:
            raise ValueError("S3 bucket name not configured. Set S3_BUCKET environment variable.")

        timestamp = datetime.now(timezone.utc)
        key = (
            f"outfits/year={timestamp.year}/month={timestamp.month:02d}/day={timestamp.day:02d}/"
            f"{timestamp.strftime('%Y%m%dT%H%M%SZ')}_{uuid.uuid4().hex}.json"
        )
        body: Dict[str, Any] = record.model_dump()

        try:
            self.s3.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=json.dumps(body).encode("utf-8"),
                ContentType="application/json",
                ServerSideEncryption="AES256",
            )
        except (BotoCoreError, ClientError) as error:
            logger.exception("Failed to write record to S3: %s", error)
            raise

        return key


