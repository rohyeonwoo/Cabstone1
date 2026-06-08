import json
import numpy as np
from tqdm import tqdm
from modules.embedding_bge import embed_text


DB_PATH = "./data/db2_fixed.jsonl"
QUESTIONS_PATH = "questions.jsonl"
OUT_PATH = "questions_auto.jsonl"


def load_db():
    docs = []
    with open(DB_PATH, "r", encoding="utf-8") as f:
        for line in f:
            obj = json.loads(line)
            docs.append(obj)
    return docs


def pick_text(d):
    """
    문서 의미를 표현할 text 추출 (우선순위)
    1) text
    2) title
    3) keywords
    """
    if d.get("text"):
        return d["text"]
    if d.get("title"):
        return d["title"]
    if d.get("keywords"):
        return " ".join(d["keywords"])
    return ""


def build_doc_embeddings(docs):
    texts = [pick_text(d) for d in docs]
    embs = embed_text(texts)
    return embs


def most_similar_doc(query, docs, doc_embs):
    q_emb = embed_text([query])[0]
    # cosine similarity 계산
    sims = doc_embs @ q_emb / (np.linalg.norm(doc_embs, axis=1) * np.linalg.norm(q_emb) + 1e-9)
    idx = int(np.argmax(sims))
    return docs[idx]["id"], docs[idx], float(sims[idx])


def load_questions():
    qs = []
    with open(QUESTIONS_PATH, "r", encoding="utf-8") as f:
        for line in f:
            qs.append(json.loads(line))
    return qs


def main():
    print("📁 DB 로딩 중...")
    docs = load_db()
    print(f"→ 문서 개수: {len(docs)}")

    print("\n🧠 문서 임베딩 생성 중...")
    doc_embs = build_doc_embeddings(docs)
    print("→ 임베딩 완료")

    print("\n📄 질문 로딩 중...")
    qs = load_questions()
    print(f"→ 질문 개수: {len(qs)}")

    print("\n🔍 문서 매칭 중...")
    out = []

    for item in tqdm(qs):
        q = item["question"]
        route = item["route"]

        if route == "none":
            # none 질문은 문서 없음
            new_ids = []
        else:
            # semantic search 기반 가장 관련 문서 찾기
            best_id, best_doc, score = most_similar_doc(q, docs, doc_embs)
            new_ids = [best_id]

        new_item = {
            "id": item["id"],
            "question": item["question"],
            "answer": item["answer"],
            "route": item["route"],
            "doc_ids": new_ids
        }
        out.append(new_item)

    print(f"\n💾 저장 중 → {OUT_PATH}")
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")

    print("\n🎉 완료! 이제 evaluate_rag.py 실행하면 정상 평가됩니다.")


if __name__ == "__main__":
    main()
