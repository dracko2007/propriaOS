# Etapa 8 — Propria OS Server (build98)

Edição Server sobre a fundação OTA: servidor multi-usuário de
arquivos e programas. Edição = conjunto de componentes; nenhuma
imagem nova. Motor intocado (9.4).

## Versões publicadas (repo build98/repo, manifesto v6)

| componente | versão | arquivo | bytes | sha256 |
|---|---|---|---|---|
| motor | 9.4 | motor-9.4.tar.gz | 123557 | 37ee03a8857b62058775cfe40d7efd93d98ac1ef8b0c82b1021a7ec2359ed890 |
| desktop | 9.2.2 | desktop-9.2.2.tar.gz | 11502 | 881e543a0591af1128bbf942c80f529af77c69052a986cf343e79cd898339bbf |
| apps | 9.3.1 | apps-9.3.1.tar.gz | 10570 | 157e3a011b601e7415faa1dd36b9ff4d8e53fb40e62b6eb2232f6b840e9d43f7 |
| shell | 9.4.2 | shell-9.4.2.tar.gz | 19637 | 1b72d6075b3daad0452d43f12242d6e260f611572bfe45f69e98645fe1800f7d |
| servicos | 9.3.9 | servicos-9.3.9.tar.gz | 247206400 | ccfc1cfe810e70aca474b8ca2a56ad3eea0adf58974593a28cdd91f4c998c794 |

Manifesto **v6**: sha256
`62e812f695f6af1bf1468e25622b48742c16665e0111e48c6a214f698252750e`,
campo "anterior" = sha do v5
(`f4ba36bc9d25f9269609a5efd8d57978be9f838a21d96a3804981ac1fdfbed40`),
assinatura verificada com a chave do projeto. (Durante o
desenvolvimento o v6 foi republicado com servicos
9.3.2→9.3.9 e shell 9.4.1→9.4.2; os discos de teste que haviam
ancorado um rascunho tiveram a âncora removida como andaime
documentado nos drivers — numa máquina real o v6 sai uma vez.)

## Desenho

### (a) Multi-usuário [shell 9.4.2 + servicos]
- Shell: `usuarios` (lista), `usuarios adicionar <nome>`,
  `usuarios remover <nome>` (a remoção apaga as contas e MANTÉM
  a pasta). Nome: `^[a-z_][a-z0-9_]{1,15}$`, recusando sistema
  (root, nas, qbit, admin, qualquer nome do /etc/passwd).
- Senha: o próprio shell pede duas vezes com `stty -echo` via
  `leia()`, grava num temporário em dados/.sistema e chama
  `sistema/usuarios.py criar <nome> <tmp>`; o script lê a 1ª
  linha e APAGA o arquivo (finally). A senha nunca vai por
  argv, log ou evento. Eventos: `usuario-criado: <nome>` /
  `usuario-removido: <nome>` (sem senha).
- usuarios.py criar: pasta `dados/usuarios/<nome>` 700 do
  usuário; `adduser` (shell /bin/sh); grupo `propriausers`;
  chpasswd; persiste nome em `dados/.config/usuarios-lista.txt`
  e a linha do shadow em `dados/.config/usuarios.shadow` (600);
  `smbpasswd`; usuário do File Browser com escopo
  `/usuarios/<nome>` (ver c); conta Nextcloud se ele já estiver
  ativo (ver d). SSH: como o usuário tem shell e senha de
  sistema, o SSH (só LAN, firewall) funciona com a mesma senha
  — decisão documentada, não acidente.
- Boot: `05-usuarios.start` (starter da imagem substituído)
  recria nas/qbit como antes + cada usuário da lista (pasta
  700, grupo, hash do shadow persistido por cima; AVISO no log
  se faltar hash).
- Samba: share `[usuarios]` = dados/usuarios,
  `valid users = @propriausers`; o isolamento real é o 700.
  `dados/midia` segue 755 legível por todos.

### (b) Sessão remota Propria UX via xrdp [servicos]
- xrdp 0.10.1-r1 + xorgxrdp 0.10.2-r0 + TigerVNC 1.13.1-r5
  (backend Xvnc do sesman), Alpine 3.21 community. Fechamento
  COMPLETO via apk.static: 79 .apk, 112 MB, em
  `opt/propria/pacotes-server/` (lista: pacotes-server.txt).
  Instalado pelo gancho 1× por boot com
  `apk add --allow-untrusted --force-non-repository` (o flag é
  obrigatório no Alpine diskless — sem ele o apk recusa pacote
  fora de repositório "porque se perderia no reboot"; medido).
  Fechamento aparado NÃO funciona: a imagem 9.1 tem bibliotecas
  fundidas sem registro no banco do apk (perl, libGL) — medido.
