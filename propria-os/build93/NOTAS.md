# Propria OS 9.1 — Etapa 4: instalador gráfico + modo instalado (+ modo recuperação)

Data: 2026-11-29. Diretório de trabalho: `~/workspace/propria-os/build93/`.
Base: apkovl pristine extraído da ISO 9.0 (`apkovl90.tar.gz`) — a 9.1 é a
9.0 + instalador + payload + parametrização do aplicar-senha. Os pacotes OTA
das Etapas 2–3 NÃO foram embutidos (seguem OTA).

## Desenho escolhido

- **Fonte da cópia do sistema**: o rootfs LIVE em execução (`cp -a` por
  árvore, excluindo /proc /sys /dev /run /tmp /media /mnt /.modloop e o
  conteúdo de /opt/propria/dados). `/lib/modules` e `/lib/firmware` são
  convertidos de symlinks (modloop) em árvores reais via `cp -aL`; o link
  de runlevel `sysinit/modloop` é removido no alvo; `/etc/apk/repositories`
  é reescrito só com os repositórios remotos.
- **Kernel/initramfs**: payload verbatim da ISO Alpine
  (`vmlinuz-lts`, `initramfs-lts`) em
  `/opt/propria/instalador/payload/` — o init stock já boota por disco com
  `root=UUID=... rootfstype=ext4`.
- **Particionamento**: GPT escrito em Python
  (`sistema/instalador/instalar.py`, CRC no estilo das etapas anteriores).
  Layout: [ESP 256 MiB FAT32 — só firmware=efi/ambos] + BIOSBOOT 1 MiB
  (EF02) + raiz ext4 `PROPRIA_RAIZ` + dados ext4 `PROPRIA_DADOS` (o
  contrato do `00-dados` não muda). Modos: `livre` (espaço livre) e
  `encolher` (resize2fs + reescrita do fim da última partição ext2/3/4 no
  GPT). Raiz padrão 6144 MiB, auto-reduzida ao espaço (mín. 1024 MiB de
  dados). Discos sem GPT (MBR) são recusados.
- **GRUB**: closure Alpine grub 2.12-r7 embarcado no payload
  (`payload/grub/{bin,lib,grub-lib}`); `grub-install --target=i386-pc` e,
  havendo ESP, `--target=x86_64-efi --removable`. grub.cfg manual com
  `search --fs-uuid`.
- **Senha**: `aplicar-senha.sh` parametrizado com `PROPRIA_BASE_DADOS` +
  `PROPRIA_MODO_ALVO=1` — no modo alvo grava só artefatos de arquivo na
  partição de dados do alvo (usuarios.shadow via `openssl passwd -6`,
  passdb.tdb via `smbpasswd -c` com smb.conf temporário, qBittorrent.conf
  via qbit-hash.py, filebrowser.db via CLI, marca `senha-definida`). O 1º
  boot instalado NÃO roda o assistente. Sem as variáveis, o comportamento
  original fica intacto.
- **Plano** (chave=valor): `disco`, `modo=livre|encolher|recuperacao`,
  `particao_encolher`, `encolher_para_mib`, `raiz_mib`,
  `firmware=bios|efi|ambos`, `confirmar_destruicao=INSTALAR` (obrigatória
  para instalar), `confirmacao=<nome do disco>` (a confirmação digitada),
  `arquivo_senha` (arquivo temporário 0600, lido e **apagado** no início;
  o plano também é apagado), `status` (arquivo que a GUI acompanha).
- **GUI** `apps/instalador.propria` (primitivas do motor 9.2 da imagem):
  telas sequenciais por recriação de janela — boas-vindas (botões
  **Instalar** × **Recuperação** × Cancelar), escolha de disco via
  `lista()` (de /sys/class/block, sem loop/ram/fd/sr; disco de boot
  sinalizado), plano de partição, senha + confirmação digitada, progresso
  via temporizador lendo o arquivo de status, concluído, confirmação da
  recuperação. Item "Instalar o Propria OS" no menu Iniciar do desktop.
  Versões da imagem: shell 9.1, desktop 9.0.1; banner/`versao` anunciam
  "Propria OS 9.1" (o motor segue anunciado 9.2, como herdado).
