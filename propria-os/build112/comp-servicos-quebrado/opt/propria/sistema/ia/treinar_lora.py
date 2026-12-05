#!/usr/bin/env python3
# treinar_lora.py - QLoRA do Nucleo IA Propria (Etapa 11d)
# Pilha: HuggingFace transformers + peft + bitsandbytes + trl (SFTTrainer).
# ALVO (aceito pelo usuario): modelo base 7-14B, QLoRA 4-bit, Tesla T4 16 GB
# (7-8B confortavel; 14B apertado - reduza --tamanho-lote para 1 e suba
# --acum-grad). Modelos grandes (70B, Qwen3-235B) sao SO inferencia: fora.
# Uso na maquina do usuario (R620 + T4):
#   pip install torch transformers peft bitsandbytes trl datasets accelerate
#   python3 treinar_lora.py --modelo Qwen/Qwen2.5-7B-Instruct \
#       --dataset ../dataset/dataset.jsonl --saida ../dataset/adaptador-propria
# Validacao sem GPU (este ambiente): --validar so le e confere o dataset.
import argparse, json, sys

def validar(caminho):
    n, erros = 0, 0
    with open(caminho, encoding="utf-8") as f:
        for i, linha in enumerate(f, 1):
            try:
                d = json.loads(linha)
                ms = d["messages"]
                assert ms[0]["role"] == "user" and ms[1]["role"] == "assistant"
                assert len(ms[0]["content"]) > 3 and len(ms[1]["content"]) > 10
                n += 1
            except Exception as e:
                erros += 1
                print("linha %d invalida: %s" % (i, e))
    print("dataset OK: %d pares validos, %d erros" % (n, erros))
    return 0 if erros == 0 and n > 0 else 1

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modelo", default="Qwen/Qwen2.5-7B-Instruct")
    ap.add_argument("--dataset", default="../dataset/dataset.jsonl")
    ap.add_argument("--saida", default="../dataset/adaptador-propria")
    ap.add_argument("--epocas", type=float, default=3.0)
    ap.add_argument("--tamanho-lote", type=int, default=2)
    ap.add_argument("--acum-grad", type=int, default=8)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--max-len", type=int, default=1024)
    ap.add_argument("--validar", action="store_true")
    a = ap.parse_args()
    if a.validar:
        return validar(a.dataset)
    # Daqui em diante: so na maquina com GPU (T4 16 GB).
    import torch
    from datasets import load_dataset
    from peft import LoraConfig
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from trl import SFTConfig, SFTTrainer
    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                             bnb_4bit_compute_dtype=torch.float16,
                             bnb_4bit_use_double_quant=True)
    modelo = AutoModelForCausalLM.from_pretrained(a.modelo, quantization_config=bnb,
                                                  device_map="auto")
    tok = AutoTokenizer.from_pretrained(a.modelo)
    lora = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, bias="none",
                      task_type="CAUSAL_LM",
                      target_modules=["q_proj", "k_proj", "v_proj", "o_proj",
                                      "gate_proj", "up_proj", "down_proj"])
    ds = load_dataset("json", data_files=a.dataset, split="train")
    cfg = SFTConfig(output_dir=a.saida, num_train_epochs=a.epocas,
                    per_device_train_batch_size=a.tamanho_lote,
                    gradient_accumulation_steps=a.acum_grad,
                    learning_rate=a.lr, logging_steps=5, save_strategy="epoch",
                    max_length=a.max_len, bf16=False, fp16=True, report_to=[])
    tr = SFTTrainer(model=modelo, args=cfg, train_dataset=ds, peft_config=lora,
                    processing_class=tok)
    tr.train()
    tr.save_model(a.saida)
    print("adaptador salvo em", a.saida)
    return 0

if __name__ == "__main__":
    sys.exit(main())
