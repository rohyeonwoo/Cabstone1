# run_test.py

from modules.vectordb_faiss import build_faiss, load_faiss
from modules.pipeline import ask

BUILD = True  # 처음 1회만 True

if BUILD:
    docs, index = build_faiss()
else:
    docs, index = load_faiss()

question = "아라캠 기숙사 입주 신청 어떻게 함?"
print(ask(question, docs, index))
