#!/usr/bin/env python3
# build138-remoto: monta a arvore de staging mesclando as propostas
# F1 (desktop robusto), F2 (energia/vigia/sair) e F3 (strut/marca).
# Le as propostas e as arvores originais; escreve SO na staging.
# Cada substituicao exige contagem exata; qualquer divergencia
# aborta sem escrever o arquivo afetado.
import os, sys

B = os.path.expanduser("~/workspace/propria-os")
ST = os.path.join(B, "build138-remoto")
ORIG_DESK = os.path.join(B, "build133/comp-desktop/opt/propria/apps/desktop_sessao.propria")
ORIG_REMOTA = os.path.join(B, "build135/comp-servicos/opt/propria/sistema/server/sessao-remota.sh")
ORIG_40 = os.path.join(B, "build135/comp-servicos/etc/local.d/40-midia.start")

def ler(p):
    with open(p, encoding="utf-8") as f:
        return f.read()

def gravar(p, txt):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(txt)
    print("escrito:", p.replace(ST, "staging"))

def sub(txt, velho, novo, n=1, rotulo=""):
    c = txt.count(velho)
    if c != n:
        print("FALHA %s: esperado %d, achado %d\n--- trecho ---\n%s" % (rotulo, n, c, velho[:200]))
        sys.exit(1)
    return txt.replace(velho, novo)

# ---------- 1) DESKTOP: base F1 + edicoes F3 (marca por usuario) ----------
desk = ler(os.path.join(ST, "propostas/F1/desktop_sessao.propria"))
f3desk = ler(os.path.join(ST, "propostas/F3/desktop_sessao.propria"))

# bloco global da F3: extrai verbatim do arquivo da F3 (entre o
# comentario "# build138 (F3): a marca" e a linha em branco final
# antes do comentario "# grava a marca")
ini = f3desk.index("# build138 (F3): a marca do clique-fora")
fim = f3desk.index("# grava a marca por usuario")
bloco = f3desk[ini:fim].rstrip() + "\n\n"
ancora = "# grava a marca /tmp/propria-fechar-popups quando o clique"
desk = sub(desk, ancora, bloco + ancora, 1, "desktop: inserir global marca_popups")
desk = sub(desk,
    "# grava a marca /tmp/propria-fechar-popups quando o clique",
    "# grava a marca por usuario /tmp/propria-fechar-popups-<uid>\n# (global marca_popups, definida logo acima) quando o clique",
    1, "desktop: comentario da marca")
# os 5 pontos de consumo (texto identico ao original; a F1 nao os tocou)
desk = sub(desk,
    'seja r = aparar(executar_cmd(["/bin/sh", "-c", "if [ -f /tmp/propria-fechar-popups ]; then M=$(stat -c %Y /tmp/propria-fechar-popups 2>/dev/null || echo 0); A=$(date +%s); rm -f /tmp/propria-fechar-popups; echo IDADE $((A - M)); fi"]))',
    'seja r = aparar(executar_cmd(["/bin/sh", "-c", "if [ -f \'" + marca_popups + "\' ]; then M=$(stat -c %Y \'" + marca_popups + "\' 2>/dev/null || echo 0); A=$(date +%s); rm -f \'" + marca_popups + "\'; echo IDADE $((A - M)); fi"]))',
    1, "desktop: snippet do tique")
desk = sub(desk,
    'executar_cmd(["rm", "-f", "/tmp/propria-fechar-popups"])',
    'executar_cmd(["rm", "-f", marca_popups])',
    4, "desktop: rm direto x4")
