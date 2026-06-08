import torch
from datasets import load_dataset
from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    TrainingArguments,
    Trainer,
    BitsAndBytesConfig,
    DataCollatorForLanguageModeling
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

# ==================================
# 1. 환경 및 파라미터 설정
# ==================================
MODEL_NAME = "upstage/SOLAR-10.7B-Instruct-v1.0"
DATA_PATH = "data.jsonl"
OUTPUT_DIR = "outputs/jeju-solar-pure-transformers"

# RAG/MCP 프로젝트를 위해 긴 문맥 유지
MAX_SEQ_LEN = 4096 

# RTX 6000은 bfloat16을 완벽 지원하므로 이를 사용하여 학습 안정성 확보
compute_dtype = torch.bfloat16 

# ==================================
# 2. 4비트 양자화 설정 (QLoRA)
# ==================================
bnb_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=compute_dtype,
    bnb_4bit_use_double_quant=True,
)

# ==================================
# 3. 모델 & 토크나이저 로드
# ==================================
print(f"🚀 {MODEL_NAME} 모델 로딩 중... (Pure Transformers)")

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
tokenizer.padding_side = "right" # Llama/Solar 계열은 우측 패딩

# Solar 모델은 pad_token이 없을 수 있어 eos_token으로 설정
if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

model = AutoModelForCausalLM.from_pretrained(
    MODEL_NAME,
    quantization_config=bnb_config,
    device_map="auto",
    torch_dtype=compute_dtype,
)

# 학습 전처리 (Gradient Checkpointing 등)
model.gradient_checkpointing_enable()
model = prepare_model_for_kbit_training(model)

# ==================================
# 4. LoRA 어댑터 설정
# ==================================
peft_config = LoraConfig(
    r=32,       # 데이터가 적으므로(약 900개) 랭크를 높여 표현력 증대
    lora_alpha=64,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    lora_dropout=0.05,
    bias="none",
    task_type="CAUSAL_LM",
)

model = get_peft_model(model, peft_config)
model.print_trainable_parameters()

# ==================================
# 5. 데이터 전처리 (TRL 제거로 인한 수동 구현)
# ==================================
# Solar ChatML 포맷: <|im_start|>system...<|im_end|><|im_start|>user...
def preprocess_function(example):
    # 1. 데이터 파싱
    text = example["text"]
    if "### 답변:" not in text:
        return {"input_ids": [], "attention_mask": [], "labels": []}
        
    parts = text.split("### 답변:")
    question = parts[0].replace("### 질문:", "").strip()
    answer = parts[1].replace("<|endoftext|>", "").strip()

    # 2. 프롬프트 구성 (시스템 프롬프트 추가)
    prompt = (
        f"<|im_start|>system\n당신은 제주대학교 정보를 안내하는 AI 챗봇입니다.<|im_end|>\n"
        f"<|im_start|>user\n{question}<|im_end|>\n"
        f"<|im_start|>assistant\n{answer}<|im_end|>"
    )

    # 3. 토큰화
    tokenized = tokenizer(
        prompt,
        truncation=True,
        max_length=MAX_SEQ_LEN,
        padding="max_length",
    )
    
    # 4. 라벨 생성 (Language Modeling은 입력이 곧 라벨)
    tokenized["labels"] = tokenized["input_ids"].copy()
    
    return tokenized

# 데이터 로드 및 매핑
dataset = load_dataset("json", data_files=DATA_PATH, split="train")
tokenized_dataset = dataset.map(preprocess_function, remove_columns=["text"])

print(f"✅ 데이터 처리 완료! (샘플 수: {len(tokenized_dataset)})")

# ==================================
# 6. 학습 설정 (Standard Trainer)
# ==================================
trainer = Trainer(
    model=model,
    train_dataset=tokenized_dataset,
    # DataCollator는 배치를 만들 때 텐서 패딩을 처리함
    data_collator=DataCollatorForLanguageModeling(tokenizer, mlm=False),
    args=TrainingArguments(
        output_dir=OUTPUT_DIR,
        per_device_train_batch_size=8, # RTX 6000 48GB -> 8~16 가능
        gradient_accumulation_steps=2,
        num_train_epochs=3,            # 900개 데이터 기준 3 Epoch 적절
        learning_rate=2e-4,            # QLoRA 표준 LR
        fp16=False,
        bf16=True,                     # RTX 6000 지원 기능
        logging_steps=10,
        optim="paged_adamw_8bit",      # 메모리 절약형 옵티마이저
        save_strategy="epoch",
        lr_scheduler_type="cosine",
        warmup_ratio=0.03,
        report_to="none",              # 완드비(WandB) 등 끄기
    ),
)

# ==================================
# 7. 학습 실행
# ==================================
if __name__ == "__main__":
    print("🔥 학습 시작!")
    trainer.train()

    # 모델 저장
    print(f"💾 모델 저장 중... ({OUTPUT_DIR})")
    model.save_pretrained(OUTPUT_DIR)
    tokenizer.save_pretrained(OUTPUT_DIR)
    
    print("🎉 모든 작업 완료!")