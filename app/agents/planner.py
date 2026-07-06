from app.agents.plan_normalizer import normalize_trip_plan_payload
from app.agents.prompts import (
    ATTRACTION_AGENT_PROMPT,
    HOTEL_AGENT_PROMPT,
    PLANNER_PROMPT,
    WEATHER_AGENT_PROMPT,
)
from app.agents.simple_agent import HelloAgentsLLM, SimpleAgent
from app.config import require_llm_api_key
from app.models.request import TripPlanRequest
from app.models.schemas import TripPlan
from app.tools.mcp_tools import create_amap_mcp_tool


class TripPlannerAgent:
    def __init__(self):
        require_llm_api_key()
        self.llm = HelloAgentsLLM()

        # 创建共享的MCP工具实例(只创建一次)
        self.mcp_tool = create_amap_mcp_tool()

        # 创建多个Agent,共享同一个MCP工具
        self.attraction_agent = SimpleAgent(
            name="AttractionSearchAgent",
            llm=self.llm,
            system_prompt=ATTRACTION_AGENT_PROMPT,
        )
        self.attraction_agent.add_tool(self.mcp_tool)  # 共享

        self.weather_agent = SimpleAgent(
            name="WeatherQueryAgent",
            llm=self.llm,
            system_prompt=WEATHER_AGENT_PROMPT,
        )
        self.weather_agent.add_tool(self.mcp_tool)  # 共享

        self.hotel_agent = SimpleAgent(
            name="HotelAgent",
            llm=self.llm,
            system_prompt=HOTEL_AGENT_PROMPT,
        )
        self.hotel_agent.add_tool(self.mcp_tool)  # 共享

        self.planner_agent = SimpleAgent(
            name="TripPlannerAgent",
            llm=self.llm,
            system_prompt=PLANNER_PROMPT,
            enable_tool_calling=False,
        )

    def plan_trip(self, request: TripPlanRequest) -> TripPlan:
        for agent in (
            self.attraction_agent,
            self.weather_agent,
            self.hotel_agent,
            self.planner_agent,
        ):
            agent.clear_history()

        tool_iters = 5

        # 步骤1: 景点搜索
        attraction_response = self.attraction_agent.run(
            f"请搜索{request.city}的{request.preferences}景点",
            max_tool_iterations=tool_iters,
        )

        # 步骤2: 天气查询
        weather_response = self.weather_agent.run(
            f"请查询{request.city}从{request.start_date}到{request.end_date}的天气",
            max_tool_iterations=tool_iters,
        )

        # 步骤3: 酒店推荐
        hotel_response = self.hotel_agent.run(
            f"请搜索{request.city}的{request.accommodation}酒店",
            max_tool_iterations=tool_iters,
        )

        # 步骤4: 整合生成计划
        planner_query = self._build_planner_query(
            request, attraction_response, weather_response, hotel_response
        )
        planner_response = self.planner_agent.run(planner_query)

        # 步骤5: 解析JSON（失败时让 planner 修正一次）
        try:
            trip_plan = self._parse_trip_plan(planner_response, request)
        except ValueError as first_error:
            fix_prompt = f"""
上一次输出的 JSON 无法通过 schema 校验。
错误: {first_error}

请重新输出完整、合法的 JSON，严格使用以下字段名:
- days[].day_index, days[].attractions[].visit_duration, days[].attractions[].location.longitude/latitude
- days[].meals[].type (breakfast/lunch/dinner/snack)
- weather_info[].day_weather, night_weather, day_temp, night_temp, wind_direction, wind_power
- budget.total_attractions, total_hotels, total_meals, total_transportation, total

只返回 JSON，不要 markdown，不要解释。

原始输出:
{planner_response[:4000]}
"""
            self.planner_agent.clear_history()
            planner_response = self.planner_agent.run(fix_prompt)
            trip_plan = self._parse_trip_plan(planner_response, request)

        return trip_plan

    def _build_planner_query(
        self,
        request: TripPlanRequest,
        attraction_response: str,
        weather_response: str,
        hotel_response: str
    ) -> str:
        """构建规划Agent的查询"""
        return f"""
请根据以下信息生成{request.city}的{request.days}日旅行计划:

**用户需求:**
- 目的地: {request.city}
- 日期: {request.start_date} 至 {request.end_date}
- 天数: {request.days}天
- 偏好: {request.preferences}
- 预算: {request.budget}
- 交通方式: {request.transportation}
- 住宿类型: {request.accommodation}

**景点信息:**
{attraction_response}

**天气信息:**
{weather_response}

**酒店信息:**
{hotel_response}

请生成详细的旅行计划,包括每天的景点安排、餐饮推荐、住宿信息和预算明细。

**重要: 只返回一个合法的 JSON 对象，不要用 markdown 代码块，不要添加任何解释文字。**

字段必须严格使用以下结构（示例）:
{{
  "city": "{request.city}",
  "start_date": "{request.start_date}",
  "end_date": "{request.end_date}",
  "overall_suggestions": "字符串",
  "budget": {{
    "total_attractions": 0, "total_hotels": 0, "total_meals": 0,
    "total_transportation": 0, "total": 0
  }},
  "weather_info": [{{
    "date": "YYYY-MM-DD", "day_weather": "晴", "night_weather": "多云",
    "day_temp": 28, "night_temp": 20, "wind_direction": "东南风", "wind_power": "2级"
  }}],
  "days": [{{
    "date": "YYYY-MM-DD", "day_index": 0,
    "description": "当日描述", "transportation": "公共交通", "accommodation": "酒店",
    "attractions": [{{
      "name": "景点名", "address": "地址",
      "location": {{"longitude": 116.4, "latitude": 39.9}},
      "visit_duration": 120, "description": "描述", "ticket_price": 60
    }}],
    "meals": [{{"type": "breakfast", "name": "餐厅名", "estimated_cost": 30}}]
  }}]
}}
"""

    def _parse_trip_plan(self, planner_response: str, request: TripPlanRequest) -> TripPlan:
        import json
        import re

        from pydantic import ValidationError

        text = planner_response.strip()
        fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
        if fenced:
            text = fenced.group(1).strip()
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1:
            raise ValueError(
                "Planner did not return JSON. Response preview: "
                + planner_response[:300]
            )
        text = text[start : end + 1]

        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON from planner: {exc}. Preview: {text[:300]}") from exc

        payload.setdefault("city", request.city)
        payload.setdefault("start_date", request.start_date)
        payload.setdefault("end_date", request.end_date)
        payload.setdefault("overall_suggestions", "祝旅途愉快！")

        payload = normalize_trip_plan_payload(payload, request)

        try:
            return TripPlan.model_validate(payload)
        except ValidationError as exc:
            error_count = exc.error_count()
            samples = "; ".join(
                f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}"
                for err in exc.errors()[:5]
            )
            raise ValueError(
                f"Trip plan validation failed ({error_count} errors). Examples: {samples}"
            ) from exc
