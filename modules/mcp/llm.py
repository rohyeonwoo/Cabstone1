import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL_PATH = r"/ceph_data/yeonwoo/models/qwen2.5-14b"

device = "cuda" if torch.cuda.is_available() else "cpu"

tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)

if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

dtype = torch.float16 if device == "cuda" else torch.float32

model = AutoModelForCausalLM.from_pretrained(
    MODEL_PATH,
    torch_dtype=dtype
).to(device)

model.eval()


def generate(prompt: str, max_new_tokens: int = 256):
    """시스템/사용자 태그 없이 깔끔한 답변 전용 생성기."""
    inputs = tokenizer(prompt, return_tensors="pt").to(device)

    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            temperature=0.0,  # RAG/MCP 후처리 안정성 극대화
            pad_token_id=tokenizer.pad_token_id,
        )

    # 전체 출력에서 prompt를 제거하지 않고, eos 기준으로만 clean
    out = tokenizer.decode(outputs[0], skip_special_tokens=True)
    return out


# ---------------------------
# 일반 일반 질의 응답 (RAG 라우터용 LLM)
# ---------------------------

GENERAL_SYSTEM_PROMPT = (
    "당신은 제주대학교 정보를 정확하게 제공하는 AI입니다. "
    "불필요한 설명 없이 답변만 출력하세요."
)

def answer_general(user_query: str) -> str:

    prompt = (
        f"{GENERAL_SYSTEM_PROMPT}\n\n"
        f"질문: {user_query}\n"
        f"답변:"
    )

    return generate(prompt).split("답변:")[-1].strip()


# ---------------------------
# MCP 후처리용 답변
# ---------------------------

def answer_with_mcp(user_query: str, tool_name: str, tool_output: str) -> str:
    prompt = (
        f"{GENERAL_SYSTEM_PROMPT}\n\n"
        f"아래는 MCP 도구의 실행 결과입니다.\n\n"
        f"[도구: {tool_name}]\n{tool_output}\n\n"
        f"사용자 질문: {user_query}\n"
        f"도구 결과를 반영하여 자연스럽게 답변하세요.\n\n"
        f"답변:"
    )

    return generate(prompt).split("답변:")[-1].strip()
