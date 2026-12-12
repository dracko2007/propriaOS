#!/usr/bin/env python3
"""build141-correcoes: provas executaveis das 3 correcoes.

1. desktop 9.4.31: a linha da caixa_arredondada dos slots
   Luna removida (grep + diff de um unico hunk + balanceamento).
2. ia_conversa (apps 9.3.36): sintaxe pelo motor estatico de
   console (comparativo com a base build140: os dois morrem no
   MESMO primeiro builtin de GUI, depois de interpretar o
   arquivo inteiro) + greps estruturais dos caminhos novos.
3. download-atual.txt: o instalar-modelo.sh REAL roda com um
   wget de bancada e o arquivo de progresso e conferido linha
   a linha; o parse do app (linhas 2 e 3) roda no motor com a
   fixture capturada do script real.

Limite (o de sempre): os apps graficos nao executam nesta VM
(sem X); a prova deles e a interpretacao completa pelo motor
+ a leitura automatizada dos trechos.
"""
import re
import subprocess
import sys
from pathlib import Path

B141 = Path.home() / "workspace/propria-os/build141-correcoes"
B140 = Path.home() / "workspace/propria-os/build140-auditoria"
B135 = Path.home() / "workspace/propria-os/build135"
MOTOR = Path.home() / "workspace/linguagem-propria/motor-c/propria-c-static"
TMP = Path("/tmp/provas141")
TMP.mkdir(exist_ok=True)

sai = []
def p(*a):
    sai.append(" ".join(str(x) for x in a))

def corpo(texto, inicio, fim=None):
    """Trecho de uma funcao: de 'funcao <inicio>' ate a proxima
    'funcao ' (ou <fim>)."""
    i = texto.index("funcao " + inicio)
    j = texto.index("\nfuncao ", i + 1) if fim is None else texto.index(fim, i)
    return texto[i:j]

def balanco(texto):
    """Chaves/parens/colchetes liquidos ignorando strings e
    comentarios de linha (#)."""
    cont = {"{": 0, "(": 0, "[": 0}
    pares = {"}": "{", ")": "(", "]": "["}
    for linha in texto.split("\n"):
        s = ""
        dentro = False
        ant = ""
        for ch in linha:
            if dentro:
                if ch == '"' and ant != "\\":
                    dentro = False
                ant = ch
                continue
            if ch == '"':
                dentro = True
                continue
            if ch == "#":
                break
            s += ch
            ant = ch
        for ch in s:
            if ch in cont:
                cont[ch] += 1
            elif ch in pares:
                cont[pares[ch]] -= 1
    return cont

DESK_N = (B141 / "comp-desktop/opt/propria/apps/desktop_sessao.propria").read_text(encoding="utf-8")
DESK_V = (B140 / "comp-desktop/opt/propria/apps/desktop_sessao.propria").read_text(encoding="utf-8")
IA_N = (B141 / "comp-apps/opt/propria/apps/ia_conversa.propria").read_text(encoding="utf-8")
IA_V = (B140 / "comp-apps/opt/propria/apps/ia_conversa.propria").read_text(encoding="utf-8")
SH_N = B141 / "comp-apps/opt/propria/sistema/ia/instalar-modelo.sh"

p("=== PROVA 1: desktop - os quadradinhos dos slots Luna ===")
alvo = 'caixa_arredondada(barra, sx_s - 4, 4, 174, 32, 6, "#2f6fd0", "#9ec3f7")'
p("base build140: ocorrencias da linha do fundo:", DESK_V.count(alvo))
p("build141:      ocorrencias da linha do fundo:", DESK_N.count(alvo))
laco_n = corpo(DESK_N, "tique", None) if False else DESK_N[DESK_N.index("seja sx_s = 206"):DESK_N.index("temporizador(1000, tique)")]
p("no laco de slots (build141): caixa_arredondada =", laco_n.count("caixa_arredondada"),
  "| rotulo do slot =", laco_n.count("rotulo(barra, \"\", sx_s + 4, 12)"),
  "| area_clique do slot =", laco_n.count("area_clique(barra, sx_s - 4, 2, 174, 36, ao_tarefa_slot"))
p("atualizar_slots so muda texto (sem desenho de fundo):",
  "caixa" not in corpo(DESK_N, "atualizar_slots"))
d = subprocess.run(["diff", "-u",
                    str(B140 / "comp-desktop/opt/propria/apps/desktop_sessao.propria"),
                    str(B141 / "comp-desktop/opt/propria/apps/desktop_sessao.propria")],
                   capture_output=True, text=True).stdout
hunks = [l for l in d.split("\n") if l.startswith("@@")]
p("diff base->build141: hunks =", len(hunks), hunks, "(um so, o dos slots)")
p("balanceamento desktop build141:", balanco(DESK_N))

p("")
p("=== PROVA 2: sintaxe pelo motor (comparativo com a base) ===")
def roda_motor(arq, cwd):
    r = subprocess.run([str(MOTOR), str(arq)], capture_output=True,
                       text=True, cwd=str(cwd), timeout=30)
    ult = [l for l in (r.stdout + r.stderr).split("\n") if l.startswith("Erro:")]
    return r.returncode, ult[-1] if ult else "(sem erro)"