# furo residual do CONTRADITORIO (alegacao A, ataque 2): no
# tique(), o pendente e apagado ANTES de acao_energia(), cujo
# executar_cmd nao tem rede - um die ali matava o callback e o
# motor desligava o tique para sempre (perdia a acao E o
# relogio). A rede nao muda a semantica de perda da acao, so
# impede a morte do tique.
desk = sub(desk,
    '        energia_pendente = ""\n        energia_pendente_cmd = ""\n        acao_energia(nome_p, cmd_p)',
    '        energia_pendente = ""\n        energia_pendente_cmd = ""\n'
    '        # build138 (contraditorio): o disparo vai em tentar/erro.\n'
    '        # Sem a rede, um die dentro de acao_energia matava este\n'
    '        # callback e o motor desligava o tique para sempre.\n'
    '        tentar {\n'
    '            acao_energia(nome_p, cmd_p)\n'
    '        } erro {}',
    1, "desktop: tentar no disparo de energia do tique")
gravar(os.path.join(ST, "comp-desktop/opt/propria/apps/desktop_sessao.propria"), desk)

# ---------- 2) SESSAO-REMOTA: original + F3 (ajudantes) + F2 (saida do laco) ----------
rem = ler(ORIG_REMOTA)
# F3: lancar barra_strut + popup_vigia antes do laco do desktop
f3rem = ler(os.path.join(ST, "propostas/F3/sessao-remota.sh"))
ini = f3rem.index("# build138 (F3): PARIDADE")
fim = f3rem.index("python3 /etc/propria/popup_vigia.py")
bloco_f3 = f3rem[ini:fim] + "python3 /etc/propria/popup_vigia.py >/dev/null 2>&1 &\n"
ancora_laco = "# O mesmo laco do console: se o desktop em Propria encerrar, volta."
rem = sub(rem, ancora_laco, bloco_f3 + ancora_laco, 1, "remota: ajudantes F3")
# F2: marca de fim por uid, removida na subida (apos o bloco XDG)
ancora_xdg = 'mkdir -p "$HOME/Desktop" "$HOME/.config" 2>/dev/null'
rem = sub(rem, ancora_xdg,
    '# build138 (F2): a marca de fim DESTA sessao (ver o laco no\n'
    '# fim do arquivo). Comeca limpa: marca velha de uma sessao\n'
    '# anterior nao pode encurtar esta.\n'
    'MARCA_FIM="/tmp/propria-sessao-fim-$(id -u)"\n'
    'rm -f "$MARCA_FIM" 2>/dev/null\n' + ancora_xdg,
    1, "remota: MARCA_FIM")
# F2: o laco ganha condicao de saida e rabo limpo
rem = sub(rem,
    "# O mesmo laco do console: se o desktop em Propria encerrar, volta.\nwhile true; do\n  ./propria-c apps/desktop_sessao.propria >> \"$LOG\" 2>&1\n  echo \"desktop Propria (remoto) encerrado - reiniciando em 2s\" >> \"$LOG\" 2>/dev/null\n  sleep 2\ndone",
    "# O laco do console, com a saida da build138 (F2): se o desktop\n"
    "# em Propria encerrar, volta - A MENOS que a sessao esteja\n"
    "# encerrando de proposito (o \"Sair\": o energia.sh grava a\n"
    "# marca desta sessao e mata os processos dela; o laco ve a\n"
    "# marca e NAO relanca).\n"
    "while [ ! -f \"$MARCA_FIM\" ]; do\n"
    "  ./propria-c apps/desktop_sessao.propria >> \"$LOG\" 2>&1\n"
    "  [ -f \"$MARCA_FIM\" ] && break\n"
    "  echo \"desktop Propria (remoto) encerrado - reiniciando em 2s\" >> \"$LOG\" 2>/dev/null\n"
    "  sleep 2\n"
    "done\n"
    "echo \"sessao remota de $USUARIO encerrada pelo Sair ($(date))\" >> \"$LOG\" 2>/dev/null\n"
    "# Derruba o que restou DESTA sessao (processos do proprio uid)\n"
    "# e devolve o controle ao sesman, que fecha o Xvnc.\n"
    "killall icewm 2>/dev/null\n"
    "killall pcmanfm 2>/dev/null\n"
    "exit 0",
    1, "remota: laco com saida")
