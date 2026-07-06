"""Normalize LLM planner JSON before Pydantic validation."""

from __future__ import annotations

from typing import Any

from app.models.request import TripPlanRequest

MEAL_TYPES = ("breakfast", "lunch", "dinner", "snack")


def _as_int(value: Any, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        if isinstance(value, str):
            cleaned = (
                value.replace("元", "")
                .replace("¥", "")
                .replace("℃", "")
                .replace("°C", "")
                .strip()
            )
            return int(float(cleaned))
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _as_float(value: Any, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _normalize_location(raw: Any) -> dict[str, float]:
    if isinstance(raw, dict):
        lng = raw.get("longitude", raw.get("lng", raw.get("lon", 0)))
        lat = raw.get("latitude", raw.get("lat", 0))
        return {"longitude": _as_float(lng), "latitude": _as_float(lat)}
    if isinstance(raw, (list, tuple)) and len(raw) >= 2:
        return {"longitude": _as_float(raw[0]), "latitude": _as_float(raw[1])}
    return {"longitude": 0.0, "latitude": 0.0}


def _normalize_attraction(raw: Any, city: str, index: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raw = {"name": str(raw)}

    visit_duration = _as_int(raw.get("visit_duration", raw.get("duration")), 90)
    if visit_duration <= 0:
        visit_duration = 90

    rating = raw.get("rating")
    if rating is not None and rating != "":
        try:
            rating = float(rating)
        except (TypeError, ValueError):
            rating = None

    name = str(raw.get("name") or raw.get("title") or f"景点{index + 1}")
    return {
        "name": name,
        "address": str(raw.get("address") or raw.get("addr") or city),
        "location": _normalize_location(raw.get("location") or raw),
        "visit_duration": visit_duration,
        "description": str(raw.get("description") or raw.get("desc") or name),
        "category": raw.get("category") or "景点",
        "rating": rating,
        "image_url": raw.get("image_url"),
        "ticket_price": _as_int(raw.get("ticket_price", raw.get("price")), 0),
    }


def _normalize_meal(raw: Any, index: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raw = {"name": str(raw)}

    meal_type = str(raw.get("type") or raw.get("meal_type") or "").lower()
    if meal_type not in MEAL_TYPES:
        meal_type = MEAL_TYPES[min(index, len(MEAL_TYPES) - 1)]

    name = str(raw.get("name") or raw.get("restaurant") or f"餐厅{index + 1}")
    location = raw.get("location")
    return {
        "type": meal_type,
        "name": name,
        "address": raw.get("address"),
        "location": _normalize_location(location) if location else None,
        "description": raw.get("description"),
        "estimated_cost": _as_int(raw.get("estimated_cost", raw.get("cost", raw.get("price"))), 0),
    }


def _normalize_hotel(raw: Any) -> dict[str, Any] | None:
    if raw is None:
        return None
    if isinstance(raw, str):
        return {"name": raw, "address": ""}
    if not isinstance(raw, dict):
        return {"name": str(raw), "address": ""}

    location = raw.get("location")
    rating = raw.get("rating")
    return {
        "name": str(raw.get("name") or "推荐酒店"),
        "address": str(raw.get("address") or ""),
        "location": _normalize_location(location) if location else None,
        "price_range": str(raw.get("price_range") or raw.get("price") or ""),
        "rating": str(rating) if rating is not None else "",
        "distance": str(raw.get("distance") or ""),
        "type": str(raw.get("type") or ""),
        "estimated_cost": _as_int(raw.get("estimated_cost", raw.get("cost")), 0),
    }


def _normalize_weather(raw: Any, fallback_date: str) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {
            "date": fallback_date,
            "day_weather": "晴",
            "night_weather": "多云",
            "day_temp": 25,
            "night_temp": 18,
            "wind_direction": "无风",
            "wind_power": "1级",
        }

    day_weather = (
        raw.get("day_weather")
        or raw.get("weather")
        or raw.get("weather_description")
        or raw.get("condition")
        or "晴"
    )
    night_weather = raw.get("night_weather") or raw.get("night") or day_weather

    return {
        "date": str(raw.get("date") or fallback_date),
        "day_weather": str(day_weather),
        "night_weather": str(night_weather),
        "day_temp": _as_int(raw.get("day_temp", raw.get("temperature", raw.get("day_temperature"))), 25),
        "night_temp": _as_int(raw.get("night_temp", raw.get("night_temperature")), 18),
        "wind_direction": str(raw.get("wind_direction") or raw.get("wind") or "无风"),
        "wind_power": str(raw.get("wind_power") or raw.get("wind_level") or "1级"),
    }


def _normalize_budget(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None

    total_attractions = _as_int(raw.get("total_attractions", raw.get("attractions")), 0)
    total_hotels = _as_int(raw.get("total_hotels", raw.get("hotels")), 0)
    total_meals = _as_int(raw.get("total_meals", raw.get("meals")), 0)
    total_transportation = _as_int(
        raw.get("total_transportation", raw.get("transportation", raw.get("transport"))),
        0,
    )
    total = _as_int(raw.get("total", raw.get("total_budget", raw.get("daily_budget"))), 0)
    if total == 0:
        total = total_attractions + total_hotels + total_meals + total_transportation

    return {
        "total_attractions": total_attractions,
        "total_hotels": total_hotels,
        "total_meals": total_meals,
        "total_transportation": total_transportation,
        "total": total,
    }


def _normalize_day(
    raw: Any,
    index: int,
    request: TripPlanRequest,
    default_date: str,
) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raw = {"description": str(raw)}

    attractions_raw = raw.get("attractions") or raw.get("activities") or raw.get("spots") or []
    if not isinstance(attractions_raw, list):
        attractions_raw = [attractions_raw]

    meals_raw = raw.get("meals") or raw.get("restaurants") or []
    if not isinstance(meals_raw, list):
        meals_raw = [meals_raw]

    return {
        "date": str(raw.get("date") or default_date),
        "day_index": _as_int(raw.get("day_index"), index),
        "description": str(raw.get("description") or raw.get("summary") or f"第{index + 1}天行程"),
        "transportation": str(raw.get("transportation") or request.transportation),
        "accommodation": str(raw.get("accommodation") or request.accommodation),
        "hotel": _normalize_hotel(raw.get("hotel")),
        "attractions": [
            _normalize_attraction(item, request.city, idx)
            for idx, item in enumerate(attractions_raw)
        ],
        "meals": [_normalize_meal(item, idx) for idx, item in enumerate(meals_raw)],
    }


def _date_for_day(request: TripPlanRequest, index: int) -> str:
    from datetime import datetime, timedelta

    try:
        start = datetime.strptime(request.start_date, "%Y-%m-%d")
        return (start + timedelta(days=index)).strftime("%Y-%m-%d")
    except ValueError:
        return request.start_date


def normalize_trip_plan_payload(payload: dict[str, Any], request: TripPlanRequest) -> dict[str, Any]:
    """Coerce common LLM output shapes into TripPlan-compatible dict."""
    days_raw = payload.get("days") or payload.get("itinerary") or payload.get("day_plans") or []
    if not isinstance(days_raw, list):
        days_raw = [days_raw]

    weather_raw = payload.get("weather_info") or payload.get("weather") or []
    if not isinstance(weather_raw, list):
        weather_raw = [weather_raw]

    days = [
        _normalize_day(day, idx, request, _date_for_day(request, idx))
        for idx, day in enumerate(days_raw)
    ]

    weather_info = [
        _normalize_weather(
            w,
            days[i]["date"] if i < len(days) else _date_for_day(request, i),
        )
        for i, w in enumerate(weather_raw)
    ]

    if not weather_info and days:
        weather_info = [_normalize_weather({}, day["date"]) for day in days]

    return {
        "city": str(payload.get("city") or request.city),
        "start_date": str(payload.get("start_date") or request.start_date),
        "end_date": str(payload.get("end_date") or request.end_date),
        "days": days,
        "weather_info": weather_info,
        "overall_suggestions": str(
            payload.get("overall_suggestions")
            or payload.get("suggestions")
            or payload.get("summary")
            or "祝旅途愉快！"
        ),
        "budget": _normalize_budget(payload.get("budget")),
    }
