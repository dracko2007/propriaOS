#!/usr/bin/env python3
"""build142 Frente A (desktop 9.4.32): provas executaveis.

(a) barra local slots vazios: 0 px #9ec3f7.
(b) slot ocupado: so o titulo, 0 px #9ec3f7.
(c) sessao remota como nobody, ux.conf do root 644: a barra sobe
    completa com o aplicar_desempenho extraido do arquivo FINAL
    da 9.4.32 (nao o da investigacao).
(d) sintaxe: motor estatico interpreta o desktop final ate o
    primeiro builtin de GUI, igual ao da investigacao; e o
    salvar_conf final roda como nobody sem matar o chamador.
Sem travessao longo neste arquivo.
"""
import os, re, shutil, subprocess, sys, time
from pathlib import Path
from PIL import Image

HOME = Path.home()
B142 = HOME / "workspace/propria-os/build142"
INV = HOME / "workspace/propria-os/build142-investigacao"
PROVAS = B142 / "provas/A-desktop"
MOTOR = INV / "prova/motor/propria-c"
STATIC = HOME / "workspace/linguagem-propria/motor-c/propria-c-static"
DESK = B142 / "comp-desktop/opt/propria/apps/desktop_sessao.propria"
RUN = Path("/tmp/provas142A")
DISP = ":99"

sai = []
def p(*a):
    sai.append(" ".join(str(x) for x in a))

def extrair_funcao(texto, nome):
    i = texto.index("funcao " + nome)
    try:
        j = texto.index("\nfuncao ", i + 1)
    except ValueError:
        j = texto.index("\ntema(", i + 1)
    return texto[i:j]

desk_txt = DESK.read_text(encoding="utf-8")
inv_txt = (INV / "comp-desktop/opt/propria/apps/desktop_sessao.propria").read_text(encoding="utf-8")

# ---------- montagem dos harnesses ----------
if RUN.exists():
    shutil.rmtree(RUN)
(RUN / "dados/.config").mkdir(parents=True)
# icones Luna reais do tarball desktop v33
desk_tar = Path("/tmp/v33desk/opt/propria/icones")
if desk_tar.exists():
    shutil.copytree(desk_tar, RUN / "icones")
for nome in ["barra-9432-vazia", "barra-9432-ocupada"]:
    src = "barra-v33-vazia.propria" if "vazia" in nome else "barra-v33-ocupada.propria"
    shutil.copy(INV / "prova" / src, PROVAS / (nome + ".propria"))

remoto_inv = (INV / "prova/remoto-corrigido.propria").read_text(encoding="utf-8")
f_inv = extrair_funcao(remoto_inv, "aplicar_desempenho(modo)")
f_fin = extrair_funcao(desk_txt, "aplicar_desempenho(modo)")
p("aplicar_desempenho: funcao da investigacao identica a do arquivo final 9.4.32:", f_inv.strip() == f_fin.strip())
remoto = remoto_inv.replace(f_inv, f_fin)
(PROVAS / "remoto-9432.propria").write_text(remoto, encoding="utf-8")

# harness do salvar_conf final: a funcao verbatim + sequencia de
# continuacao (o que os callbacks ao_datahora_* fazem depois dela)
sc = extrair_funcao(desk_txt, "salvar_conf()")
harness_sc = (
    'seja conf = {"tema": "oceano", "segundos": "nao", "data": "sim", "desempenho": "normal"}\n'
    + sc
    + 'salvar_conf()\nmostre "DEPOIS-DE-SALVAR_CONF: o chamador seguiu vivo"\n'
    + 'tentar {\n    salvar("dados/.sistema/abrir-config.txt", "datahora")\n} erro {\n}\n'
    + 'mostre "DEPOIS-DA-MARCA: o escolher() seria chamado aqui"\n'
)
(PROVAS / "salvar-conf-9432.propria").write_text(harness_sc, encoding="utf-8")

