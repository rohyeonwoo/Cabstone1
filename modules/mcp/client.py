import asyncio
import torch
import sys
from transformers import AutoModelForCausalLM, AutoTokenizer
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# ========================================================
# 1. 모델 로드 (기존과 동일)
# ========================================================
MODEL_PATH = r"/home/kdg4609/LLM/jeju_llm_output/final_model"
device = "cpu"

print("모델 로딩 중...", file=sys.stderr)
tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

dtype = torch.float16 if device == "cuda" else torch.float32
model = AutoModelForCausalLM.from_pretrained(MODEL_PATH, torch_dtype=dtype).to(device)
model.eval()
print("모델 로딩 완료!", file=sys.stderr)


def generate_text(prompt: str) -> str:
    inputs = tokenizer(prompt, return_tensors="pt").to(device)
    input_len = inputs.input_ids.shape[1]

    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=256,
            do_sample=True,
            temperature=0.3,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id
        )

    gen = outputs[0][input_len:]
    return tokenizer.decode(gen, skip_special_tokens=True).strip()


# ========================================================
# 2. MCP Client Loop
# ========================================================

async def run_chat_session():
    server_params = StdioServerParameters(
        command="python",
        args=["server.py"],
        env=None
    )

    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            tool_descriptions = "\n".join(
                f"- {t.name}: {t.description}" for t in tools.tools
            )

            print(f"\n[MCP 연결 성공] 발견된 도구:\n{tool_descriptions}\n", file=sys.stderr)
            print("\n사용자> ", end="", flush=True)

            while True:
                user_query = await asyncio.get_event_loop().run_in_executor(
                    None, sys.stdin.readline
                )
                if not user_query: break
                user_query = user_query.strip()
                if not user_query:
                    print("사용자> ", end="", flush=True)
                    continue

                # ---------------------------------------------------------
                # Step 1. 라우팅
                # ---------------------------------------------------------
                routing_prompt = (
                    f"사용 가능한 도구:\n{tool_descriptions}\n\n"
                    "규칙:\n"
                    "1. 버스 남은 시간/배차 질문 -> [TOOL:get_bus_info:A 또는 B]\n"
                    "2. 버스 전체 시간표 질문 -> [TOOL:get_bus_timetable:A 또는 B]\n"
                    "3. 학식, 메뉴, 밥 질문 -> [TOOL:get_cafeteria_menu:전체]\n"
                    "4. 가게 정보 -> [TOOL:search_place_detail:상호명]\n"
                    "5. 일반 검색 -> [TOOL:search_place:키워드]\n\n"
                    "예시:\n"
                    "a버스 몇분 남았어 -> [TOOL:get_bus_info:A]\n"
                    "오늘 학식 뭐야? -> [TOOL:get_cafeteria_menu:전체]\n"
                    "정문 맛집 -> [TOOL:search_place:맛집]\n\n"
                    f"사용자: {user_query}\n"
                    "답변:"
                )

                llm_response = generate_text(routing_prompt)
                final_answer = ""

                # ---------------------------------------------------------
                # Step 2. 도구 실행
                # ---------------------------------------------------------
                if "[TOOL:" in llm_response:
                    try:
                        content = llm_response.split("[TOOL:")[1].split("]")[0]
                        tool_parts = content.split(":", 1)
                        tool_name = tool_parts[0]
                        tool_arg = tool_parts[1].strip() if len(tool_parts) > 1 else ""

                        print(f"📡 MCP 요청 → {tool_name}({tool_arg})", file=sys.stderr)

                        # 인자 매핑
                        args = {}
                        if tool_name in ["get_bus_info", "get_bus_timetable"]:
                            args = {"route_name": tool_arg}
                        elif tool_name == "get_cafeteria_menu":
                            args = {"query": tool_arg}
                        elif tool_name == "search_place_detail":
                            args = {"name": tool_arg}
                        elif tool_name in ["search_place", "keyword_autocomplete"]:
                            args = {"keyword": tool_arg}
                        elif tool_name == "search_category_top":
                            args = {"category": tool_arg}

                        result = await session.call_tool(tool_name, arguments=args)
                        
                        tool_output = "결과 없음"
                        if result.content:
                            tool_output = result.content[0].text
                        
                        print(f"📥 [DEBUG] 도구 반환값(앞부분): {tool_output[:50]}...", file=sys.stderr)

                        # -----------------------------------------------------
                        # Step 3. 긴 데이터 처리 (학식/시간표) - 여기가 핵심 수정됨
                        # -----------------------------------------------------
                        
                        # [변경점] 긴 데이터는 LLM에게 물어보지 않고 코드가 바로 답변을 생성합니다.
                        # 이렇게 하면 "홈페이지 보세요" 같은 헛소리를 원천 차단합니다.
                        direct_output_tools = [
                            "get_bus_timetable", 
                            "get_cafeteria_menu", 
                            "search_place", 
                            "search_category_top",
                            "search_restaurants",
                            "search_parking",
                            "search_bus_stations",
                            "quick_search",
                            "search_place_detail",
                            "get_cafeteria_menu2",
                            "get_cafeteria_menu3",
                            "get_menu_professor",
                            "get_menu_dorm1"    
                        ]

                        if tool_name in direct_output_tools:
                            final_answer = "요청하신 정보는 다음과 같습니다.\n\n" + tool_output
                        
                        else:
                            # 나머지(버스 시간, 장소 검색 등)는 LLM이 예쁘게 말하도록 시킴
                            FINAL_SYSTEM_PROMPT = (
                                "당신은 제주대학교 챗봇입니다. 아래 지시를 따르세요:\n"
                                "1. [검색결과]가 '운행이 종료되었습니다'라면, 핑계를 대지 말고 **'금일 운행이 종료되었습니다'**라고 사실대로 말하세요.\n"
                                "2. 상호명 검색 시 주소, 전화번호를 있는 그대로 읽어주세요.\n"
                                "3. 없는 정보를 지어내지 마세요."
                            )

                            final_prompt = (
                                f"[SYSTEM]\n{FINAL_SYSTEM_PROMPT}\n\n"
                                f"[검색결과]\n{tool_output}\n\n"
                                f"[사용자]\n{user_query}\n\n"
                                f"[챗봇]\n"
                            )

                            final_answer = generate_text(final_prompt)

                    except Exception as e:
                        final_answer = f"오류 발생: {e}"

                else:
                    final_answer = llm_response

                print(f"챗봇> {final_answer}\n")
                print("사용자> ", end="", flush=True)


if __name__ == "__main__":
    try:
        asyncio.run(run_chat_session())
    except KeyboardInterrupt:
        print("\n종료합니다.")