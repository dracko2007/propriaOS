# NOTAS-108 — Segunda revisão externa × código do build107 (componentes, sem OTA, sem ISO)

Data: 2026-12-02. Origem: segunda revisão externa sobre a verificação
e as correções do build107 (13 itens A–L), incluindo um **adendo** do
dono/revisor com refinamentos aos itens H, B, F e L — os trechos
marcados "(adendo)" abaixo vieram dele.

Regras respeitadas: **repo OTA build100 INTOCADO** (congelado no
manifesto v9), **nenhuma ISO assada**, **árvores do build107
intocadas** (copiadas para `build108/`; só as cópias mudaram — um
`__pycache__` gerado por engano pela simulação in-process foi
removido e a árvore do build107 conferida de volta ao estado
entregue). Motor 9.6 e desktop 9.4.0 **não mudam** (tarballs do
build106).

## Versões novas (tarballs em `build108/pacotes/`)

| Componente | De → Para | sha256 do tarball | Tamanho | Entradas |
|---|---|---|---|---|
| servicos | 9.4.3 → **9.4.4** | `9a8874a86417cc56c48048966508953e8d0e7338c08e601c0f8fe64fdce559e1` | 258.935.645 B | 1120 (= build107) |
| shell | 9.5.5 → **9.5.6** | `113db80c4c5ccf20d77c2a20409b549eab2c5efb06e5f00294ee54de613bef80` | 1.090.270 B | 31 (= build107) |
| apps | 9.3.4 → **9.3.5** | `a6967ade50304b4f59baca7783369b9ba02bca16ba4ecf8ea10aee72ddffdeab` | 19.627 B | 17 (= build107) |

Diff build107→build108 (`diff -rq`): **só** `instalar.py`,
`expandir.py`, `componentes.py` (servicos), `auditoria.sh`,
`rede.sh`, `propria_os.propria` (shell), `instalador.propria`
(apps) + os três `versao.txt`. Nada mais.

## Tabela item a item (A–L)

### A. Starters 95/96 "mortos no boot" — ❌ NÃO PROCEDE (a revisão errou)
A revisão afirmou que os ganchos de 40-midia/10-firewall cobririam
"só publicar, server, ia.sh e auditoria" e que backup (95) e
eventos (96) estariam silenciosamente inativos na 9.1.2.
**Refutação com o código executável**: o `40-midia.start` da
**imagem 9.1.2** (`build104/ovl104/etc/local.d/40-midia.start`,
byte-idêntico ao do build107 — `diff` vazio) contém, além dos
comentários das linhas 35–52:
- linha 54: `python3 /opt/propria/sistema/evento.py espelhar`
  (o 96-eventos: one-shot, idempotente pelo offset em
  `.sistema/eventos-ota.offset` — rodar de novo não duplica elos);
- linhas 58–60: laço do backup com guarda anti-duplicidade por
  /proc — `nohup /bin/sh -c 'while true; do python3
  /opt/propria/sistema/backup.py ciclo ...; sleep 3600; done' &`
  (o 95-backup).
O 40-midia roda na posição 40 do `local`, depois do aplicador (01)
e do sombreamento (02), com o disco de dados já montado (o próprio
starter exige o mountpoint). Publicar (linhas 26–31), server
(70–75) e ia (82–87) usam o mesmo padrão, e a auditoria é lançada
pelo `10-firewall.start` (`auditoria.sh aplicar`).
**Nada mudou.** (O cozimento da 9.1.3 embarcar os starters 95–99
em `/etc/local.d` continua valendo como formalização — as guardas
impedem duplicidade com os ganchos.)

### B. BLKPG com número errado — ✅ PROCEDE (confirmado) → CORRIGIDO
- **Constante**: `instalar.py:347` (imagem) e a cópia do build107
  em `expandir.py` montavam `(1 << 30) | (24 << 16) | (0x12 << 8)
  | 105` = **0x40181269** = `_IOW(0x12, 105, 24)`. O kernel
  (`linux/blkpg.h`) define BLKPG = `_IO(0x12, 105)` = **0x1269**
  (aritmética conferida: dir=1/size=24 na forma antiga × dir=0 na
  do kernel). Com o número errado o ioctl voltava **ENOTTY** — o
  caminho BLKPG **nunca funcionou**, nem no instalador nem no
  expandir do build107 (que herdou a construção).