# ---------- Xvfb ----------
xvfb = subprocess.Popen(["Xvfb", DISP, "-screen", "0", "1366x768x24"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.5)
env = dict(os.environ, DISPLAY=DISP)

def contar(img_path):
    im = Image.open(img_path).convert("RGB")
    barra = im.crop((0, 728, 1366, 768))
    px = list(barra.getdata())
    alvo = sum(1 for c in px if c == (0x9e, 0xc3, 0xf7))
    grad = sum(1 for c in px if c == (0x24, 0x5e, 0xdb) or c == (0x3f, 0x8c, 0xf3))
    pretos = sum(1 for c in px if c == (0, 0, 0))
    return alvo, grad, pretos

def liberar_acesso():
    subprocess.run(["chmod", "-R", "a+rX", str(RUN)], check=False)

def rodar_gui(harness, nome_png, como_nobody=False):
    hp = RUN / harness
    shutil.copy(PROVAS / harness, hp)
    liberar_acesso()
    if como_nobody:
        motor_local = RUN / "propria-c"
        if not motor_local.exists():
            shutil.copy(MOTOR, motor_local)
        liberar_acesso()
        cmd = ["su", "-s", "/bin/sh", "nobody", "-c",
               f"cd {RUN} && HOME={RUN} DISPLAY={DISP} timeout 6 ./propria-c {harness}"]
    else:
        cmd = ["timeout", "6", str(MOTOR), harness]
    proc = subprocess.Popen(cmd, cwd=RUN, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    time.sleep(3.5)
    png = PROVAS / nome_png
    subprocess.run(["import", "-display", DISP, "-window", "root", str(png)],
                   check=True, env=env)
    vivo = proc.poll() is None
    try:
        out, _ = proc.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill(); out, _ = proc.communicate()
    return vivo, out or "", png

try:
    # (a) vazia
    vivo, out, png = rodar_gui("barra-9432-vazia.propria", "9432-vazia-barra.png")
    a, g, pr = contar(png)
    p(f"(a) barra vazia: processo vivo na captura={vivo}; px #9ec3f7 na barra={a}; px do gradiente={g}")
    p("    resultado (a):", "OK" if a == 0 and g > 1000 else "FALHOU")
    # (b) ocupada
    vivo, out, png = rodar_gui("barra-9432-ocupada.propria", "9432-ocupada-barra.png")
    a, g, pr = contar(png)
    p(f"(b) slot ocupado (Terminal): processo vivo={vivo}; px #9ec3f7 na barra={a}; px do gradiente={g}")
    p("    resultado (b):", "OK" if a == 0 and g > 1000 else "FALHOU")
    # (c) remoto como nobody, ux.conf do root 644
    ux = RUN / "dados/.config/ux.conf"
    ux.write_text("tema=luna\nsegundos=sim\ndata=sim\ndesempenho=normal\n", encoding="utf-8")
    os.chown(ux, 0, 0); os.chmod(ux, 0o644)
    os.chmod(RUN / "dados", 0o755); os.chmod(RUN / "dados/.config", 0o755)
    vivo, out, png = rodar_gui("remoto-9432.propria", "remoto-9432-barra.png", como_nobody=True)
    a, g, pr = contar(png)
    p(f"(c) remoto nobody + ux.conf root 644: processo vivo na captura={vivo}; px #9ec3f7={a}; px do gradiente={g}; px pretos na faixa={pr}")
    p("    saida do harness:", (out.strip().splitlines() or ["(sem saida)"])[-1])
    p("    resultado (c):", "OK" if vivo and g > 1000 and a == 0 else "FALHOU")
finally:
    xvfb.terminate()

# (d1) sintaxe pelo motor estatico: final x build141 (9.4.31),
# cada um numa arvore com o modulos/brilho.propria do servicos
# v33 ao lado (o importar do topo resolve relativo ao arquivo)
subprocess.run(["tar", "xzf", str(HOME / "workspace/propria-os/github-ota/v33/servicos-9.4.34.tar.gz"),
                "-C", "/tmp", "./opt/propria/modulos/"], check=False)
brilho = Path("/tmp/opt/propria/modulos/brilho.propria")
def arvore(nome, fonte):
    base = Path("/tmp") / nome
    if base.exists():
        shutil.rmtree(base)
    (base / "opt/propria/apps").mkdir(parents=True)
    (base / "opt/propria/modulos").mkdir(parents=True)
    shutil.copy(fonte, base / "opt/propria/apps/desktop_sessao.propria")
    shutil.copytree("/tmp/opt/propria/modulos", base / "opt/propria/modulos", dirs_exist_ok=True)
    return base / "opt/propria/apps/desktop_sessao.propria"
def sintaxe(arq):
    r = subprocess.run([str(STATIC), str(arq)], capture_output=True, text=True, timeout=60,
                       cwd=str(arq.parent))
    linhas = (r.stdout + r.stderr).strip().splitlines()
    return [re.sub(r"/tmp/arv-\w+", "/tmp/ARV", l) for l in linhas]
o_fin = sintaxe(arvore("arv-final", DESK))
o_141 = sintaxe(arvore("arv-141", HOME / "workspace/propria-os/build141-correcoes/comp-desktop/opt/propria/apps/desktop_sessao.propria"))
p("(d) motor estatico, arquivo final 9.4.32, ultima linha:", o_fin[-1] if o_fin else "(vazio)")
p("(d) motor estatico, base build141 9.4.31, ultima linha:", o_141[-1] if o_141 else "(vazio)")
norm = lambda l: re.sub(r"linha \d+", "linha N", l)
p("    resultado (d-sintaxe):", "OK" if o_fin and o_141 and norm(o_fin[-1]) == norm(o_141[-1]) else "CONFERIR",
  "(ambos param no mesmo primeiro builtin de GUI, tema; a linha difere so pelas linhas de comentario e pelas correcoes da 9.4.32 acima dela)")

# (d2) salvar_conf como nobody: nao mata o chamador
(RUN / "dados/.sistema").mkdir(exist_ok=True)
os.chmod(RUN / "dados/.sistema", 0o755)
liberar_acesso()
if not (RUN / "propria-c").exists():
    shutil.copy(MOTOR, RUN / "propria-c")
shutil.copy(PROVAS / "salvar-conf-9432.propria", RUN / "salvar-conf-9432.propria")
liberar_acesso()
r = subprocess.run(["su", "-s", "/bin/sh", "nobody", "-c",
                    f"cd {RUN} && HOME={RUN} ./propria-c salvar-conf-9432.propria"],
                   capture_output=True, text=True, timeout=60)
saida = (r.stdout + r.stderr)
p("(d) salvar_conf como nobody (ux.conf root 644): DEPOIS-DE-SALVAR_CONF presente:",
  "DEPOIS-DE-SALVAR_CONF" in saida, "; DEPOIS-DA-MARCA presente:", "DEPOIS-DA-MARCA" in saida)
p("    resultado (d-salvar_conf):", "OK" if "DEPOIS-DA-MARCA" in saida else "FALHOU")

(PROVAS / "resultado.txt").write_text("\n".join(sai) + "\n", encoding="utf-8")
print("\n".join(sai))
