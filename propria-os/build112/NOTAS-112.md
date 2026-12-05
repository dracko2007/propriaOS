# NOTAS-112 — user-space Linux em Propria (motor 9.7 + bibliotecas)

Rodada da SPEC-userspace-propria.md, na fila do dono depois da
build111 (logs via OTA, v10) e da build113 (correção UEFI,
v11): **a lógica de hardware sai do C e dos scripts e vira
texto .propria**, atrás de uma ponte mínima nova no motor.
Trabalho sobre cópias das árvores correntes (build106 motor,
build111 shell/desktop, build113 serviços) — builds anteriores
intocadas.

**Conjunto PREPARADO, NÃO publicado** (regra do
congelamento) — e **RENUMERADO por decisão de 2026-12-03**:
a UI do dono (app Atualizador + ícones) sai como manifesto
**v12** por uma build114 separada; o conjunto desta build
passa a ser o **v13**, encadeado ao hash da v12 quando ela
for publicada. Por isso número e campo `anterior` estão
**intencionalmente NÃO finalizados**: os pacotes finais
ficam em `build112/repo-v13-pendente/` e o manifesto
preparado fica guardado como `manifesto-RASCUNHO.json`
(preparado como v12: sha256
**`031ff094f671470f0562b1e909c36ff9877ba651f311861f298211e5504b19bd`**,
`anterior` = hash do v11, `d88666f90f…`). Quando a conversa
principal passar o hash da v12, o manifesto final é gerado
com `versao: 13` e esse `anterior`, re-assinado e verificado
— os tarballs não mudam. Componentes: motor **9.7**, shell
**9.5.9**, desktop **9.4.3**, apps 9.3.6 (reuso), serviços
**9.4.9**. Detalhes em `repo-v13-pendente/PENDENTE.md`.
O aceite em guest aplicou o conjunto de um repo de TESTE
local (`build112/www/v12`), pelo mesmo caminho assinado.
(Atenção: houve uma PRIMEIRA preparação, sha256
`e8e5294b…` — foi ela que o guest aplicou primeiro. O aceite
pegou dois erros de constante na biblioteca e o conjunto foi
REGENERADO com a biblioteca corrigida; é a segunda,
`031ff094…`, a que fica pronta. Ver §6.4.)

## 1. Motor 9.7 — só a ponte (nenhuma lógica de hardware)

Fonte: `linguagem-propria/motor-c/propria.c` (snapshot prévio
em `motor-c/propria-9.6.c.bak`). Primitivas novas, todas no
`chamar()`, ao lado das de GUI/rede:

- `abrir(caminho, modo[, opcoes])` → handle inteiro (tabela
  interna de 64 fds por processo; 0/negativo inválido). Modos:
  `leitura`, `escrita` (cria/trunca, 0644), `acrescentar`,
  `leitura-escrita`/`ambos`. Opções texto separadas por `+`:
  `nb` (O_NONBLOCK), `cloexec`, `sync`.
- `fechar_fd(fd)`, `ler_bytes(fd, n)` (0..16 MiB),
  `escrever_bytes(fd, dados)` (loop até escrever tudo).
- `ioctl(fd, numero, buffer)`: buffer TEXTO = copiado, chamada
  com ponteiro, devolve o buffer pós-chamada no mesmo tamanho
  fixo (1..1 MiB, validado ANTES); buffer NÚMERO = forma de
  argumento inteiro (I2C_SLAVE, LOOP_SET_CAPACITY), devolve o
  retorno inteiro do ioctl.
- `ioctl_ref(fd, numero, buffer, [[desloc_ptr, desloc_alvo],…])`
  — a ÚNICA concessão a structs com ponteiros (blkpg, i2c_rdwr):
  o programa declara DESLOCAMENTOS dentro de um buffer único;
  o C grava `base+desloc_alvo` em `desloc_ptr` antes da chamada
  e valida as faixas (dp+8 ≤ tamanho, da ≤ tamanho). Nenhum
  endereço cru chega ao código Propria.
