# NOTAS — build113: correção do boot UEFI do instalador + publicação OTA (manifesto v11)

Data: 2026-12-02 (JST). Spec: `~/workspace/propria-os/SPEC-uefi-boot.md`.
Rodada autorizada pelo dono em 2026-12-02 21:12 JST, com prioridade sobre a
fila, como exceção ao congelamento do repo (entrega via OTA).

## 1. Causa raiz (recapitulando a spec)

No notebook Fujitsu do dono, a instalação 9.1.3 "concluiu" mas a máquina
ligava direto no Debian: o passo EFI do `instalar.py` rodava
`grub-install --target=x86_64-efi … --removable` (modo pendrive), que grava
só o caminho genérico `\EFI\BOOT\BOOTX64.EFI` e **não registra nenhuma
entrada no firmware**. Sem entrada `PropriaOS` no NVRAM, o firmware seguia
a BootOrder antiga (Debian primeiro).

## 2. A correção (componente servicos 9.4.7 → 9.4.8)

Árvore trabalhada: cópia da árvore final da build111
(`build113/comp-servicos/`, conferida byte a byte contra o
`servicos-9.4.7.tar.gz` publicado). Arquivo alterado:
`opt/propria/sistema/instalador/instalar.py` (comentários "build113" no
código). Passo BIOS **intacto**.

1. **Disco fixo**: `grub-install --target=x86_64-efi --efi-directory=<ESP>
   --boot-directory=<raiz>/boot --bootloader-id=PropriaOS --recheck`
   (**sem** `--removable`). Falha (rc≠0) aborta com erro visível.
2. **Disco removível de verdade** (detectado por
   `/sys/class/block/<disco>/removable == "1"`; arquivo ausente ⇒ tratado
   como fixo): mantém o comando antigo com `--removable` e imprime
   "UEFI: disco removivel - carregador so no caminho generico; firmware
   nao tocado (por desenho)".
3. **Verificação pós-instalação obrigatória** (só no caminho fixo): relê
   as variáveis EFI e só declara sucesso se existir entrada `PropriaOS`
   **e** ela estiver na BootOrder; imprime
   `UEFI: entrada 'PropriaOS' confirmada no firmware (BootXXXX, posicao N
   da BootOrder)`. Sem sessão UEFI (sem `/sys/firmware/efi/efivars`), sem
   entrada, ou entrada fora da BootOrder ⇒ `RuntimeError` com mensagem
   acionável em português (a instalação **falha visivelmente**, nunca
   "conclui" muda). A leitura é um parser efivars próprio em Python puro
   (Boot####: pula atributos da variável + Attributes + FilePathListLength
   e lê a descrição UTF-16LE; BootOrder: lista uint16 LE) — não depende de
   ferramenta externa para verificar.
4. **`garantir_modulos()`**: `modprobe ext4` e `modprobe vfat` (nunca
   fatal) no início de `main()` e de `executar_recuperacao()` — o achado
   da build111 (mount EINVAL com o módulo não carregado).

### Decisão necessária: o payload não tinha `efibootmgr`

Sem `efibootmgr`, o `grub-install` sem `--removable` não consegue
registrar a entrada — e não havia `efibootmgr` em **nenhum** lugar da
imagem/payload. O componente servicos 9.4.8 passa a embarcar, do Alpine
3.21 (apk `efibootmgr 18-r2`, via `apk.static`):

- `usr/sbin/efibootmgr`
- `usr/lib/libefiboot.so.1` (+ `.so.1.39`)
- `usr/lib/libefivar.so.1` (+ `.so.1.39`)

(As demais NEEDED — libpopt.so.0, libintl.so.8, musl — já existiam na
imagem.) A verificação do instalador não usa o binário (parser próprio);
ele fica disponível ao sistema e foi usado nas provas do aceite.

### Correção companheira necessária: ESP achado pelo TIPO GPT

O código antigo só reconhecia o ESP estrangeiro se a partição se
chamasse literalmente "ESP". No caso real do dono (e no cenário do
aceite) o ESP do outro sistema **não tem esse nome** — sem achar o ESP, a
correção inteira seria um no-op. Agora: sem partição chamada "ESP",
varre o GPT e usa a primeira partição com o tipo ESP
(`c12a7328-f81f-11d2-ba4b-00a0c93ec93b`), tanto na instalação quanto na
recuperação.

### Testes de unidade — 15/15

`build113/scripts/teste-unidade.py`: parser efivars sobre blobs sintéticos
(descrição UTF-16LE, BootOrder), verificação aprova/reprova (sem efivars,
sem entrada, fora da BootOrder), argv **exato** do grub-install para
disco fixo vs removível (grub-install falso no payload), e a mensagem de
erro da sessão não-UEFI.

## 3. Publicação — manifesto v11 (repo local)

Repo: `~/workspace/propria-os/build100/repo` (a publicação no GitHub é
outra frente, da conversa principal — esta rodada não tocou GitHub nem
Drive).