- **Correção**: `BLKPG = 0x1269` nas DUAS cópias
  (`instalar.py:354`, `expandir.py:44` — varredura: não há
  terceira cópia). Opcodes conferidos: ADD=1, RESIZE=3 (DEL=2 não
  é usado). Estrutura conferida: `blkpg_partition` de 152 B
  (start@0, length@8, pno@16 — 148 arredondado pelo alinhamento
  de 8) e `blkpg_ioctl_arg` de 24 B (op/flags/datalen + padding +
  ponteiro@16, datalen=152) — corretas, não mudaram.
- **Por que as instalações funcionaram mesmo assim**
  (`reler_particoes`, instalar.py): o caminho primário é
  **partprobe**; com EBUSY, libera o disco e tenta partprobe de
  novo; o BLKPG é só o TERCEIRO recurso — e falhando ele também,
  o instalador aborta com a orientação de reiniciar e rodar de
  novo: a tabela NO DISCO sempre esteve certa e o boot seguinte a
  lê do zero, com o caminho de retomada reconhecendo o
  encolhimento pronto. Ou seja: o BLKPG era uma otimização para
  evitar reboot; o fallback carregou todas as instalações.
- **(adendo) Falha visível, nunca engolida**: conferido —
  `expandir.py/avisar_kernel_direto` captura o OSError e **loga**
  ("expansao: BLKPG falhou (%r); resize2fs dira a verdade…");
  `instalar.py/blkpg_atualizar` acumula os erros por partição e
  `reler_particoes` os transforma em RuntimeError com orientação.
  Nenhum `except: pass` no caminho do ioctl.
- **(adendo) `start` byte a byte**: no expandir, o início nunca
  muda (só o fim cresce) → o start da GPT é sempre o que o kernel
  conhece. No instalador, `blkpg_atualizar` agora **recusa o
  RESIZE se o início mudou** (`ini_k != p["first"]` lido de
  `/sys/class/block/<part>/start`): BLKPG não move partição —
  vira erro explícito e cai no caminho reboot+retomada, em vez de
  mandar um start que o kernel rejeitaria (ou pior, aceitaria
  errado).
- **Prova**: aritmética dos dois valores + leitura dos fluxos.
  **Prova parcial declarada**: o smoke test do ioctl em
  dispositivo real NÃO foi possível nesta VM — não há loop
  devices (`/dev/loop-control` inexistente, `losetup -f` falha,
  módulo `loop` ausente). A confirmação em dispositivo
  (size antes/depois via sysfs, sem reboot) fica para o aceite
  da 9.1.3 em guest.

### C. C1-B unidades (loop) — ✅ JÁ ESTAVA CORRETO no build107
A revisão mirava o texto do plano/.md, não o código entregue.
Conferido no `expandir.py` do build107 (= build108, sem mudança):
- `aplicar_sizelimit_loop()`: `LOOP_GET_STATUS64` (0x4C05) → muda
  só `lo_sizelimit` (offset 32 da `loop_info64`) → `LOOP_SET_
  STATUS64` (0x4C04), chamado **antes** do `LOOP_SET_CAPACITY`
  (0x4C07) e do resize (ordem nas linhas 285–298);
- o `lo_sizelimit` gravado é a **extensão alvo** da partição
  (não o tamanho antigo — o defeito descrito não existe);
- o tamanho do `resize2fs` vai em **setores** (`"%ds"`), unidade
  absoluta de 512 B — **não há divisão por 4096 em nenhum ponto**
  do arquivo (grep: 0 ocorrências), logo não há presunção de
  bloco de 4 KiB; com bs de 1/2 KiB a conta é a mesma.
**Nada mudou.**

### D. C2 aperto (instalador) — ⚠️ PROCEDE em 2 de 3 pontos → CORRIGIDO
1. **e2fsck**: o build107 aceitava rc ∈ {0, 1, 2}. A revisão tem
   razão: rc=2 é "erros corrigidos, REINICIE" — o próprio e2fsck
   pede reboot antes de confiar no fs. **Agora só (0, 1)**;
   rc=2 aborta como os demais (a retomada reconhece o estado
   depois do reboot).