- Gancho: `sistema/server/servidor.sh`, lançado ao fim do
  `40-midia.start` (starter da imagem substituído) com guarda
  anti-duplicidade por /proc; log em dados/.sistema/server.log;
  eventos `servidor-pacotes-instalados` e `servidor-rdp-ativo`.
  O `98-server.start` do componente é só documentação (starter
  novo nunca roda nesta base — regra da Etapa 7).
- Porta 3389 somada à lista LAN-only do nft (junto da 8083).
- Cert: cópias de dados/.config/tls.pem para /etc/xrdp a cada
  boot (fallback: certificado dedicado gerado).
- Sessão: sesman com modelos próprios (xrdp.ini só com a seção
  [Xvnc]; sesman.ini com EnableUserWindowManager=false);
  startwm.sh → `sistema/server/sessao-remota.sh`, que roda COMO
  o usuário: HOME=dados/usuarios/<nome>, XDG_RUNTIME_DIR
  próprio, atalhos dos arquivos do HOME no Desktop (a marca
  aparece), pcmanfm --desktop + janela do HOME, icewm, e o loop
  de `apps/desktop_sessao.propria` (a Propria UX do usuário),
  com log em ~/desktop-remoto.log.
- Restrições honestas da sessão remota (LEIA-ME.txt no
  componente): apps que escrevem fora da pasta do usuário
  (VPN/Compartilhar gravam em dados/ como root no console)
  falham a escrita na sessão remota — rodam sem derrubar o
  loop; Fotos/Arquivos/Torrent funcionam; a sessão local do
  console (root) não muda.

### (c) Painel por usuário
File Browser: banco com root = dados/arquivos e o link
`arquivos/usuarios -> ../usuarios` (criado pelo 50-webui.start,
que também passou a gravar o root no banco na criação). Cada
usuário do Server entra com escopo `/usuarios/<nome>` — provado
no host e no guest: a listagem mostra só a própria pasta;
tentativa de fuga (`../outro`) devolve 404. O admin mantém o
escopo atual (a pasta dados/arquivos inteira).

### (d) Nextcloud (melhor esforço — ENTREGUE, sem editor)
- nextcloud28 28.0.14-r0 + php82 8.2.35 (fpm + extensões incl.
  pdo_sqlite/sqlite3) + nginx 1.26.3-r5 + sqlite: fechamento
  completo, 88 .apk, ~126 MB, em `opt/propria/pacotes-nextcloud/`
  (lista: pacotes-nextcloud.txt), mesmo mecanismo de instalação
  por boot do item (b).
- Sobe pelo mesmo servidor.sh: php-fpm82 (nobody,
  127.0.0.1:9000, máx. 5 filhos) + nginx próprio na **8083**
  (LAN-only). Persistência: `dados/.sistema/nextcloud/config` e
  `.../data` (sqlite); /etc/nextcloud vira link para a config
  persistente a cada boot.
- Admin `admin` com senha aleatória em
  dados/.config/nextcloud-admin.txt (600). Usuário criado pelo
  `usuarios` DEPOIS do NC ativo ganha conta NC com a mesma
  senha (occ = `php82 console.php`, o pacote Alpine não traz o
  script occ). Usuários criados ANTES da primeira ativação não
  ganham conta retroativa — as senhas nunca existem em texto
  puro para recriá-las (limitação documentada).
- **Sem editor de documentos**: OnlyOffice/Collabora não têm
  pacotes limpos no Alpine 3.21 — lacuna documentada, nada
  fingido. O NC entrega arquivos web por usuário, calendário/
  contatos das apps padrão etc.

### (e) ajuda + eventos
`ajuda` com `usuarios`, a pasta usuarios/, as portas 3389/8083
e a seção "EDICAO SERVER" (conferido contra o dispatch).
Criação/remoção de usuário e ativações (pacotes, RDP,
Nextcloud) no eventos.log via evento.py — cadeia verificada
ÍNTEGRA ao fim de todos os runs.

## Os três defeitos que o aceite caçou (todos corrigidos)

