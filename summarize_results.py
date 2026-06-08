import pandas as pd

def summarize(path="rag_eval_results.csv"):
    df = pd.read_csv(path)

    print("\n===== 전체 질문 기준 성능 요약 =====")
    print("Accuracy:", df["accuracy"].mean())
    print("Hallucination Rate:", df["hallucination"].mean())

    print("\n===== Retrieval 질문(rag, both) 기준 성능 =====")
    retr_df = df[df["route"].isin(["rag", "both"])]

    print("Recall@5:", retr_df["recall@5"].mean())
    print("Precision@5:", retr_df["precision@5"].mean())
    print("MRR:", retr_df["mrr"].mean())

    print("\n===== Route 타입별 성능 =====")
    for route_type in ["rag", "mcp", "both", "none"]:
        sub = df[df["route"] == route_type]
        if len(sub) == 0:
            continue

        print(f"\n--- {route_type.upper()} ---")
        print("개수:", len(sub))
        print("Accuracy:", sub["accuracy"].mean())
        print("Hallucination:", sub["hallucination"].mean())

        if route_type in ["rag", "both"]:
            print("Recall@5:", sub["recall@5"].mean())
            print("Precision@5:", sub["precision@5"].mean())
            print("MRR:", sub["mrr"].mean())

    print("\n📁 요약 완료.")


if __name__ == "__main__":
    summarize()
