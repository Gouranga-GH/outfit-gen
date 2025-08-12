from __future__ import annotations

from typing import Optional, Literal, Dict, Any
from pydantic import BaseModel, Field, field_validator


GenderLiteral = Literal["male", "female", "non-binary", "other"]


class LocationInput(BaseModel):
    city: Optional[str] = Field(default=None, description="City name, e.g., 'London'")
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)

    @field_validator("city")
    @classmethod
    def normalize_city(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        value = value.strip()
        return value or None


class RecommendRequest(BaseModel):
    mood: str = Field(description="User mood, e.g., 'relaxed', 'adventurous'")
    gender: GenderLiteral
    location: LocationInput
    user_id: Optional[str] = Field(default=None, description="Optional caller/user identifier")


class WeatherInfo(BaseModel):
    latitude: float
    longitude: float
    resolved_name: Optional[str] = None
    timezone: Optional[str] = None
    temperature_c: Optional[float] = None
    apparent_temperature_c: Optional[float] = None
    precipitation_mm: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    weather_code: Optional[int] = None
    weather_description: Optional[str] = None


class RecommendationResult(BaseModel):
    model_output_text: str


class RecommendationRecord(BaseModel):
    request: RecommendRequest
    weather: WeatherInfo
    recommendation: RecommendationResult
    metadata: Dict[str, Any]