- `empacotar(formato, …)` / `desempacotar(formato, bytes[, início])`:
  estilo struct, `<` (padrão) ou `>`, códigos `b B h H i I q Q s x`
  com contagens (`16s`, `232x`), sem alinhamento; faixas
  conferidas por código; `Q` aceita até 2^64−1 e volta como
  inteiro ou Big conforme o valor. O 3.º argumento de
  `desempacotar` (deslocamento inicial) é o que torna viável
  analisar mensagens netlink e arrays de structs.
- `poll(fds, timeout_ms)` → handles prontos
  (POLLIN|POLLPRI; HUP/ERR contam como pronto).
- `soquete(dominio, tipo, protocolo[, grupos])`: domínios
  `netlink`/`unix`/`ipv4`/`ipv6`/`pacote` ou número; o 4.º
  argumento (só netlink) faz o bind com `nl_groups` (uevents).
  Sem `#include <linux/*.h>`: o layout de `sockaddr_nl` é
  declarado localmente (o chroot Alpine não tem linux-headers;
  também é melhor para auditar).

**TODA falha do kernel vira erro tratável** (`tentar/erro`,
errno + strerror em `mensagem_erro`) — nunca `die()` por
syscall; `die()` só por uso errado da primitiva (handle
inválido, tamanho fora do limite, formato inválido).

### A mudança de fundação: strings com comprimento

A SPEC pressupunha o comprimento guardado no cabeçalho da
string; **não estava** (só refcount, tudo era strlen). Sem
comprimento armazenado, buffer binário com NUL é impossível.
O cabeçalho virou `StrHdr {int rc; int tam}`: `str_alloc`
registra o tamanho, o construtor de strings (SB) o mantém, e
os dois pontos que aparavam saída de comando sincronizam.
Com isso, `+` entre duas strings e a igualdade (`valor_igual`)
passaram a operar **pelos comprimentos guardados** (memcmp) —
texto se comporta igual (a suíte prova), binário atravessa.
Builtins de texto via `fmt()` seguem strlen (documentado:
texto é texto; a ponte é binária-segura).

### Compilador

`compilador.py`: as 10 primitivas da ponte entraram em
`RECUSADOS` — o compilador 10.x as recusa POR NOME, como já
fazia com GUI/rede/sistema (verificado: abrir/empacotar/
soquete recusados com a mensagem nomeando o builtin).

### Provas do motor (host)

- Suíte da linguagem **sem regressão**: `./testar` 12/12 nos
  motores Python, C, propria e propria-c; compilado 12/12.
- Suíte nova da ponte (`linguagem-propria/testar-ponte.py` +
  `testes/ponte/`, só motor C): **4/4** — formatos (todos os
  códigos, contagens, `s`, `x`, big-endian, deslocamento),
  NUL no meio do buffer com ida-e-volta exata, arquivos
  (abrir/escrever/ler/poll/EOF), erros tratáveis (ENOENT=2,
  ENOTTY=25 em arquivo comum, ioctl_ref fora do buffer,
  fechar duas vezes, bytes insuficientes, faixa do empacotar,
  handle desconhecido) e **netlink de verdade**: RTM_GETLINK
  de uma foto com resposta parseada (tipo 16, índice 1, "lo").
- ASan/UBSan: suíte da ponte e a suíte C limpas (com
  `detect_leaks=0`; com detecção ligada, o LeakSanitizer
  aponta os vazamentos de saída do interpretador — refcount
  com limites documentados, pré-existente, não é overflow).
- Binário musl (chroot Alpine, como o 9.6): sha256
  `1a210dd55abe5b5b9c60f80357d572f1f10fd8c351043fc69a2e7d7e26f56962`;
  os 4 casos da ponte produzem saída **byte a byte igual** à
  esperada do glibc dentro do chroot.

## 2. Bibliotecas .propria (componente serviços 9.4.9)

Em `comp-servicos/opt/propria/modulos/` — texto puro, via OTA:

