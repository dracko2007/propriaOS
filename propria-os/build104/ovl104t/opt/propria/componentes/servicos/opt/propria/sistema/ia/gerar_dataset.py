#!/usr/bin/env python3
# gerar_dataset.py - gera o dataset de ajuste (LoRA) do Nucleo IA Propria
# a partir das fontes REAIS do projeto: Manual-Propria.md (descricoes dos
# builtins e secoes), exemplos/*.propria e apps/*.propria (codigo comentado).
# Reexecutavel: python3 ia/gerar_dataset.py [--saida dataset/dataset.jsonl]
# Formato: JSONL, um objeto por linha, formato "messages" (padrao TRL/peft):
#   {"messages":[{"role":"user","content":...},{"role":"assistant","content":...}]}
# Nenhum par e inventado: cada resposta vem de um trecho real das fontes.
import json, os, re, sys

RAIZ = os.environ.get("IA_FONTES_DIR") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS_IA = os.environ.get("IA_DOCS_DIR", "/opt/propria/ia-docs")
DADOS_DOCS = os.path.join(os.environ.get("PROPRIA_BASE_DADOS", "/opt/propria/dados"), "documentos")

def secoes_manual():
    caminho = os.path.join(RAIZ, "Manual-Propria.md")
    if not os.path.exists(caminho):
        caminho = os.path.join(DOCS_IA, "Manual-Propria.md")
    with open(caminho, encoding="utf-8") as f:
        texto = f.read()
    partes = re.split(r"\n(?=#{2,3} )", texto)
    for p in partes:
        m = re.match(r"#{2,3}\s+(.*)", p)
        if m:
            yield m.group(1).strip(), p.strip()

def pares():
    out, vistos = [], set()
    def add(inst, resp, fonte):
        chave = inst.lower()
        if chave in vistos or len(resp) < 30:
            return
        vistos.add(chave)
        out.append({"messages": [
            {"role": "user", "content": inst},
            {"role": "assistant", "content": resp}], "_fonte": fonte})
    for titulo, corpo in secoes_manual():
        mb = re.match(r"`([a-z_0-9]+)\(([^)]*)\)`", titulo)
        limpo = re.sub(r"```.*?```", "", corpo, flags=re.S).strip()
        limpo = re.sub(r"\n{3,}", "\n\n", limpo)
        if mb:
            nome, args = mb.group(1), mb.group(2)
            desc = limpo.split("\n", 1)[1].strip() if "\n" in limpo else limpo
            cod = re.search(r"```propria\n(.*?)```", corpo, flags=re.S)
            resp = desc[:900]
            if cod:
                resp += "\n\nExemplo:\n```propria\n" + cod.group(1).strip()[:600] + "\n```"
            add("O que faz o builtin %s(%s) da linguagem Propria? Explique e de um exemplo." % (nome, args),
                resp, "Manual-Propria.md (§%s)" % titulo)
            add("Como uso %s() em Propria?" % nome, resp, "Manual-Propria.md (§%s)" % titulo)
        elif len(limpo) > 200 and not titulo.startswith("Sumário"):
            titulo_txt = titulo.strip("` ")
            add("Explique, na linguagem Propria: %s" % titulo_txt,
                limpo[:1100], "Manual-Propria.md (§%s)" % titulo_txt)
    # Documentos novos do usuario (dados/documentos): viram pares de
    # explicacao - e assim que o reajuste mensal "aprende" o conteudo novo.
    if os.path.isdir(DADOS_DOCS):
        for nome in sorted(os.listdir(DADOS_DOCS)):
            if nome.endswith((".md", ".txt")):
                with open(os.path.join(DADOS_DOCS, nome), encoding="utf-8", errors="replace") as f:
                    conteudo = f.read().strip()
                if len(conteudo) > 120:
                    add("Explique o conteudo do documento %s." % nome,
                        conteudo[:1400], "documentos/%s" % nome)
    for pasta, pergunta in (("exemplos", "Escreva um programa em Propria (arquivo de exemplo %s) e explique o que ele faz."),
                            ("apps", "Mostre o codigo do app Propria %s e explique o que ele faz.")):
        d = os.path.join(RAIZ, pasta)
        if not os.path.isdir(d):
            continue
        for nome in sorted(os.listdir(d)):
            if not nome.endswith(".propria"):
                continue
            with open(os.path.join(d, nome), encoding="utf-8", errors="replace") as f:
                codigo = f.read().strip()
            if len(codigo) < 60:
                continue
            cab = [l.lstrip("# ").strip() for l in codigo.splitlines() if l.startswith("#")][:3]
            expl = " ".join(cab) if cab else "Programa em Propria do projeto."
            resp = expl + "\n\n```propria\n" + codigo[:1800] + "\n```"
            add(pergunta % nome, resp, "%s/%s" % (pasta, nome))
    return out

def main():
    saida = os.path.join(RAIZ, "dataset", "dataset.jsonl")
    if "--saida" in sys.argv:
        saida = sys.argv[sys.argv.index("--saida") + 1]
    ps = pares()
    os.makedirs(os.path.dirname(saida), exist_ok=True)
    fontes = {}
    with open(saida, "w", encoding="utf-8") as f:
        for p in ps:
            fontes[p["_fonte"].split(" ")[0].split("/")[0]] = fontes.get(p["_fonte"].split(" ")[0].split("/")[0], 0) + 1
            f.write(json.dumps({"messages": p["messages"]}, ensure_ascii=False) + "\n")
    print("dataset: %d pares -> %s" % (len(ps), saida))
    for k, v in sorted(fontes.items()):
        print("  fonte %s: %d pares" % (k, v))
    return 0

if __name__ == "__main__":
    sys.exit(main())