2. **Teto `novo_last ≤ part["last"]`**: **já estava no build107**
   (a sanidade dura confere `first ≤ novo_last ≤ min(last atual,
   fim da lacuna)` antes do `pack_into`) — este subponto não
   procede contra o build107 (procedia contra a 9.1.2).
3. **Arredondamento para cima**: `fs_setores = (blocos * bs +
   511) // 512` (era piso). Com bs real de ext (1024/2048/4096,
   todos múltiplos de 512) piso e teto coincidem — a fórmula
   certa não depende disso.
- **Prova** (`provas/sim108.py` + `sim108_inprocess.py`, imagem
  GPT real de 8 GiB + stubs, diferencial build107 × build108):
  - build108 + dumpe2fs falhando → aborta, **GPT byte-idêntica**;
  - build108 + e2fsck rc=8 → aborta, GPT intacta;
  - build108 + **e2fsck rc=2 → aborta, GPT intacta** (status nomeia
    o rc=2);
  - build107 (controle) + e2fsck rc=2 → **GPT ESCRITA**
    (last=2099199): o rc=2 passava e o encolhimento prosseguia —
    o aperto muda o comportamento exatamente onde devia;
  - build108 + tudo ok → GPT escrita com last=2099199 (mesmo
    valor correto do build107 — sem regressão);
  - arredondamento: unidade — (3 blocos × 1000 B): piso=5 setores
    × teto=6; com bs=4096/1024 os dois coincidem (provado por
    avaliação das expressões extraídas dos dois arquivos).

### E. C3 (00-dados) — ✅ JÁ ESTAVA CORRETO no build107
O build107 **não** usa grep de UUID em `/proc/cmdline` (os dois
problemas da revisão — casar PARTUUID e o fallback errado no
live — não existem). A desambiguação é por **disco-pai via
sysfs**: `disco_de()` resolve `/sys/class/block/<part>` por
`readlink -f` + dirname; o disco de boot é identificado pela
fonte montada em `/` (instalado) ou em `/media/*` (live — o
pendrive); a PROPRIA_DADOS **do mesmo disco do boot** vence;
sem boot identificável, vence a do disco com PROPRIA_RAIZ;
por fim, ordem determinística. É exatamente o desenho que a
revisão pede para o cenário crítico (live numa máquina já
instalada → escolhe os dados do pendrive, não os do disco
interno). **Nada mudou** (prova por leitura; o cenário de dois
discos em guest segue para o aceite da 9.1.3, como no build107).

### F. S1 lista branca — ✅ PROCEDE → CORRIGIDO (shell 9.5.6)
O portão do build107 era lista **negra** de portas (TCP
{21,22,139,445,3389,6881,8080–8084,8200,8443} + UDP {137,138}):
porta nova ou esquecida passava. Agora a tabela `inet
auditoria` (gerada por `portao_fechar()`, capturada na prova) é:
```
table inet auditoria {
    chain input {
        type filter hook input priority -10; policy accept;
        iifname "tailscale0" ct state established,related accept
        iifname "tailscale0" drop
    }
}
```
- **Semântica de prioridade (adendo)**: chain em -10 roda ANTES
  da `inet propria` (0). `accept` em -10 **não** pula a tabela
  principal — o pacote aceito segue para a chain 0 (que aceita
  tailscale0, como precisa ser para o estado LIGADA funcionar);
  `drop` em -10 é **final**. É isso que faz a lista branca
  funcionar com a chain enxuta acima. Respostas de conexões
  iniciadas pelo NAS passam (established,related); a LAN não é
  tocada (a regra só casa `iifname "tailscale0"`); o WireGuard
  chega pela interface física, não por tailscale0 — o nó
  continua na tailnet com o portão fechado.
