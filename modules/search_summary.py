# modules/search_summary.py

import json
import re
from transformers import AutoTokenizer, AutoModelForCausalLM
import torch

# Worker LLM: Qwen2.5-14B
WORKER_PATH = "/ceph_data/yeonwoo/models/qwen2.5-14b"

worker_tokenizer = AutoTokenizer.from_pretrained(
    WORKER_PATH, trust_remote_code=True
)
worker_model = AutoModelForCausalLM.from_pretrained(
    WORKER_PATH,
    torch_dtype="auto",
    device_map="auto",
    trust_remote_code=True
)

def worker_generate(text, max_new_tokens=128):
    messages = [
        {"role": "system", "content":
            "너는 검색엔진을 위한 전문 키워드 추출기이다. "
            "절대 문장을 생성하지 말고, 핵심 단어만 JSON 형식으로 출력해라."
        },
        {"role": "user", "content": text}
    ]

    prompt = worker_tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )

    inputs = worker_tokenizer(prompt, return_tensors="pt").to("cuda:0")
    input_len = inputs.input_ids.shape[1]

    output = worker_model.generate(
        **inputs,
        max_new_tokens=max_new_tokens,
        do_sample=False,
        eos_token_id=worker_tokenizer.eos_token_id
    )

    gen = output[0][input_len:]
    return worker_tokenizer.decode(gen, skip_special_tokens=True).strip()

def extract_json(text: str):
    """모델 출력에서 JSON만 깔끔하게 추출 (이전 논의 코드)"""
    # LLM 응답 전체에서 첫 번째 {부터 마지막 }까지 추출 시도
    json_match = re.search(r"\{.*\}", text.strip(), re.DOTALL)
    if not json_match:
        return None
    try:
        # 추출된 문자열을 파싱
        return json.loads(json_match.group())
    except:
        # 파싱 실패 (JSON 형식이 맞지 않음)
        return None

def build_search_summary(item: dict) -> str:
    """
    검색용 키워드 기반 summary 생성 (문장 요약 금지).
    → LLM은 keyword만 뽑고
    → search_summary는 단어 나열 + 카테고리/학과명 기반 rule-based 확장
    """

    # 1) 원문 텍스트 확보
    if item.get("text"):
        base_text = item["text"]
    else:
        base_text = "\n".join([f"{k}: {v}" for k, v in item.items()])

    # 2) LLM에게 '키워드만' 추출하도록 요청
    instruction = (
        "다음 문서에서 중요한 키워드만 5~12개 정도 추출해라. "
        "문장 생성 금지. JSON으로만 출력해라.\n\n"
        "반환 형식: {\"keywords\": [\"키워드1\", \"키워드2\", ...]}\n\n"
        f"문서:\n{base_text}"
    )

    raw = worker_generate(instruction, max_new_tokens=196)

    # 3) JSON 파싱 (extract_json 사용)
    keywords = []
    
    # 🚨 수정: raw 대신 extract_json 사용
    data = extract_json(raw) 
    
    if data:
        keywords = data.get("keywords", [])

    # 4) 추가 rule-based 키워드(검색 강화)
    rule_keywords = []

    if "category" in item:
        rule_keywords.append(item["category"])

    for k in ["college", "department", "major"]:
        if k in item:
            rule_keywords.append(item[k])

    # 5) 최종 search_summary 구성
    final_keywords = list(dict.fromkeys(keywords + rule_keywords))  # 중복 제거
    
    return " ".join(final_keywords)