1. **Senhas dos usuários não sobreviviam ao desligamento.**
   O `05-usuarios.stop` herdado da imagem salvava SÓ a linha do
   `nas` em usuarios.shadow a cada shutdown limpo, apagando os
   hashes dos usuários do Server; no boot seguinte eles
   renasciam travados (`!`) e o PAM recusava o RDP
   ("User does not exist, or could not be authenticated" —
   screenshot lido). O aplicar-senha.sh tinha a mesma doença
   nos dois pontos de escrita. Correção: os três escritores
   agora PRESERVAM as linhas dos demais usuários (merge);
   prova: após poweroff limpo, o shadow segue com
   nas+alice+bruno (hashes de 106) e o login RDP é aceito.
2. **Sessão remota morria em 0 s (startwm, código 2).** Cadeia
   de permissões dos componentes (modos de grupo 660/770,
   pensados para a sessão local root): (i) sessao-remota.sh
   ilegível; (ii) /opt/propria/sistema em 700 (a usuária não
   atravessa); (iii) o golpe final: o startwm.sh copiado do
   modelo 770 ficava **751 — executável mas ilegível**, e
   script via shebang precisa de LEITURA (`sh: can't open
   '/etc/xrdp/startwm.sh': Permission denied`, reproduzido como
   a usuária). Correção no servidor.sh a cada boot: chmod 755
   nos diretórios do caminho, 644 nos .propria/.png, 755 em
   sessao-remota.sh, propria-c e /etc/xrdp/startwm.sh.
   Prova: sessão sobe (Xvnc na 5910, 8 processos da alice,
   desktop_sessao dela rodando, log da sessão criado).
3. **Nextcloud "instalado" sem instalar.** Três causas em
   camadas: (i) nginx morria com `include fastcgi_params`
   relativo (emerg) — virou caminho absoluto e o servidor.sh
   passou a VERIFICAR a 8083 antes de anunciar; (ii) na
   primeira ativação o link /etc/nextcloud→config persistente
   ainda não existia, o occ escreveu na config de RAM e o
   `maintenance:install` morreu com "Cannot write into config
   directory" DEVOLVENDO 0 (sucesso falso) — correção: o setup
   cria o link ANTES do occ, verifica `instanceid` na config
   persistente e o servidor.sh tem AUTOCURA (marca sem
   instalação real → reativa); (iii) o config de fábrica aponta
   apps graváveis para /var/lib/nextcloud/apps, inexistente —
   "Environment not properly prepared" — correção: o servidor.sh
   cria o diretório do nobody a cada boot (e o setup também).

## Aceite (QEMU 4 GB RAM declarados, 2 vCPUs, imagem combinada
9.1 pristine + atualizar com este repo)

Runs principais: F/G (fluxo completo da imagem pristine),
CONT (continuação), DIAG5 (sessão+capacidade), DIAG6
(Nextcloud) — logs em logs/driver*.log e aceite-*.log;
correções intermediárias injetadas no componente em dados e
depois publicadas identicas no repo (9.3.3→9.3.9).

- OTA v6 baixa, verifica assinatura, aplica; histórico íntegro
  com o v6 ancorado; serviços do Server sobem sozinhos
  (xrdp provado por CONEXÃO RDP real, não por processo).
- Usuários alice (A) e bruno (B) criados pelo shell (fluxo de
  senha interativo); pastas 700; `usuarios` lista os dois.
- **Isolamento**: `su bruno -c 'cat .../alice/marca-A.txt'` →
  Permission denied (capturado); bruno lê a mídia comum.
- **Painel**: login alice → listagem `['marca-A.txt']`; login
  bruno → `['marca-B.txt']` (sem a marca alheia nos dois).
- **RDP real** (freerdp no sandbox sob Xvfb, hostfwd 3389):
  login aceito, sessão Propria UX da alice aberta —
  **screenshot LIDO** (rdp-alice-diag5b.png): PCManFM aberto na
  pasta dela (/opt/propria/dados/usuarios/alice) mostrando
  **marca-A.txt**, Desktop e desktop-remoto.log, sobre o fundo
  teal da Propria UX; segundo screenshot com o **Firefox ESR
  aberto dentro da sessão** (rdp-alice-diag5-firefox.png).
- **Nextcloud**: status.php `installed:true`; /login com
  requesttoken; POST de login do admin abre
  /index.php/apps/files/ autenticado (200); usuária duda
  criada pelo shell com o NC ativo → `occ user:list` mostra
  admin e duda (DIAG6: 16/16).
