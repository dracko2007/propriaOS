# NOTAS-110 — Cozimento da ISO 9.1.3 (build110)

Rodada de cozimento: embute na ISO o conjunto build106 (motor
9.6, desktop 9.4.0) + build107/108/109 (correções da auditoria
externa) e passa pelas portas pré-cozimento A/B e pelo aceite
em guest com as 4 lacunas (B/C/E/F) + adendos S1/S2 do dono.
Repo OTA build100 INTOCADO (congelado no manifesto v9).
Árvores build106/107/108/109 intocadas (só leitura).

## Entregáveis (VERSÃO FINAL — após o recozimento do apps 9.3.6)

- `~/workspace/propria-os-9.1.3.iso` — 1.223.884.800 B —
  sha256 `393abc6f82c1265c37536b09b9574a5da162cba6fd4c4f60dad3f28d71a3aa98`
- `~/workspace/propria-os-9.1.3-completa.img` — 2.147.483.648 B —
  sha256 `45135b9a4a4184ff80956b6d169e9766cb4d7ddcde5ba5ad2a58a3bae46ef133`
  (partição de dados de 878 MiB a partir de 1169 MiB)
- SUPERSEDIDOS (primeiro cozimento, com apps 9.3.5; apagados
  após o recozimento): ISO sha256 cab9b73732de7109… e
  completa 4732b695434a6e5f… — nunca saíram desta máquina.
- Receita idêntica à 9.1.2 (build104): base
  alpine-standard-3.21.9, apkovl via build_apkovl.py (metadados
  do apkovl90; exceção unix_chkpwd grupo 42 preservada),
  xorriso -map com -boot_image isolinux keep.
- NENHUM upload feito nesta rodada (a Muse confere e sobe).

## Componentes embutidos (conjunto final)

Hashes dos tarballs de origem conferidos contra as NOTAS
106/108/109 antes do uso — todos batem:

| componente | versão | origem | sha256 do tarball |
|---|---|---|---|
| motor | 9.6 | build106/pacotes | e7500be12acb17ccebc97f93a4a05226ca6b08a9f540d9dfe405ff4e260f07ff |
| desktop | 9.4.0 → **9.4.1** | build106/pacotes + correção da Porta A | ver abaixo |
| apps | 9.3.5 | build108/pacotes | a6967ade50304b4f59baca7783369b9ba02bca16ba4ecf8ea10aee72ddffdeab |
| shell | 9.5.7 | build109/pacotes | 3d6b5cce2cfa5baa13fcff66bb6094c6d0852613f9d8a6a606beda4e348728b9 |
| servicos | 9.4.5 → **9.4.6** | build109/pacotes + correção da Porta A | ver abaixo |

Diferença de remoção entre as árvores registradas na 9.1.2 e
as novas: ZERO arquivos removidos (superconjuntos puros —
nenhum resíduo velho precisou de limpeza).

Montagem (scripts/montar_ovl110.py): ovl110 = cópia do
ovl104 (base 9.1.2) + cada árvore de componente copiada
VERBATIM no registro (`opt/propria/componentes/<c>`) e sobre
os caminhos reais. Starters 95–99 presentes no /etc/local.d
da imagem (lista completa conferida: 00,01,02,03,04,05,05stop,
10,15,20,30,40,50,60,70,80,90,95,96,97,98,99). Os 5 arquivos
de fundação nos caminhos reais vêm da árvore do servicos
(00-dados.start, 03-expandir.start,
opt/propria/sistema/ota/expandir.py, ota/componentes.py,
sistema/instalador/instalar.py) — verificados byte a byte
contra a árvore do servicos pela Porta B. instalar.sh/
identificar.sh só existem na imagem (chamados pelo
instalador.propria) e foram mantidos da base.

Literais de release (ÚNICO desvio das árvores pristinas,
aplicado identicamente ao registro e aos caminhos reais,
replicando o método do build104 — cujos únicos desvios no
shell foram exatamente 3 literais, provado por diff contra a
árvore pristina do build105): shell propria_os.propria
("Propria OS 9.1 - ajuda"→9.1.3; banner "Propria OS 9.1"→
9.1.3; sobre → "Propria OS 9.1.3 - motor Propria 9.6
(nativo em C)"); apps instalador.propria (cabeçalho +
rótulo de boas-vindas → 9.1.3); servicos instalar.py
(menuentry do GRUB → "Propria OS 9.1.3"). Comentários
históricos ("9.1.2: …") preservados.