gravar(os.path.join(ST, "comp-servicos/opt/propria/sistema/server/sessao-remota.sh"), rem)

# ---------- 2b) SERVIDOR.SH: reparo de travessia (contraditorio, alegacao B) ----------
# A imagem entrega /opt e /opt/propria em 0755 (apkovl da ISO
# 9.1.3), mas nenhum codigo REPARA um 700 vindo de qualquer
# origem: servidor.sh e a guarda do 40-midia so chmodam os
# filhos. Sem travessia, o sesman nao inicia o Xvnc do usuario
# comum (errno 13, o S0 do rig). Estende o bloco existente.
srv = ler(os.path.join(B, "build135/comp-servicos/opt/propria/sistema/server/servidor.sh"))
srv = sub(srv,
    "  chmod 755 /opt/propria/apps /opt/propria/icones \\\n    /opt/propria/sistema /opt/propria/sistema/server 2>/dev/null",
    "  # build138: a travessia dos DOIS diretorios entra no mesmo\n"
    "  # bloco - a imagem os entrega em 755, mas nada reparava um\n"
    "  # 700 vindo de qualquer origem, e sem +x em /opt/propria o\n"
    "  # sesman nem inicia o Xvnc do usuario comum (errno 13).\n"
    "  chmod 755 /opt /opt/propria /opt/propria/apps /opt/propria/icones \\\n"
    "    /opt/propria/sistema /opt/propria/sistema/server 2>/dev/null\n"
    "  # build138 (prova do rig): os ajudantes da sessao sao\n"
    "  # lancados COMO O USUARIO (python3 /etc/propria/...): com\n"
    "  # 750/660 de root eles nem sao lidos e a correcao da barra\n"
    "  # nasce morta. Normaliza a leitura a cada boot, como o\n"
    "  # restante do bloco faz com os seus arquivos.\n"
    "  chmod 644 /etc/propria/barra_strut.py /etc/propria/popup_vigia.py 2>/dev/null",
    1, "servidor.sh: chmod da travessia")
gravar(os.path.join(ST, "comp-servicos/opt/propria/sistema/server/servidor.sh"), srv)

# ---------- 3) 40-midia.start: original + trecho F2 no fim ----------
s40 = ler(ORIG_40)
trecho = ler(os.path.join(ST, "propostas/F2/40-midia.start-trecho.txt"))
ini = trecho.index("# build138 (F2): o vigia ROOT")
fim = trecho.index("\n--------------------------------------------------------------------", ini)
bloco40 = trecho[ini:fim].rstrip() + "\n"
if "energia-vigia" in s40:
    print("FALHA 40-midia: trecho ja presente")
    sys.exit(1)
gravar(os.path.join(ST, "comp-servicos/etc/local.d/40-midia.start"), s40.rstrip() + "\n\n" + bloco40)

# ---------- 4) copias diretas ----------
import shutil
shutil.copy(os.path.join(ST, "propostas/F2/energia.sh"),
            os.path.join(ST, "comp-servicos/opt/propria/sistema/energia.sh"))
shutil.copy(os.path.join(ST, "propostas/F2/energia-vigia.sh"),
            os.path.join(ST, "comp-servicos/opt/propria/sistema/energia-vigia.sh"))
os.makedirs(os.path.join(ST, "comp-desktop/etc/propria"), exist_ok=True)
shutil.copy(os.path.join(ST, "propostas/F3/popup_vigia.py"),
            os.path.join(ST, "comp-desktop/etc/propria/popup_vigia.py"))
print("copias ok: energia.sh, energia-vigia.sh, popup_vigia.py")