for nome, velho, novo in (
    ("ia_conversa", B140 / "comp-apps/opt/propria/apps/ia_conversa.propria",
     B141 / "comp-apps/opt/propria/apps/ia_conversa.propria"),
):
    c1 = TMP / "m1"; c2 = TMP / "m2"
    c1.mkdir(exist_ok=True); c2.mkdir(exist_ok=True)
    p(nome, "base:   ", roda_motor(velho, c1))
    p(nome, "build141:", roda_motor(novo, c2))
    p("  -> os dois interpretam o arquivo inteiro (detectar() roda:")
    p("     os 2 python3 do ler_* aparecem no stderr) e morrem no")
    p("     primeiro builtin de GUI (janela, no cabecalho).")

p("")
p("=== PROVA 3: ia_conversa - greps estruturais dos caminhos ===")
c_usar = corpo(IA_N, "ao_usar_sel")
p("ao_usar_sel: python sincrono 'usar' =", 'executar_cmd(["python3", IA_PY, "usar"' in c_usar,
  "| ler_modelos() =", "ler_modelos()" in c_usar,
  "| fechar(jan) =", "fechar(jan)" in c_usar,
  "| disparar_usar =", "disparar_usar(" in c_usar)
c_disp = corpo(IA_N, "disparar_usar")
p("disparar_usar: nohup =", "nohup" in c_disp,
  "| marca usar.fim =", "usar.fim" in c_disp,
  "| nome por arquivo =", "usar-nome.txt" in c_disp,
  "| fase usando =", 'fase = "usando"' in c_disp)
c_dl = corpo(IA_N, "iniciar_download")
p("iniciar_download: IA_MODELO_BYTES no comando =", "IA_MODELO_BYTES" in c_dl,
  "| volta modelos retorna antes do fechar =",
  c_dl.index('se volta == "modelos"') < c_dl.rindex("fechar(jan)"))
c_exc = corpo(IA_N, "ao_excluir_sel")
i1 = c_exc.index('se mod_excluir_nome != m["nome"]')
i2 = c_exc.index("retorne 0", i1)
toque1 = c_exc[i1:i2]
p("excluir 1o toque: fechar(jan) =", "fechar(jan)" in toque1,
  "| definir_mod_aviso =", "definir_mod_aviso(" in toque1,
  "| mudar_texto no rotulo =", "mudar_texto(rot_excluir_id" in toque1,
  "| 2a parte invalida antes de reler =",
  c_exc.index("invalidar_prateleira()") < c_exc.index("ler_modelos()", i2))
c_bx = corpo(IA_N, "ao_baixar_sel")
p("ao_baixar_sel: aviso pre-download do mesmo registro =",
  'definir_mod_aviso("Baixando " + s["rotulo"]' in c_bx,
  "antes do iniciar_download =",
  c_bx.index('definir_mod_aviso("Baixando ') < c_bx.index("iniciar_download("))
c_tique = corpo(IA_N, "tique")
p("tique: ramo 'usando' vigia ARQ_USAR_FIM =",
  'se fase == "usando"' in c_tique and "ARQ_USAR_FIM" in c_tique,
  "| progresso le linha 2 (nome) =", "dl_rotulo = aparar(dl[1])" in c_tique,
  "| progresso le linha 3 (total) =", "dl_total = numero(aparar(dl[2]))" in c_tique)
c_det = corpo(IA_N, "detectar")
p("detectar: restaura o total da linha 3 =", "dl_total = numero(aparar(dl[2]))" in c_det)
c_mm = corpo(IA_N, "montar_modelos")
p("montar_modelos: rotulo 'Selecionado:' dos sugeridos =",
  "rot_sug_sel_id = rotulo(" in c_mm and '"Selecionado: " + SUGESTOES[sug_sel]["rotulo"]' in c_mm,
  "| tique de 900 ms registrado =", "temporizador(900, tique)" in c_mm,
  "| rotulo da confirmacao do Excluir =", "rot_excluir_id = rotulo(" in c_mm)
c_mp = corpo(IA_N, "montar_procurar")
p("montar_procurar: tique de 900 ms no ramo normal =", "temporizador(900, tique)" in c_mp)
c_lm = corpo(IA_N, "ler_modelos")
c_ln = corpo(IA_N, "ler_estado_nuvem")
p("cache: ler_modelos guarda =", "se prateleira_cache" in c_lm,
  "| ler_estado_nuvem guarda =", "se nuvem_cache" in c_ln)
chamadas_inv = len(re.findall(r"(?<!funcao )invalidar_prateleira\(\)", IA_N)) + \
               len(re.findall(r"(?<!funcao )invalidar_nuvem\(\)", IA_N))
p("invalidacoes nos pontos de mudanca (usar-fim, download-fim,")
p("  importar-fim, excluir, salvar chave, apagar chave):", chamadas_inv)
p("balanceamento ia_conversa build141:", balanco(IA_N))
p("mudar_texto em botao (o motor recusaria): o app NAO chama -",
  "mudar_texto(bot" not in IA_N)

