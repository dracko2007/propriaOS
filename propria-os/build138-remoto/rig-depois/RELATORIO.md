# build138-remoto: prova no rig (ANTES × DEPOIS)

Data: 2026-12-07 (JST). Guest: `a132.qcow2` (v31: servicos 9.4.31, desktop 9.4.27) no rig KVM do notebook Debian (host `master`). Nada publicado, nenhuma IMG gerada.

Credencial de teste criada nesta frente: usuario `remoto`, senha `remoto138` (uid 1003, home `/opt/propria/dados/usuarios/remoto`).

Evidencia bruta: `logs/coleta-final.tgz` (coleta138 completa do guest, desktop-remoto.log, energia.log, log diario), `logs/desktop-remoto.log`, `logs/energia.log`, `logs/diario-2026-12-07.log`, fotos em `fotos/`.

Resumo dos vereditos:

| Sintoma | ANTES (v31) | DEPOIS (staging build138) |
|---|---|---|
| S0 (sessao remota nao abre) | Confirmado e mais fundo que o rig-antes descreveu | Sem correcao de produto nesta staging (fora do escopo dela); sessao so abre com bancada |
| S1 (apps nao abrem no remoto) | Reproduzido, com 3 causas empilhadas | Parcial: o erro visivel some; o defeito funcional persiste neste guest |
| S2 (Desligar morto no remoto) | Reproduzido (rc 126, log intocado, guest de pe) | Via `sh`: CORRIGIDO e provado (guest desligou de verdade). Execucao direta segue rc 126 pelo modo do arquivo |
| S3 (Barra Propria sobre a barra do IceWM) | Reproduzido com medicao (sem strut, y=784) | Strut passa a existir quando o ajudante consegue rodar; a barra continua coberta na pratica |

## S0: veredito

O bloqueio da sessao remota neste guest NAO e so o usuario que faltava, e NAO e so a travessia de `/opt` e `/opt/propria`:

1. Nao existia usuario comum (so `nas`, uid 1000, home `/opt/propria/dados`). Criado o `remoto` pelo caminho oficial (`python3 /opt/propria/sistema/usuarios.py criar remoto <arquivo-da-senha>`, rodado como root no xterm local; coleta `01-criar-remoto.txt`). Sozinho, nao bastou: o RDP autenticava e o sesman respondia "X server could not be started" (foto `fotos/rdp-antes1.png`).
2. O diagnostico minimo prescrito (`chmod 711 /opt /opt/propria`) tambem NAO bastou: mesma falha (foto `rdp-antes2.png` no host). Neste guest, `/usr`, `/usr/bin`, `/usr/lib`, `/usr/sbin`, `/usr/share` e `/etc` tambem estavam 700 root (lista completa em `coleta138/19-dirs700.txt`).
3. Mesmo com os diretorios em 711/755, o usuario comum nao conseguia carregar NENHUMA biblioteca de `/usr/lib` pelo loader (EACCES em todas as dependencias via `ld-musl --list`), embora lesse os mesmos arquivos sem erro, os modos fossem normais (755/777/644), nao houvesse mount noexec nem overlay, e copias identicas das bibliotecas em `/tmp` carregassem. Como root, tudo carrega. A causa raiz desse terceiro nivel nao foi identificada (strace nao rendeu); e um comportamento especifico deste guest/imagem instalada. No hardware do dono a sessao do `teste` abria, entao isto nao e necessariamente o comportamento do produto em campo.

Bancada usada para destravar a sessao (diagnostico, NAO correcao de produto): copia de `/usr/lib` para `dados/usrlib-copia` (745,6 MB), arquivo `/etc/ld-musl-x86_64.path` apontando primeiro para a copia, `chmod 711` nos diretorios 700 de `/etc`, `/usr` e `/opt/propria` (incl. `/opt/propria/modulos`, sem o qual o desktop remoto entrava em loop de crash). Com isso a sessao remota abriu (Xvnc :10, IceWM 3.6.0; foto `fotos/rdp-antes5.png`). Essas alteracoes de bancada FICARAM no guest (ver "Estado final do guest").

