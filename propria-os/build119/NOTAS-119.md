# NOTAS-119 — Rodada do dono, entrega 1 (bugs + menu + login + configurações por seções)

Build119 fecha a lista que o dono fez em 2026-12-04 ao usar o sistema
instalado, mais os três adendos da mesma noite (bandeja agrupada + fluxo
do Atualizador + polimento; norte visual Windows XP com rolagem e
espaçamento; Central com desinstalar e cara de loja + lista de
dispositivos nos Drivers). Empacotado como **manifesto v18** sobre a v17.

## Pacote entregue (manifesto v18)

- sha256 do manifesto: `84f3fb5014269a5358e14310d719f86289b50a8af146f90314da0e14ffbe8772`
- anterior: `dab338d4…` (v17) — assinatura Ed25519 verificada.
- Componentes: **motor 9.9**, **desktop 9.4.7**, **apps 9.3.11**,
  **servicos 9.4.11**, shell 9.5.10 (inalterado, tarball do repo).
- Publicado no repo LOCAL (`build100/repo`, com backup da v17 em
  `build119/repo-v17-backup/`) e staged em
  `~/workspace/propria-os/github-ota/v18/` (5 tarballs + manifesto.json
  + manifesto.json.sig + **manifesto-17.json/.sig**, o walk link
  byte-exato da v17). **Nada foi subido ao GitHub** — é o passo da
  conversa principal.

## O que foi construído

### Motor 9.9 (`linguagem-propria/motor-c/propria.c`, diff em logs/)
- `clique_botao()`: devolve o botão do mouse do último clique (1/3) —
  base dos cliques direitos (relógio e USB). Recusado por nome no modo
  compilado (compilador.py atualizado).
- **Rolagem no widget `lista`** (adendo 2): campo `rolagem`; a
  renderização desenha a janela visível e uma **barra de rolagem**
  (trilha + polegar proporcional) quando os itens excedem a altura;
  rodinha sobe/desce 3 itens sem disparar o callback; o clique mapeia
  `rolagem + linha` (seleção correta com a lista rolada — provado).
- Suítes: glibc linguagem 12/12, ponte 4/4, compilado 12/12; musl
  ponte 4/4. Binário musl sha256
  `03e173a84cf92e4f4a2369208f3fd6f2496357cda46a801cabac0b47286d539c`.
- A "ponte" (buscar/lseek) foi renumerada para **9.10** no cabeçalho.

### Bug 1 — Central reabria ao fechar pelo X (CORRIGIDO)
Causa raiz: o laço principal da Central recriava a janela sempre que
`mostrar()` retornava; a flag `sair` só era marcada pelo botão Fechar.
Correção: flag `recriar`, marcada só pelo caminho de conclusão de
operação. O **mesmo padrão existia em `arquivos.propria`** — corrigido
nos dois. Prova A/B no host (9.3.10 reabre; 9.3.11 encerra) e prova no
guest (provas119-45/46): fechou pelo X do IceWM e NÃO reabriu; o botão
Fechar continua funcionando (provas119-53).

### Relógio/fuso (item 2)
- Seção **Data e Hora** nas Configurações: lista de ~38 fusos com
  rolagem (Asia/Tokyo presente), campos de data/hora, botões separados
  **Aplicar fuso** (não toca o relógio interno) e **Acertar data e
  hora** (`date -s` validado + `hwclock -w` protegido).
- Persistência: `dados/.config/hora.conf` + `sistema/hora-aplicar.sh`
  ligado ao fim de `05-usuarios.start` (regra da build97: gancho em
  starter existente). A árvore **zoneinfo viaja no componente
  servicos** (`usr/share/zoneinfo/`, 624 entradas, tzdata 2026f) — a
  imagem base não a tem; sem ela o fuso não resolve (lembrete do guia
  do dono, conferido e coberto).
- **Clique direito no relógio** da barra abre as Configurações direto
  nesta seção (marca `dados/.sistema/abrir-config.txt`).
