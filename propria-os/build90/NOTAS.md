# Propria OS 9.0 — Etapa 1 (fundação OTA) — notas de desenho

## Mecanismo de sombreamento (UM só, para todos os componentes)
- Cada componente é uma árvore de arquivos com caminhos relativos à raiz
  do sistema (ex.: `opt/propria/sistema/propria_os.propria`,
  `etc/local.d/20-torrent.start`) + um `versao.txt` na raiz do componente.
- A imagem traz a cópia-base em `/opt/propria/componentes/<nome>/`.
- No disco de dados, os componentes ativos vivem em
  `dados/.sistema/componentes/<nome>/`.
- Boot: `01-atualizar.start` (aplica pendentes/rollback) roda ANTES de
  `02-componentes.start`, que copia (arquivo a arquivo, preservando modo
  e symlinks) cada componente ativo do disco de dados SOBRE os caminhos
  da imagem. Como local.d roda antes de todos os starters de serviço
  (05+) e antes do console (iniciar.sh) e do desktop (90-desktop), este
  único passo cedo sombreia motor, shell, desktop, servicos e apps de
  forma coerente. Sem componente no disco de dados, vale a imagem.
- O núcleo OTA (01-atualizar, 02-componentes, 03-expandir e
  `sistema/ota/*.py`) NÃO é um componente: fica só na imagem, para um
  componente quebrado nunca matar o próprio mecanismo de recuperação.