- **sis.propria** (base): ler/escrever sysfs em texto e
  binário **pela ponte** (não por `carregar/salvar`, que têm o
  sandbox da linguagem), byte/fatia por deslocamento, hex, e
  `sis_div_int` — a divisão inteira `(a − a%b)/b`, necessária
  em toda parte porque o `/` da linguagem é float.
  **Concessão documentada**: listar diretório usa
  `executar_cmd(["ls", dir])` — a ponte mínima não tem
  getdents; é o único ponto em que a base chama um processo.
- **brilho.propria**: a migração do brilho.sh (ver §3).
- **disco.propria**: **a constante BLKPG mora AQUI, num lugar
  só** — `DISCO_BLKPG = 4681` (0x1269), com o histórico das
  builds 107–109 no comentário (o 0x40181269 errado vivia em
  DUAS cópias Python; o kernel respondia ENOTTY e os fallbacks
  salvavam). Buffers blkpg idênticos aos do Python provado,
  loop_info64 (GET/interpretar/definir-limite preservando os
  outros campos — o cuidado C1-B da build107), BLKGETSIZE64,
  LOOP_SET_CAPACITY, leitura de /sys/class/block e **acesso
  posicional sem lseek** (ver §5).
- **entrada.propria**: evdev — abrir não-bloqueante, poll +
  ler input_event de 24 bytes (`<qqHHi`), mapa de teclas
  editável incluindo as FN multimídia (brilho 224/225,
  volume 114/115, mudo 113, energia 116, touchpad 530),
  enumeração por /sys/class/input.
- **rede2.propria** (parcial, como manda a SPEC): dump de
  interfaces pelo NETLINK_ROUTE (pedido, atributos rtattr,
  MAC/MTU/nome) e uevents (NETLINK_KOBJECT_UEVENT grupo 1,
  campos NUL-separados parseados byte a byte). **nl80211
  FORA** — o Wi-Fi segue com o wpa_supplicant.
- **barramento.propria**: I2C (I2C_SLAVE por ioctl de
  argumento inteiro; transação simples; I2C_RDWR completo com
  structs empacotadas e ponteiros por `ioctl_ref`) e GPIO
  pela interface sysfs clássica.

## 3. Migração gradual (ordem da SPEC)

- **Brilho primeiro (prova de fogo)**:
  - Desktop **9.4.3**: `desktop_sessao.propria` não chama mais
    `/opt/propria/sistema/brilho.sh` por processo externo —
    importa `../modulos/brilho.propria` e usa
    `brilho_dir()`/`brilho_percentual()`/`brilho_passo()` no
    próprio processo (detecção, rótulo da bandeja, popup).
  - Shell **9.5.9**: `sistema/brilho.propria` (CLI com o mesmo
    contrato) + `brilho.sh` virado **casca fina** que o invoca
    e preserva até o exit 1 sem backlight — as teclas
    XF86MonBrightness do IceWM seguem funcionando, agora sobre
    a mesma biblioteca. Um caminho só, em Propria.
  - Equivalência provada no host contra um backlight falso
    (937/468): percentuais e escritas idênticos à aritmética
    do brilho.sh (49%, passo + → 561, definir 25 → 234,
    passo − → 141); desktop sob Xvfb no host mostrando
    "Brilho: 49%" na bandeja vindo da biblioteca
    (`provas/desktop-host-brilho.png`).
- **Disco por último**: a biblioteca está pronta e os
  diferenciais das builds 107–109 foram refeitos contra ela
  (§4); a prova completa em guest é a P5 (§6). Os chamadores
  Python (instalar.py/expandir.py) **ainda não** foram
  religados — ver parciais (§7).

## 4. Diferenciais refeitos (builds 107–109 × biblioteca nova)

