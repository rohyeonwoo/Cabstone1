# modules/embedding_bge.py

import torch
from transformers import AutoModel, AutoTokenizer

EMBED_PATH = "/ceph_data/yeonwoo/models/bge-m3"
DEVICE = 3

embed_tokenizer = AutoTokenizer.from_pretrained(EMBED_PATH)

embed_model = AutoModel.from_pretrained(
    EMBED_PATH,
    torch_dtype="auto",
    device_map={"": DEVICE}
)

def embed_text(texts):
    inputs = embed_tokenizer(
        texts,
        padding=True,
        truncation=True,
        return_tensors="pt"
    ).to(f"cuda:{DEVICE}")

    with torch.no_grad():
        outputs = embed_model(**inputs)
        cls = outputs.last_hidden_state[:, 0, :]
        cls = torch.nn.functional.normalize(cls, p=2, dim=1)

    return cls.cpu().numpy()