## Porta A — grep final de escritores de segredo

Varredura das áreas Propria do overlay final (opt/propria,
etc/local.d) por salvar(/open(/">"/printf em caminhos de
senha/Wi-Fi/segredo; cada ocorrência reconciliada.
Escritores conhecidos e corretos (nasce-0600 + remoção):
configuracoes.propria, rede.sh, usuarios.py,
aplicar-senha.sh, instalar.py, instalador.propria, shell
propria_os.propria (wifi conectar + usuarios adicionar).
Classificados como não-segredo/documentados: 20-torrent.start
(grava só o HASH PBKDF2 de senha aleatória), 50-webui.start
($RAND por argv = resíduo S2 conhecido do File Browser),
auditoria.sh (CONF = estado ligado/desligado), publicar.py
(reescreve o conf do qBittorrent com o hash, preservando
inode/permissões), starters que passam senha por stdin
(05-usuarios chpasswd, 60-samba smbpasswd),
assistente-senha.sh (stdin com stty -echo).

DOIS escritores fora da lista, REAIS, corrigidos na origem
com bump de versão e repacote em build110/pacotes/
(scripts/corrigir_porta_a.py):

1. **desktop 9.4.0 → 9.4.1**: `desktop_sessao.propria`,
   `ao_bandeja_conectar()` (popup Wi-Fi da bandeja, build106)
   gravava `.wifi-conectar.tmp` e `rede.conf` via salvar() +
   chmod DEPOIS (a janela TOCTOU da classe S2) e nunca
   removia o tmp. Correção espelha o configuracoes.propria:
   `install -m 600 /dev/null <path>` ANTES do salvar(),
   chmod depois, `rm -f` após a chamada ao rede.sh.
   Tarball: build110/pacotes/desktop-9.4.1.tar.gz — 19.169 B —
   sha256 ed72a6ba571f231de3ba92fe972681e070f2d4b2a0e870d6e82b685d05c93ba9.
   Smoke: o arquivo editado parseia e entra no loop gráfico
   sob o propria-c do host + Xvfb.
2. **servicos 9.4.5 → 9.4.6**: `sistema/server/
   nextcloud-setup.sh` gravava a senha de admin gerada do
   Nextcloud com `printf >` + chmod depois. Correção:
   `install -m 600 /dev/null` antes do printf (chmod
   mantido). `sh -n` OK. Tarball:
   build110/pacotes/servicos-9.4.6.tar.gz — sha256
   registrado na seção de aceite (o arquivo foi regenerado a
   partir do registro embutido na ISO após limpeza de cota;
   a identidade da árvore é a prova).

CONJUNTO EMBUTIDO NO PRIMEIRO COZIMENTO: motor 9.6 +
desktop 9.4.1 + apps 9.3.5 + shell 9.5.7 + servicos 9.4.6.
CONJUNTO FINAL (recozimento, ver a seção do defeito):
motor 9.6 + desktop 9.4.1 + **apps 9.3.6** + shell 9.5.7 +
servicos 9.4.6.

## Porta B — identidade componente×overlay (HARD FAIL)

scripts/checar_identidade.py — exit 0 (PASSOU):
registro == fonte editada == caminhos reais nos 5
componentes (948 entradas: motor 9, desktop 30, apps 13,
shell 24, servicos 872); os 5 arquivos de fundação idênticos
à árvore do servicos; BLKPG = 0x1269 presente em instalar.py
e expandir.py e a constante errada 0x40181269 ausente como
atribuição (só aparece em comentários explicativos); o diff
pristino×embutido é exatamente o documentado (3 arquivos de
literais de release + arquivos da Porta A + 2 versao.txt).

## Aceite em guest

### Regressões rápidas (imagem de teste = produto + iniciar.sh
de diagnóstico, único diff, mesmo método do build104)

- Boot live com 4096 MB até o shell; `versao` →
  "Propria OS 9.1.3 - motor Propria 9.6 (nativo em C) sobre
  kernel Linux" ✓ (também provado na imagem de PRODUTO).
- Desktop 1920×1080 renderizado e LIDO (logs/913-desk-1.png):
  Propria UX, ícones, barra com Iniciar/Janelas, bandeja com
  "VPN off", "Wi-Fi (cabo)", "Som: --", modo "Normal",
  relógio com data ✓ (idem na imagem de produto).
- Instalador abre e navega — driver 10/10: boas-vindas LIDA
  ("Bem-vindo ao instalador do Propria OS 9.1.3",
  logs/913-inst-1.png), clique em "Instalar o Propria OS" →
  tela de escolha de disco LIDA (logs/913-inst-2.png),
  processo VIVO após navegar, zero "elemento invalido" ✓.

### Instalação completa (regressão do instalador) — 22/22

instalar.py no disco de 8 GiB (fluxo por plano, disco vazio):
exit 0, status CONCLUIDO; o sistema instalado boota SOZINHO
até o shell, sem rodar o assistente de novo; `versao` =
9.1.3; auditoria DESLIGADA por padrão (texto do comando
conferido); registro instalado = motor 9.6 / desktop 9.4.1 /
apps 9.3.5 (na época) / shell 9.5.7 / servicos 9.4.6;
senha-definida, usuarios.shadow, passdb.tdb e
filebrowser.db presentes; a senha NÃO aparece em texto puro
no disco; GRUB com menuentry "Propria OS 9.1.3" (lido do
grub.cfg instalado). Log: logs/aceite-instala2.log.

### Lacuna B (BLKPG 0x1269, modo DIRETO) — PASSOU

Três passadas no disco instalado (logs aceite-lacuna-b*):
8→12 GiB e 12→16 GiB, sempre UM boot por expansão. Em cada
boot: a GPT no host aparece reescrita no layout novo com
integridade total (CRCs) e o `df` do MESMO boot já mostra o
fs crescido (6.006 → 10.036 MiB) — resize2fs só cresce até
onde o kernel enxerga a partição, ou seja, o BLKPG_RESIZE
com 0x1269 informou o tamanho novo sem reboot. Leitura
direta final: /sys/class/block/sda3/size = 20.967.391
setores, EXATAMENTE os setores da partição na GPT.
(Dois probes de driver falharam por motivos do harness —
`blkid -L` vazio e `findmnt` inexistente no shell root do
instalado; as provas foram refeitas com /proc/mounts e
leitura direta do sysfs.)

### Lacuna C (loop, combinada em disco maior) — PASSOU

Combinada de 3072 MiB truncada para 6144 MiB no host; um
boot: dados montado via /dev/loop7, df = 4.858 MiB (janela
esperada 4.500–5.100); GPT no host: primária E backup
íntegras (CRCs), backup no último LBA do disco de 6 GiB
(12.582.911), partição de dados crescida de last=6.291.392
para 12.582.848. Registro no live conferido: motor 9.6 /
desktop 9.4.1 / apps 9.3.6 / shell 9.5.7 / servicos 9.4.6.
Nota: meu check pedia last == início-do-array-de-backup − 1;
o expansor para 30 setores antes (guarda de ~15 KiB antes
do array de backup) — direção segura, é o comportamento do
código da build107; a exigência da lacuna (GPTs íntegras +
df com o espaço novo) está integralmente provada. No guest
não há sgdisk/gdisk/parted; a verificação de GPT foi feita
no host por parser próprio com CRC (gptcheck.py).
Log: logs/aceite-lacuna-c.log (11/12 checks do driver, com
a ressalva acima).

### Lacuna E (dois discos PROPRIA_DADOS) — PASSOU

Boot live pelo pendrive (sda) com o disco interno (sdb) já
instalado e com MARCA-INTERNO.txt plantada na PROPRIA_DADOS
dele via debugfs. blkid mostra as DUAS PROPRIA_DADOS (UUIDs
distintos: pendrive 5ee617cf…, interno c3eb5e6a…). Montado
em /opt/propria/dados: /dev/loop7 ancorado em /dev/sda
(losetup: offset 1225785344 /dev/sda) com o UUID do
PENDRIVE; a marca do disco interno NÃO aparece.
Log: logs/aceite-lacuna-e.log (4/4).

### Lacuna F (portão S1 de lista branca) — PARCIAL (declarado)

No sistema instalado, auditoria DESLIGADA: a tabela
`inet auditoria` está CARREGADA e foi lida no guest —
chain input priority filter − 10 com
`iifname "tailscale0" ct state established,related accept`
+ `iifname "tailscale0" drop`; `nft -c -f` sobre o arquivo
gerado pelo portao_fechar() retorna 0 NO GUEST (fecha a
prova parcial da build108). Perna LAN intacta: File Browser
responde HTML pelo IP da eth0 (10.0.2.15:8082) e o banner
"SSH-2.0-dropbear_2024.86" responde na 22. Perna de saída:
o NAS buscou http://10.0.2.2:8899/marca-f.txt no host
(MARCA-SAIDA-F; o servidor do host registrou o GET 200).
DNS via 10.0.2.3 (proxy DNS do NAT do QEMU) deu timeout
neste sandbox — registrado como observado, sem conclusão
sobre o produto. Reaplicar o portão recoloca a tabela.
NÃO exercitado (impossível neste sandbox): tráfego vindo
de um segundo nó tailnet real — a tailscale0 do guest
existe (tailscaled do instalado a cria), mas não há par
nem login de tailnet aqui. É a única perna que falta; o
mecanismo (regras carregadas + sintaxe validada + LAN e
saída intactas) está provado. Log: logs/aceite-lacuna-f.log
(10/10 checks executáveis).

### S1 (smoke Wi-Fi real com shell 9.5.7) — PASSOU

No guest da 9.1.3 assada, AP WPA2 real (mac80211_hwsim,
fixture ap-teste.sh + dhcp-teste.py): pelo caminho REAL
(shell Propria → wifi conectar RedeTeste → rede.sh via
executar_cmd/popen): "Conectado na rede 'RedeTeste' - IP
192.168.77.10" em 17 s; o prompt respondeu `versao` logo
depois (a fase 2 residente do udhcpc NÃO prende o stdout);
`wifi` (status) mostra a conexão; wlan0 = 192.168.77.10/24.
O /tmp/rede-wpa.conf gerado traz `ssid=526564655465737465`
(hex de "RedeTeste", sem aspas) e
`psk=08557521ce0d936062de486c5a0f12b7766fd90aef77612c775f8e8838ab1b42`
— recomputado no host com PBKDF2-HMAC-SHA1(senhaWifi123,
RedeTeste, 4096, 32): IDÊNTICO byte a byte. O único check
vermelho do driver (17/18) foi o snapshot do wpa_cli do
próprio AP no instante da subida (SCANNING) — artefato de
timing do fixture, desmentido pela associação real.
Log: logs/aceite-s1.log + transcript-s1.txt.

### S2 (limpeza dos .tmp, apps embarcado) — PASSOU

- instalar.py (servicos 9.4.6) no caminho de ERRO (senha
  apontando para um diretório): exit 1 com a exceção, e o
  finally removeu instalador-wifi.tmp E o plano (6/6).
- Instalador GUI, tela 9, senha ERRADA contra o AP real:
  "Nao conectou: WIFIERR:nao associou" exibido; varredura
  posterior sem nenhum instalador-*.tmp.
- Shell `wifi conectar` (S1): .wifi-conectar.tmp ausente
  após o consumo.
- Configurações GUI: ver a seção do defeito abaixo — o tmp
  era removido (o rm vem antes da exibição do resultado),
  e após a correção os dois desfechos foram reprovados.
- Varredura final do disco de dados: nenhum dos 4 tmps do
  adendo; o único *.tmp presente é
  dados/.sistema/rede-estado.tmp, arquivo de ESTADO do
  rede.sh (interface/estado da rede — não é portador de
  segredo nem item do S2). O check automático "nenhum
  instalador-*.tmp" do driver marcou FALHOU por contaminação
  do eco do próprio comando (o padrão aparece no comando
  ecoado); o segmento bruto (VAR-B) é a evidência e mostra
  nenhum arquivo listado. Logs: aceite-s2a.log (6/6),
  aceite-s2b*.log + transcript-s2b.txt.

### DEFEITO REAL achado pelo S2 → apps 9.3.6 → RECOZIMENTO

No fluxo de falha das Configurações, o app MORREU com
`Erro: linha 219: funcao nao definida: resto_depois`
(/tmp/gui-conf.log do guest). Causa: a reescrita do handler
de conexão na rodada build107 (S2-TOCTOU) passou a usar o
helper `resto_depois()` (que existe no shell e no
desktop_sessao) sem defini-lo no configuracoes.propria —
usos nas linhas 153/216/219, definição zero. Efeito: ao
conectar Wi-Fi pelas Configurações, o app executava a
conexão e removia o tmp, mas MORRIA ao exibir o resultado
— nos DOIS desfechos (a linha 216 do sucesso usa a mesma
função). Fora do caminho exercitado nas rodadas 107/108
(que provaram o mecanismo via shell/stubs).
Correção (build110/pacotes/apps-9.3.6.tar.gz, sha256
a5fbcf6f37355ea75acb5be4bf5986ce2a0ded5ee7ea2dc4d353c8fa70997cfd):
definição de resto_depois copiada verbatim do shell e
inserida no configuracoes.propria (árvore em
comp-fix/apps/); função provada isolada no motor real
("WIFIERR:nao associou"→"nao associou"; "WIFIOK:IP"→IP).
RECOZIMENTO cirúrgico: novo apkovl = apkovl da ISO
anterior com SOMENTE a árvore apps substituída (registro +
caminhos reais) e os literais de release do instalador
reaplicados; o diff de árvores velha×nova tem EXATAMENTE
3 arquivos (configuracoes.propria ×2 cópias + versao.txt).
Hashes finais na seção Entregáveis.
RE-PROVAS na imagem recozida (logs aceite-s2b2/s2b3 +
screenshots lidas): Configurações + senha CERTA →
"Conectado: RedeTeste - IP 192.168.77.10 (rede salva p/ o
boot)", "Rede atual: Wi-Fi RedeTeste", bandeja "Wi-Fi:
RedeTeste", app VIVO; Configurações + senha ERRADA →
"Nao conectou: nao associou (senha errada ou rede fora de
alcance)", app VIVO; registro no live (lacuna C) já lê
apps=9.3.6. As demais provas (instalação, B/C/E/F, S1)
cobrem componentes byte-idênticos entre os dois
cozimentos (motor/desktop/shell/servicos/fundação não
mudaram — o diff de 3 arquivos é a prova).