`scripts/dif-blkpg.py` (host): os buffers que a
`disco.propria` monta para o BLKPG são **byte a byte iguais**
aos que o Python de instalar.py/expandir.py monta com struct
(4 casos: ADD/DEL/RESIZE, partições 1/2/7/12, faixas grandes),
e a interpretação + remontagem do loop_info64 (sizelimit no
offset 32, resto preservado) também. Depois do achado do
aceite (§6.4), o mesmo script **audita os números** das
constantes contra os _IO/_IOR calculados — buffers E
números, os dois lados do diferencial.

`scripts/dif-gpt.py` (host): com o cabeçalho+entradas reais
do disco de prova, o cabeçalho GPT remontado pela lógica do
P5b (CRCs aritméticos incluídos) é **byte a byte igual** ao
da construção struct/zlib do expandir.py.

CRC32 em Propria: a linguagem **não tem operadores bitwise**
— o CRC32 (o do GPT/zlib) foi implementado com aritmética
(divisão inteira, resto, potências de 2) em
`provas/crc32.propria` e confere com o zlib nos vetores
("123456789" → 3421780262 = 0xCBF43926; "" → 0; 1000×"A" →
1369452033).

## 5. Decisões de desenho que a SPEC não fechava

- **Sem lseek na ponte** (a lista da SPEC é fechada): o acesso
  posicional vive na biblioteca — abrir, avançar lendo (a
  posição do fd anda junto), ler/escrever no ponto
  (`disco_ler_em`/`disco_escrever_em`/`disco_avancar`).
  Preço honesto: escrever a GPT de backup no fim de um disco
  de TB lê o disco inteiro antes (O(disco)); num disco de
  prova de 2 GiB são segundos. A lógica continua texto.
- **ioctl de argumento inteiro** (buffer número): sem ele,
  I2C_SLAVE/LOOP_SET_CAPACITY exigiriam structs falsas.
- **ioctl_ref**: structs com ponteiros (blkpg_partition*,
  i2c_msg*) sem expor endereço: deslocamentos declarados,
  validados no C.
- **desempacotar com deslocamento**: mensagens netlink são
  sequências de structs; sem offset, cada análise viraria
  cópias de fatias.
- **LOOP_SET_FD não é expressível**: ele recebe um NÚMERO de
  fd e a ponte só expõe handles abstratos (de propósito).
  Associar arquivo↔loop segue com o `losetup` do sistema; a
  manipulação do status (o sizelimit do C1-B) é da biblioteca
  — provada na P5a.

## 6. Aceite em guest

Ambiente: QEMU deste sandbox (TCG, 4096 MB, uma VM por vez),
boot da ISO por kernel direto (o ISOLINUX para no `boot:`
aqui), root pelo **Terminal do desktop** (xterm root — o
console serial do produto NÃO tem MODO TESTE: `sair`
reinicia o shell; o SSH entra como `nas` sem escalada, então
o canal de root do produto é o Terminal, como nas builds
111/113), leitura de resultados por SSH como `nas`.
Scripts e transcritos: `scripts/`, `www/f*.sh`,
`logs/res-*.txt`, `provas/`.

### 6.1 Instalação e a subida pela corrente assinada

- **F1**: ISO 9.1.2 pura + disco vazio de 16 GiB; instalação
  pelo Terminal do desktop live com o plano de teste
  (disco=sdb, modo=livre, firmware=ambos, senha de teste) +
  `modprobe ext4` antes (a rota de kernel direto não carrega
  o ext4 sozinha — observação já registrada na build111).
  Status final na tela: **CONCLUIDO** (`logs/f1-inst2.png`).
- **F2a**: boot do instalado; `atualizar.conf` → repo local;
  `atualizar` baixou o conjunto v11 inteiro (pendentes:
  motor 9.6, shell 9.5.8, desktop 9.4.2, apps 9.3.6,
  servicos 9.4.8).