- **Guardas de disco**: o disco de boot do live (pai das montagens
  /media/*) é sempre recusado. Instalar também recusa se qualquer
  partição do alvo estiver montada (reparticionar com partição montada é
  inseguro — acontece de verdade: com dois PROPRIA_DADOS no sistema, o
  `00-dados` do live pode montar a dados do disco vizinho). Recuperar
  recusa apenas se a partição RAIZ alvo estiver montada.

## Modo recuperação (adição aprovada pelo usuário)

Plano `modo=recuperacao` (exige só `confirmacao=<disco>`; sem flag de
destruição, sem senha). Descobre a instalação pelo GPT (nomes
PROPRIA_RAIZ/PROPRIA_DADOS; reserva por LABEL via blkid), monta SÓ a
raiz, recopiar a base (`copiar_sistema`), reinstala o GRUB com grub.cfg
regenerado do UUID descoberto. **Preserva** `/etc/fstab` e
`/etc/hostname` da instalação (lidos antes, restaurados depois).
**Nunca monta a partição de dados**, não formata nada, não roda
aplicar-senha nem o assistente. Arquivos estranhos à base na raiz não
são apagados (a cópia sobrescreve/adiciona) — limitação documentada.

## Bugs reais encontrados e corrigidos nesta etapa

1. **blkid busybox ignora `-s/-o value`** e devolve a linha inteira →
   UUID poluído no grub.cfg/fstab (o boot instalado caía no shell de
   emergência do initramfs). `blkid_campo()` extrai por regex da saída
   padrão.
2. **ESP não montava no caminho de encolher** (faltava o módulo vfat):
   `modprobe vfat` + `mount -t vfat` em `instalar_grub`.
3. **Recópia sobre raiz existente quebrava** em `/lib/{modules,firmware}`
   (conflito symlink do live × diretório real do alvo): o `copiar_sistema`
   remove os dois do alvo antes de copiar; a conversão os recria reais.
4. **Senha Linux do sistema instalado era a aleatória da sessão live**
   (o mais sério): o `/etc` copiado é o da RAM do live, que já contém o
   usuário `nas` criado no boot com senha aleatória; o
   `05-usuarios.start` do instalado via o usuário pronto, não aplicava o
   hash da instalação, e o `05-usuarios.stop` sobrescrevia o
   `usuarios.shadow` correto no primeiro desligamento. SMB/qBittorrent
   não usam o shadow (por isso os testes de serviço passavam) — SSH/
   login Linux quebraria. Correção: o `copiar_sistema` expurga
   `nas:`/`qbit:` de passwd/shadow/group/gshadow do alvo (o start os
   recria no 1º boot aplicando o hash salvo) e apaga as chaves de host
   dropbear da sessão (a máquina instalada gera as próprias).
   Prova: após instalar + bootar + desligar, o `usuarios.shadow` do
   disco confere com a senha da instalação via crypt no host.

## Provas (QEMU, drivers em build93/)

- **Aceite principal** (`testar_instalador93.py`, A=combinada-teste 9.1,
  B=8 GiB com "Debian falso" ext4 de 2 GiB + espaço livre): **23/24**.
  Instalação exit 0, status `CONCLUIDO: Propria OS instalado em sdb`;
  GPT: Debian sdb1 (2048–4196351 preservados), BIOSBOOT sdb2, RAIZ sdb3
  (5117 MiB auto), DADOS sdb4 (1024 MiB). Boot só por B: shell 9.1
  responde, assistente NÃO rodou, SMB (nas) e qBittorrent (admin) aceitam
  a senha da instalação, artefatos presentes, senha NÃO está em texto
  puro no disco, Debian falso íntegro (montado ro no guest e debugfs no
  host), `atualizar` baixou os 5 componentes do repo cumulativo build92
  e gravou pendentes. A única "falha" (23/24) é artefato do driver:
  procura "baixado"; o texto real é "Atualizacao baixada; sera aplicada
  no proximo boot" — e o check irmão "pendentes gravados" passou.
- **GUI**: tela de boas-vindas LIDA em PNG (`gui-tela2-discos.png` —
  nome herdado; a imagem mostra a tela 1) com os botões "Instalar o
  Propria OS" × "Recuperacao (resgate)" × "Cancelar"; tela de escolha
  de disco LIDA em PNG: "Escolha o disco onde instalar:" com
  `sda - 2 GiB` e `sdb - 8 GiB`, e a validação "Escolha um disco na
  lista primeiro." funcionando. Cliques sintéticos do QEMU (HMP/QMP)
  não acionam os botões nesta sessão; o clique que funciona é XTest via
  ctypes (`clicar.py`, libXtst.so.6 do guest via HTTP).
- **Encolher** (`testar_encolher93.py`): **6/6** — resize2fs de 6 GiB
  para 3072 MiB, partição com 3.145.728 KiB exatos, sistema encolhido
  boota por BIOS, Debian íntegro, GRUB BIOS e x86_64-efi instalados sem
  erro. Rodado numa build intermediária da etapa; as alterações
  posteriores do instalar.py não tocam o código de encolhimento.
- **UEFI**: boot PROVADO com OVMF (BOOTX64.EFI → GRUB EFI → OpenRC →
  `propria>`) em disco com firmware=ambos; log `logs-uefi.txt`. Também
  de build intermediária; o payload EFI não mudou depois.
- **Regressão combinada 9.1 final** (`testar_combinada93.py`): **14/14**
  (inclui `apk update` alcançando main+community) — o live segue válido.
- **Recuperação** (`testar_recuperacao93.py`, ciclo completo na build
  final): **22/24**. Estrago aplicado de propósito na instalação de
  teste: `/boot/vmlinuz-lts` apagado, grub.cfg substituído por lixo,
  `opt/propria/sistema/propria_os.propria` apagado. Recuperação pelo
  live A: exit 0, status `CONCLUIDO: recuperacao terminada`. Depois,
  boot só por B: shell 9.1 responde, assistente não rodou,
  MARCA-DADOS (arquivo do usuário na partição de dados) intacta, marca
  senha-definida presente, **md5 do usuarios.shadow INALTERADO**
  (`a326a1e403817d7e4d24bb3f6e502d1a` antes e depois — a senha não foi
  refeita), Debian falso íntegro, SMB aceita a senha original (listagem
  real no log serial da fase 5, sem NT_STATUS_LOGON_FAILURE). As duas
  "falhas" são artefatos dos checks do driver: (1) o check da marca
  procura a string que o próprio eco do comando contém — o md5 foi
  capturado e a comparação da fase 5 passou; (2) o check de SMB exige
  "midia" nas 6 primeiras linhas da listagem (`head -6`), e nesta
  instalação a listagem começa por "arquivos".

## Artefatos finais (pristine, da build final)

- `~/workspace/propria-os/propria-os-9.1.iso` — 703.922.176 bytes —
  sha256 `7903f88ac81a5cc63f6926cfeebf45fd3be5e633a40da55ad99110901fba5755`
- `~/workspace/propria-os/propria-os-9.1-completa.img` — 2.147.483.648
  bytes — sha256
  `d1538a2c9bdf5cf523284f61d9a69a1fae88e065b0be5c7978061fe2f45da33a`

## Limitações honestas

- Discos MBR (sem GPT) são recusados pelo instalador.
- A recuperação não apaga arquivos estranhos à base que estejam na raiz
  (só sobrescreve/adiciona os da base) e não repara a partição de dados.
- O shell OTA 9.0.2 publicado nas Etapas 1–2 é "diferente" do shell 9.1
  desta imagem e o `atualizar` compara por `!=`: aplicar esse OTA num
  9.1 instalado reverteria banner/aplicar-senha para 9.0.2. Um pacote
  shell ≥ 9.1.1 futuro resolve; fica registrado.
- Com dois PROPRIA_DADOS no mesmo computador, o `00-dados` do live
  monta o primeiro que o blkid devolver (pode ser o da instalação
  vizinha). É comportamento herdado do sistema live; os guardas do
  instalador foram desenhados para conviver com isso.
- Instalações feitas a partir da imagem de TESTE carregam o console
  MODO TESTE; as da imagem de produção, o console normal.
- Encolher e UEFI foram provados em builds intermediárias desta etapa
  (o código desses caminhos não mudou depois); aceite principal,
  recuperação e regressão foram reexecutados integralmente na build
  final.