## Componentes e versões iniciais
- motor 9.2 — propria-c, propria, propria.py, motor.propria
- shell 9.0.1 — sistema/propria_os.propria (comando atualizar + ajuda completa) + assistente/aplicar/qbit-hash
- desktop 9.0 — apps/desktop_sessao.propria, apps/desktop_gui.propria,
  etc/propria/xinitrc, etc/icewm/*
- servicos 9.0 — etc/local.d/05..90 (.start/.stop), etc/samba/smb.conf,
  etc/vsftpd/vsftpd.conf, etc/minidlna.conf
- apps 9.0 — apps/cliente_torrent.propria, gerenciador.propria, torrent.propria

## Manifesto e assinatura
- `manifesto.json` + `manifesto.json.sig` (Ed25519 destacado, raw).
- Sintaxe CONFIRMADA no host e no chroot Alpine (OpenSSL 3.3.7):
  assinar: `openssl pkeyutl -sign -inkey privada -rawin -in manifesto.json -out manifesto.json.sig`
  verificar: `openssl pkeyutl -verify -pubin -inkey chave-publica.pem -rawin -in manifesto.json -sigfile manifesto.json.sig`
  → imprime `Signature Verified Successfully` no stdout.
- A imagem ganhou `usr/bin/openssl` (closure apk: só usr/, libs
  libssl/libcrypto já existiam), `usr/bin/lspci` (pciutils) e
  `usr/sbin/resize2fs` (e2fsprogs-extra, arquivo real em usr/sbin) +
  libs novas (libext2fs/libe2p/libcom_err/libss/libpci) — testados por
  chroot no próprio overlay.

## Aplicador e rollback (01-atualizar / sistema/ota/aplicar.py)
- `dados/.sistema/pendentes/pendentes.json` = plano gravado pelo
  comando `atualizar`: {"componentes": {nome: {"arquivo","versao"}}}.
- Aplicar: backup do ativo (disco de dados, senão cópia da imagem) para
  `dados/.sistema/anteriores/<nome>/`, extrai o pacote em
  `dados/.sistema/componentes/<nome>/`, limpa pendentes, marca
  `aguardando-boot-ok` e põe `boots-falhos` = 1.
- Boot-ok: o shell Propria, ao subir (depois do banner, antes do loop),
  zera `boots-falhos` e apaga `aguardando-boot-ok`. Shell com erro de
  sintaxe nunca roda → nunca marca.
- Boot seguinte com `aguardando-boot-ok` presente: incrementa o
  contador; se chegar a >= 2, ROLLBACK (restaura `anteriores/` →
  `componentes/`, limpa contador/marca/pendentes) e o boot continua com
  a versão boa (02-componentes roda depois e sombreia a restaurada).
- Tudo logado em `dados/.sistema/ota.log`.

## Drivers (seção `drivers` do manifesto)
- IDs da máquina: `lspci -nn` (pciutils, agora na imagem) + `lsusb`;
  casamento por substring do id `VVVV:DDDD` no texto.
- Casou → `apk add <pacotes>` imediato (não é pendente de boot).
- Demo: PCI 8086:100e (e1000 do QEMU) → pacote `linux-firmware-none`
  (1.280 bytes no índice Alpine 3.21 — inofensivo, é o pacote vazio de
  "nenhum firmware"). Se o apk remoto falhar por egresso bloqueado no
  sandbox, a detecção e a tentativa ficam registradas; ver relatório.

## Expansão (03-expandir / sistema/ota/expandir.py)
- python3 (já na imagem) reescreve o GPT: porta da lógica de CRC de
  build87/build_combined.py. Move o GPT de backup para o fim real do
  disco, estica a última partição (PROPRIA_DADOS) até o último setor
  utilizável e atualiza a entrada híbrida 0x83 no MBR. Idempotente:
  se a partição já alcança o fim (menos folga de 1 MiB), não mexe.
- Depois `resize2fs` no dispositivo montado (no caso da imagem
  combinada é um loop com offset: o loop já cobre o disco todo atrás
  do offset; tenta LOOP_SET_CAPACITY via ioctl antes, por via das
  dúvidas). Qualquer erro = loga e não mexe mais.
- Localização da partição: se a fonte da montagem é partição direta,
  usa /sys/class/block/<part>/partition + disco pai; se é loop, casa o
  offset do loop com o first_lba das entradas GPT dos discos.

## Adição do usuário (2026-11-29, durante a Etapa 1): comando `ajuda` completo
- `mostrar_ajuda()` reescrito: lista os 19 comandos do dispatch
  (ajuda, versao, agora, ola, webui, torrents, sistema, servicos,
  apps, discos, backup, vpn, conectar, rede, limpar, eco, atualizar,
  sair, desligar) + seções ONDE FICAM AS COISAS (midia/, downloads/,
  .config/, painel 8082, SMB \\PROPRIAOS\dados), SERVIÇOS E PORTAS
  (8080/8082/8081/8200/21/22/445 — conferidas contra os starters),
  ATUALIZAÇÃO (atualizar → aplica no próximo boot → rollback) e
  SENHA (sem fábrica; assistente no 1º boot; uma senha para tudo).
- Conferido no host com o motor C (saída completa) e será capturado
  no teste serial do guest, item a item contra o dispatch.
- Componente shell sobe para 9.0.1 por esta adição; os pacotes de
  teste foram reconstruídos sobre ele (repo-teste shell 9.1,
  repo-quebrado shell 9.2).

## Incidente de ambiente (2026-11-29 ~04:51 JST)
- A célula reiniciou no meio dos testes: processos QEMU/drivers
  morreram e os pacotes apt (qemu/xorriso) sumiram (rootfs efêmero;
  ~/workspace persistiu intacto). Um replay automático de "os-intent"
  reinstala os pacotes registrados após o restart.

## Resultados finais dos testes (2026-11-29)
- testar_ota90.py: 64/64 (ajuda completa item a item; assinatura
  invalida aborta sem gravar pendentes; atualizar 9.0.1->9.1 baixa so
  o shell; boot 2 aplica e versao responde 9.1; quebrado 9.2 aplica,
  shell cai com erro de parse, contador=1; boot 4 ROLLBACK e o shell
  volta na 9.1, contador=0). Unica nota falsa do log bruto: "driver
  instalado" na suite OTA era falso-positivo de substring do proprio
  driver (a saida serial mostra DRIVER-NAO-INSTALADO para o
  linux-firmware-none remoto); a prova real de instalacao e a do
  testar_driver90 (doas, repositorio local).
- testar_driver90.py: 6/7 - deteccao 8086:100e, "Installing doas" na
  saida do atualizar, apk info confirma /usr/bin/doas. O item falho
  foi a pre-checagem "doas ausente" (timeout do apk info abrindo os
  repositorios remotos), nao a instalacao.
- testar_expansao90.py: 8/8 (bug corrigido: getsize em block device
  retorna 0 -> tamanho via sysfs/ioctl; fs 1354->5389 MiB no boot 1,
  kernel le a particao nova no boot 2, idempotente).
- testar_combinada90.py: 14/14 (regressao 8.9, incl. apk update).
- testar_assistente90.py: 18/18.
- Visual: build90/vt7-90b.png - desktop Propria no vt7 igual ao 8.9.
- Linguagem: ./testar 11/11.
- Incidente: a celula reiniciou ~04:51 e perdeu os pacotes apt;
  qemu/xorriso foram extraidos dos .deb em cache para
  ~/workspace/tools/ (persistente) e tambem restaurados no sistema
  pelo replay de os-intent.
