import json
import numpy as np
import pandas as pd
from tqdm import tqdm

from modules.pipeline import ask_no_worker, route_question
from modules.vectordb_faiss import search_docs, load_faiss
from modules.embedding_bge import embed_text
from modules.worker_expand import expand_query
from rouge_score import rouge_scorer


# ----------------------------------------
# Utility
# ----------------------------------------
def cosine_sim(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


# ----------------------------------------
# Retrieval Metrics
# ----------------------------------------
def recall_at_k(gt_ids, retrieved_ids, k):
    return 1 if any(doc_id in retrieved_ids[:k] for doc_id in gt_ids) else 0

def precision_at_k(gt_ids, retrieved_ids, k):
    top_k = retrieved_ids[:k]
    correct = sum(1 for d in top_k if d in gt_ids)
    return correct / k

def mrr(gt_ids, retrieved_ids):
    for rank, doc_id in enumerate(retrieved_ids, start=1):
        if doc_id in gt_ids:
            return 1.0 / rank
    return 0.0


# ----------------------------------------
# Generation Metrics
# ----------------------------------------
def answer_accuracy(pred, gt):
    if gt == "정보 없음":
        return 1 if "없" in pred or "모르" in pred else 0
    
    # semantic similarity 기준 평가로 변경
    sim = answer_semantic_similarity(pred, gt)
    return 1 if sim >= 0.55 else 0


def answer_semantic_similarity(pred, gt):
    if not gt or gt == "정보 없음":
        return 0
    vec = embed_text([pred, gt])
    return cosine_sim(vec[0], vec[1])


def hallucination_semantic(pred, context_texts):
    if not context_texts:
        return 0
    pred_emb = embed_text(pred)[0]
    ctx_embs = embed_text(context_texts)
    return max(cosine_sim(pred_emb, c) for c in ctx_embs)


def rouge_f1(pred, gt):
    scorer = rouge_scorer.RougeScorer(["rougeL"], use_stemmer=False)
    return scorer.score(pred, gt)["rougeL"].fmeasure


def token_f1(pred, gt):
    pred_tokens = set(pred.split())
    gt_tokens = set(gt.split())
    if not gt_tokens:
        return 0
    inter = len(pred_tokens & gt_tokens)
    precision = inter / len(pred_tokens) if pred_tokens else 0
    recall = inter / len(gt_tokens)
    if precision + recall == 0:
        return 0
    return 2 * precision * recall / (precision + recall)


# ----------------------------------------
# Main Evaluation (정상화 버전)
# ----------------------------------------
def evaluate(dataset_path="questions_auto.jsonl", out_path="rag_eval_results.csv"):

    docs, index = load_faiss()

    with open(dataset_path, "r", encoding="utf-8") as f:
        items = [json.loads(l) for l in f]

    print("\n===== RAG 평가 시작 (정상화 버전) =====")

    results = []

    for item in tqdm(items):
        q = item["question"]
        gt_answer = item["answer"]
        gt_docs = item["doc_ids"]
        route_gt = item["route"]      # ★ GT 기반 평가

        # -----------------------------
        # 1) Router Accuracy
        # -----------------------------
        route_pred = route_question(q)
        router_correct = 1 if route_pred == route_gt else 0

        # -----------------------------
        # 2) Retrieval (GT route 기준)
        # -----------------------------
        if route_gt in ["rag", "both"]:
            # worker 확장
            expanded = expand_query(q)

            # 검색 2가지 방식
            retrieved_exp = search_docs(expanded, index, docs, topk=5)
            retrieved_orig = search_docs(q, index, docs, topk=5)

            # 둘 중 더 긴 문서 리스트 선택
            retrieved = retrieved_exp if len(retrieved_exp) > len(retrieved_orig) else retrieved_orig

            retrieved_ids = [d.get("id", f"doc_{i}") for i, d in enumerate(retrieved)]
            retrieved_texts = [d.get("text", "") or "" for d in retrieved]

        else:
            retrieved = []
            retrieved_ids = []
            retrieved_texts = []

        # -----------------------------
        # 3) Generation
        # -----------------------------
        if route_gt in ["rag", "both"]:
            pred = ask_no_worker(q, retrieved=retrieved)
        else:
            pred = ""   # RAG 평가 제외

        # -----------------------------
        # 4) Metrics
        # -----------------------------
        if route_gt in ["rag", "both"]:
            r5 = recall_at_k(gt_docs, retrieved_ids, 5)
            p5 = precision_at_k(gt_docs, retrieved_ids, 5)
            m = mrr(gt_docs, retrieved_ids)

            acc = answer_accuracy(pred, gt_answer)
            sem_sim = answer_semantic_similarity(pred, gt_answer)
            faith = hallucination_semantic(pred, retrieved_texts)
            rougeL = rouge_f1(pred, gt_answer)
            f1 = token_f1(pred, gt_answer)
        else:
            r5 = p5 = m = None
            acc = sem_sim = faith = rougeL = f1 = None

        results.append({
            "id": item["id"],
            "question": q,
            "route_gt": route_gt,
            "route_pred": route_pred,
            "router_correct": router_correct,

            "prediction": pred,
            "semantic_sim": sem_sim,
            "faithfulness": faith,
            "accuracy": acc,
            "rougeL_f1": rougeL,
            "token_f1": f1,

            "recall@5": r5,
            "precision@5": p5,
            "mrr": m,
        })

    df = pd.DataFrame(results)
    df.to_csv(out_path, index=False)

    # -----------------------------
    # Summary (RAG 질문만)
    # -----------------------------
    rag_df = df[df["route_gt"].isin(["rag", "both"])]

    print("\n===== SUMMARY (정상화된 RAG 평가) =====")
    print("Router Accuracy:", df["router_correct"].mean())
    print("Semantic Similarity:", rag_df["semantic_sim"].mean())
    print("Faithfulness:", rag_df["faithfulness"].mean())
    print("Semantic Accuracy:", rag_df["accuracy"].mean())
    print("ROUGE-L F1:", rag_df["rougeL_f1"].mean())
    print("Token F1:", rag_df["token_f1"].mean())
    print("Recall@5:", rag_df["recall@5"].mean())
    print("Precision@5:", rag_df["precision@5"].mean())
    print("MRR:", rag_df["mrr"].mean())

    return df


# ----------------------------------------
# evaluate_all.py 호환용
# ----------------------------------------
def evaluate_rag_quality(dataset_path="questions_auto.jsonl", out_path="rag_eval_results.csv"):
    df = evaluate(dataset_path, out_path)

    rag_df = df[df["route_gt"].isin(["rag", "both"])]

    return {
        "semantic_similarity": float(rag_df["semantic_sim"].mean()),
        "faithfulness": float(rag_df["faithfulness"].mean()),
        "semantic_accuracy": float(rag_df["accuracy"].mean()),
    }


if __name__ == "__main__":
    evaluate()