## S1: apps nao abrem na sessao remota

### ANTES (arquivos v31)

Tres causas empilhadas, todas medidas:

1. **A parede dos logs de app**: `/tmp/apps/*.log` pre-existentes sao root 644 (criados por sessoes root anteriores; `/tmp` aqui nao e limpo no boot). O lancador do desktop roda `app-vigia.sh`, que faz `/bin/sh -c "<app>" >> /tmp/apps/<slug>.log`: o redirecionamento falha com Permission denied para o usuario comum e o app NUNCA executa. Prova: clique em Calculadora pelo menu Iniciar e por Todos os programas gerou `lancado: Calculadora` no desktop-remoto.log, mas nenhuma janela (client list inalterada), nenhum processo, log de 0 bytes com mtime antigo, e `echo teste >> /tmp/apps/calculadora.log` como `remoto` retorna "Permission denied". O vigia tambem nao monta pacote de crash (o `mkdir` em `dados/.sistema/crashes`, root 755, falha e ele sai em silencio). O app em si funciona: lancado a mao com DISPLAY=:10, a Calculadora roda.
2. **O estado envenenado pos-destruicao (o defeito da F1)**: abrir Todos os programas, fechar a janela Programas pelo X da moldura do IceWM (destruicao externa), reabrir o menu e clicar num app: o log registra `Aviso: erro no callback 'ao_item_luna': linha 2408: fechar(): janela invalida ou ja fechada` e o lancamento se perde. O mesmo erro mata os outros callbacks da sessao: `ao_energia_menu` (o botao Desligar nao faz NADA) e `ao_sair` (Fazer logoff nao faz nada). A sessao nao se recupera sozinha.
3. **A marca global compartilhada**: `rm: can't remove '/tmp/propria-fechar-popups': Operation not permitted` (arquivo criado pela sessao root, `/tmp` com sticky bit): e exatamente o alvo da F3.

### DEPOIS (staging aplicada e guest reiniciado)

- Clique simples (antes de qualquer destruicao): `lancado: Calculadora` registrado, SEM erro de callback. A janela continua sem abrir por causa da causa 1 (a staging nao mexe no `app-vigia.sh` nem na posse dos logs; confirmei com o log de 0 bytes e mtime intocado).
- Sequencia da destruicao: o erro `janela invalida ou ja fechada` NAO aparece mais (F1 cumpre o que promete no log). Porem o resultado funcional persiste neste guest: depois da destruicao externa, os cliques nos itens do menu fecham o menu e nao lancam nada, sem `lancado` e sem erro no log. Reproduzido 3 vezes, inclusive com a parede dos logs removida (chmod 666 de controle) e com o popup_vigia parado. Clique em Terminal, idem. O menu abre e fecha normalmente; os botoes de rodape (Desligar o computador) seguem respondendo e abrem o popup Energia.
- Leitura honesta: a F1 trocou a falha ruidosa por uma falha silenciosa neste guest; nao consegui isolar o mecanismo restante (suspeitas nao provadas: consumo do clique pelo caminho da marca/fechar-pela-marca, ou estado interno do desktop pos-destruicao). O que esta provado: app nao abre depois da sequencia, nas mesmas condicoes em que no ANTES tambem nao abria.

## S2: botao de desligar morto na sessao remota

### ANTES

- SSH como `remoto`, execucao direta: `/opt/propria/sistema/energia.sh: Permission denied`, rc=126 (arquivo `-rwxr-xr--` root: outros nao tem execucao). `energia.log` intocado (23 linhas), guest de pe.
- Via `sh`: o script roda mas cada escrita em `dados/.sistema/energia.log` falha (Permission denied) e o fim e `exec: line 74: poweroff: not found`. Nada desliga.
- GUI em sessao fresca: menu de energia abre, confirmacao abre ("Desligar o Propria OS agora?"), Confirmar registra `energia: desligar` no log da sessao e 60 s depois o guest continua de pe, `energia.log` intocado (foto `fotos/s2f3.png`).
- GUI na sessao envenenada (pos-S1): o botao Desligar nem abre o menu (erro `ao_energia_menu`, ver S1).