- **F2b**: boot aplicou a v11 — registro-sombra
  (`dados/.sistema/componentes/`) em motor 9.6 / desktop
  9.4.2, boots-falhos=0; o log do próprio atualizador mostra
  a leitura correta do estado ("desktop: 9.4.2 -> 9.4.3" na
  etapa seguinte). `atualizar` para a v12 (repo de teste):
  "Assinatura do manifesto verificada. Corrente de
  manifestos: encadeamento conferido." e os 4 componentes
  novos baixados. Bônus: o **pop-up do produto** apareceu na
  sessão anunciando "Nova versão do sistema: 12" com os
  deltas certos (`logs/f2b-estado.png`) — dispensado no Não;
  os pendentes ficaram para o boot.
  (Nota de leitura: `/opt/propria/componentes/*/versao.txt`
  é o registro da IMAGEM-base, não o ativo — o ativo é o
  registro-sombra em `dados/.sistema/componentes/`.)
- **F3**: boot aplicou a v12. Registro completo:
  **motor=9.7, desktop=9.4.3, apps=9.3.6, shell=9.5.9,
  servicos=9.4.9**, boots-falhos=0, `--versao` =
  "Propria 9.7 (motor nativo em C)". **Hash do motor
  (baseline da tese): `1a210dd55abe5b5b9c60f80357d572f1f10fd8c351043fc69a2e7d7e26f56962`**
  — idêntico ao binário musl construído no host.
  Desktop 9.4.3 vivo em screenshot lido
  (`provas/guest-desktop-v12.png`).

### 6.2 Provas (todas no sistema com a v12 aplicada)

- **P1 (ponte)**: NUL no meio do buffer com ida-e-volta,
  leitura de sysfs, ioctl em arquivo comum → ENOTTY
  tratável (errno 25), abrir inexistente → ENOENT tratável
  (errno 2). ✓
- **P2 (brilho)**: no guest, contra sysfs falso pelo
  override: lê 49, passo + escreve 561, definir 25 escreve
  234; sem backlight a casca sai com rc=1 — idêntico ao
  host e ao brilho.sh histórico. ✓
- **P4 (rede2)**: dump netlink lista `lo` e `eth0` com MAC
  e MTU. Uevent: a primeira tentativa falhou por
  SINCRONIA (o `mostre` fica no buffer do stdio e o
  marcador de pronto não aparecia no arquivo a tempo);
  com marcador em arquivo, capturado:
  `change@/devices/virtual/net/lo`, ACTION=change,
  SUBSYSTEM=net. Um ouvinte Python e a ponte crua
  receberam o mesmo datagrama — a biblioteca está certa. ✓
- **P5a (loop)**: losetup pelo sistema; GET_STATUS64 →
  sizelimit 0; `disco_loop_definir_limite` → 123456789;
  GET de novo: sizelimit novo, `numero`/`device`/`inode`
  preservados. ✓
- **P3 (evdev)**: dispositivos enumerados (event0 = AT
  Translated Set 2 keyboard etc.); leitor pela
  entrada.propria decodificou as teclas injetadas pelo
  monitor QMP: **30 (a), 48 (b), 28 (enter)** e as FN
  **114 (volume-) e 115 (volume+)** — pressiona e solta,
  com os nomes do mapa da biblioteca. (O `mute` via
  sendkey não gerou evento; o código 113 está no mapa e
  foi provado por unidade no host.) ✓
- **P3FN (FN sintética, autônoma)**: `/dev/uinput` existe
  após `modprobe uinput`. Um programa Propria criou um
  teclado virtual **pela ponte** (SETEVBIT/SETKEYBIT +
  write do `uinput_user_dev` + DEV_CREATE), injetou
  KEY_BRIGHTNESSUP e leu de volta pelo evdev:
  `TECLA 225 valor=1 brilho+`. Achado: o **UI_DEV_SETUP
  devolve EINVAL neste kernel** (reproduzido em Python —
  não é a ponte); o caminho legado por write funciona e é
  o que a prova usa. ✓

### 6.3 A TESE (quebrar em texto, corrigir em texto, motor intocado)

Duas voltas completas pela corrente assinada:

