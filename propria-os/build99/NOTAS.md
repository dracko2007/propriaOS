# Etapa 9 — Propria OS Terminal (build99)

Cliente magro com imagem mínima própria (exceção de fundação, como a
Etapa 4: é imagem de boot, com ciclo próprio). O par é a edição
Server da Etapa 8 (build98). Nenhuma subida ao Drive.

## Desenho

### A imagem (base: receita da 9.1)
- Alpine standard 3.21.9 + apkovl PRÓPRIO montado do zero em
  `ovl99/` (não é cópia do overlay do NAS): fechamento apk via
  apk.static (repositórios 3.21 main+community, 142 pacotes) com
  merge SÓ de `usr/` (regra 1) + etc seletivo (udev, dbus-1, fonts,
  X11 do fechamento). `sbin/unix_chkpwd` 0/42 `-rwxr-sr-x` presente
  no tar (metadados herdados pelo build_apkovl.py de duas etapas da
  build93); conjunto completo de symlinks de runlevel do OpenRC
  (menos `propria-firewall`, serviço do NAS que não existe aqui);
  nenhum `lib/apk` nem symlink de `sbin/` de fechamento foi mesclado
  (os binários reais do eudev, udevd/udevadm, foram copiados como
  arquivos reais para `usr/sbin`/`usr/bin`).
- **Tem**: kernel/init stock da ISO; Xorg (modesetting/vesa/fbdev) +
  libinput/eudev; IceWM mínimo como gerenciador (barra dele
  escondida, ShowTaskBar=0, winoptions do projeto); motor Propria
  9.4 (binário do componente motor da build98, que dlopen libXft/
  libpng/libjpeg — fechamento inclui libxft, libpng, libjpeg-turbo,
  fontconfig e fontes DejaVu); **freerdp 2.11.7** (pacote freerdp do
  Alpine 3.21, binário `xfreerdp`); a app de login; console de
  emergência (abaixo).
- **NÃO tem** (nem binário nem starter): qBittorrent, File Browser,
  Samba, vsftpd/FTP, darkhttpd/stunnel, minidlna, Tailscale,
  Nextcloud, xrdp SERVIDOR, dropbear/SSH, shell Propria do NAS,
  Python. Os únicos starters `local.d` são `00-dados`, `04-rede`,
  `05-console` e `90-desktop`. Prova por varredura de portas e
  processos no guest (driver do aceite).
- **Boot direto para a tela de login**: OpenRC `local` →
  `90-desktop.start` (udev + xinit no vt7) → `/etc/propria/xinitrc`
  (IceWM + laço da app de login). O console de texto fica no tty1.
- **Persistência mínima**: imagem combinada (receita
  build_combined) com partição `PROPRIA_DADOS` de **64 MiB** (a do
  NAS é ~1,3 GiB úteis na imagem de 2 GiB). Guarda só
  `.config/terminal.conf` (`servidor=`; opcional `ip=`/`gateway=`
  para rede estática, aplicados pelo `04-rede.start`) e
  `.config/root.hash` (hash da senha do console). Usuário, senha e
  arquivos NUNCA são gravados. A ISO pura (sem partição) funciona
  igual, mas o servidor lembrado e a senha do console valem só até
  desligar — limitação documentada no LEIA-ME da imagem.

### Tamanhos (pristine, regenerados da ISO final após as correções)
| artefato | bytes | sha256 |
|---|---|---|
| propria-os-terminal.iso | 409.993.216 | 7bfb6789400552eddd2b08f4b08bed919e556196d242dc2d735fb8044bec6a6c |
| propria-os-terminal-completa.img | 480.247.808 | bc748e30dcd0e78293282da196a457bf64b0a757eb14890ca951f74a7bd734b8 |
| propria-os-terminal-teste.iso | 409.993.216 | eeba57b4ad815e7c2b01108f91c87fe62d71bca110ba92134ccb68429cd89f66 |
| propria-os-terminal-combinada-teste.img | 480.247.808 | 27bedc9466ccfaa5f29bf56e47cb91e300c2d7bbe6788288b1fd82e3026ebe86 |
| apkovl99.tar.gz | 129 MB | a969a9a32ccd6c42ccb93b13218af450626e019f7517d082f005d96e3ab8904f |
| apkovl99-teste.tar.gz | 129 MB | 038910006739690befe224d114deb46818f10c4af2ae5e32faa89df866a58ec2 |

