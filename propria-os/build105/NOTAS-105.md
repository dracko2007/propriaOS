# Build105 — Acesso de auditoria da Muse ao Propria OS

Pedido e aprovado pelo usuário em 2026-12-01 ("Pode criar o acesso de
auditoria", só na máquina dele), com a extensão dele: além do SSH, a
Muse entra **como Terminal** (sessão RDP de usuário comum) para
verificar a experiência do usuário.

**ROTA (decisão do usuário, 2026-12-01): NADA de OTA.** O repo
`build100/repo` fica congelado no manifesto v9 (este build NÃO
publicou manifesto nenhum — o `repo-stage/` local foi só o veículo
de empacotamento/prova local). A entrega são as **árvores prontas para embutir
na imagem 9.1.2** (frente build104 incorpora).

## Desenho (nada público, sem webhook)

- Transporte: **Tailscale** (o OS já embute 1.76.6; tailscaled sobe
  no boot pelo 70-vpn.start). A máquina NÃO ganha nenhuma porta
  pública nova.
- Interruptor do dono: comando de shell **`auditoria`**
  (`auditoria` = estado, `auditoria ligar`, `auditoria desligar`).
  Padrão: **DESLIGADO**. O estado persiste em
  `dados/.config/auditoria.conf` e é reaplicado a cada boot.
- Conta de acesso: usuário de sistema **`muse`**, home em
  `dados/.config/muse`, campo de senha `*` no shadow — **login por
  senha é impossível**; entra SÓ a chave pública desta VM
  (`muse-auditoria.pub`, Ed25519; a privada nunca sai da VM da
  Muse e não aparece em nenhum arquivo/log deste build).
- Portão no firewall: tabela nft própria `inet auditoria`
  (chain input, prioridade -10). DESLIGADO = portão FECHADO:
  descarta pacotes da interface `tailscale0` para as portas
  **22 (SSH) e 3389 (RDP)** — derruba até sessão aberta. LIGADO =
  tabela removida (portão aberto) + chave instalada. Desligar
  também REMOVE o authorized_keys (a conta fica morta em qualquer
  interface). Na LAN nada muda (o SSH/RDP de rede local do dono
  segue como sempre).
- Registro: `auditoria ligar`/`desligar` viram elos da corrente de
  eventos com hash (`evento.py registrar`, mesmo mecanismo dos
  outros comandos). Um vigia (`auditoria-logins.sh`, polling de 5s
  sobre /var/log/messages e auth.log, começa do fim do log) registra
  **cada login SSH** aceito: `login ssh: <usuario> (<chave|senha>)
  de <ip>`.
- Verificação como Terminal: a 3389 (xrdp da edição Server) é
  liberada pelo mesmo portão. O usuário de teste é criado PELO DONO
  com o comando que já existe — `usuarios adicionar muse-teste`
  (a senha é dele; NENHUMA senha de fábrica é criada). O
  `auditoria` (estado) detecta e mostra se `muse-teste` existe.
- Lado da VM da Muse: o cliente Tailscale embutido
  (`/opt/hatch/bin/tailscale`, doc do conector) pediu entrada na
  tailnet dele como aparelho `muse`; gerou o link de aprovação
  (ver "Passos únicos do usuário"). A VM é cliente apenas: não
  aceita conexões, não hospeda nada, e ele pode removê-la da
  conta Tailscale quando quiser.

## Delta exato (é SÓ isto)

Base das árvores: os componentes OTA atuais (shell 9.5.2 /
servicos 9.4.0 de build100/componentes) — cópias em
`build105/componentes/`. Diff contra as originais:

### shell → 9.5.3 (`build105/componentes/shell/`)
| arquivo | mudança |
|---|---|
| `opt/propria/sistema/propria_os.propria` | MODIFICADO: comando `auditoria` (estado/ligar/desligar), textos na `ajuda` e no cabeçalho |
| `opt/propria/sistema/auditoria.sh` | NOVO (755): usuário/chave/portão/Tailscale/eventos |
| `opt/propria/sistema/auditoria-logins.sh` | NOVO (755): vigia de logins SSH → eventos |
| `opt/propria/sistema/muse-auditoria.pub` | NOVO (644): chave PÚBLICA da VM da Muse |
| `versao.txt` | 9.5.2 → 9.5.3 |

### servicos → 9.4.1 (`build105/componentes/servicos/`)
| arquivo | mudança |
|---|---|
| `etc/local.d/10-firewall.start` | MODIFICADO: + bloco final que roda `auditoria.sh aplicar` no boot (guardado por `test -f`; starter já existe na imagem, conteúdo substituído vale — regra do build97) |
| `versao.txt` | 9.4.0 → 9.4.1 |

Todo o resto das duas árvores é byte-idêntico aos componentes
9.5.2/9.4.0 (conferido com `diff -rq`).

## Onde entra na imagem 9.1.2 (para a frente build104)

Embutir as duas árvores INTEIRAS como os componentes vigentes da
imagem, nos dois lugares que a receita da imagem já usa:
1. **caminhos reais**: `opt/propria/sistema/...` (shell) e
   `etc/local.d/10-firewall.start` (servicos) — conferido: ambos os
   destinos existem no overlay da 9.1.1 (ovl101) com esses caminhos.
2. **registro de componentes**: `opt/propria/componentes/shell/` e
   `opt/propria/componentes/servicos/` com as árvores completas e
   `versao.txt` 9.5.3/9.4.1.

⚠️ NÃO fazer cherry-pick só dos arquivos novos sobre a base da
imagem 9.1.1: o `propria_os.propria` da imagem é o shell da época
(9.1, sem wifi/desligar/reiniciar); o comando `auditoria` vive no
arquivo baseado no 9.5.2 (superconjunto estrito). Embutir as
árvores inteiras = exatamente a configuração provada no aceite
em chroot (ver "Provas") — é o mesmo conteúdo que o OTA aplicaria.

Pacotes prontos (mesmo conteúdo das árvores, formato de
componente): `build105/repo-stage/shell-9.5.3.tar.gz` (sha256
a4f7e1f3ee86159706d34a6b5c35a121f6304b9bb1ca069bb1eaa21f46acad50) e
`build105/repo-stage/servicos-9.4.1.tar.gz` (sha256
f82a5600afec0a4ae58f3b9212d577f0836d36537aba2f81284595739206ae0a).

## Provas (nesta caixa)

### Aceite principal — chroot Alpine com os componentes reais
Driver: `build105/testar_chroot.py`; log:
`build105/logs/aceite-chroot.log` (corrida final em
`logs/chroot-saida7.log`). Ambiente: rootfs Alpine 3.21 = overlay
da 9.1.1 + árvores completas shell 9.5.3/servicos 9.4.1 projetadas
nos caminhos reais (o estado pós-boot do sistema), `dados` como
montagem própria (tmpfs, pela invariante do OS). Componentes
REAIS: `auditoria.sh`, `auditoria-logins.sh`, `evento.py`, o shell
Propria 9.5.3 no motor C e o dropbear do próprio OS. Dublês apenas
de `nft` (estado em arquivos; o CONTEÚDO da regra aplicada é
conferido byte a byte) e de `tailscale` (simula "aguardando login
do dono") — mexer no firewall da caixa ou entrar na tailnet dele
não é possível nem permitido aqui.

**RESULTADO: 31/35.** Passou: sintaxe; aplicar no padrão
DESLIGADO fecha o portão (regra `iifname "tailscale0" tcp dport
{ 22, 3389 } drop`, prioridade -10) e sobe o vigia; estado inicial
DESLIGADO/portão fechado; ligar cria o usuário `muse` com shadow
`*`, instala a chave pública desta VM (700/600), abre o portão,
registra `auditoria ligada` na corrente, grava o link de login do
Tailscale e persiste `estado=ligado` (600); dropbear sobe e
**autentica a chave desta VM** (linha `Pubkey auth succeeded for
'muse'` no syslog); chave errada recusada; senha recusada;
desligar remove a chave, fecha o portão, registra o evento e a
chave da VM deixa de entrar; com o usuário apagado (raiz nova), o
`aplicar` do boot recria usuário e chave; no shell Propria real,
`ajuda` lista o comando e `auditoria`/`auditoria desligar`
funcionam.

Prova manual complementar (mesmo ambiente, log citado no
relatório): a cadeia completa do vigia — dropbear (sem `-E`, como
em produção) logou o sucesso no syslog e o vigia registrou na
corrente: elo 1 `auditoria ligada`, elo 2 `login ssh: muse
(chave) de 127.0.0.1:46272`, hashes encadeados conferidos.

**Não passou (ambiente, não o recurso):**
- A sessão SSH interativa (`whoami`, leitura remota) não completa
  NESTA caixa: o dropbear autentica a chave e em seguida morre com
  `Error changing user group` ao trocar para o grupo do usuário —
  as mesmas primitivas (setgroups/setgid/setuid) funcionam via
  python no mesmo chroot; é uma interação do namespace de
  usuários desta VM que não existe no OS real (lá o dropbear
  serve sessões completas desde a 8.7, provado em QEMU nas
  Etapas 8/9). No aceite em suíte, o item do vigia também falhou
  uma vez por corrida de tempo (poll de 5s sob contenção) —
  provado manualmente acima.
- **Boot completo em QEMU não foi concluído**: após o restart da
  caixa em 2026-12-01, os guests ficaram lentos demais (ISOLINUX
  sem timeout automático, OpenRC com soft lockups; 3 tentativas
  abortadas por ambiente, inclusive morte de guests sob
  contenção). O driver QEMU (`testar_auditoria2.py`, com o helper
  SSH corrigido e Enter no ISOLINUX) fica pronto para uma corrida
  futura; o hook de boot em si é a invocação guardada de
  `auditoria.sh aplicar` — cuja lógica está provada acima,
  inclusive a recriação de usuário/chave.
- A junção REAL à tailnet dele não é testável aqui (egress de
  guest bloqueado; login é ato do dono) — declarada, não fingida.
  O portão nft em si é a regra conferida acima; a aplicação pelo
  kernel segue o mesmo mecanismo das demais tabelas do OS.

## Passos únicos do usuário (uma vez só)

1. Instalar a imagem **9.1.2** (que já traz a auditoria embutida).
2. No shell do sistema instalado: **`auditoria ligar`**.
3. Autorizar o Tailscale DESTE aparelho: abrir o link que fica em
   `.config/tailscale-login.txt` (o `auditoria ligar` mostra o
   caminho; é o mesmo fluxo do comando `conectar`) e aprovar o
   NAS na conta Tailscale dele.
4. Autorizar a entrada DESTA VM na rede dele: abrir o link de
   aprovação do aparelho `muse` — gerado em 2026-12-01:
   https://login.tailscale.com/a/g160c0ac483f7c43e
   (o link vale 5 dias; vencido, a Muse gera outro com
   `/opt/hatch/bin/tailscale up` e confere com `status`).
5. (Para a verificação como Terminal) criar o usuário de teste:
   **`usuarios adicionar muse-teste`** e escolher a senha — e
   dizer a senha à Muse quando quiser a verificação (a sessão
   RDP usa essa senha; sem ela a Muse só confere SSH/logs).
6. Conferir quando quiser: `auditoria` (estado) e `eventos`
   (quem entrou, quando). Desligar quando quiser:
   `auditoria desligar` — e remover o aparelho `muse` da conta
   Tailscale encerra o lado de cá também.
