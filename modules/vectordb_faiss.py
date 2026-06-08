import json
import faiss
import numpy as np
from modules.embedding_bge import embed_text

DB_PATH = "/home/yeonwoo/CAB/data/db2_fixed.jsonl"
FAISS_PATH = "/home/yeonwoo/CAB/vector_store/faiss.index"
DOCS_PATH = "/home/yeonwoo/CAB/vector_store/docs.json"


def item_to_text(item):
    if "text" in item and item["text"]:
        return item["text"]

    return " ".join([f"{k}: {v}" for k, v in item.items()])


def build_faiss():
    docs = []
    vectors = []

    with open(DB_PATH, "r", encoding="utf-8") as f:
        for line in f:
            item = json.loads(line)
            text = item_to_text(item)

            docs.append(item)
            vectors.append(embed_text(text)[0])

    vectors = np.vstack(vectors).astype("float32")

    dim = vectors.shape[1]
    index = faiss.IndexFlatL2(dim)
    index.add(vectors)

    faiss.write_index(index, FAISS_PATH)
    json.dump(docs, open(DOCS_PATH, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    print("🔥 FAISS index 구축 완료:", vectors.shape)
    return docs, index


def load_faiss():
    index = faiss.read_index(FAISS_PATH)
    docs = json.load(open(DOCS_PATH, "r", encoding="utf-8"))
    return docs, index


def search_docs(query: str, index, docs, topk=3):
    q_vec = embed_text(query)[0].astype("float32")
    scores, idx = index.search(np.array([q_vec]), topk)
    return [docs[i] for i in idx[0]]
