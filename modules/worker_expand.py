# modules/worker_expand.py

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

WORKER_PATH = "/ceph_data/yeonwoo/models/qwen2.5-14b"
DEVICE = "cuda:2"

tokenizer_worker = AutoTokenizer.from_pretrained(WORKER_PATH)

worker_model = AutoModelForCausalLM.from_pretrained(
    WORKER_PATH,
    torch_dtype="auto"
).to(DEVICE)


def expand_query(query: str) -> str:
    prompt = (
        "아래 질문을 FAISS 검색 성능이 최대가 되도록 재작성하세요.\n"
        "규칙:\n"
        "1) 문장 금지. 불용어 금지.\n"
        "2) 핵심 명사, 전공 용어, 행정 용어만 나열.\n"
        "3) 단어 수는 3~7개. 쉼표, 문장부호 금지.\n"
        "4) 예시:\n"
        "   전과 신청 자격 → 전과 신청 자격 기준 학점 수료 요건\n"
        "   장학금 신청 언제 → 장학금 신청 기간 일정 기준\n"
        "\n"
        f"질문: {query}\n"
        "검색어:"
    )

    inputs = tokenizer_worker(prompt, return_tensors="pt").to(DEVICE)

    output = worker_model.generate(
        **inputs,
        max_new_tokens=32,
        do_sample=False
    )

    generated = tokenizer_worker.decode(output[0], skip_special_tokens=True)

    # 프롬프트 제거
    if "검색어:" in generated:
        generated = generated.split("검색어:", 1)[1].strip()

    # 여러 줄이면 첫 줄만
    expanded = generated.splitlines()[0].strip()

    # 너무 짧은 경우 또는 이상한 경우 fall-back
    if len(expanded.split()) < 2:
        expanded = query

    print(f"[WORKER DEBUG] 확장 검색어: {expanded}")
    return expanded