- `servicos-9.4.8.tar.gz` — sha256
  `03433a2084170682656699d93663bdb2c41389982552e4552a0cdb77a8b6112a`
  (diff de listagem vs 9.4.7 = só as adições pretendidas + remoção de 2
  `__pycache__` velhos que a 9.4.7 carregava).
- Manifesto **v11**: `anterior` = sha256 do manifesto v10
  (`2ee311279d4aa5e9cfb72d996afcdab9c27f19978f1903080f3ce2af4e88c24f`),
  só o servicos muda (9.4.7 → 9.4.8); motor 9.6 / shell 9.5.8 /
  desktop 9.4.2 / apps 9.3.6 intactos.
- Arquivo do manifesto v11: sha256
  `d88666f90fb3f595fc0cb22526d4ba607ed9e6586516b65a7d9aa48c6a4f9223`;
  assinatura Ed25519 verificada contra as cópias do repo
  (`openssl pkeyutl -verify` → OK). Backup do manifesto v10 + .sig em
  `build113/repo-v10-backup/`; cópias do v11 em
  `build113/manifesto-v11.json{,.sig}`.

## 4. Aceite em guest (OVMF + SeaBIOS) — cenário da SPEC

Ferramenta: QEMU bare com sockets próprios + driver de desktop
(`scripts/drv113.py`); screenshots lidos a cada passo (pasta `logs/`).
Duas adaptações honestas de cenário:

- **A ISO 9.1.3 assada não existe mais neste workspace** (só no Drive,
  fora do escopo desta rodada). A base instalada foi a **ISO 9.1.2** e o
  `atualizar` saltou direto ao v11 — o atualizador é por componente/
  versão, logo o estado final é idêntico ao de uma 9.1.3 + OTA v11.
- **Não há "MODO TESTE"** nesta linhagem (a string não existe nas fontes
  nem no apkovl da 9.1.2; `sair` reinicia a shell). Todo o trabalho root
  nos guests foi feito pelo **Terminal gráfico** (xterm root), com
  `setxkbmap us` para digitação exata (provada por ida-e-volta).

Cenário NVRAM: um único `OVMF_VARS` (`vars-cenario.fd`) compartilhado por
todas as fases OVMF, para o NVRAM persistir entre elas. Disco "notebook"
(N, 20 GiB): p1 ESP 256 MiB **sem nome GPT**, com `\EFI\debian\grubx64.efi`
(GRUB standalone) e fallback; p2 rootfs "Debian GNU/Linux 13 (trixie)"
falso (minirootfs Alpine disfarçado, hostname `debian-falso`); 15,7 GiB
livres. Senha-fixture de todo o aceite: `senhaTeste113`.

### A1 — base instalada (instalador antigo)
Live 9.1.2 → instalou no disco S (16 GiB) com o instalador da imagem:
`INSTALOU=0`, "CONCLUIDO: Propria OS instalado em sdb". O ESP do S ficou
com o fallback do instalador antigo (`--removable`) — bootável em OVMF.

### A2/A3 — OTA v11 aplicada sobre a instalação
`atualizar` apontado ao repo local (HTTP no host): baixou o conjunto v11
inteiro (manifesto + os 5 tarballs, incluindo `servicos-9.4.8.tar.gz` —
log de GETs do servidor). No boot seguinte, o aplicador aplicou:
ota.log `atualizacao aplicada (apps 9.3.6, desktop 9.4.2, motor 9.6,
servicos 9.4.8, shell 9.5.8)`; registro vivo
(`dados/.sistema/componentes`) = motor 9.6 / desktop 9.4.2 / apps 9.3.6 /
shell 9.5.8 / **servicos 9.4.8**; `manifestos/11.json` na corrente;
**boots-falhos = 0**; `command -v efibootmgr` = `/usr/sbin/efibootmgr`;
libs `libefiboot.so.1`/`libefivar.so.1` presentes; `efibootmgr` executa
(sob SeaBIOS responde "EFI variables are not supported" — binário e libs
carregam); `grep -c 'bootloader-id'` no `instalar.py` **em execução** = 2
(o antigo tinha 0). A bandeja nova do desktop 9.4.2 apareceu na tela.

### B1 — outro sistema registrado e primeiro na BootOrder
OVMF com S+N: S bootou pelo fallback EFI. Dentro do guest:
`efibootmgr -c -d /dev/sdb -p 1 -L debian -l '\EFI\debian\grubx64.efi'`
criou `Boot0008* debian` e a BootOrder passou a começar por **0008**
(debian primeiro, à frente das entradas automáticas do OVMF) — o cenário
que escondia o defeito, montado.

### B2 — instalação em N com o instalador ATUALIZADO (prova a)
Plano **sem** a linha `firmware=` (como a GUI gera e como no caso real do
dono), `modo=livre` no espaço livre de N. Resultado:
**CONCLUIDO**, com a linha do próprio instalador:
`UEFI: entrada 'PropriaOS' confirmada no firmware (Boot0009, posicao 1
da BootOrder)`. `efibootmgr` depois: **BootOrder 0009,0008,…** —
`Boot0009* PropriaOS … \EFI\PropriaOS\grubx64.efi` primeiro, debian
segundo; ESP de N com `EFI/PropriaOS/grubx64.efi` e `EFI/debian/`
intacto. O ESP sem nome foi achado pelo tipo GPT (a correção
companheira trabalhando). Logs do GRUB: "Installing for i386-pc
platform." + "Installing for x86_64-efi platform."