- **DECISÃO EXPLÍCITA (adendo) — icmp/icmpv6 e gestão com a
  auditoria DESLIGADA: isolamento TOTAL.** O drop genérico
  derruba também ping (icmp/icmpv6) e qualquer porta de gestão,
  sem exceções. O dono **não** se tranca fora: (1) a LAN não é
  afetada em nenhum estado; (2) o interruptor é um comando
  local no console/desktop (`auditoria ligar`); (3) o aparelho
  segue visível na tailnet (o túnel não cai) — ligou, abriu.
  A decisão está escrita no cabeçalho do `auditoria.sh`, no
  comentário do `portao_fechar()` e no **texto do comando
  `auditoria`** (ajuda do shell: "O isolamento com ela desligada
  e total: nem ping (icmp) responde pela Tailscale").
  Estado LIGADA: como hoje — a tabela some por inteiro.
- **Prova parcial declarada**: a tabela gerada foi capturada da
  função real (`provas/gate108.nft`); `nft -c -f` está
  **bloqueado pelo sandbox** (netlink "Operation not permitted",
  rc=3) — inclusive dentro de `unshare -rn` (netns nova) e
  inclusive para a tabela do build107, cuja estrutura
  (table/chain/prioridade) é a que roda em produção desde a
  9.1.2. A validação de sintaxe/carga fica para o aceite da
  9.1.3 em guest.

### G. M3a forma do udhcpc — ✅ PROCEDE → CORRIGIDO (shell 9.5.6)
A forma do build107 (`timeout 45 udhcpc -i $IFACE -t 6 -T 3 -p
$PIDF`, sem -n/-q/-b) apostava no daemonizar pós-lease do
BusyBox: correto no caminho feliz, mas o **cliente residente
vivia sob o mesmo timeout da espera inicial** — lease lento ou
daemonizar falho = timeout matando quem renova. Nova forma, em
**duas fases** (o padrão que a revisão prescreve):
- **Fase 1 (limitada)**: `timeout 45 udhcpc -i $IFACE -n -q -t 6
  -T 3 -p $PIDF` — obtém o primeiro lease ou falha; `-n` sai sem
  lease, `-q` sai logo após obtê-lo. (A dupla -n -q SOZINHA era
  o bug original do M3a; aqui ela é só a fase 1.)
- **Fase 2 (residente, SEM timeout)**: `udhcpc -i $IFACE -b -p
  $PIDF` — `-b` manda para o fundo; ele confirma o lease e
  renova sozinho, tentando de novo se o roteador cair. O
  pidfile passa a ser dele (a reconexão continua encerrando o
  anterior pelo pidfile).
- **Prova** (`provas/rede108.sh`, chroot Alpine real + stubs,
  log em `provas/udhcpc.log` e `provas/timeout.log`): o
  `conectar` completou (WIFIOK) e o udhcpc foi chamado
  exatamente 2 vezes — fase 1 `[-i wlan0 -n -q -t 6 -T 3 -p
  /var/run/udhcpc.wlan0.pid]` **através** do timeout (o stub de
  timeout registrou 1 única invocação:
  `45 udhcpc -i wlan0 -n -q -t 6 -T 3 -p ...`) e fase 2
  `[-i wlan0 -b -p /var/run/udhcpc.wlan0.pid]` **direta, sem
  timeout**. Semântica das flags conferida no `--help` do
  **BusyBox 1.37.0 da própria imagem** (extraído do .apk
  embarcado): `-b` "Background if lease is not obtained",
  `-n` "Exit if lease is not obtained", `-q` "Exit after
  obtaining lease", `-f` "Run in foreground".
  A renovação ao longo de horas segue não observada (como no
  build107) — a forma agora é a documentada para isso.

### H. Injeção via rede.conf / wpa_supplicant.conf — ⚠️ PARCIAL → CORRIGIDO o vetor real (shell 9.5.6) — PRIORIDADE ALTA
- **Parse do rede.conf: NÃO procede como descrito.** Não há
  `. "$CONF"`, `source` nem `eval` em nenhum consumidor: o
  `rede.sh` extrai com `sed -n 's/^wifi_ssid=//p'` /
  `s/^wifi_senha=//p` (linhas 175–176) e o arquivo temporário
  do `conectar` com `s/^ssid=//p` / `s/^senha=//p` (227–228);
  os demais consumidores são o `instalar.py` (Python, leitura
  por linha) e os escritores `.propria`. Prova: conf malicioso
  com `wifi_ssid=$(touch /tmp/pwn_parse)` e senha com backticks
  — valores extraídos **literalmente**, nenhum arquivo criado.
- **O vetor REAL estava na geração do wpa_supplicant.conf**
  (e o adendo o nomeou com precisão): o build107 montava
  `ssid="$(esc "$SSID")"` / `psk="$(esc "$SENHA")"` — o escape
  de `\` e `"` **não cobre quebra de linha**: um SSID/senha com
  `\n` injetaria diretivas arbitrárias no bloco `network={}`.
- **Correção (adendo, forma blindada prescrita)**: o conf agora
  só recebe hexadecimal, sem aspas:
  - `ssid=<hex>` — formato nativo do wpa_supplicant, aceita
    qualquer byte sem escape;
  - `psk=<64 hex>` **pré-calculado**: PBKDF2-HMAC-SHA1(senha,
    sal=SSID, 4096 iterações, 32 bytes) via
    `hashlib.pbkdf2_hmac` — o mesmo cálculo do wpa_passphrase,
    **sem** wpa_passphrase e **sem** senha em argv: os valores
    chegam ao Python pelo **ambiente** (`os.environb`, byte a
    byte). A função `esc()` foi aposentada. Falha do cálculo =
    erro explícito antes de escrever o conf.
- **Prova** (`provas/rede108.sh`, mesmo chroot da prova G) com
  o payload obrigatório do adendo —
  SSID `Test$(touch /tmp/pwn_ssid)"';\id`` ` e senha
  `se"nha $(touch /tmp/pwn_psk) \`id\`;fim`:
  `/tmp/pwn_ssid` e `/tmp/pwn_psk` **não foram criados**; o
  conf gerado (`provas/wpa-gerado.conf`) contém um único bloco
  `network={}` com `ssid=546573742428...69646060` (exatamente o
  hex do payload) e `psk=47c6d5c8...e9d28` (exatamente o
  PBKDF2 esperado, conferido por cálculo independente), e
  **nenhum** ssid/psk entre aspas.

### I. salvar() × TOCTOU — ✅ mecanismo JÁ CORRETO; cobertura ESTENDIDA (shell 9.5.6, apps 9.3.5)
- **`salvar()` preserva o inode**: `propria.c:1876` —
  `fopen(caminho, "wb")`, que **trunca o arquivo existente**
  mantendo permissões e inode (sem unlink, sem rename). Prova
  com o motor C real: pré-criado 0600 → após `salvar()`,
  **mesmo inode (243→243), modo 600**, conteúdo gravado;
  controle sem pré-criar → nasce 0660 (umask desta VM; na
  imagem, 0644) legível pelo grupo/outros.
- **O `.wifi-conectar.tmp` NÃO foi esquecido no build107**:
  `configuracoes.propria` protege os dois (linhas 204 e 213:
  `install -m 600 /dev/null` antes do `salvar()` + chmod de
  cinto). Nestes dois pontos a revisão **não procede**.
- **Mas a mesma janela existia em OUTROS escritores de segredo
  que o build107 não tocou** — corrigidos agora com o mesmo
  padrão (nascer 0600 antes do conteúdo):
  - shell `propria_os.propria` (`wifi conectar`):
    `.wifi-conectar.tmp` e o `rede.conf` persistente eram
    `salvar()` → chmod **depois**;
  - shell `propria_os.propria` (`usuarios adicionar`):
    `.senha-novo-usuario.tmp` era `salvar()` direto, **sem
    chmod nenhum depois**;
  - apps `instalador.propria`: `instalador-wifi-teste.tmp`
    (tela 9) e `instalador-senha.tmp` (a senha do sistema!) +
    `instalador-wifi.tmp` (tela 5) — `salvar()` com o chmod só
    no comando seguinte.
- **Prova**: motor real (acima) + smokes de execução:
  `instalador.propria` sob Xvfb abre e fica no loop da GUI sem
  nenhum erro (timeout esperado); `propria_os.propria` sobe e
  fica no console aguardando comando, sem erros (o módulo
  `sistema_os.propria` vem da imagem — dependência pré-
  existente entre árvores, inalterada).

### J. Nomes NVMe/eMMC — ✅ JÁ ESTAVA CORRETO no build107
Nenhum dos três arquivos deriva disco↔partição por cirurgia de
string: todos resolvem pelo **sysfs**
(`/sys/class/block/<part>` → readlink → diretório pai):
- `00-dados.start`: `disco_de()` = basename(dirname(readlink -f
  /sys/class/block/$PART)); tamanhos de `/sys/class/block/
  <disco>/size` e `<part>/start`;
- `expandir.py`: `achar_particao()` lê `.../<part>/partition` e
  o pai pelo readlink; `tamanho_disco()` idem;
- `instalar.py`: `disco_pai()` pelo realpath do sysfs e
  `nome_part()` pela regra "disco terminado em dígito ganha
  `p`" (nvme0n1→nvme0n1p4, mmcblk0→mmcblk0p4, sda→sda4).
- **Prova** (`provas/nomes108.sh`, chroot com sysfs falso no
  layout do kernel, código REAL dos três arquivos):
  sda4→sda ✓, nvme0n1p4→nvme0n1 ✓, nvme0n1p12→nvme0n1 ✓,
  mmcblk0p4→mmcblk0 ✓, sdb12→sdb ✓ — `disco_de`, `disco_pai`,
  `nome_part` (ida e volta) e `achar_particao` certos nos 5
  casos (`provas/nomes-resultado.txt`). **Nada mudou** — não
  foi preciso criar função nova: a "função única" que a
  revisão pede já é, na prática, o sysfs.

### K. hidepid=2 — ✅ aplicado certo; impacto analisado, SEM quebra real
- **Onde/quando**: `10-firewall.start` (servicos) remonta
  `/proc` com `hidepid=2` — o starter roda **a cada boot**
  (local.d), então a mitigação é reaplicada sempre; melhor
  esforço com aviso se o remount falhar.
- **Impacto por serviço** (quem lê `/proc` de quem):
  - guardas por `/proc/[0-9]*/cmdline` dos starters
    (40-midia: publicar/backup/server/ia; 95/96 idem) rodam
    como **root** — hidepid não esconde nada de root: **sem
    efeito**;
  - `publicar.py`/`backup.py`/`evento.py`: lançados como root
    pelos starters — idem;
  - qBittorrent (uid 1001) e File Browser: não enumeram
    processos alheios; enxergam os próprios (o dono sempre vê
    os seus) — **sem efeito**;
  - xrdp/sesman: o sesman roda como root (vê tudo); as sessões
    de usuário veem os próprios processos, que é o que a UX
    usa — **sem efeito funcional**; `ps`/`top` de usuário
    comum passam a mostrar só os próprios processos (efeito
    cosmético, e é justamente a intenção da mitigação);
  - desktop/shell: rodam como root (console) ou como o
    usuário da sessão para os próprios processos — **sem
    efeito**.
- **Conclusão**: nenhuma quebra real identificada; o desenho
  fica como está. **Nada mudou** além deste registro.

### L. removidos.txt × realpath — ✅ PROCEDE → CORRIGIDO na forma do adendo (servicos 9.4.4)
O build107 já recusava `..`, absoluto e fora-do-território,
mas **não** via symlink no caminho — e a prova abaixo mostra o
furo ao vivo. Correção na **forma correta do adendo** (a
primeira versão desta correção validava o realpath do ARQUIVO
e foi refeita: ela bloquearia a remoção legítima de um symlink
obsoleto):
1. o relativo continua sem absoluto e sem `..` (validação de
   texto existente);
2. imediatamente antes do `os.remove`, confere-se
   **`os.path.realpath(os.path.dirname(alvo))` idêntico ao pai
   lógico** — diretório-symlink no caminho recusa; o arquivo
   listado **nunca** é resolvido, então um symlink obsoleto
   continua removível (remove apaga o link, não o destino).
- **Prova** (`provas/componentes108.sh`, namespace, diferencial
  build107 × build108):
  - build108: remoção normal ✓; **symlink obsoleto removido
    com o destino fora-do-território INTACTO** ✓;
    **arquivo sob diretório-symlink → RECUSADO** (log:
    "diretorio pai resolvido '/opt/propria/fora' difere do
    logico '/opt/propria/sistema/atalho'") e o arquivo de fora
    **INTACTO** ✓; recusas antigas (`../`, absoluto,
    fora-do-território, diretório) intactas ✓;
  - build107 (controle): o caso do diretório-symlink **APAGOU
    o arquivo de fora** ("removido da raiz:
    opt/propria/sistema/atalho/segredo.txt") — o furo era real.

## Placar da segunda revisão

- **Procedem e foram corrigidos**: B (BLKPG), D (2/3), F (lista
  branca), G (udhcpc), H (vetor real: wpa conf), L (realpath).
- **Procede parcial / cobertura estendida**: I (mecanismo já
  certo; faltavam 3 escritores de segredo).
- **Já estava correto no build107**: C, D(2/3 — o teto), E, J,
  I (configuracoes, os dois arquivos).
- **Não procede**: A (95/96 vivos pelo 40-midia), H-parse
  (nunca houve source/eval).
- **Análise sem mudança de código**: K (hidepid=2 sem quebra).

## O que o cozimento da ISO 9.1.3 deve embarcar (checklist ATUALIZADO)

Substitui o checklist das NOTAS-107 nos itens de versão; o resto
dela (fundação nos caminhos reais, starters, identidade) continua
valendo com estas trocas:

1. **Componentes**: motor **9.6** e desktop **9.4.0** dos tarballs
   do build106; shell **9.5.6**, servicos **9.4.4** e apps
   **9.3.5** dos tarballs DESTE build108 — árvores **verbatim**
   no registro de componentes da imagem.
2. **Fundação nos caminhos reais da imagem** — copiar da árvore
   do servicos **9.4.4** (build108): `etc/local.d/00-dados.start`,
   `etc/local.d/03-expandir.start`,
   `opt/propria/sistema/ota/expandir.py`,
   `opt/propria/sistema/ota/componentes.py`,
   `opt/propria/sistema/instalador/instalar.py` (é daqui que sai
   o BLKPG 0x1269 da imagem — o `instalar.py` do ovl104 ainda tem
   o número errado).
3. **Starters 95–99 em `/etc/local.d` da imagem** (da árvore do
   servicos 9.4.4): formalização do item A/M4 — os ganchos do
   40-midia/10-firewall podem ficar; as guardas impedem
   duplicidade.
4. **Checagem de identidade componente × overlay (M4-hashes)**:
   sha256 igual para todo arquivo presente na imagem e em
   componente embutido sob o mesmo `versao.txt`; divergiu, o
   build **falha**.
5. Restante como nas NOTAS-107: ovl a partir da base 9.1.2,
   `versao` da imagem = 9.1.3, repo OTA **congelado** no
   manifesto v9.

## Lacunas honestas

- B: o ioctl BLKPG corrigido não foi exercitado em dispositivo
  de bloco real nesta VM (sem loop devices); aritmética,
  estrutura e fluxos de fallback sustentam a correção. Fecha no
  aceite da 9.1.3 em guest (size via sysfs antes/depois).
- F: a tabela nft nova não foi carregada nem validada com
  `nft -c` (sandbox sem netlink, até em netns nova); a estrutura
  é a do portão que roda desde a 9.1.2. Fecha no aceite.
- G: a renovação de lease por horas não foi observada; a forma
  em duas fases segue o `--help` do BusyBox da imagem e o
  comportamento documentado do udhcpc.
- C/E: como no build107 — matemática e lógica provadas, o
  exercício em hardware/guest (loop real, dois PROPRIA_DADOS)
  fica para o aceite da 9.1.3.

## Arquivos de prova (`build108/provas/`)

- `sim108.py`, `sim108_inprocess.py`, `stubs/` — D (e regressão
  do C2): cenários A/B/C/D × build107 × build108.
- `componentes108.sh` — L em namespace (diferencial 107 × 108).
- `rede108.sh` + `entrada.txt`, `esperado.sh`, `vereditos.txt`,
  `wpa-gerado.conf`, `udhcpc.log`, `timeout.log` — G + H no
  chroot Alpine com stubs.
- `nomes108.sh` + `nomes-resultado.txt` — J (5 nomes × 3
  arquivos, código real).
- `gate108.nft` — a tabela que o `portao_fechar()` do build108
  gera, capturada com nft stubado (F).
