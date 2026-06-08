# modules/pipeline.py

from modules.main_llm import generate_answer
from modules.vectordb_faiss import search_docs, load_faiss

from modules.mcp.llm import answer_general, answer_with_mcp
from modules.mcp.bus import run_bus_tool
from modules.mcp.kakao import run_kakao_tool
from modules.mcp.food import run_food_tool


# ---------------------------------------------------------
# 🔹 1) MCP Router
# ---------------------------------------------------------
def run_mcp_tools(question: str):
    q = question.lower()

    if any(k in q for k in ["버스", "정류장", "몇 분", "도착"]):
        return ("bus", run_bus_tool(question))

    if any(k in q for k in ["카페", "편의점", "식당", "근처"]):
        return ("kakao", run_kakao_tool(question))

    if any(k in q for k in ["밥", "맛집", "점심"]):
        return ("food", run_food_tool(question))

    return ("none", None)


# ---------------------------------------------------------
# 🔹 2) RAG/MCP Router
# ---------------------------------------------------------
def route_question(question: str):
    q = question.lower()

    # Rule-based 우선
    if any(k in q for k in ["카페", "편의점", "식당", "근처", "맛집"]):
        return "mcp"
    if any(k in q for k in ["버스", "정류장", "몇 분", "도착"]):
        return "mcp"

    # LLM 판단
    prompt = f"""
    다음 질문을 rag/mcp/both/none 중 하나로 분류해라.
    질문: {question}
    라벨만 출력:
    """
    label = answer_general(prompt).strip().lower()

    if label not in ["rag", "mcp", "both", "none"]:
        label = "rag"

    return label


# ---------------------------------------------------------
# 🔹 3) Retrieval — Worker 제거 ✨
# ---------------------------------------------------------
def retrieve_simple(question, docs, index, topk=5):
    """
    원래 잘 나왔던 기본 검색 방식 사용.
    """
    return search_docs(question, index, docs, topk=topk)


# ---------------------------------------------------------
# 🔹 4) 최종 ask() 함수
# ---------------------------------------------------------
def ask(question: str, docs=None, index=None, use_worker=True):
    route = route_question(question)

    # 📌 ① RAG
    if route == "rag":
        docs, index = load_faiss()
        retrieved = retrieve_simple(question, docs, index, topk=5)
        return generate_answer(question, retrieved)

    # 📌 ② MCP
    if route == "mcp":
        tool_name, tool_output = run_mcp_tools(question)

        if tool_name == "none":
            return "해당 질문은 MCP 도구로 처리할 수 없습니다."

        return answer_with_mcp(question, tool_name, tool_output)

    # 📌 ③ both
    if route == "both":
        docs, index = load_faiss()
        retrieved = retrieve_simple(question, docs, index, topk=5)
        rag_ans = generate_answer(question, retrieved)

        tool_name, tool_output = run_mcp_tools(question)

        combo_prompt = f"""
        학사 정보:
        {rag_ans}

        실시간 정보:
        {tool_output}

        두 정보를 종합하여 정확한 답변을 작성하라.
        """

        return answer_general(combo_prompt)

    # 📌 ④ none
    return "해당 질문에 대한 정보를 찾을 수 없습니다."


# ---------------------------------------------------------
# 🔹 5) 평가용 ask_no_worker — worker 제거 버전
# ---------------------------------------------------------
def ask_no_worker(question, retrieved=None, index=None, docs=None):
    """
    평가 전용: MCP 제외 / worker 제외.
    """
    if retrieved is not None:
        return generate_answer(question, retrieved)

    if docs is None:
        docs, index = load_faiss()

    retrieved = retrieve_simple(question, docs, index, topk=5)
    return generate_answer(question, retrieved)