- **Volta 1 (g13→g14)**: servicos 9.4.10 (constante
  quebrada) baixada e aplicada (a loja de manifestos
  guardou 13.json; a partição de prova teve a GPT
  regravada pelo programa de expansão rodando sob a
  biblioteca quebrada); 9.4.11 (corrigida) baixada e
  aplicada (14.json). O transcrito detalhado desta volta
  se perdeu quando o ambiente matou o guest no meio da
  leitura (o /tmp é tmpfs) — a volta 2 repete a prova com
  registro completo.
- **Volta 2 (g15→g16)**, com a constante histórica REAL
  (0x40181269 = 1075319401) numa cópia da biblioteca:
  - servicos **9.4.12** aplicada. Evidências no boot:
    registro 9.4.12, a linha da constante mostrando
    1075319401, **hash do motor idêntico** ao baseline.
  - **P5C (só o BLKPG): `BLKPG-FALHOU`** — o ioctl com o
    número errado recebe ENOTTY e a biblioteca devolve
    falso tratável. **P5B**: leu a GPT, escreveu entradas
    primárias + cabeçalho + backup, e o passo do kernel:
    **`BLKPG FALHOU`**. Sistema vivo em seguida
    (`SISTEMA-VIVO`), e o `atualizar` baixou a correção.
    Nuance honesta: mesmo com o BLKPG falhando, o /sys
    acabou mostrando o tamanho novo — o fechamento dos
    fds de escrita dispara um rescan da tabela pelo
    kernel (o mesmo tipo de fallback que salvava as
    builds 107–109). O discriminador limpo é o P5C, que
    não escreve nada: falhou no quebrado, passou no
    corrigido.
  - servicos **9.4.13** (só o texto da constante muda)
    aplicada no boot seguinte: registro 9.4.13,
    **hash do motor idêntico** (`1a210dd5…` nas três
    etapas), boots-falhos=0. **P5C: `BLKPG-OK`.**
    **P5B completa**: GPT regravada, `BLKPG ok`,
    `CRESCEU verdadeiro`, **resize2fs cresceu o
    filesystem de 131072 para 524027 blocos** (512 MiB →
    ~2 GiB), e o conferente independente (Python do
    próprio sistema, fora do caminho) validou a GPT:
    assinatura, CRC do cabeçalho e CRC das entradas,
    último setor 4194270. **A lacuna B está refeita 100%
    em Propria** — GPT, CRC32 aritmético, BLKPG e sysfs,
    nenhum Python no caminho.

### 6.4 O que o aceite pegou (e foi corrigido)

1. **Duas constantes com a conversão decimal errada** na
   primeira versão da disco.propria: DISCO_BLKPG estava
   4681 (o certo é 4713 = 0x1269) e DISCO_BLKGETSIZE64
   estava 2148037746 (o certo é 2148012658 = 0x80081272).
   O diferencial de buffers não exercita o NÚMERO do
   ioctl — só o guest viu (BLKGETSIZE64 → ENOTTY;
   diagnóstico discriminou ponte × biblioteca com
   blockdev/Python/probe em C: a ponte estava certa, a
   constante errada). Correção: valores certos na fonte,
   `scripts/dif-blkpg.py` agora audita os números contra
   os _IO/_IOR calculados, e o conjunto v12 foi
   REGENERADO (novo sha256 do manifesto, nova assinatura)
   — a v12 pronta para publicar é a `031ff094…`.
2. **O primeiro tarball servicos-9.4.9 saiu sem os
   helpers posicionais** (`disco_ler_em` etc.) — a árvore
   os tinha, o pacote não (montagem anterior à edição).
   A regeneração resolveu; os três tarballs finais foram
   conferidos por extração.
3. `retorne` sem valor não existe na linguagem e `e` é
   palavra-chave (não serve de variável) — dois erros de
   parse nos programas de prova, corrigidos; todas as
   provas agora passam por parse-check no host antes.

## 7. Parciais honestos

- **Chamadores Python ainda não religados**: instalar.py
  e expandir.py seguem chamando o próprio `_blkpg` em
  Python. A biblioteca disco.propria está pronta, provada
  no fluxo completo (P5B) e os diferenciais refeitos —
  religar os chamadores (o Python virar casca fina) é o
  passo seguinte da migração gradual, não desta rodada.