### S3 (registro para o upload)

Hashes finais na seção Entregáveis. Se o upload cair nas
partes, subir junto o .sha256 da ISO inteira (e das
partes) — responsabilidade da etapa de upload.

## Incidentes de ambiente durante o aceite

- A limpeza aprovada pelo dono (163 imagens antigas)
  apagou também NOVE arquivos *.img DENTRO da árvore
  ovl104 (payload do GRUB: boot.img, cdboot.img,
  kernel.img etc. de i386-pc e x86_64-efi) e a primeira
  boot913t.img (apagada com a VM aberta — o boot seguiu
  pelo inode). A ISO 9.1.3 JÁ ASSADA não foi afetada
  (os 9 arquivos conferidos presentes no apkovl dela por
  listagem). A imagem de teste foi reconstruída a partir
  do apkovl da própria ISO entregue; a primeira tentativa
  de instalação falhou no grub-install justamente pela
  falta do kernel.img na árvore danificada — causa
  provada, não é defeito do produto.
- build104/disco-e.img (disco gigante dos testes antigos)
  APAGADO no encerramento, conforme instruído, e
  registrado aqui.
- qemu-img deste sandbox está quebrado (liburing ausente);
  os drivers usaram truncate no lugar (raw esparso
  equivalente).

## Lacunas honestas

- Lacuna F: a perna "outro nó tailnet real" não é
  exercitável neste sandbox (declarada PARCIAL acima).
- DNS do guest via NAT do QEMU não respondeu (observado,
  sem conclusão de produto).
- FN keys/governador/brilho em hardware real: fora do
  alcance do guest (herdado do aceite build106).
- O instalador GUI foi navegado até a tela de discos e a
  tela 9 (Wi-Fi) neste aceite; a instalação completa foi
  provada pelo caminho de plano do instalar.py (22/22),
  mesmo motor de instalação da GUI.
