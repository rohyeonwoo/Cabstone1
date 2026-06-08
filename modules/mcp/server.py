import asyncio
import logging
from typing import Any, Dict, List, Optional

import kakao
import food  # 👈 [추가됨] 학식 크롤링 모듈 임포트
import food2
import food3
import food4
# bus 모듈은 핸들러 내부에서 임포트 (기존 스타일 유지)

from mcp.server.models import InitializationOptions
import mcp.types as types
from mcp.server import NotificationOptions, Server
import mcp.server.stdio

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("jeju-uni-server")

server = Server("jeju-uni-bot")

# ---------------------------
# 1) Tools 목록 등록
# ---------------------------
@server.list_tools()
async def handle_list_tools() -> List[types.Tool]:
    tools: List[types.Tool] = [
        # [기존] 실시간 도착 정보
        types.Tool(
            name="get_bus_info",
            description="제주대학교 셔틀버스(A, B)가 언제 오는지(남은 시간) 조회합니다.",
            inputSchema={
                "type": "object",
                "properties": {
                    "route_name": {"type": "string", "enum": ["A", "B"], "description": "노선명"}
                },
                "required": ["route_name"]
            },
        ),
        # [기존] 전체 시간표 조회 도구
        types.Tool(
            name="get_bus_timetable",
            description="제주대학교 셔틀버스(A, B)의 전체 시간표를 조회합니다.",
            inputSchema={
                "type": "object",
                "properties": {
                    "route_name": {"type": "string", "enum": ["A", "B"], "description": "노선명"}
                },
                "required": ["route_name"]
            },
        ),
        # 👇 [추가됨] 학식 메뉴 조회 도구
        types.Tool(
            name="get_cafeteria_menu",
            description="오늘의 제주대학교 학식(백록관) 메뉴를 조회합니다.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "식당 이름 (선택사항)"}
                }
            },
        ),
        types.Tool(
            name="get_cafeteria_menu2",
            description="오늘의 제주대학교 학식(사라캠) 메뉴를 조회합니다.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "식당 이름 (선택사항)"}
                }
            },
        ),
        types.Tool(
            name="get_cafeteria_menu3",
            description="오늘의 제주대학교 학식(학생생활관 6호관) 메뉴를 조회합니다.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "식당 이름 (선택사항)"}
                }
            },
        ),
        # ... (나머지 도구들은 기존과 동일) ...
        types.Tool(
            name="search_place",
            description="키워드로 제주대 주변 장소 검색",
            inputSchema={
                "type": "object",
                "properties": {
                    "keyword": {"type": "string"},
                    "category": {"type": "string", "enum": list(kakao.CATEGORY_MAP.keys()) + [None]},
                    "radius": {"type": "integer", "default": 2000},
                    "top_n": {"type": "integer", "default": 10}
                },
                "required": ["keyword"]
            },
        ),
        types.Tool(
            name="search_place_detail",
            description="특정 상호의 상세 정보(주소, 전화번호 등) 검색",
            inputSchema={
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"]
            },
        ),
        types.Tool(
             name="search_bus_stations",
             description="제주대 주변 버스 정류장 검색",
             inputSchema={
                 "type": "object",
                 "properties": { "top_n": {"type": "integer", "default": 5} }
             }
        ),
        types.Tool(
            name="keyword_autocomplete",
            description="키워드 자동완성",
            inputSchema={
                "type": "object",
                "properties": {"keyword": {"type": "string"}},
                "required": ["keyword"]
            }
        ),
        types.Tool(
            name="search_category_top",
            description="카테고리별 장소 검색",
            inputSchema={
                "type": "object",
                "properties": {
                    "category": {"type": "string", "enum": list(kakao.CATEGORY_MAP.keys())},
                    "top_n": {"type": "integer", "default": 5},
                    "radius": {"type": "integer", "default": 2000}
                },
                "required": ["category"]
            },
        ),
        types.Tool(
            name="search_parking",
            description="주차장 검색",
            inputSchema={
                "type": "object",
                "properties": {"radius": {"type": "integer", "default": 2000}}
            }
        ),
        types.Tool(
            name="search_restaurants",
            description="음식점 검색",
            inputSchema={
                "type": "object",
                "properties": {"top_n": {"type": "integer", "default": 10}, "radius": {"type": "integer", "default": 2000}}
            }
        ),
        types.Tool(
            name="get_menu_professor",
            description="제주대학교 '교수회관' 식당의 메뉴와 운영시간을 조회합니다.",
            inputSchema={
                "type": "object",
                "properties": {}, # 인자 없음 (단순 호출)
            },
        ),
        types.Tool(
            name="get_menu_dorm1",
            description="제주대학교 '학생생활관 1호관(기숙사)' 식당의 메뉴를 조회합니다.",
            inputSchema={
                "type": "object",
                "properties": {}, # 인자 없음
            },
        ),
        types.Tool(
            name="quick_search",
            description="빠른 카테고리 검색",
            inputSchema={
                "type": "object",
                "properties": {"category_name": {"type": "string"}},
                "required": ["category_name"]
            }
        ),
        types.Tool(
            name="get_coords",
            description="좌표 검색",
            inputSchema={
                "type": "object",
                "properties": {"place_name": {"type": "string"}},
                "required": ["place_name"]
            }
        ),
        types.Tool(
            name="get_jejunu_landmark",
            description="랜드마크 좌표 검색",
            inputSchema={
                "type": "object",
                "properties": {"name": {"type": "string"}},
                "required": ["name"]
            }
        )
    ]
    return tools

