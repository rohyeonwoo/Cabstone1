# modules/worker_summary.py
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

WORKER_PATH = "/ceph_data/yeonwoo/models/qwen2.5-14b"

tok = AutoTokenizer.from_pretrained(WORKER_PATH, trust_remote_code=True)
model = AutoModelForCausalLM.from_pretrained(
    WORKER_PATH,
    torch_dtype="auto",
    device_map="auto",
    trust_remote_code=True
)

def summarize_docs(docs: list) -> str:
    merged = ""
    for i, d in enumerate(docs):
        merged += f"[DOC{i+1}]\n{d.get('text','')}\n\n"

    prompt = f"""
    아래의 문서 내용을 읽고, 사용자 질문에 필요한 핵심 정보만 추출하여
    간결한 요약으로 만들고 불필요한 문장은 모두 제거하라.

    문서:
    {merged}

    핵심 요약:
    """

    inputs = tok(prompt, return_tensors="pt").to(model.device)
    output = model.generate(
        **inputs, 
        max_new_tokens=256,
        do_sample=False
    )
    gen = tok.decode(output[0], skip_special_tokens=True)
    return gen.split("핵심 요약:")[-1].strip()