# ---------- 6) APP-VIGIA: o log nao pode matar o app (rig, S1 causa 1) ----------
# Provado no rig: /tmp/apps/<slug>.log pre-existente de root
# (644, criado pela sessao local) faz o `>>` do vigia falhar
# ANTES de o app executar - sem janela, sem crash, sem rastro.
# O cabecalho do proprio vigia promete o contrario ("o vigia
# nunca impede o app de rodar"). Correcao: escolher um log
# gravavel por ESTE usuario (padrao -> por-uid -> /dev/null)
# ANTES de rodar o app; o app roda uma unica vez.
vig = ler(os.path.join(B, "build135/comp-servicos/opt/propria/sistema/app-vigia.sh"))
vig = sub(vig,
    'LOG="/tmp/apps/${SLUG}.log"\nmkdir -p /tmp/apps 2>/dev/null',
    'LOG="/tmp/apps/${SLUG}.log"\nmkdir -p /tmp/apps 2>/dev/null\n'
    '# build138: se o log padrao ja existe de outro usuario (a\n'
    '# sessao local, de root, lancou o mesmo app antes: 644), o\n'
    '# redirecionamento abaixo falharia ANTES de o app executar.\n'
    '# Escolhe um log gravavel por quem esta lancando; em ultimo\n'
    '# caso o app roda sem log - rodar sem log e melhor que nao\n'
    '# rodar, que e a promessa do cabecalho deste vigia.\n'
    'if ! ( >> "$LOG" ) 2>/dev/null; then\n'
    '  LOG="/tmp/apps/${SLUG}-$(id -u).log"\n'
    '  if ! ( >> "$LOG" ) 2>/dev/null; then\n'
    '    LOG=/dev/null\n'
    '  fi\n'
    'fi',
    1, "app-vigia: log gravavel")
gravar(os.path.join(ST, "comp-servicos/opt/propria/sistema/app-vigia.sh"), vig)

# ---------- 7) BARRA_STRUT.PY: conteudo intacto, so o modo muda ----------
# O rig provou a logica (strut aplicado com o ajudante lancado
# como o usuario), mas o arquivo viaja 750 de root e o usuario
# da sessao nem o le. Entra na staging sem tocar no conteudo,
# com 644; o servidor.sh corrigido tambem normaliza no boot.
os.makedirs(os.path.join(ST, "comp-desktop/etc/propria"), exist_ok=True)
shutil.copy(os.path.join(B, "build133/comp-desktop/etc/propria/barra_strut.py"),
            os.path.join(ST, "comp-desktop/etc/propria/barra_strut.py"))
print("copia ok: barra_strut.py (conteudo intacto, modo 644)")

# ---------- 8) modos dos arquivos ----------
# O empacotador barra modos fora do padrao (a guarda nasceu do
# acidente dos 0660 em que nenhum servico subiu). Padroes: os
# das arvores de origem, com tres excecoes PROVADAS no rig:
# energia.sh 755 (o desktop so o chama se [ -x ] para o
# usuario; o script se auto-protege por uid e o vigia root
# valida o pedido), app-vigia.sh 755 (o desktop o chama
# DIRETAMENTE via nohup como o usuario da sessao; a 750 a
# sessao remota recebia Permission denied RC=126 e nenhum
# app lancava - RETESTE-315; o script cai para o log por-uid
# quando o padrao nao e gravavel), popup_vigia.py e
# barra_strut.py 644 (lancados como o usuario via python3).
for p, m in [
    ("comp-desktop/opt/propria/apps/desktop_sessao.propria", 0o640),
    ("comp-desktop/etc/propria/popup_vigia.py", 0o644),
    ("comp-desktop/etc/propria/barra_strut.py", 0o644),
    ("comp-servicos/opt/propria/sistema/energia.sh", 0o755),
    ("comp-servicos/opt/propria/sistema/app-vigia.sh", 0o755),
    ("comp-servicos/opt/propria/sistema/energia-vigia.sh", 0o750),
    ("comp-servicos/opt/propria/sistema/server/sessao-remota.sh", 0o750),
    ("comp-servicos/opt/propria/sistema/server/servidor.sh", 0o750),
    ("comp-servicos/etc/local.d/40-midia.start", 0o750),
]:
    os.chmod(os.path.join(ST, p), m)
print("modos normalizados")
print("STAGING MONTADA")