### DEPOIS

- Execucao direta como `remoto`: continua rc=126. Motivo: preservei na instalacao o modo original do arquivo vivo (754); o conteudo novo nao muda o modo. Se o produto espera o usuario comum executando o script diretamente, o modo de distribuicao precisa dar execucao a outros (ou o chamador oficial e via `sh`, como o desktop faz). Registro como ressalva de empacotamento, nao como falha da logica nova.
- Via `sh` (o caminho que o desktop usa): **funciona e foi provado de ponta a ponta**. `sh energia.sh desligar` retorna rc=0 e grava `dados/.sistema/energia-pedidos/remoto.pedido`; o vigia root (`energia-vigia.sh`, iniciado pelo `40-midia.start` novo, pid 3072) aceita e executa a sequencia como root. `energia.log`: `14:24:29 vigia | pedido desligar de 'remoto' aceito - executando como root`, seguido de `pedido recebido`, `marca de fim de sessao gravada`, `sincronizacao dos discos feita`, `tudo pronto`. O guest desligou de verdade (VM fora do ar no rig em menos de ~25 s apos o pedido).
- GUI Sair: o popup Energia abre, "Sair (volta para a tela de login)" mostra "Encerrando a sessao..." e fecha as janelas (foto `fotos/d-sair2.png`), mas a sessao NAO terminou em 60+ s: processos da sessao (desktop_sessao, sessao-remota.sh, Xvnc :10) seguiam vivos e o guest de pe. Parcial: o fluxo comeca, nao conclui neste guest, sem erro registrado no log da sessao.

## S3: Barra Propria flutuando sobre a barra do IceWM

### ANTES

Medido via SSH na sessao :10: janela "Barra Propria" 1280x40 em (5, 784), ou seja, 24 px fora da tela (tela 1280x800) e sob a barra do IceWM (774-800). `_NET_WM_STRUT`, `_NET_WM_STRUT_PARTIAL` e `_NET_WM_WINDOW_TYPE`: inexistentes. O IceWM a trata como janela comum: tem moldura com botoes, aparece na barra de tarefas do IceWM como um programa qualquer (foto `fotos/rdp-antes5.png`).

### DEPOIS

- Como a staging foi instalada: a barra continua em (5, 784), sem strut (foto `fotos/rdp-depois1.png`). Causa medida: a `sessao-remota.sh` nova lanca `python3 /etc/propria/barra_strut.py` como o usuario da sessao, mas o arquivo e `-rwxr-x---` root (750) e o `popup_vigia.py` e `-rw-rw----` root (660): o usuario comum nao executa nenhum dos dois (EACCES provado na mao), a saida e descartada (`>/dev/null 2>&1`) e nada acontece. Os ajudantes da F2/F3 nascem mortos para usuario comum com os modos atuais dos arquivos em `/etc/propria` (coleta `26-etcpropria.txt`).
- Com bancada pontual (chmod 755 no barra_strut.py e 644 no popup_vigia.py, coleta `27-perms-helpers.txt`) e o ajudante lancado como `remoto`: o strut APARECE: `_NET_WM_STRUT_PARTIAL = 0, 0, 0, 40`, `_NET_WM_STRUT = 0, 0, 0, 40`, e a `_NET_WORKAREA` do desktop principal cai de 1280x774 para 1280x760 (a faixa de 40 px passa a ser respeitada para maximizar janelas). Ou seja, a logica da F2 funciona; o bloqueio e permissao de arquivo.
- Limite visual: mesmo com o strut ativo, a janela da barra nao se move para a faixa reservada (segue em y=784) e continua coberta pela barra do IceWM na foto (foto `fotos/depois2.png`). A reserva de espaco existe; a sobreposicao visual persiste neste guest.