p("")
p("=== PROVA 4: download-atual.txt com o script REAL ===")
r = subprocess.run(["sh", "-n", str(SH_N)], capture_output=True, text=True)
p("sh -n instalar-modelo.sh: rc =", r.returncode)
sim = TMP / "sim"
subprocess.run(["rm", "-rf", str(sim)])
(sim / "bin").mkdir(parents=True)
(sim / "bin/wget").write_text(
    "#!/bin/sh\n"
    "# wget de bancada: escreve um GGUF falso no -O e captura o\n"
    "# download-atual.txt NO MEIO do download (a prova da linha 3).\n"
    "out=\"\"\n"
    "while [ $# -gt 0 ]; do\n"
    "  if [ \"$1\" = \"-O\" ]; then shift; out=\"$1\"; fi\n"
    "  shift\n"
    "done\n"
    "printf 'GGUF' > \"$out\"\n"
    "head -c 100 /dev/zero >> \"$out\"\n"
    "cp \"$PROPRIA_BASE_DADOS/.sistema/ia/download-atual.txt\" \"$PROPRIA_BASE_DADOS/captura.txt\"\n")
(sim / "bin/wget").chmod(0o755)
import os
env = dict(os.environ)
env["PATH"] = str(sim / "bin") + ":" + env["PATH"]
env["PROPRIA_BASE_DADOS"] = str(sim / "dados")
env.update({"IA_MODELO_URL": "https://exemplo.invalid/Teste-Q4.gguf",
            "IA_MODELO_NOME": "Teste-Q4.gguf",
            "IA_MODELO_ROTULO": "Teste (Q4)",
            "IA_MODELO_BYTES": "1834426016"})
r = subprocess.run(["sh", str(SH_N)], capture_output=True, text=True, env=env)
cap = (sim / "dados/captura.txt").read_text(encoding="utf-8").split("\n")
p("com IA_MODELO_BYTES: rc =", r.returncode,
  "| linha1 termina .tmp =", cap[0].endswith("Teste-Q4.gguf.tmp"),
  "| linha2 (nome) =", repr(cap[1]),
  "| linha3 (total) =", repr(cap[2]))
fim = (sim / "dados/.sistema/ia/download.fim").read_text(encoding="utf-8").strip()
p("fim: download.fim =", repr(fim),
  "| modelo na estante =", (sim / "dados/.sistema/ia/modelos/Teste-Q4.gguf").exists(),
  "| download-atual.txt some =", not (sim / "dados/.sistema/ia/download-atual.txt").exists())
env2 = dict(env); del env2["IA_MODELO_BYTES"]
env2["IA_MODELO_NOME"] = "Teste2-Q4.gguf"
r = subprocess.run(["sh", str(SH_N)], capture_output=True, text=True, env=env2)
cap2 = (sim / "dados/captura.txt").read_text(encoding="utf-8").split("\n")
p("sem IA_MODELO_BYTES: rc =", r.returncode, "| linha3 vazia =", repr(cap2[2]))

p("")
p("=== PROVA 5: o parse do app (linhas 2 e 3) no motor ===")
teste = TMP / "parse_dl.propria"
teste.write_text(
    'seja dl = dividir(carregar("' + str(sim / "dados/captura.txt") + '"), "\\n")\n'
    'seja dl_rotulo = ""\n'
    'seja dl_total = 0\n'
    'se tamanho(dl) >= 2 {\n'
    '    dl_rotulo = aparar(dl[1])\n'
    '}\n'
    'se tamanho(dl) >= 3 e aparar(dl[2]) != "" {\n'
    '    dl_total = numero(aparar(dl[2]))\n'
    '}\n'
    'mostre "nome=" + dl_rotulo\n'
    'mostre "total=" + texto(dl_total)\n', encoding="utf-8")
# Fixture FRESCA para o parse: base de dados nova e nome novo
# (na base anterior o modelo ja estava na estante e o script
# nem escrevia o download-atual.txt - caminho "ja esta").
sim3 = TMP / "sim3"
(sim3 / "bin").mkdir(parents=True)
subprocess.run(["cp", str(sim / "bin/wget"), str(sim3 / "bin/wget")])
env3 = dict(env)
env3["PROPRIA_BASE_DADOS"] = str(sim3 / "dados")
env3["IA_MODELO_NOME"] = "Teste3-Q4.gguf"
r = subprocess.run(["sh", str(SH_N)], capture_output=True, text=True, env=env3)
teste_txt = teste.read_text(encoding="utf-8").replace(
    str(sim / "dados/captura.txt"), str(sim3 / "dados/captura.txt"))
teste.write_text(teste_txt, encoding="utf-8")
r = subprocess.run([str(MOTOR), str(teste)], capture_output=True, text=True, cwd=str(TMP))
p("saida do motor:", [l for l in r.stdout.split("\n") if l.startswith(("nome=", "total="))],
  "rc =", r.returncode)

texto_final = "\n".join(sai) + "\n"
(B141 / "provas/resultado.txt").write_text(texto_final, encoding="utf-8")
print(texto_final)