- Regressões: sessão local do console de pé (desktop_sessao
  do root nos /proc), serviços do NAS ouvindo (8082/445/21/22/
  8200/8443 nas listagens), eventos ÍNTEGRA, `atualizar
  historico` íntegro com o v6, senhas sobrevivendo a shutdown
  limpo (item 1 dos defeitos).

## Capacidade (medição real, QEMU 4 GB)

Método declarado: delta do `free` (coluna used) e do
MemAvailable entre (0) sistema+serviços sem sessão, (1) uma
sessão Propria UX, (2) a mesma sessão com Firefox ESR aberto
nela. A soma de RSS por processo do BusyBox subconta (ele
humaniza valores grandes: "60m"/"253m"), por isso os deltas
são a medida oficial — e os dois deltas concordam:

- Reserva medida SO+serviços (NAS + xrdp + Nextcloud, sem
  sessão): **241 MB** usados (MemAvailable 1671928 kB).
- (1) Sessão leve: 283 MB → **+42 MB por sessão**
  (MemAvailable −42928 kB).
- (2) Sessão + Firefox: 478 MB → **+237 MB por sessão**
  (MemAvailable −248560 kB); o Firefox sozinho ≈ +195 MB.

### Extrapolação (premissas declaradas)
Premissas: reserva de SO+serviços de **1,5 GB** em hardware
real (medido 0,24 GB na VM; margem para kernel/drivers e
variação — cache de disco NÃO conta como capacidade e não
entra na conta); sessão leve = 45 MB; sessão com Firefox =
240 MB; números por RAM — a CPU limita sessões INTERATIVAS
muito antes da RAM nas sessões leves (adoto ~2–3 sessões
leves ativas por thread e ~1 sessão Firefox ativa por 1–2
threads como teto prático).

- **Principal — Ryzen 7 1700X (8c/16t) + 16 GB**: úteis
  14,5 GB → por RAM: ~320 sessões leves ou ~60 com Firefox.
  Teto prático por CPU: ~32–48 leves ativas; ~8–16 com
  Firefox em uso real.
- **Secundário — 1700X + 32 GB**: úteis 30,5 GB → por RAM:
  ~675 leves ou ~127 com Firefox; teto por CPU igual ao de
  16 GB (a RAM extra serve a cache e a folga, não a mais
  sessões ativas simultâneas neste CPU).
- **Futuro — Dell PowerEdge R620, 512 GB DDR3, 24 núcleos
  (2× E5-2697 v2, 48 threads)**: úteis ~510 GB → por RAM:
  ~11 mil leves ou ~2.100 com Firefox (a RAM deixa de ser o
  limite); teto prático por CPU: ~96–144 leves ativas,
  ~24–48 com Firefox. Planejamento honesto: dezenas de
  sessões ativas simultâneas com folga enorme de RAM.

## Limitações e desvios honestos

- **Troca de componente grande na imagem de TESTE (2 GiB)**:
  aplicar o servicos (247 MB) com uma versão anterior já
  instalada estourou a partição de dados de 1,34 GB
  (`ERRO ao aplicar pendentes: No space left`, logado; o
  sistema manteve a versão anterior e bootou — degradação
  graciosa provada). O núcleo do aplicar é da IMAGEM (não
  sombreável por OTA) e a etapa proíbe imagem nova; em disco
  real a partição expande no 1º boot (pendrive/HDD do usuário)
  e a troca cabe com folga. Fica como item para a próxima
  imagem: aplicar apagando o componente antigo antes de
  extrair o novo.
- Instalação dos .apk a cada boot (rootfs RAM): na VM de
  teste (1,5 CPU compartilhada) o servidor.sh leva ~20–40 min
  até o "fim"; em hardware real são os mesmos ~240 MB locais,
  sem emulação — minutos. Os serviços do NAS sobem antes; só
  os do Server esperam o gancho.
- Nextcloud sem editor de documentos (item d) e sem storage
  externo mapeado para dados/usuarios (a conta NC tem os
  arquivos dela; o mapeamento via external storage fica como
  evolução possível).
- Clipboard/redirecionamento de disco do RDP não testados;
  backend Xvnc (não Xorg) por desenho.
- A barra da Propria UX (desktop_sessao.propria) roda na
  sessão remota (processo + log provados); nos screenshots o
  PCManFM maximizado cobre a maior parte da tela.