- Prova no guest: UTC 18:05 → aplicar Asia/Tokyo → barra em
  **04/12/2026 03:06 JST** na hora; persistiu por todos os reboots
  seguintes (provas119-42/44/65/89).

### Lentidão / IA sob demanda (item 3)
Achado confirmado em código e em guest: com o modelo presente, o
`ia.sh` da v9.4.10 (gancho no fim de `40-midia.start`) **subia o
llama-server a cada boot** (log do guest: "llama-server iniciado na
porta 8084" DUAS vezes no mesmo boot — o script é chamado por dois
caminhos), **reindexava o RAG no boot** (245 trechos) e armava o ciclo
de reajuste — tudo sem ninguém chamar.
- v9.4.11: `ia.sh` não sobe mais servidor nem indexa; só arma o
  reajuste mensal. `ia.py` ganhou `garantir_servidor()`: a primeira
  pergunta/resumo sobe o servidor (mesmas flags), espera o /health e
  indexa se o índice estiver velho. `ia status` NÃO sobe nada e diz:
  "modelo: fora do ar — sob demanda: sobe na primeira pergunta".
- Números do guest (4 GB, 2 vCPU): v17 pós-boot com o servidor já
  morto (ver parcial): `free -m` used 226 MB. Na v18, pós-boot o
  servidor está fora do ar por design (provas119-67) e a pergunta
  dispara a subida sob demanda (provas119-68/70/72).
- Sem promessa de milagre: o restante do peso da sessão (Xorg,
  pcmanfm, php-fpm/nginx do NAS) é o desenho atual do sistema.