## Instalacao da staging (DEPOIS)

Caminhos efetivos descobertos no guest (coleta `23-efetivos.txt`): os componentes OTA em `dados/.sistema/componentes/<comp>/` sao a fonte que o starter reaplica; instalei nos DOIS lugares (arvore do componente e caminho vivo), preservando o modo de cada destino, com `.bak-138` de cada original (coleta `24-instala.txt`):

- `desktop_sessao.propria` (desktop): `/opt/propria/apps/` (644) e `componentes/desktop/opt/propria/apps/` (640). sha256 instalado 60886f3c... (o arquivo na pasta da staging desta VM; o hash caa83fef... que constava em registro anterior era de uma copia intermediaria no host e foi substituido pelo arquivo canonico da staging antes de instalar).
- `popup_vigia.py` (desktop): `/etc/propria/` e `componentes/desktop/etc/propria/` (660). sha256 592b3d36.
- `energia.sh` (servicos): `/opt/propria/sistema/` (754) e `componentes/servicos/opt/propria/sistema/` (750). sha256 743d67b0.
- `energia-vigia.sh` (novo): idem, 755/750. sha256 6a14d91f.
- `sessao-remota.sh` (servicos): `/opt/propria/sistema/server/` (755) e `componentes/servicos/opt/propria/sistema/server/` (750). sha256 49ee18df.
- `40-midia.start` (servicos): `/etc/local.d/` e `componentes/servicos/etc/local.d/` (750). sha256 c1bdc69b.

Guest reiniciado pelo fluxo normal (poweroff da sessao local + start no rig). Pos-boot: hashes conferem nos caminhos vivos, `energia-vigia.sh` rodando como root, diretorio `energia-pedidos` criado (coleta `25-posboot.txt`).

## Estado final do guest

- Arquivos da staging RESTAURADOS dos `.bak-138` nos 10 destinos (hashes dos originais reconferidos, coleta `29-restaura.txt`); `energia-vigia.sh` removido dos dois destinos; backups `.bak-138` apagados apos a restauracao.
- Modos de bancada revertidos: `/etc/propria/barra_strut.py` de volta a 750, `popup_vigia.py` de volta a 660 (via backup), `/tmp/apps/*.log` de volta a 644.
- Permanecem no guest (bancada do S0, documentada acima): usuario `remoto` criado, diretorios de sistema em 711, `/etc/ld-musl-x86_64.path` e a copia `dados/usrlib-copia`. Sem elas a sessao remota deste guest nao abre de forma alguma; remove-las e devolver o guest ao estado "quebrado como encontrado" fica a criterio do coordenador.
- Guest DESLIGADO pelo fluxo normal (poweroff), confirmado no rig ("nenhuma VM rodando").

## O que nao deu para provar

- A causa raiz do terceiro nivel do S0 (loader recusando as bibliotecas de `/usr/lib` para usuario comum com diretorios ja em 711/755). Sem isso, nao da para dizer se o S0 em campo e so empacotamento de permissoes ou algo da imagem instalada.
- Se no hardware do dono os logs de `/tmp/apps` tambem sao de root (a causa 1 do S1 depende de uma sessao root ter lancado os apps antes; neste guest era o caso). O mecanismo esta provado aqui; a prevalencia em campo, nao.
- O mecanismo exato do silencio pos-destruicao no DEPOIS (S1): provado o sintoma (menu abre, item nao lanca, nada no log), nao a causa.
- O Sair da GUI ate o fim (voltar a tela de login do xrdp): o encerramento nao concluiu em 60+ s neste guest; nao da para separar "lento" de "travado" sem esperar mais ou instrumentar a sessao-remota.sh.
- O comportamento da barra com strut num boot em que o ajudante ja nasca executavel: o teste do strut foi com o ajudante lancado a mao no meio da sessao, nao pelo fluxo de login.
