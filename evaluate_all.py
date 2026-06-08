# evaluate_all.py
import json
from modules.pipeline import ask, route_question
from modules.mcp.kakao import run_kakao_tool
from modules.mcp.bus import run_bus_tool
from modules.mcp.food import get_today_menu

from evaluate_rag import evaluate_rag_quality  # 기존 RAG 평가 함수 재사용

from setproctitle import setproctitle

setproctitle("rohyeonwoo")


# ============================================================
# 🔧 MCP 출력 정규화 도우미
# ============================================================

def normalize_output(obj):
    """dict → json 문자열 변환, 문자열이면 그대로"""
    if isinstance(obj, dict):
        return json.dumps(obj, ensure_ascii=False)
    return str(obj)


# ============================================================
# 🔥 1) Router Accuracy 평가
# ============================================================

ROUTER_TESTS = [
    ("정문에서 가장 가까운 카페 알려줘", "mcp"),
    ("A코스 다음 버스 언제와?", "mcp"),
    ("전과 신청 자격 알려줘", "rag"),
    ("수강신청 정정 기간 알려줘", "rag"),
]

def test_router():
    correct = 0
    for q, gold in ROUTER_TESTS:
        pred = route_question(q)
        if pred == gold:
            correct += 1
    return correct / len(ROUTER_TESTS)


# ============================================================
# 🔥 2) MCP 평가 – Kakao
# ============================================================

def test_mcp_kakao():
    q = "정문에서 가장 가까운 카페 알려줘"
    out = run_kakao_tool(q)
    out_norm = normalize_output(out)

    ok = ("카페" in out_norm.lower()) or ("coffee" in out_norm.lower())

    return ok, out


# ============================================================
# 🔥 3) MCP 평가 – Bus
# ============================================================

def test_mcp_bus_next():
    q = "A코스 다음 버스 몇 분 후야?"
    out = run_bus_tool(q).lower()

    ok = ("분" in out) or ("출발" in out)
    return ok, out


def test_mcp_bus_timetable():
    q = "B코스 시간표 보여줘"
    out = run_bus_tool(q)

    ok = ("회차" in out) and ("정문" in out)
    return ok, out


# ============================================================
# 🔥 4) MCP 평가 – Food(학식)
# ============================================================

def test_mcp_food():
    q = "오늘 학식 뭐야?"
    out = get_today_menu()
    out_norm = normalize_output(out)

    ok = ("학식" in out_norm.lower()) or ("메뉴" in out_norm.lower())
    return ok, out


# ============================================================
# 🔥 5) 전체 평가 실행
# ============================================================

def main():
    print("====================================================")
    print("                FULL SYSTEM EVALUATION")
    print("====================================================")

    # ---------------------------------------------------------
    # 1. Router 평가
    # ---------------------------------------------------------
    print("\n[1] Router Accuracy 평가…")
    router_acc = test_router()
    print(f" → Router Accuracy = {router_acc}")

    # ---------------------------------------------------------
    # 2. RAG 평가
    # ---------------------------------------------------------
    print("\n[2] RAG 품질 평가…")
    rag_scores = evaluate_rag_quality()  # (STS, faithfulness, semantic_acc)

    print(f" → Semantic Similarity: {rag_scores['semantic_similarity']}")
    print(f" → Faithfulness: {rag_scores['faithfulness']}")
    print(f" → Semantic Accuracy: {rag_scores['semantic_accuracy']}")

    # ---------------------------------------------------------
    # 3. MCP 평가
    # ---------------------------------------------------------
    print("\n[3] MCP 평가…")

    kakao_ok, kakao_out = test_mcp_kakao()
    print("\n[KakaoMap]")
    print("PASS" if kakao_ok else "FAIL")
    print(kakao_out)

    bus_ok1, bus_out1 = test_mcp_bus_next()
    print("\n[Bus - Next Bus]")
    print("PASS" if bus_ok1 else "FAIL")
    print(bus_out1)

    bus_ok2, bus_out2 = test_mcp_bus_timetable()
    print("\n[Bus - Timetable]")
    print("PASS" if bus_ok2 else "FAIL")
    print(bus_out2)

    food_ok, food_out = test_mcp_food()
    print("\n[Food]")
    print("PASS" if food_ok else "FAIL")
    print(food_out)

    # MCP 전체 성능
    mcp_pass = sum([kakao_ok, bus_ok1, bus_ok2, food_ok])
    mcp_acc = mcp_pass / 4

    # ---------------------------------------------------------
    # 💯 종합 출력
    # ---------------------------------------------------------
    print("\n====================================================")
    print("                    SUMMARY")
    print("====================================================")
    print(f"Router Accuracy: {router_acc:.2f}")
    print(f"RAG Semantic Similarity: {rag_scores['semantic_similarity']:.3f}")
    print(f"RAG Faithfulness: {rag_scores['faithfulness']:.3f}")
    print(f"RAG Semantic Accuracy: {rag_scores['semantic_accuracy']:.3f}")
    print(f"MCP Accuracy: {mcp_acc:.2f}")
    print("====================================================")


if __name__ == "__main__":
    main()
