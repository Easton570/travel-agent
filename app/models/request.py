from pydantic import BaseModel, Field


class TripPlanRequest(BaseModel):
    city: str
    start_date: str
    end_date: str
    days: int
    preferences: str = "热门景点"
    budget: str = "中等"
    transportation: str = "公共交通"
    accommodation: str = "舒适型"