Comparação com o NAS (9.1): ISO 703.922.176 B → Terminal
409.993.216 B (**42% menor**); combinada 2 GiB → **458 MiB**
(dados de 64 MiB a partir de 393 MiB). Hashes também em
`logs/sha256-artefatos.txt`.

### A app de login — `opt/propria/apps/terminal_login.propria`
- Tela cheia (`tela()` do motor 9.4) na paleta Propria UX oceano
  `tema("#1e3a4c", "#2f5d75", "#e8f1f5")`: título "Propria OS
  Terminal", campos Servidor/Usuário/Senha (`campo()` — a senha
  APARECE enquanto digita, como em todos os apps do projeto; o
  motor 9.4 não tem campo mascarado), alternador "Lembrar servidor"
  (botão Alternar + estado `[X]`/`[ ]` visível) e botão Conectar
  (Enter no campo Senha também conecta). Servidor vem preenchido
  do `terminal.conf` quando existe.
- Conectar valida os campos (servidor/usuário sem espaços nem
  caracteres de shell, pois entram numa linha de comando), grava o
  servidor no `terminal.conf` se "lembrar" estiver marcado (e SÓ
  isso) e chama `opt/propria/sistema/conectar.sh <serv> <usu>`.
- `conectar.sh` lê a senha de `/opt/propria/terminal-pass.tmp`
  (RAM, 0600, gravado pela app) e APAGA o arquivo antes de rodar:
  `xfreerdp /v:<serv> /u:<usu> /p:<senha> /f /cert-ignore /bpp:24
  /dynamic-resolution /network:lan` (sintaxe do FreeRDP 2.11:
  `/cert-ignore`, não `/cert:ignore` do FreeRDP 3). Ao encerrar,
  imprime `RDPFIM:<código>`. Duas correções nascidas do aceite:
  (1) **`/bpp:24` é obrigatório** — sem ele o cliente pede 32bpp e
  o sesman do xrdp lança o Xvnc com `-depth 32`, que o TigerVNC
  recusa ("X server could not be started"); (2) o script **garante
  `HOME=/root`** quando a variável falta — a sessão X do Terminal
  nasce do OpenRC sem HOME no ambiente, e sem HOME o FreeRDP 2.11
  morre na hora com código 1 e log vazio (provado no guest e no
  host, com o mesmo binário: sem HOME = exit 1 silencioso; com
  HOME = conecta).
- **Senha no argv**: o FreeRDP 2.11 do Alpine 3.21 não tem
  `/from-stdin` (recurso do FreeRDP 3), então a senha aparece no
  argv do processo xfreerdp durante a sessão — visível em `ps`
  apenas para o root local deste quiosque mono-usuário. Exposição
  conhecida e aceita, registrada aqui e no LEIA-ME da imagem. O
  arquivo temporário da senha vive segundos e só na RAM.
- **Volta ao login**: a app espera o `conectar.sh` fora do laço GUI
  (padrão de telas recriadas do instalador da 9.1); quando o
  xfreerdp encerra (logout ou queda), a janela de login é recriada
  do zero — campos vazios, **senha limpa por construção**. Código
  de saída ≠ 0 mostra "Não foi possível conectar. Confira
  servidor, usuário e senha." na própria tela; código 0 mostra
  "Sessão encerrada." Nunca tela preta, nunca shell gráfico.

### Console de emergência (produção)
- tty1 roda `opt/propria/console.sh`: sem senha de fábrica (regra
  do projeto) — na primeira vez pede para CRIAR a senha do root; o
  hash sha512 (`cryptpw`) fica em `dados/.config/root.hash` (0600)
  e o `05-console.start` o aplica ao `/etc/shadow` a cada boot via
  `chpasswd -e`. Depois, login normal (getty) como root. ttyS0 tem
  getty com a mesma senha. Sem partição de dados, a criação se
  repete a cada boot (limitação documentada).
- A imagem de TESTE troca o console pelo MODO TESTE do projeto
  (root direto em tty1/ttyS0) e ganha `xdotool` (+ libXtst/libxdo)
  como andaime para dirigir a GUI no aceite — nada disso vai na
  imagem de produção.

