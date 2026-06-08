# modules/main_llm.py

import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

MAIN_PATH = "/ceph_data/yeonwoo/models/qwen2.5-32b"

tokenizer_main = AutoTokenizer.from_pretrained(
    MAIN_PATH, trust_remote_code=True
)

main_model = AutoModelForCausalLM.from_pretrained(
    MAIN_PATH,
    torch_dtype="auto",
    device_map="auto",
    trust_remote_code=True
)

def generate_answer(question: str, retrieved_docs: list) -> str:
    """
    강화된 RAG 답변 생성 함수.
    - 검색된 문서만 사용
    - 문서에 없는 내용은 반드시 '문서에 정보가 없습니다.'라고 답변
    - LLM의 허상 생성(hallucination) 최소화
    """

    # 🔹 문서 context 구성
    context_text = ""
    for i, doc in enumerate(retrieved_docs):
        doc_id = doc.get("id", f"doc_{i}")
        text = doc.get("text", "") or ""
        context_text += f"[문서 {i+1}: {doc_id}]\n{text}\n\n"

    # 🔹 강화된 System Prompt
    system_prompt = """
    당신은 제주대학교 공식 학사/행정 챗봇입니다.
    반드시 제공된 문서(DOC_i)에서만 근거를 사용하여 답하세요.
    문서에 없는 내용은 절대로 추론하지 마세요.
    어떠한 경우에도 문서에 없는 정보는 생성하지 말고,
    '문서에 정보가 없습니다.'라고만 답하세요.
    """
    
    # 🔹 User Prompt
    user_prompt = f"""
    [문서 Context]
    {context_text}

    [사용자 질문]
    {question}

    위 문서 내용만 사용하여 정답을 작성하세요.
    문서에 없으면 반드시 "문서에 정보가 없습니다."라고 답하세요.
    """

    # 🔹 Qwen ChatTemplate 적용
    messages = [
        {"role": "system", "content": system_prompt.strip()},
        {"role": "user", "content": user_prompt.strip()},
    ]

    prompt = tokenizer_main.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )

    # 🔹 모델 입력
    inputs = tokenizer_main(prompt, return_tensors="pt").to("cuda:0")
    input_len = inputs.input_ids.shape[1]

    # 🔹 생성 (sampling X → deterministic)
    output = main_model.generate(
        **inputs,
        max_new_tokens=256,
        do_sample=False,
        eos_token_id=tokenizer_main.eos_token_id,
    )

    gen = output[0][input_len:]
    answer = tokenizer_main.decode(gen, skip_special_tokens=True)

    return answer.strip()
