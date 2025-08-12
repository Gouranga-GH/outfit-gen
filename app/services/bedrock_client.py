from __future__ import annotations

import json
from typing import Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from app.config import CONFIG
from app.utils.logging import get_logger


logger = get_logger(__name__)


class BedrockService:
    """Wrapper around AWS Bedrock Runtime with graceful fallback.

    Attempts to use the modern Converse API first; falls back to invoke_model
    if the SDK/runtime does not yet expose Converse.
    """

    def __init__(self, region_name: Optional[str] = None, model_id: Optional[str] = None) -> None:
        # Generic setup: honor provided region or env-configured region
        self.region_name = region_name or CONFIG.aws_region
        self.model_id = model_id or CONFIG.bedrock_model_id
        self.client = boto3.client("bedrock-runtime", region_name=self.region_name)

        logger.info(
            "Bedrock client init | region=%s | use_converse=%s | has_profile_arn=%s",
            self.region_name,
            CONFIG.bedrock_use_converse,
            bool(CONFIG.bedrock_inference_profile_arn),
        )

        # Capability detection for Converse API (config-gated)
        self._has_converse = CONFIG.bedrock_use_converse and hasattr(self.client, "converse")
        if CONFIG.bedrock_use_converse and not self._has_converse:
            logger.warning(
                "Bedrock Runtime 'converse' API not found in current boto3. Falling back to 'invoke_model'. "
                "Consider updating boto3 in a Lambda layer if you want Converse."
            )

    def suggest_outfit(self, mood: str, gender: str, weather_text: str) -> str:
        prompt = self._build_prompt(mood=mood, gender=gender, weather_text=weather_text)

        # Try Converse first (when enabled), otherwise fallback to invoke_model
        if self._has_converse:
            try:
                return self._call_converse(prompt)
            except (BotoCoreError, ClientError) as converse_error:
                logger.warning(
                    "Converse failed; falling back to invoke_model. Error: %s",
                    converse_error,
                )
        # Fallback path and default path
        return self._call_invoke_model(prompt)

    def _build_prompt(self, mood: str, gender: str, weather_text: str) -> str:
        return (
            "You are a helpful personal stylist. Consider the user's mood, gender, and the current weather.\n"
            f"Mood: {mood}\n"
            f"Gender: {gender}\n"
            f"Weather: {weather_text}\n\n"
            "Provide 1-2 practical outfit suggestions, including:\n"
            "- top, bottom, footwear, and optional outerwear\n"
            "- accessories and color palette ideas\n"
            "- adjustments for indoor vs. outdoor\n\n"
            "Respond in concise, friendly language."
        )

    def _call_converse(self, prompt: str) -> str:
        # Newer Bedrock guidance: when using an inference profile, pass the profile ARN as modelId
        model_identifier = CONFIG.bedrock_inference_profile_arn or self.model_id
        response = self.client.converse(
            modelId=model_identifier,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"maxTokens": 600, "temperature": 0.4, "topP": 0.9},
        )
        # Extract concatenated text parts
        try:
            contents = response["output"]["message"]["content"]
            parts = [part.get("text", "") for part in contents if isinstance(part, dict)]
            text = "".join(parts).strip()
            return text or "(No text returned)"
        except Exception:  # noqa: BLE001
            logger.warning("Unexpected Converse response structure: %s", json.dumps(response)[:2000])
            return json.dumps(response)

    def _call_invoke_model(self, prompt: str) -> str:
        # Meta Llama on Bedrock expects {"prompt": ..., "max_gen_len": ..., "temperature": ..., "top_p": ...}
        body = json.dumps({
            "prompt": prompt,
            "max_gen_len": 600,
            "temperature": 0.4,
            "top_p": 0.9,
        })
        # If an inference profile is provided, use it as the modelId
        model_identifier = CONFIG.bedrock_inference_profile_arn or self.model_id
        response = self.client.invoke_model(
            modelId=model_identifier,
            body=body,
            contentType="application/json",
            accept="application/json",
        )
        payload = response.get("body")
        if hasattr(payload, "read"):
            raw = payload.read()
            data = json.loads(raw)
        else:
            data = json.loads(payload)

        # Llama responses typically include a 'generation' string
        text = data.get("generation") or data.get("output_text") or json.dumps(data)
        return str(text).strip()


