#!/bin/sh
# Propria OS Server (Etapa 8): sessao remota Propria UX.
#
# Quem chama e o xrdp-sesman (via /etc/xrdp/startwm.sh, que o gancho
# do 40-midia.start aponta para ca a cada boot, depois de instalar
# os pacotes). Este script roda COMO O USUARIO LOGADO (nunca root):
# o X ja foi criado pelo xrdp (Xvnc) e DISPLAY ja vem no ambiente.
#
# A sessao e a MESMA Propria UX do console: IceWM (mesmo tema, das
# preferencias do sistema) + PCManFM + o laco do
# apps/desktop_sessao.propria no motor C. Diferencas honestas em
# relacao a sessao do console (root):
#   - HOME = dados/usuarios/<nome> (a pasta privada do usuario);
#   - o PCManFM abre ja na pasta do usuario e os arquivos do topo
#     da pasta ganham icones na area de trabalho (links em
#     ~/Desktop) - e assim que a marca do usuario aparece na tela;
#   - apps que escrevem fora da pasta do usuario (ex.: VPN e
#     Compartilhar gravam em dados/ como root no console) vao
#     falhar a gravacao como usuario comum - eles sao lancados em
#     segundo plano pelo desktop_sessao, entao a falha NAO derruba
#     a sessao; a barra/menu e os apps de leitura (Arquivos, Fotos)
#     funcionam normais dentro da pasta do usuario e da midia
#     compartilhada (dados/midia, leitura para todos).
USUARIO=$(whoami)
BASE=/opt/propria/dados/usuarios/$USUARIO
if [ -d "$BASE" ]; then
  HOME=$BASE
  export HOME
fi
export XDG_RUNTIME_DIR=/tmp/runtime-$USUARIO
mkdir -p "$XDG_RUNTIME_DIR" && chmod 700 "$XDG_RUNTIME_DIR"
# build138 (F2): a marca de fim DESTA sessao (ver o laco no
# fim do arquivo). Comeca limpa: marca velha de uma sessao
# anterior nao pode encurtar esta.
MARCA_FIM="/tmp/propria-sessao-fim-$(id -u)"
rm -f "$MARCA_FIM" 2>/dev/null
mkdir -p "$HOME/Desktop" "$HOME/.config" 2>/dev/null
# Icones da area de trabalho: um link para cada arquivo do topo da
# pasta do usuario (a marca dele incluida). Idempotente.
for f in "$HOME"/*; do
  [ -f "$f" ] || continue
  ln -sf "$f" "$HOME/Desktop/" 2>/dev/null
done
setxkbmap jp 2>/dev/null
# Firefox como usuario comum NESTA imagem: os processos de
# conteudo morrem com "Exiting due to channel error" e nenhuma
# pagina carrega (nem 127.0.0.1) - a sandbox de conteudo nao se
# da com o ambiente diskless/userns da imagem (como root ela
# nao se aplica e o Firefox funciona). Contorno provado no
# aceite da build120: desligar SO a sandbox de conteudo nas
# sessoes remotas; a causa raiz (namespaces na imagem) e
# assunto de rodada de imagem.
export MOZ_DISABLE_CONTENT_SANDBOX=1
eval $(dbus-launch --sh-syntax) 2>/dev/null
cd /opt/propria || exit 1
LOG=$HOME/desktop-remoto.log
echo "sessao remota Propria UX de $USUARIO em $DISPLAY ($(date))" >> "$LOG" 2>/dev/null
pcmanfm --desktop >/dev/null 2>&1 &
icewm >/dev/null 2>&1 &
# Janela do gestor de arquivos ja aberta na pasta do usuario.
pcmanfm "$HOME" >/dev/null 2>&1 &
# build138 (F3): PARIDADE com a sessao do console - os DOIS
# ajudantes que o xinitrc local lanca (xinitrc:141,146) e que
# faltavam aqui:
#   - barra_strut.py: reserva a faixa da barra no IceWM (strut
#     EWMH). Sem ele, a barra era uma janela comum posicionada
#     uma unica vez: maximizadas deslizavam para baixo dela e
#     a faixa inferior do IceWM disputava o mesmo espaco. O
#     ajudante e agnostico de DISPLAY (XOpenDisplay(None): usa
#     o DISPLAY herdado, o :10+ desta sessao) e de corrida (ele
#     ESPERA a janela "Barra Propria" nascer, varrendo a arvore
#     a cada 1 s, e reaplica se a barra renascer no laco).
#   - popup_vigia.py: o clique-fora fecha os pop-ups, como no
#     console. O grab e por DISPLAY (raiz deste Xvnc), nao
#     colide com o grab da sessao local no :0. A marca que ele
#     grava e POR USUARIO (ver popup_vigia.py corrigido):
#     /tmp/propria-fechar-popups-<uid> - a sessao local (root)
#     e esta (usuario comum) nao se consomem mais.
# Os logs internos dos ajudantes vao para /var/log/*.log; como
# usuario comum a escrita pode falhar e os dois toleram isso
# (o strut enfileira e tenta de novo; o vigia engole OSError) -
# a funcao nao depende do log. Se um ajudante nao subir, a
# sessao segue sem ele, como o xinitrc ja previa para o console.
python3 /etc/propria/barra_strut.py >/dev/null 2>&1 &
python3 /etc/propria/popup_vigia.py >/dev/null 2>&1 &
# O laco do console, com a saida da build138 (F2): se o desktop
# em Propria encerrar, volta - A MENOS que a sessao esteja
# encerrando de proposito (o "Sair": o energia.sh grava a
# marca desta sessao e mata os processos dela; o laco ve a
# marca e NAO relanca).
while [ ! -f "$MARCA_FIM" ]; do
  ./propria-c apps/desktop_sessao.propria >> "$LOG" 2>&1
  [ -f "$MARCA_FIM" ] && break
  echo "desktop Propria (remoto) encerrado - reiniciando em 2s" >> "$LOG" 2>/dev/null
  sleep 2
done
echo "sessao remota de $USUARIO encerrada pelo Sair ($(date))" >> "$LOG" 2>/dev/null
# Derruba o que restou DESTA sessao (processos do proprio uid)
# e devolve o controle ao sesman, que fecha o Xvnc.
killall icewm 2>/dev/null
killall pcmanfm 2>/dev/null
exit 0
