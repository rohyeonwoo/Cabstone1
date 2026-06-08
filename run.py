# run.py

from modules.pipeline import ask
from modules.vectordb_faiss import load_faiss, build_faiss

try:
    docs, index = load_faiss()
    print("📁 기존 FAISS index 로드 완료")
except:
    print("⚠️ index 없음 → 새로 구축 중...")
    docs, index = build_faiss()

print("🔥 JNU RAG Chatbot Ready!")
print("질문을 입력하세요. (종료: exit)")
print("Worker 모드: on/off 입력으로 변경 가능\n")

use_worker = True

while True:
    query = input("👤 질문: ").strip()

    if query == "exit":
        break

    if query.lower() == "worker off":
        use_worker = False
        print("🔧 Worker OFF 모드로 변경됨\n")
        continue

    if query.lower() == "worker on":
        use_worker = True
        print("🔧 Worker ON 모드로 변경됨\n")
        continue

    answer = ask(query, docs, index, use_worker=use_worker)
    print("\n🤖 답변:\n", answer, "\n")