# ---------------------------
# 2) Tool 실행 로직
# ---------------------------
@server.call_tool()
async def handle_call_tool(
    name: str, arguments: Optional[Dict[str, Any]]
) -> List[types.TextContent]:
    logger.info("Call tool: %s with args: %s", name, arguments)
    args = arguments or {}

    try:
        if name == "get_bus_info":
            # 기존: 남은 시간(분) 조회
            route = args.get("route_name")
            import bus
            if route == "A":
                result = bus.get_minutes_until_next_A()
            elif route == "B":
                result = bus.get_minutes_until_next_B()
            else:
                result = "잘못된 노선입니다."
            return [types.TextContent(type="text", text=str(result))]

        # 기존: 전체 시간표 조회 핸들러
        elif name == "get_bus_timetable":
            route = args.get("route_name")
            import bus
            if route == "A":
                # bus.py에 있는 시간표 텍스트 반환 함수 호출
                result = bus.get_A_timetable_text()
            elif route == "B":
                result = bus.get_B_timetable_text()
            else:
                result = "잘못된 노선입니다. A 또는 B를 입력하세요."
            return [types.TextContent(type="text", text=str(result))]

        # 👇 [추가됨] 학식 메뉴 핸들러
        elif name == "get_cafeteria_menu":
            # 인자가 무엇이든 현재 food.py는 오늘 메뉴를 가져오므로 바로 호출
            result = food.get_today_menu()
            return [types.TextContent(type="text", text=str(result))]

        elif name == "get_cafeteria_menu2":
            # 인자가 무엇이든 현재 food.py는 오늘 메뉴를 가져오므로 바로 호출
            result = food2.get_today_menu()
            return [types.TextContent(type="text", text=str(result))]
        
        elif name == "get_cafeteria_menu3":
            # 인자가 무엇이든 현재 food.py는 오늘 메뉴를 가져오므로 바로 호출
            result = food3.get_today_menu()
            return [types.TextContent(type="text", text=str(result))]
        
        elif name == "get_menu_professor":
            result = food4.get_menu_professor()
            return [types.TextContent(type="text", text=str(result))]

        elif name == "get_menu_dorm1":
            result = food4.get_menu_dorm1()
            return [types.TextContent(type="text", text=str(result))]
        
        # ... (나머지 기존 핸들러들은 그대로 유지) ...
        elif name == "search_place":
            keyword = args.get("keyword", "").strip()
            category = args.get("category")
            radius = int(args.get("radius", 2000))
            top_n = int(args.get("top_n", 10))
            if not keyword:
                return [types.TextContent(type="text", text="검색어가 없습니다.")]
            raw = kakao.search_around_jeju_uni(keyword, category=category, radius=radius)
            return [types.TextContent(type="text", text=raw)]

        elif name == "search_place_detail":
            name_kw = args.get("name")
            result = kakao.search_place_by_name(name_kw)
            return [types.TextContent(type="text", text=result)]

        elif name == "search_category_top":
            category = args.get("category")
            top_n = int(args.get("top_n", 5))
            radius = int(args.get("radius", 2000))
            result = kakao.search_category_top(category, top_n=top_n, radius=radius)
            return [types.TextContent(type="text", text=result)]

        elif name == "search_parking":
            radius = int(args.get("radius", 2000))
            result = kakao.search_parking(radius=radius)
            return [types.TextContent(type="text", text=result)]

        elif name == "search_bus_stations":
            top_n = int(args.get("top_n", 5))
            result = kakao.search_bus_stations(top_n=top_n)
            return [types.TextContent(type="text", text=result)]

        elif name == "search_restaurants":
            top_n = int(args.get("top_n", 10))
            result = kakao.search_restaurants(top_n=top_n)
            return [types.TextContent(type="text", text=result)]

        elif name == "keyword_autocomplete":
            keyword = args.get("keyword", "")
            result = kakao.keyword_autocomplete(keyword)
            return [types.TextContent(type="text", text=result)]

        elif name == "quick_search":
            category_name = args.get("category_name")
            result = kakao.quick_search(category_name)
            return [types.TextContent(type="text", text=result)]

        elif name == "get_coords":
            place_name = args.get("place_name")
            result = kakao.get_coords(place_name)
            return [types.TextContent(type="text", text=result)]

        elif name == "get_jejunu_landmark":
            name_val = args.get("name")
            result = kakao.get_jejunu_landmark(name_val)
            return [types.TextContent(type="text", text=result)]

        else:
            return [types.TextContent(type="text", text=f"Unknown tool: {name}")]

    except Exception as e:
        logger.exception("Tool 실행 중 예외 발생")
        return [types.TextContent(type="text", text=f"툴 실행 중 오류가 발생했습니다: {str(e)}")]

async def main():
    logger.info("Starting MCP Jeju Uni Server...")
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="jeju-uni-server",
                server_version="0.2.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Server terminated by user.")