### Rede do aceite
- Segmento: QEMU `netdev socket` **listen/connect** (Server
  `listen=:12399`, Terminal `connect=127.0.0.1:12399`). O desenho
  original era mcast UDP, mas nesta célula o mcast NÃO entregou
  (RX=0 no Server, ping 100% de perda — medido); listen/connect
  entregou 3/3 com 0% de perda. Server com 2 NICs (n0=user/hostfwd
  3389→13399 para controle e sondas, n1=socket com `10.99.0.2/24`
  aplicado por comando no console); Terminal com 1 NIC (socket) e
  `ip=10.99.0.3/24` vindo do `terminal.conf` semeado na cópia de
  teste (o pristine sai sem `terminal.conf`: DHCP por padrão).

## PXE (desenho — passo futuro, não implementado)
Boot por rede a partir do Server, para terminais sem disco:
1. No Server (componente futuro da edição Server): dnsmasq com
   DHCP + TFTP ativados só na interface da rede dos terminais,
   servindo `ipxe.efi`/`undionly.kpxe` (pacote ipxe do Alpine) e,
   por HTTP (o mesmo dnsmasq ou o darkhttpd de um diretório
   dedicado), um script iPXE que baixa `vmlinuz-lts` +
   `initramfs-lts` da ISO do Terminal com
   `alpine_repo`/apkovl por HTTP: o initramfs do Alpine aceita
   `apkovl=http://<server>/propriaos.apkovl.tar.gz` e
   `alpine_dev`/`modules` pela rede — ou seja, o Terminal pode
   bootar 100% diskless reaproveitando ESTA ISO desmontada
   (kernel + modloop + apkovl publicados num diretório do Server).
2. Sem partição de dados no modo PXE, o `terminal.conf` pode vir de
   um segundo apkovl por máquina (apkovl por MAC: o iPXE monta a
   URL com `${mac}` e o Server serve `conf/<mac>.apkovl.tar.gz`
   contendo só o `terminal.conf` com servidor+ip) — o desenho
   mantém a regra "só o endereço do servidor persiste".
3. Riscos a provar quando for implementado: tempo de boot do
   modloop por HTTP em TCG/rede lenta, e o Xorg subindo sem disco
   local (o rootfs já é RAM no modo live, então o risco é baixo).
Fica como desenho registrado; o aceite desta etapa é o boot local.

## Aceite (duas VMs, par com a Etapa 8) — APROVADO
Server: disco da linhagem da Etapa 8 (diag6) bootado da receita
9.1+Server; `servidor.sh` até o marcador de fim de CADA boot antes
de qualquer tentativa de RDP (a prontidão real é esse marcador —
a porta 3389 abre muito antes e engana); alice (uid 1003) e bruno
(uid 1004) com marca-A.txt/marca-B.txt. Drivers:
`testar_terminal99.py` (fase 1) e `testar_terminal99_fase2.py`
(fases seguintes); log final `logs/aceite99-fase9.log` =
**10/10**, com os screenshots abaixo LIDOS pelo agente:

1. **Boot + login + varredura** (fase 1, 13/16 — os 3 pontos
   perdidos eram temporização do Server ainda instalando e um
   check de `ps` mal calibrado): Terminal boota da combinada,
   dados montados via loop, `terminal.conf` lido, IP estático
   aplicado pelo `04-rede.start`; **varredura: ZERO portas TCP/UDP
   ouvindo e nenhum processo de serviço do NAS** (só Xorg, xinit,
   udevd, udhcpc, syslogd). Screenshot `aceite-login.png`: tela
   cheia Propria UX, "Propria OS Terminal", Servidor pré-preenchido
   `10.99.0.2`, Usuário/Senha vazios, `[X] Lembrar servidor`,
   Conectar. `aceite-form-alice.png`: formulário preenchido pela
   GUI (senha visível ao digitar, como documentado).
2. **Login alice** (fase final): cliques/digitação reais via
   xdotool dentro do guest → a sessão Propria UX DO SERVER ocupa a
   tela do Terminal. `aceite-alice-sessao.png`: PCManFM em
   `/opt/propria/dados/usuarios/alice` com **marca-A.txt**,
   Desktop e desktop-remoto.log; `ps` no guest mostra o xfreerdp
   com as flags finais.
3. **Desconexão** (`pkill xfreerdp`, caminho de queda):
   `aceite-retorno-login.png` — tela de login de volta, Usuário e
   Senha VAZIOS. Como a saída foi ≠ 0, a mensagem exibida é a de
   erro de conexão (ver Limitações); checks no guest: o
   `terminal-pass.tmp` não existe mais, a partição de dados contém
   SÓ `.config/terminal.conf` com `ip=`+`servidor=` (a correção
   que preserva as outras linhas — ver bugs), e `grep` não acha a
   senha em nenhum arquivo dos dados.
