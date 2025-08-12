from __future__ import annotations

import json
from typing import Any, Dict

from app.config import CONFIG
from app.models import RecommendRequest, RecommendationRecord, RecommendationResult
from app.services.bedrock_client import BedrockService
from app.services.storage import StorageService
from app.services.weather import WeatherService
from app.utils.logging import get_logger


logger = get_logger(__name__)


def _response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": CONFIG.cors_allowed_origins,
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "OPTIONS,POST,GET",
        },
        "body": json.dumps(body),
    }


def handler(event: Dict[str, Any], _context: Any) -> Dict[str, Any]:
    """Lambda entrypoint for API Gateway proxy integration."""
    logger.info("Event received: %s", json.dumps({k: event.get(k) for k in ("version", "routeKey", "rawPath", "requestContext")}))

    if event.get("httpMethod") == "OPTIONS" or (event.get("requestContext", {}).get("http", {}).get("method") == "OPTIONS"):
        return _response(200, {"message": "OK"})

    try:
        body_str = event.get("body") or "{}"
        if event.get("isBase64Encoded"):
            body_str = json.loads(body_str)
        payload = json.loads(body_str) if isinstance(body_str, str) else body_str
    except Exception:  # noqa: BLE001
        return _response(400, {"error": "Invalid JSON body"})

    try:
        req = RecommendRequest(
            mood=payload.get("mood"),
            gender=payload.get("gender"),
            location=payload.get("location", {}),
            user_id=payload.get("user_id"),
        )
    except Exception as e:  # noqa: BLE001
        return _response(400, {"error": f"Validation error: {e}"})

    weather_svc = WeatherService()

    # Determine coordinates
    lat = req.location.latitude
    lon = req.location.longitude
    resolved_name = None
    if (lat is None or lon is None) and req.location.city:
        resolved = weather_svc.resolve_city(req.location.city)
        if not resolved:
            return _response(400, {"error": f"Could not resolve city '{req.location.city}'"})
        lat, lon, resolved_name = resolved

    if lat is None or lon is None:
        return _response(400, {"error": "Provide either 'location.city' or both 'location.latitude' and 'location.longitude'"})

    weather = weather_svc.get_current_weather(lat, lon)
    if resolved_name:
        weather.resolved_name = resolved_name

    weather_text = weather_svc.to_human_text(weather)

    # Bedrock call
    bedrock = BedrockService()
    model_output = bedrock.suggest_outfit(mood=req.mood, gender=req.gender, weather_text=weather_text)

    record = RecommendationRecord(
        request=req,
        weather=weather,
        recommendation=RecommendationResult(model_output_text=model_output),
        metadata={
            "model_id": CONFIG.bedrock_model_id,
            "region": CONFIG.aws_region,
        },
    )

    # Persist to S3 if configured
    saved_key = None
    try:
        if CONFIG.s3_bucket_name:
            storage = StorageService()
            saved_key = storage.save_record(record)
        else:
            logger.info("S3 bucket not configured; skipping persistence")
    except Exception as e:  # noqa: BLE001
        logger.exception("Failed to save to S3: %s", e)

    response_body = {
        "inputs": {
            "mood": req.mood,
            "gender": req.gender,
            "location": req.location.model_dump(),
        },
        "resolved": {
            "weather_text": weather_text,
            "weather": weather.model_dump(),
        },
        "suggestion": record.recommendation.model_dump(),
        "s3_key": saved_key,
    }

    return _response(200, response_body)


