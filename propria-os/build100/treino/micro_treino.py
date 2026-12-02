#!/usr/bin/env python3
# micro_treino.py - PROVA DE PIPELINE (nao e o treino real):
# LoRA em CPU num modelo de 0,5B, punhado de exemplos do dataset real,
# poucos passos - so para provar dataset -> treino -> adaptador salvo.
# O treino de verdade (7-14B QLoRA na T4) e o treinar_lora.py.
import json, sys, torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import LoraConfig, get_peft_model

BASE = "Qwen/Qwen2.5-0.5B-Instruct"
DATASET = "/home/hatch/workspace/linguagem-propria/dataset/dataset.jsonl"
SAIDA = "/home/hatch/workspace/propria-os/build100/treino/adaptador-micro"
N_EX, PASSOS, MAXLEN = 16, 6, 256

tok = AutoTokenizer.from_pretrained(BASE)
if tok.pad_token is None:
    tok.pad_token = tok.eos_token
modelo = AutoModelForCausalLM.from_pretrained(BASE, dtype=torch.float32)
modelo = get_peft_model(modelo, LoraConfig(r=8, lora_alpha=16, lora_dropout=0.0,
                                           task_type="CAUSAL_LM",
                                           target_modules=["q_proj", "v_proj"]))
modelo.print_trainable_parameters()

pares = [json.loads(l) for l in open(DATASET, encoding="utf-8")][:N_EX]
def codificar(p):
    msgs = p["messages"]
    texto = tok.apply_chat_template(msgs, tokenize=False)
    ids = tok(texto, truncation=True, max_length=MAXLEN)["input_ids"]
    return torch.tensor([ids]), torch.tensor([ids])

opt = torch.optim.AdamW((p for p in modelo.parameters() if p.requires_grad), lr=1e-3)
modelo.train()
for passo in range(PASSOS):
    p = pares[passo % len(pares)]
    ids, labels = codificar(p)
    out = modelo(input_ids=ids, labels=labels)
    out.loss.backward()
    opt.step(); opt.zero_grad()
    print("passo %d/%d loss=%.4f" % (passo + 1, PASSOS, out.loss.item()), flush=True)
modelo.save_pretrained(SAIDA)
tok.save_pretrained(SAIDA)
print("adaptador micro salvo em", SAIDA)