4. **Login bruno**: `aceite-bruno-sessao.png` — desktop Propria
   UX do bruno com o ícone **marca-B.txt** e NENHUMA marca-A.

### Bugs reais que o aceite pegou (todos corrigidos e reprovados)
1. **terminal.conf apagava o `ip=`**: a primeira versão da app
   regravava o conf só com `servidor=`, o que faria o Terminal
   perder o IP estático no boot seguinte. `salvar_servidor()`
   passou a preservar as demais linhas; provado no guest.
2. **Sessão RDP não abria — `-depth 32`**: sem `/bpp:24` o
   FreeRDP pede 32bpp, o sesman lança `Xvnc -depth 32` e o
   TigerVNC recusa. Corrigido com `/bpp:24` no `conectar.sh`.
3. **xfreerdp morria mudo pelo caminho da app — HOME ausente**: a
   app chamava certo (args, PWD, DISPLAY e o arquivo de senha
   conferidos por wrapper de depuração), mas a sessão X nasce do
   OpenRC sem `HOME`, e o FreeRDP 2.11 sem HOME sai com código 1
   e log de 0 bytes. `conectar.sh` agora garante `HOME=/root`.
4. **tmpfs do Server a 100% matava o Xvnc em silêncio**: com o
   Server a 2560 MB de RAM (redução feita por OOM do host), o
   tmpfs raiz (1,2 GB) encheu com os pacotes que o `servidor.sh`
   instala a cada boot; o Xvnc criava o lock vazio e morria com
   `Could not write pid to lock file in /tmp/.tX10-lock` (erro
   lido no console VGA do Server). Com 2816 MB (tmpfs ~1,4 GB) a
   sessão abre. **Nota para a Etapa 8**: em hardware real com
   pouca RAM, a edição Server tem o mesmo risco — vale a
   instalação deixar folga no tmpfs ou limpar o cache do apk.
5. Ambiente de teste (não é defeito do produto): o host desta
   célula tem teto de ~6 GB; cada QEMU TCG custa guest+~1 GB de
   cache JIT. As VMs só coexistiram com `-accel tcg,tb-size=128`
   nos dois QEMUs (RSS do Server caiu de 3867→2985 MB) e o Server
   a 2816 MB. Vários boots foram perdidos para OOM/restarts da
   célula até essa combinação — registrado para as próximas
   etapas não repetirem a busca.
6. No Server, o `servidor.sh` de TODOS os boots desta etapa
   registrou `ERRO na instalacao dos pacotes do Nextcloud` (os
   índices remotos do apk falham por "temporary error" nesta
   célula e o conjunto do Nextcloud não instala). Não faz parte
   do aceite da Etapa 9 (só RDP), mas fica o registro para a
   Etapa 8: o painel Nextcloud do par não foi exercitado aqui.

## Limitações honestas
- A senha APARECE enquanto é digitada no campo Senha (o motor 9.4
  não tem campo mascarado) e aparece no argv do xfreerdp durante
  a sessão (`ps` local, só root) — exposições documentadas do
  quiosque mono-usuário; o FreeRDP 2.11 não oferece `/from-stdin`.
- Desconexão por QUEDA/kill mostra a mensagem "Não foi possível
  conectar..." (a app distingue só pelo código de saída: kill ≠
  0). Logout feito DENTRO da sessão encerra o xfreerdp com 0 e
  mostra "Sessão encerrada." — os dois caminhos voltam ao login
  com a senha limpa; só o texto difere.
- ISO pura (sem a partição de 64 MiB): servidor lembrado e senha
  do console valem só até desligar; a criação da senha do console
  se repete a cada boot sem partição de dados.
- A resolução da sessão remota acompanha a janela local via
  `/dynamic-resolution`; a geometria que o Server concede é a do
  xrdp (1280x800 no aceite). Em monitor maior, a app usa a tela
  toda (`tela()`), mas a sessão RDP nasce na geometria negociada.
- O alternador "Lembrar servidor" grava só o endereço; IP estático
  e gateway são linhas manuais do `terminal.conf` (documentadas
  no LEIA-ME), não têm campo na tela de login.
- PXE: apenas o desenho acima; nada foi implementado nem provado.
- O aceite rodou em QEMU TCG (1,5 vCPU de célula): tempos de boot
  e de abertura de sessão são ordens de grandeza piores que no
  hardware real; nada no desenho depende dessa lentidão.
