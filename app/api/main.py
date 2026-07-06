import asyncio
import logging
import os
from functools import lru_cache

from app.agents.planner import TripPlannerAgent
from app.config import get_settings
from app.models.schemas import TripPlan, TripPlanRequest
from app.services.unsplash_service import UnsplashService, get_unsplash_service_cached, is_unsplash_enabled
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

logger = logging.getLogger(__name__)

app = FastAPI(title="Travel Agent API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@lru_cache
def get_trip_planner_agent() -> TripPlannerAgent:
    return TripPlannerAgent()


@lru_cache
def get_unsplash_service() -> UnsplashService | None:
    settings = get_settings()
    if not settings.unsplash_access_key or not is_unsplash_enabled():
        return None
    return get_unsplash_service_cached(settings.unsplash_access_key)


def enrich_attraction_images(trip_plan: TripPlan, unsplash: UnsplashService) -> TripPlan:
    """Post-process: attach Unsplash images (best-effort, never raises)."""
    max_images = int(os.getenv("UNSPLASH_MAX_IMAGES", "8"))
    max_failures = int(os.getenv("UNSPLASH_MAX_FAILURES", "3"))
    failures = 0
    enriched = 0

    for day in trip_plan.days:
        for attraction in day.attractions:
            if attraction.image_url or enriched >= max_images:
                continue
            if failures >= max_failures:
                logger.warning(
                    "Unsplash skipped remaining attractions after %d failures (network/SSL?)",
                    failures,
                )
                return trip_plan

            query = f"{attraction.name} {trip_plan.city}"
            try:
                url = unsplash.get_photo_url(query)
                if url:
                    attraction.image_url = url
                    enriched += 1
                else:
                    failures += 1
            except Exception as exc:
                failures += 1
                logger.warning("Unsplash enrich failed for %r: %s", query, type(exc).__name__)

    return trip_plan


async def generate_trip_plan(request: TripPlanRequest) -> TripPlan:
    try:
        trip_plan = await asyncio.to_thread(get_trip_planner_agent().plan_trip, request)
    except RuntimeError as exc:
        logger.exception("Configuration error")
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        logger.exception("Planner output error")
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Trip planning failed")
        raise HTTPException(status_code=500, detail=f"Trip planning failed: {exc}") from exc

    unsplash = get_unsplash_service()
    if unsplash is not None:
        trip_plan = await asyncio.to_thread(enrich_attraction_images, trip_plan, unsplash)

    return trip_plan


@app.get("/")
async def root():
    return {
        "message": "Travel Agent API is running",
        "docs": "/docs",
        "plan_endpoint": "POST /api/trip/plan",
        "frontend": "Run `npm run dev` in frontend/ → http://localhost:5173",
    }


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/trip/plan", response_model=TripPlan)
async def create_trip_plan(request: TripPlanRequest) -> TripPlan:
    """
    创建旅行计划

    FastAPI自动：
    1. 验证请求数据(TripPlanRequest)
    2. 验证响应数据(TripPlan)
    3. 生成OpenAPI文档
    """
    trip_plan = await generate_trip_plan(request)
    return trip_plan
