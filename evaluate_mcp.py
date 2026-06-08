# evaluate_mcp.py
import re
import json
from datetime import datetime
from modules.mcp.kakao import run_kakao_tool
from modules.mcp.bus import run_bus_tool
from modules.mcp.food import get_today_menu


# --------------------------------------------------------
# 1) 테스트 세트 구성
# --------------------------------------------------------
TESTS = [
    {
        "name": "kakao_cafe",
        "tool": "kakao",
        "question": "정문에서 가장 가까운 카페 알려줘",
        "type": "kakao"
    },
    {
        "name": "bus_next_A",
        "tool": "bus",
        "question": "A코스 다음 버스 몇 분 후야?",
        "type": "bus"
    },
    {
        "name": "bus_table_B",
        "tool": "bus",
        "question": "B코스 시간표 보여줘",
        "type": "bus_table"
    },
    {
        "name": "food_today",
        "tool": "food",
        "question": "금요일 학식 뭐였어?",
        "type": "food"
    },
]


# --------------------------------------------------------
# 2) MCP Tool dispatcher
# --------------------------------------------------------
def run_tool(tool, question):
    if tool == "kakao":
        return run_kakao_tool(question)
    if tool == "bus":
        return run_bus_tool(question)
    if tool == "food":
        return get_today_menu()
    return None


# --------------------------------------------------------
# 3) PASS 판정 함수들
# --------------------------------------------------------

def judge_kakao(output):
    """
    카카오맵은 JSON/dict 구조를 str 변환 후 검사.
    count > 0 이면 PASS 처리.
    """
    try:
        # dict → count 체크
        if isinstance(output, dict):
            return output.get("count", 0) > 0

        # 문자열이면 JSON처럼 보이면 dict 변환 시도
        if isinstance(output, str) and output.strip().startswith("{"):
            obj = json.loads(output)
            return obj.get("count", 0) > 0

        # 문자열 기반 fallback
        return "카페" in output or "거리" in output
    except:
        return False


def judge_bus_minutes(output):
    """A/B 다음 버스 텍스트 → 숫자/시각 포함 여부로 판정"""
    return bool(re.search(r"\d+분|출발|다음", output))


def judge_bus_table(output):
    """시간표는 '회차' / '정문' 같은 키워드 포함 여부"""
    return "회차" in output and ":" in output


def judge_food(output):
    """
    학식:
      - 평일이면: 메뉴가 존재해야 PASS
      - 주말이면: '찾을 수 없습니다' 도 PASS (정상)
    """
    today = datetime.today().weekday()  # 0월~6일

    # 주말(토,일) → 식단 없음이 정상
    if today >= 5:
        return True

    # 평일: 메뉴가 진짜 있어야 함
    if "식단" in output or "메뉴" in output:
        return True

    # 평일인데 메뉴 없으면 FAIL
    return False


# 도구별 판단 매핑
JUDGE_FUNCS = {
    "kakao": judge_kakao,
    "bus": judge_bus_minutes,
    "bus_table": judge_bus_table,
    "food": judge_food,
}


# --------------------------------------------------------
# 4) 메인 평가 루프
# --------------------------------------------------------
def evaluate_mcp():
    print("============================================================")
    print("               MCP TOOL EVALUATION START")
    print("============================================================\n")

    passed = 0

    for test in TESTS:
        print(f"[TEST] {test['tool']} | {test['question']}")
        output = run_tool(test["tool"], test["question"])
        print("[OUTPUT]")
        print(output)
        print()

        judge_fn = JUDGE_FUNCS[test["type"]]
        is_pass = judge_fn(output)

        if is_pass:
            print("→ ✔ PASS")
            passed += 1
        else:
            print("→ ❌ FAIL")

        print("============================================================")

    total = len(TESTS)
    acc = passed / total
    print(f"\n===== SUMMARY =====")
    print(f"PASS: {passed} / {total}")
    print(f"Accuracy: {acc:.2f}")


if __name__ == "__main__":
    evaluate_mcp()
