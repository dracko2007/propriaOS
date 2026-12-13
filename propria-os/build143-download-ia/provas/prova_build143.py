#!/usr/bin/env python3
"""build143-download-ia: provas executaveis da correcao do
download da IA travado (achado do dono, 2026-12-13).

1. ia_conversa (apps 9.3.37): sintaxe pelo motor estatico de
   console, comparativo com a base build141 (os dois morrem
   no MESMO primeiro builtin de GUI, depois de interpretar o
   arquivo inteiro) + greps estruturais dos caminhos novos.
2. instalar-modelo.sh REAL com wget/curl de bancada:
   a. download ok: linha 4 do download-atual.txt e o PID
      vivo do script; fim "ok"; modelo na estante.
   b. cancelar: TERM no PID da linha 4 mata o wget filho,
      limpa .tmp e estado, grava fim "cancelado".
   c. wget falha, curl assume (com os timeouts novos nos
      argumentos, conferidos pelo registro da bancada).
3. Estado morto: o comando de limpeza EXTRAIDO do app roda
   numa arvore de bancada com download-atual.txt + .tmp e
   apaga os dois; o padrao pgrep '[i]nstalar-modelo.sh' nao
   casa com a propria linha de comando.

Limite (o de sempre): o app grafico nao executa nesta VM
(sem X); a prova dele e a interpretacao completa pelo motor
+ a leitura automatizada dos trechos. O aceite e no
hardware real, pelo fluxo do dono.
"""
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

B143 = Path.home() / "workspace/propria-os/build143-download-ia"
B141 = Path.home() / "workspace/propria-os/build141-correcoes"
MOTOR = Path.home() / "workspace/linguagem-propria/motor-c/propria-c-static"
TMP = Path("/tmp/provas143")
TMP.mkdir(exist_ok=True)

sai = []
falhas = []
def p(*a):
    sai.append(" ".join(str(x) for x in a))
def confere(nome, cond):
    p(("OK  " if cond else "FALHA ") + nome)
    if not cond:
        falhas.append(nome)

IA_N = (B143 / "comp-apps/opt/propria/apps/ia_conversa.propria").read_text(encoding="utf-8")
IA_V = (B141 / "comp-apps/opt/propria/apps/ia_conversa.propria").read_text(encoding="utf-8")
SH = B143 / "comp-apps/opt/propria/sistema/ia/instalar-modelo.sh"
SH_TXT = SH.read_text(encoding="utf-8")

p("=== PROVA 1: sintaxe pelo motor (comparativo com a base) ===")
def roda_motor(arq, cwd):
    cwd.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([str(MOTOR), str(arq)], capture_output=True,
                       text=True, cwd=str(cwd), timeout=30)
    ult = [l for l in (r.stdout + r.stderr).split("\n") if l.startswith("Erro:")]
    return r.returncode, ult[-1] if ult else "(sem erro)"
base = roda_motor(B141 / "comp-apps/opt/propria/apps/ia_conversa.propria", TMP / "m1")
novo = roda_motor(B143 / "comp-apps/opt/propria/apps/ia_conversa.propria", TMP / "m2")
p("ia_conversa base build141:", base)
p("ia_conversa build143:    ", novo)
confere("motor: mesmo primeiro erro de GUI da base (linha deslocada pelas linhas novas)",
        base[0] == novo[0] and base[1].split(": ", 2)[-1] == novo[1].split(": ", 2)[-1])

p("")
p("=== PROVA 2: caminhos novos no app (estrutural) ===")
for trecho, nome in [
    ("funcao download_vivo()", "download_vivo existe"),
    ("pgrep -f '[i]nstalar-modelo.sh'", "pgrep com [i] (nao casa consigo)"),
    ("funcao limpar_download_morto()", "limpar_download_morto existe"),
    ("funcao ao_cancelar_download()", "ao_cancelar_download existe"),
    ("nao download_vivo()", "detectar confere processo vivo"),
    ("dl_sem_processo >= 3", "tique desiste apos 3 tiques sem processo"),
    ('res == "cancelado"', "tique trata fim cancelado"),
    ('botao(jan, "Cancelar o download", 20, 206, ao_cancelar_download)',
     "botao Cancelar na tela Baixando"),
    ('botao(jan, "Cancelar o download", 430, mod_view_y + cy, ao_cancelar_download)',
     "botao Cancelar na tela Modelos"),
    ("Ja ha um download em andamento", "segundo download bloqueado"),
    ("dl_pid = aparar(dl[3])", "linha 4 (PID) lida"),
]:
    confere(nome, trecho in IA_N)
confere("base nao tinha download_vivo", "download_vivo" not in IA_V)

p("")
p("=== PROVA 3: instalar-modelo.sh real, bancada ===")
BIN = TMP / "bin"
BIN.mkdir(exist_ok=True)
# wget de bancada: registra os argumentos; comportamento pelo
# arquivo de modo (ok = escreve GGUF; lento = escreve parcial
# e dorme; falha = sai 1). curl idem, sempre ok.
(BIN / "wget").write_text(
    "#!/bin/sh\n"
    "echo \"wget $*\" >> \"$BANCO_LOG\"\n"
    "SAIDA=\"\"\n"
    "while [ $# -gt 0 ]; do case \"$1\" in -O) SAIDA=\"$2\"; shift 2;; *) shift;; esac; done\n"
    "MODO=$(cat \"$BANCO_MODO\" 2>/dev/null)\n"
    "case \"$MODO\" in\n"
    "  lento) printf 'GGUFparcial' > \"$SAIDA\"; exec sleep 30;;\n"
    "  falha) exit 1;;\n"
    "  *) printf 'GGUFmodelo-de-bancada' > \"$SAIDA\";;\n"
    "esac\n")