- **Barramento sem hardware**: I2C/GPIO provados por
  construção, parse e ausência graciosa (erro tratável
  com errno); nenhum barramento real neste sandbox. O
  I2C_RDWR com ponteiros por `ioctl_ref` não foi
  exercitado contra um dispositivo.
- **Brilho real**: a matemática e o caminho estão
  provados (host com sysfs falso idêntico, guest idem,
  desktop mostrando o percentual vindo da biblioteca);
  backlight de verdade só no notebook do dono (o
  intel_backlight dele) — a prova em hardware real é
  dele, como nas rodadas anteriores.
- **FN**: volume+/volume− e brilho+ provados ao vivo
  (sendkey e uinput); `mute` (113) não gerou evento via
  sendkey neste QEMU — o código está no mapa, provado
  por unidade. FN de notebook real (as teclas físicas
  dele) segue dependendo do hardware dele.
- **LOOP_SET_FD não expressível** (recebe número de fd;
  a ponte expõe handles abstratos): a associação
  arquivo↔loop fica com o `losetup` do sistema; a
  manipulação do status é da biblioteca (provada).
- **Acesso posicional O(disco)**: sem lseek na ponte (a
  lista da SPEC é fechada), escrever a GPT de backup lê
  o disco inteiro antes — segundos em 2 GiB, minutos em
  TB. Registrado como o preço da ponte fechada.
- **Base do aceite**: instalação da ISO **9.1.2** + salto
  OTA até a v11 (a ISO 9.1.3 assada só existe no Drive
  do dono) — o mesmo atalho das builds 111/113, estado
  final equivalente.
- **Letras de disco instáveis entre boots**: neste
  sandbox, sda/sdb trocaram de lugar numa das subidas
  (o produto monta por UUID e não sofre com isso; as
  provas passaram a achar o disco de prova pelo
  tamanho). Fica o registro para as próximas rodadas.
- A v12 que o guest aplicou foi a primeira preparação
  (`e8e5294b…`); a regenerada (`031ff094…`) difere dela
  SÓ nas duas constantes corrigidas da disco.propria e
  no tarball refeito — o caminho assinado, as versões e
  os demais componentes são os mesmos já exercitados.

## 8. Arquivos desta build

- `comp-motor/` (9.7), `comp-shell/` (9.5.9), `comp-desktop/`
  (9.4.3), `comp-servicos/` (9.4.9) — árvores dos componentes.
- `pacotes/` — os 4 tarballs novos + os de teste da tese
  (servicos-9.4.10 quebrado / 9.4.11 corrigido).
- `repo-v13-pendente/` — pacotes finais + manifesto guardado
  como `manifesto-RASCUNHO.json` (NÃO publicado; vira o
  manifesto v13 quando o hash da v12 da build114 chegar —
  ver `PENDENTE.md` na pasta). `repo-teste/v13|v14` — a
  cadeia da tese da primeira volta (ancorada no rascunho
  regenerado; numeração local de teste, sem relação com a
  v13 entregável);
  `repo-teste/g13|g14|g15|g16` — as cadeias servidas ao
  guest (g13/g14 ancoradas na v12 que a máquina aceitou;
  g15/g16 = a segunda volta, servicos 9.4.12/9.4.13).
- `provas/` — programas .propria das provas + screenshots.
- `scripts/` — harness112.py, boot112.py, lancar112.sh,
  drv112.py, ssh112.py, dif-blkpg.py, dif-gpt.py.
- `www/` — raiz HTTP do aceite (v11→repo oficial local,
  v12–v14/g13–g16→pastas desta build, provas, scripts das
  fases f*.sh).
- `logs/` — resultados resgatados do guest (res-*.txt) e
  screenshots das fases.
- Discos de teste (disco-s.img, disco-prova.img) apagados
  ao encerrar, como manda a casa.