### Menu Iniciar (itens 4 e 5)
- Os 4 botões soltos viraram **um botão "Energia"** que abre o painel
  Desligar/Reiniciar/Suspender/**Sair (volta para a tela de login)**;
  Desligar/Reiniciar mantêm a confirmação (provas119-38/39).
- Botão **"Programas"**: painel com todos os apps do sistema em uma
  coluna com ícones (provas119-40). Num sistema instalado, "Instalar o
  Propria OS" some do menu e do Programas (detecção existente).

### Login gráfico (item 6)
- `etc/propria/sessao-loop.sh` (novo): o X roda em laço supervisionado
  por `90-desktop.start` (que o usa quando existe) — "Sair" mata o X e
  ele volta, **sem boot e sem matar nada às cegas**.
- `xinitrc`: porteiro ANTES da sessão — só em sistema INSTALADO
  (mesmos sinais de `sistema_instalado()`) E com a marca
  `dados/.config/senha-definida` (criada pelo `aplicar-senha.sh` na
  instalação). Sessão LIVE entra direto, como hoje.
- `apps/login_sessao.propria`: cartão Fluent centrado, campo de senha,
  tentativas contadas; verifica via `etc/propria/login_verificar.py`
  contra o hash $6$ de `dados/.config/usuarios.shadow` (arquivo
  temporário 0600 fora de /tmp — a lição do `salvar()`), sem nunca
  imprimir senha nem hash. SEMSENHA (sem hash válido) não barra.
  Após 5 falhas do app de login, o xinitrc abre a sessão com AVISO no
  log (válvula de escape documentada, além do shell no tty1).
- Provas no guest: greeter no boot (34), senha errada com contador
  (35), senha certa abre a sessão (37), **Sair → greeter de novo**
  (86), boot final com greeter (88).

### Configurações por seções (itens 7 e 8 + adendos 1 e 2)
O app foi reestruturado: índice com 5 seções descritas → janelas por
seção com Voltar/Fechar; X fecha de verdade (mesma correção da
Central); **regra de espaçamento aplicada** (botões nunca encostam no
texto; rodapés com folga real — o dono tinha visto Salvar/Fechar
sobrepostos). Seções:
- **Aparência e experiência**: a de antes (tema/formato/UX) + o tema
  **"XP (Luna)"** e as variantes do guia do dono: **XP Verde-Oliva,
  XP Prateado, XP Clássico (#d4d0c8)** ao lado dos temas atuais
  (sessão e login conhecem os mesmos presets).
- **Data e Hora**: ver item 2.
- **Energia**: tampa (nada/suspender/desligar) e botão de energia
  (perguntar/suspender/desligar/nada) → `dados/.config/energia.conf`;
  **desempenho Turbo/Normal/ECO** gravado no MESMO `desempenho=` do
  ux.conf que a bandeja usa (Turbo=performance, ECO=powersave,
  Normal=schedutil/ondemand). Salvar reinicia a sessão e a barra
  assume o modo (prova: barra "Turbo", provas119-57).
  Execução: `sistema/acpi-handler.sh` + modelos em
  `sistema/acpi/events/`, chamados pelo acpid (pacote de drivers).
  "perguntar" deixa a marca `/tmp/propria-pedir-energia`; a sessão
  vigia no tique de 1s e abre Desligar/Suspender/Cancelar (prova ao
  vivo: provas119-75). Marcas com >60s expiram sozinhas.
- **Rede e Wi-Fi**: a lógica anterior, sem mudança de comportamento.
- **Drivers**: blocos ÁUDIO (placa/nome via /proc/asound, módulos
  snd, amixer), BLUETOOTH (hardware/serviço), ENERGIA (acpid) e a
  **lista de dispositivos PCI/USB** (`drivers.sh dispositivos`:
  tipo · classe · vendor:device · driver ou SEM DRIVER) com rolagem —
  embrião do gerenciador de dispositivos. Botão **Instalar/habilitar
  drivers**: aplica o pacote que viaja no sistema
  (`pacotes-drivers/`, 27.apks, 7,3 MB: alsa-utils, bluez, acpid e
  dependências, Alpine 3.21) com `apk add --allow-untrusted
  --force-non-repository` (padrão Etapa 8), sobe acpid/dbus/
  bluetoothd, desmuta o Master a 70% e marca
  `dados/.config/drivers-habilitados` — o boot re-aplica sozinho via
  gancho no fim de `40-midia.start`. **Impressoras (CUPS) NÃO
  entraram**; o desenho deixa o caminho preparado (mais um pacote no
  conjunto + um serviço em `subir_servicos`, sem mudar a estrutura) —
  registrado no cabeçalho do drivers.sh e na própria tela.
  Provas no guest com `-device intel-hda`: placa detectada
  "HDA-Intel", instalar → status OK, bandeja "Som: mudo" → **"Som:
  70%"**, pós-boot "Som: 73%" (reaplicação automática), lista PCI
  com drivers/SEM DRIVER (provas119-58/60/61/89).

### Bandeja agrupada (adendo 1.1) e clique direito no USB (item 9)
- Os popups separados (wifi/som/brilho/modo) foram APAGADOS e
  substituídos por `abrir_pop_status()`: **um painel só** — Wi-Fi
  (estado + até 4 redes + senha + Conectar), Som (linha + botões),
  Brilho, **Bateria** (nova leitura de /sys/class/power_supply),
  USB (até 3 linhas de remoção), Desempenho (Turbo/Normal/ECO) e
  Fechar. Clique esquerdo em qualquer item da bandeja abre este
  painel (provas119-41/77). Relógio/data intactos.
- **Clique direito no item USB** abre direto o popup de remoção
  segura (o único que manteve popup próprio). Prova completa no
  guest com pendrive QEMU hot-plugado: kernel enumerou [sdb], monte
  manual (o módulo vfat também não sobe sozinho — ver parciais),
  barra mostrou "USB: 1", clique direito abriu o popup, remoção
  executada: "Removido com seguranca: /media/usb - ja pode tirar."
  (provas119-78/81/85). Clique esquerdo continua abrindo o painel.

### Atualizador (adendo 1.2)
Tela principal redesenhada: **"Versão atual do sistema: vN"** em cima,
resumo de componentes em UMA linha, e o estado claro após Verificar —
**"Nova versão disponível: vX"** + **"O que muda: motor → 9.9 ·
…"**, ou **"Você está na versão mais recente (vX)."** O despejo de
componentes virou o botão **Detalhes** (janela secundária). Provas:
no guest já na v18, Verificar → "Você está na versão mais recente
(v18)" (provas119-73/74); o estado "Nova versão" foi provado com o
app novo contra o manifesto v18 REAL assinado, num fixture de sistema
em v17 no host (provas119-64: "Nova versão disponível: v18 / O que
muda: motor → 9.9 · desktop → 9.4.7 · servicos → 9.4.11 · apps →
9.3.11").

### Central (adendo 3)
- **Cara de loja**: catálogo curado de 20 pacotes com nome amigável,
  categoria (Sistema/Arquivos/Texto e código/Terminal/
  Desenvolvimento/Rede) e descrição em frase; a lista mostra
  cabeçalhos de categoria; o detalhe mostra título, pacote,
  categoria, estado (Instalado / no pendrive sem internet / no
  repositório) e a descrição.
- **Desinstalar de verdade**: botão Desinstalar → confirmação →
  `apk del` em segundo plano com a barra de progresso da SPEC
  (indeterminada honesta) → "OK: X desinstalado."
- **Avançado**: nomes crus (curados + pacotes do repo local do
  pendrive) com a mesma máquina de instalar/desinstalar; botão
  alterna Loja/Avançado.
- Provas no guest: instalar htop ("OK: htop instalado."),
  desinstalar ("OK: htop desinstalado."), Avançado (provas119-45…53).

## Aceite no rig KVM (guest a119, 1366×768, disco novo)
Fluxo: boot live da ISO 9.1.3 (sem greeter — live entra direto) →
`modprobe ext4` (P1 conhecido) → instalação com senha `teste119` →
OTA v17 do repo do rig → download do modelo de IA → OTA v18 →
bateria de provas. Registro final no guest: motor 9.9 · shell 9.5.10
· desktop 9.4.7 · servicos 9.4.11 · apps 9.3.11, **boots-falhos 0**,
âncora `18.json=84f3fb5014269a5358e14310d719f86289b50a8af146f90314da0e14fbe8772`
== manifesto publicado (provas119-73/87). 65 fotos numeradas em
`aceite/provas/` + smokes de host em `logs/smoke/`.
Harness novo no rig: `scripts/vm119.sh` (vm118 + `-device intel-hda
-device hda-duplex`) e `scripts/drv119.sh`→`drv119.py` (drv118 +
`rclick` e `wheel`).

## Defeito achado PELO aceite (fica na v18, correção pronta p/ v19)
`drivers.sh` usava `pgrep -x` (BusyBox): neste Alpine, `pgrep -x
acpid` NÃO casa o processo (sem `-x` casa; `pidof` também — provado
no guest, provas119-62/63). Efeito na v18 entregue: a seção Drivers
mostra "acpid: parado / bluetoothd: parado" **mesmo com os dois
rodando** (pidof no guest: acpid e bluetoothd no ar), e a guarda
"já em execução" de `subir_servicos` pode tentar subir duplicados
(o segundo acpid/bluetoothd morre sozinho ao disputar o socket —
auto-limitado). A correção (trocar por `pidof`, 4 pontos) está
pronta e validada no nível de comando dentro do guest, empacotada
como **servicos 9.4.12** em `build119/fix-v19-candidato/`
(tarball sha256 `5f76775141a98509b431780a8c3da866b271a8852aa899e50c0e8dadde88cd7e`
+ `drivers.sh-9.4.12`). **Não entrou na v18** porque a tentativa de
reemitir a v18 com ela foi recusada pela própria corrente de
manife
...[truncated 1718 chars]