### B3 — a máquina liga no GRUB do Propria por padrão (prova b)
OVMF só com N, mesmo NVRAM: boot direto em "Booting `Propria OS 9.1.2'"
pela entrada registrada, desktop no ar. De dentro do N:
**BootCurrent: 0009**, BootOrder 0009,0008,…; o `grub.cfg` do N tem as
duas entradas: "Propria OS 9.1.2" e "Debian GNU/Linux 13 (trixie)
(dual boot)".

### B4 — a entrada dual-boot do outro sistema funciona (prova c, com ressalva)
Menu do GRUB capturado em screenshot com "Debian GNU/Linux 13 (trixie)
(dual boot)" selecionada; a entrada carregou o kernel+initrd **da
partição do outro sistema** e o boot seguiu até o prompt de login dele
("Welcome to Alpine Linux 3.21 … (none) login:" — o rootfs falso é um
minirootfs). **Ressalva honesta**: no primeiro mount do root, o initramfs
(emprestado do payload Propria para compor o sistema falso) caiu na
shell de emergência com o EINVAL conhecido da corrida do módulo ext4 (o
mesmo achado da build111); o mount manual idêntico funcionou na hora
(RC=0) e `exit` completou o boot até o login. Isso é propriedade do
initramfs substituto, não da entrada que o instalador escreveu — num
Debian real, o initramfs dele monta o próprio root. O hostname exibido
foi "(none)" (o minirootfs não processa `/etc/hostname` como o Debian),
sem efeito sobre a prova da entrada.

### B5 — regressão BIOS (SeaBIOS)
O mesmo disco N, sob SeaBIOS: boot pelo GRUB i386-pc da partição
BIOSBOOT ("Booting `Propria OS 9.1.2'") até o desktop. O passo BIOS,
intacto, segue instalando e ligando.

### B6 — alvo removível não escreve no NVRAM
Pendrive USB (8 GiB; QEMU `usb-storage` com `removable=on` — sem isso o
QEMU reporta `removable=0`; no guest, `/sys/class/block/sdb/removable`
= 1). Instalação com `firmware=ambos`: **CONCLUIDO**, log com
`UEFI: disco removivel - carregador so no caminho generico; firmware nao
tocado (por desenho)`; `efibootmgr` antes/depois **byte a byte idêntico**
(diff vazio, "NVRAM-IDENTICO"); ESP do pendrive só com
`EFI/BOOT/BOOTX64.EFI` (nenhum `EFI/PropriaOS`).
*Nota de processo*: a primeira tentativa da B6 foi interrompida por um
restart do serviço do sandbox exatamente no passo GRUB (a VM morreu; o
ESP ficou só com o rótulo, confirmado por inspeção da imagem no host). A
B6 foi então **refeita do zero** (pendrive recriado) e concluída como
descrito acima.

## 5. Parciais e limites declarados

- Aceite rodou sobre base **9.1.2 + salto OTA ao v11** (equivalente em
  estado final), não sobre a ISO 9.1.3 assada — ver §4.
- A prova (c) tem a ressalva do initramfs substituto descrita em B4.
- O cenário "outro sistema" é um Debian **simulado** (GRUB standalone
  registrado via efibootmgr + rootfs disfarçado), como a própria tarefa
  permitia; o GRUB, as entradas e o NVRAM são reais.
- **Falta a prova em hardware real**: no notebook do dono, após o OTA ao
  v11 (que ele já pode receber — a v10 já chegou lá via GitHub), uma
  instalação nova/reinstalação com o instalador atualizado deve registrar
  a entrada sozinha. A republicação do manifesto v11 na Release `ota` do
  GitHub é da frente da conversa principal e espera este relatório.
- Tempos de guest neste sandbox são muito lentos (boot de vários minutos;
  a cópia para USB levou ~55 min por tentativa) — sem efeito nos
  resultados.

## 6. Arquivos desta rodada

- `build113/comp-servicos/` — árvore do servicos 9.4.8 (fonte do pacote).
- `build113/pacotes/servicos-9.4.8.tar.gz` — pacote publicado.
- `build113/manifesto-v11.json` + `.sig` — cópias do publicado.
- `build113/repo-v10-backup/` — manifesto v10 + assinatura (pré-publicação).
- `build113/scripts/` — harness/driver do aceite, testes de unidade,
  comandos digitados nos guests, leitor FAT de inspeção.
- `build113/logs/` — screenshots lidos de todas as fases + logs de QEMU.
- Discos de teste apagados ao encerrar (live912/disco-s/disco-n/stick/
  vars-cenario e extratos), conforme a regra da casa.