(BIN / "curl").write_text(
    "#!/bin/sh\n"
    "echo \"curl $*\" >> \"$BANCO_LOG\"\n"
    "SAIDA=\"\"\n"
    "while [ $# -gt 0 ]; do case \"$1\" in -o) SAIDA=\"$2\"; shift 2;; *) shift;; esac; done\n"
    "printf 'GGUFvia-curl' > \"$SAIDA\"\n")
for f in ("wget", "curl"):
    (BIN / f).chmod(0o755)

def ambiente(dados, modo):
    log = dados / "banco.log"
    (dados / "modo").write_text(modo)
    env = dict(os.environ)
    env.update({
        "PATH": str(BIN) + ":" + env["PATH"],
        "PROPRIA_BASE_DADOS": str(dados),
        "IA_MODELO_URL": "https://exemplo.invalid/modelo.gguf",
        "IA_MODELO_NOME": "Bancada.gguf",
        "IA_MODELO_ROTULO": "Bancada (teste)",
        "IA_MODELO_BYTES": "12345",
        "BANCO_LOG": str(log),
        "BANCO_MODO": str(dados / "modo"),
    })
    return env, log

def arvore(nome):
    dados = TMP / nome
    subprocess.run(["rm", "-rf", str(dados)])
    (dados / ".sistema/ia/modelos").mkdir(parents=True)
    return dados

# 3a: download ok, linha 4 = PID
dados = arvore("ok")
env, log = ambiente(dados, "lento")
proc = subprocess.Popen(["sh", str(SH)], env=env,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
atual = dados / ".sistema/ia/download-atual.txt"
for _ in range(100):
    if atual.exists():
        break
    time.sleep(0.05)
linhas = atual.read_text().splitlines()
p("download-atual.txt:", linhas)
confere("linha 1 = .tmp", linhas[0].endswith("Bancada.gguf.tmp"))
confere("linha 2 = rotulo", linhas[1] == "Bancada (teste)")
confere("linha 3 = bytes", linhas[2] == "12345")
confere("linha 4 = PID vivo do script",
        len(linhas) >= 4 and linhas[3].isdigit() and int(linhas[3]) == proc.pid)

# 3b: cancelar pelo TERM no PID da linha 4
os.kill(int(linhas[3]), signal.SIGTERM)
saida, _ = proc.communicate(timeout=10)
fim = (dados / ".sistema/ia/download.fim").read_text().strip()
p("apos TERM: fim =", fim, "| saida:", saida.strip().splitlines()[-1:])
confere("fim = cancelado", fim == "cancelado")
confere("download-atual.txt removido", not atual.exists())
confere(".tmp removido", not (dados / ".sistema/ia/modelos/Bancada.gguf.tmp").exists())
confere("modelo nao entrou na estante",
        not (dados / ".sistema/ia/modelos/Bancada.gguf").exists())
confere("wget recebeu -T 30", "-T 30" in log.read_text())

# 3c: wget falha, curl assume com timeouts
dados = arvore("curl")
env, log = ambiente(dados, "falha")
r = subprocess.run(["sh", str(SH)], env=env, capture_output=True, text=True, timeout=30)
fim = (dados / ".sistema/ia/download.fim").read_text().strip()
p("wget falha -> fim =", fim, "| log:", log.read_text().strip().splitlines())
confere("fim = ok via curl", fim == "ok")
confere("modelo na estante via curl",
        (dados / ".sistema/ia/modelos/Bancada.gguf").exists())
confere("curl com --connect-timeout 30 e --speed-limit",
        "--connect-timeout 30" in log.read_text() and "--speed-limit 1024" in log.read_text())

# 3d: download ok direto pelo wget
dados = arvore("direto")
env, log = ambiente(dados, "ok")
r = subprocess.run(["sh", str(SH)], env=env, capture_output=True, text=True, timeout=30)
confere("fim = ok via wget",
        (dados / ".sistema/ia/download.fim").read_text().strip() == "ok")
confere("estado removido no ok", not (dados / ".sistema/ia/download-atual.txt").exists())

p("")
p("=== PROVA 4: estado morto e padrao pgrep ===")
dados = arvore("morto")
(dados / ".sistema/ia/download-atual.txt").write_text(
    str(dados / ".sistema/ia/modelos/Bancada.gguf.tmp") + "\nBancada\n12345\n999999\n")
(dados / ".sistema/ia/modelos/Bancada.gguf.tmp").write_bytes(b"GGUF" + b"x" * 1000)
m = re.search(r'executar_cmd\(\["/bin/sh", "-c", "(rm -f [^"]*download-atual[^"]*)"\]\)', IA_N)
confere("comando de limpeza extraido do app", m is not None)
cmd = m.group(1).replace("/opt/propria/dados", str(dados))
subprocess.run(["/bin/sh", "-c", cmd], check=True)
confere("limpeza apaga estado e .tmp",
        not (dados / ".sistema/ia/download-atual.txt").exists()
        and not (dados / ".sistema/ia/modelos/Bancada.gguf.tmp").exists())
r = subprocess.run(["/bin/sh", "-c",
                    "pgrep -f '[i]nstalar-modelo.sh' >/dev/null 2>&1 && echo sim || echo nao"],
                   capture_output=True, text=True)
p("pgrep sem download rodando:", r.stdout.strip())
confere("pgrep nao casa com a propria linha", r.stdout.strip() == "nao")

p("")
p("RESULTADO:", "TODAS VERDES" if not falhas else "FALHAS: " + ", ".join(falhas))
texto = "\n".join(sai) + "\n"
print(texto)
(B143 / "provas/resultado.txt").write_text(texto, encoding="utf-8")
sys.exit(1 if falhas else 0)
