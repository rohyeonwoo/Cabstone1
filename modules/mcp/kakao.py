import requests
from typing import Dict, Any, Optional

KAKAO_API_KEY = "d2a57a7a335d70df11340815bc7d0175"
HEADERS = {"Authorization": f"KakaoAK {KAKAO_API_KEY}"}

BASE_X = "126.56194"
BASE_Y = "33.45499"

CATEGORY_MAP = {
    "카페": "CE7",
    "음식점": "FD6",
    "식당": "FD6",
    "편의점": "CS2",
    "정류장": "SW8",
}


def _search_kakao(query: str, category: Optional[str] = None, limit: int = 5) -> Dict[str, Any]:
    """카카오맵 API 호출 → JSON 반환 (자연어 X)."""

    params = {
        "query": query,
        "x": BASE_X,
        "y": BASE_Y,
        "sort": "distance"
    }

    url = "https://dapi.kakao.com/v2/local/search/keyword.json"

    if category and category in CATEGORY_MAP:
        params["category_group_code"] = CATEGORY_MAP[category]

    res = requests.get(url, headers=HEADERS, params=params, timeout=5)
    data = res.json()

    docs = data.get("documents", [])
    results = []

    for d in docs[:limit]:
        results.append({
            "place_name": d.get("place_name"),
            "distance_m": d.get("distance"),
            "address": d.get("road_address_name"),
            "phone": d.get("phone"),
            "url": d.get("place_url"),
            "category": d.get("category_name")
        })

    return {
        "query": query,
        "category": category,
        "count": len(results),
        "results": results
    }


def run_kakao_tool(question: str) -> Dict[str, Any]:
    """질문을 분석해 적절한 카카오맵 검색을 수행하고 JSON만 반환."""

    q = question.lower()

    # 카페 검색
    if "카페" in q:
        return _search_kakao("카페", "카페")

    # 식당/밥
    if "밥" in q or "식당" in q or "점심" in q or "맛집" in q:
        return _search_kakao("식당", "음식점")

    # 편의점
    if "편의점" in q:
        return _search_kakao("편의점", "편의점")

    # 정류장
    if "정류장" in q:
        return _search_kakao("정류장", "정류장")

    # “근처” + 장소 타입 추론
    if "근처" in q:
        for k in ["카페", "식당", "편의점", "정류장"]:
            if k in q:
                return _search_kakao(k, k)

        return _search_kakao("장소")  # fallback

    # 매칭 안됨 → empty JSON
    return {
        "query": question,
        "category": None,
        "count": 0,
        "results": []
    }
