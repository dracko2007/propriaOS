# NOTAS-107 — Correções da auditoria externa da 9.1.2 (componentes, sem OTA, sem ISO)

Data: 2026-12-02. Origem: `auditoria-externa-912/VERIFICACAO.md` (13 achados:
11 confirmados, 4 parciais — todos corrigidos aqui). Decisão do dono:
**corrigir tudo e embutir na ISO 9.1.3**, junto com o build106.

Regras respeitadas: **repo OTA build100 INTOCADO** (congelado no manifesto
v9 — nada publicado, nenhum manifesto novo), **nenhuma ISO assada**,
**árvores do build106 intocadas** (foram copiadas para `build107/` e só as
cópias mudaram). Motor 9.6 e desktop 9.4.0 **não mudam** (valem os tarballs
do build106).

## Versões novas (tarballs em `build107/pacotes/`)

| Componente | De → Para | sha256 do tarball | Tamanho |
|---|---|---|---|
| shell | 9.5.4 → **9.5.5** | `95e11f5a66325fbbd092742072a9265868fd219f6f5289719e9129c256ab6b5b` | 1.088.012 B |
| servicos | 9.4.2 → **9.4.3** | `02ce39a99d3fb48c78d437610084cf5d80aa636c69fe894f74727bfd3f716874` | 258.903.142 B |
| apps | 9.3.3 → **9.3.4** | `16c544634ed161728e9c61ef6bb8cba451c9bc39a6b7f3de9a228c663e43f23a` | 19.381 B |

Entradas nos tarballs: shell 31 (= build106), apps 17 (= build106),
servicos 1120 (+7 sobre o build106: os 5 arquivos da fundação abaixo + os
2 diretórios novos `ota/` e `instalador/`).

**Arquivos da fundação que entraram na árvore do servicos** (viviam só na
imagem; importados da 9.1.2 `build104/ovl104`, corrigidos, e agora têm dono
de componente): `etc/local.d/00-dados.start`, `etc/local.d/03-expandir.start`
(importado **sem alteração**, só para completar a propriedade do par de
expansão), `opt/propria/sistema/ota/expandir.py`,
`opt/propria/sistema/ota/componentes.py`,
`opt/propria/sistema/instalador/instalar.py`.

## Status item a item (numeração da tarefa = VERIFICACAO.md)

### 1. C2 — instalador (`instalar.py`, servicos) — ✅ corrigido + PROVADO
- Novo `ler_fs_ext()`: dumpe2fs com rc obrigatório = 0 e `blocos > 0` e
  `bs > 0`; qualquer desvio devolve None.
- `e2fsck -f -y`: retorno conferido — aceita 0/1/2 (limpo/corrigido);
  rc ≥ 4 ou operacional → **aborta antes do resize e de qualquer escrita**.
- Leitura decisiva pós-resize via `ler_fs_ext()`; None → aborta com
  "disco intocado" **antes** do `pack_into` na GPT.
- Sanidade dura nova: `first ≤ novo_last ≤ min(last atual, fim da lacuna)`
  — a guarda antiga só barrava estouro para cima quando havia vizinha.
- **Prova** (`provas/sim_instalador.py` + `sim_inprocess.py`, imagem GPT
  esparsa real de 8 GiB criada pelo próprio código GPT do instalador,
  stubs no PATH, plano real de encolher 6 GiB → 1 GiB):
  - NOVO + dumpe2fs falhando → rc=1, status "dumpe2fs nao confirmou…
    abortando ANTES de escrever a tabela", **GPT byte-idêntica**.
  - NOVO + e2fsck rc=8 → rc=1, status "e2fsck… falhou (rc=8)",
    **GPT byte-idêntica**.
  - NOVO + tudo ok → GPT escrita, partição com `last=2099199` (o valor
    alinhado correto); a simulação morre depois, no device node que não
    se materializa para disco falso (limite do harness, não do código).
  - CONTROLE com o código da 9.1.2 + dumpe2fs falhando → **GPT escrita
    com `last=2047 < first=2048`: a entrada vazia/corrompida da
    auditoria, reproduzida** — o defeito era real.
  - (O cenário "tudo ok" em subprocess puro para no `tamanho_disco()`,
    que lê `/sys/class/block/<disco>/size` — inexistente para o disco
    falso; por isso o cenário C roda in-process com só essa função
    substituída. Num disco real o sysfs existe.)

### 2. C1-B — loop sem invadir a GPT de backup — ✅ corrigido, prova parcial
- `expandir.py`: `resize2fs` **sempre** com tamanho explícito em setores
  (`"<n>s"`), derivado do `novo_ultimo = backup_arr - 1` já calculado.
- Equivalente do `--sizelimit` (o BusyBox 1.37 da imagem **não tem** a
  opção — provado no chroot: `losetup: unrecognized option: sizelimit`):
  antes do `LOOP_SET_CAPACITY`, o expandir aplica
  `LOOP_SET_STATUS64` com `lo_sizelimit` = extensão alvo da partição
  (GET_STATUS64 → muda só o campo sizelimit → SET_STATUS64; falha é
  logada e não fatal — o resize explícito continua sendo barreira).
- `00-dados.start`: tenta `--sizelimit` (teto = último setor utilizável
  da GPT) **só se** `losetup --help` anunciar a opção (sonda silenciosa,
  sem alarme a cada boot).
- **Prova**: matemática conferida nos números concretos — tamanho
  explícito do resize (16.775.135 setores = 8.588.869.120 B) é
  **exatamente igual** ao teto do loop, e o último byte do fs fica 1 byte
  antes do início do array da GPT de backup. A aplicação do ioctl em
  dispositivo loop real não foi exercitada (esta VM não tem dispositivos
  loop — `losetup` indisponível); a construção do ioctl espelha o
  `_blkpg` do instalador, padrão já provado em produção.

### 3. C1-A — caminho direto: BLKPG + fim da armadilha da idempotência — ✅ corrigido, prova parcial
- `expandir.py` ganhou `_blkpg()`/`avisar_kernel_direto()` (mesma
  construção de `instalar.py`): após reescrever a GPT, chama
  `BLKPG_RESIZE_PARTITION` (op 3) na partição antes do `resize2fs`.
  Falha do ioctl é logada, não fatal (o resize denuncia e o boot seguinte
  tenta de novo).
- **Idempotência corrigida**: o retorno precoce "já ocupa o disco todo"
  virou a flag `ja_no_tamanho` — sem escrita nova na GPT, mas o fluxo
  **segue** para avisar o kernel e rodar o resize (idempotente) até o fs
  alcançar a partição. Antes, um boot que gravasse a GPT sem o fs
  crescer condenava o fs a ficar pequeno para sempre.
- Prova parcial pelo mesmo motivo do item 2 (sem block/loop reais na
  VM); lógica revisada linha a linha + `py_compile` + a prova do item 1
  exercita o mesmo padrão de ioctl no instalador.

### 4. C3 — PROPRIA_DADOS ambíguo (`00-dados.start`) — ✅ corrigido + prova por leitura
- Coleta **todos** os candidatos `LABEL="PROPRIA_DADOS"` e escolhe:
  1. a partição **no mesmo disco do dispositivo de boot** (fonte de bloco
     montada em `/` no sistema instalado, ou a mídia montada em
     `/media/*` no live — disco derivado pelo sysfs);
  2. senão, a do disco que também tem `PROPRIA_RAIZ` (instalado);
  3. senão, ordem determinística (primeiro nome ordenado).
- Com mais de um candidato, loga a lista, o escolhido e o **motivo**.
  Caso de um só candidato: comportamento idêntico ao anterior.

### 5. S1 — portão da auditoria vira a chave-geral do Tailscale — ✅ corrigido, prova parcial
- `auditoria.sh` `portao_fechar()`: com a auditoria DESLIGADA, a tabela
  `inet auditoria` (prioridade -10) agora derruba em `tailscale0`
  **todas** as portas de serviço que os starters sobem — TCP
  {21, 22, 139, 445, 3389, 6881, 8080, 8081, 8082, 8083, 8084, 8200,
  8443} e UDP {137, 138} (lista conferida starter a starter:
  FTP/SSH/Samba/RDP/qBittorrent peer+WebUI/darkhttpd/File
  Browser/Nextcloud/IA/minidlna/stunnel). LIGADA: como hoje (tabela some,
  chave instalada, acesso liberado).
- `propria.nft`: regra `tailscale0 accept` **mantida** (sem ela, nem
  ligada a auditoria alcança os serviços) e comentário novo explicando a
  interação das duas tabelas.
- Textos do comando `auditoria` no shell (`ajuda`, bloco AUDITORIA,
  `auditoria_estado`, `auditoria_ligar`, `auditoria_desligar`) dizem a
  verdade nova: desligada = **nenhum** serviço acessível via Tailscale;
  ligada = acesso remoto liberado.
- **SEMÂNTICA NOVA (registrada a pedido da tarefa)**: o `auditoria` virou
  a **chave-geral do acesso remoto via Tailscale** — inclusive o acesso
  do **próprio dono** aos painéis do NAS pela rede privada só funciona
  com a auditoria LIGADA. Na LAN, nada muda nos dois estados.
- Prova parcial: conteúdo da tabela extraído do script e conferido; a
  estrutura é idêntica à do portão da 9.1.2 (que funciona em produção),
  só o conjunto de portas cresceu. `nft -c` foi bloqueado pelo sandbox
  (netlink "Operation not permitted") e a tabela não foi carregada num
  guest nesta rodada.

### 6. S3 — xrdp `AllowRootLogin=false` — ✅ corrigido + provado (grep: linha 16 do sesman.ini).

### 7. M2 — `removidos.txt` no `componentes.py` — ✅ corrigido + PROVADO
- Cada componente pode trazer `removidos.txt` na raiz da árvore (um
  caminho relativo por linha, `#` comenta). Após copiar os arquivos do
  componente, os alvos são apagados da raiz — o único jeito de aposentar
  arquivo que só existe na **imagem** sem assar imagem nova.
- Travas (contra acidente; componente é pacote assinado): só caminho
  relativo normalizado, sem `..`; recusados `proc/ sys/ dev/ run/` e os
  metadados (`versao.txt`, `removidos.txt`); **território** = o diretório
  pai do alvo tem de ser um diretório onde o próprio componente entrega
  arquivos; só apaga arquivo/symlink, **nunca diretório**; tudo logado
  no `ota.log`. `removidos.txt` entrou nos metadados que não vão para a
  raiz.
- **Prova** (`provas/teste_componentes.sh`, namespace de montagem com
  /opt em tmpfs, host intocado): remoção real de `obsoleto.py` da
  "imagem" ✓; sombreamento normal intacto ✓; recusas corretas e logadas
  para `../etc/passwd` (travessia), `/etc/passwd` (absoluto),
  `etc/passwd` (fora do território) e `opt/propria/sistema/sub`
  (diretório) ✓.
- Nota estrutural: o `componentes.py` que roda no boot é o da **imagem**
  (02-componentes executa antes do sombreamento) — o suporte a
  `removidos.txt` passa a valer quando a imagem o embarcar (9.1.3, ver
  abaixo). Idem para `00-dados.start` (roda no passo 00, antes de
  qualquer sombreamento): via OTA esses dois só "pegam" no boot seguinte
  ao da troca da imagem — na 9.1.3 eles já nascem corretos.

### 8. M4-starters — 95–99 formalizados — ✅ feito (nota em cada starter)
- Os cinco starters (95-backup, 96-eventos, 97-publicar, 98-server,
  99-ia) ganharam a nota **build107/M4**: são os starters OFICIAIS das
  suas funções a partir do servicos 9.4.3. As guardas anti-duplicidade
  já existiam e foram conferidas (95/97: guarda por /proc; 96:
  one-shot idempotente por offset; 98: pgrep no servidor.sh; 99: ia.sh
  com guarda própria) — embarcar na imagem **não** duplica execução com
  os ganchos do 40-midia/10-firewall.
- O que o cozimento deve fazer está na seção própria abaixo.

### 9. B2 — `ia.sh`: cláusula morta removida — ✅ corrigido + provado (grep: `[ "$DIA" = "1" ]` não existe mais; `sh -n` ok). (`date +%d` é zero-padded, a cláusula nunca casava.)

### 10. B1 — `aplicar-senha.sh` modo ALVO com chown do qbit — ✅ corrigido + provado (grep: `chown -R qbit "$DADOS/.qbit-profile"` agora nos dois caminhos, linhas 72 e 128).

### 11. M1 — `atualizar` só grava histórico depois de baixar e conferir — ✅ corrigido + PROVADO
- `comando_atualizar()` (shell): a cópia do manifesto para
  `manifestos/<v>.json` + o elo no `indice.txt` saíram de antes do loop
  de downloads e foram para **depois** do loop (todos os componentes
  baixados e com sha256 conferido). Nova `limpar_pendentes_parciais()`:
  em abort (download ou sha), remove de `pendentes/` **só** os tarballs
  que esta execução copiou (pendentes de uma execução anterior
  bem-sucedida não são tocados).
- **Prova** (`provas/teste_m1.sh`, shell REAL no motor 9.6, namespace
  com layout mínimo, fixture assinada do build106):
  - Fixture íntegra (v11): apps 9.3.3→9.3.4 baixado;
    `manifestos/11.json` gravado, `indice.txt` com o elo,
    `pendentes/` com tarball + `pendentes.json` ✓.
  - Fixture com o tarball do apps adulterado: aborta no sha256;
    `manifestos/11.json` **ausente**, `indice.txt` **ausente**,
    `pendentes/` **vazio** ✓.
  - Fixture v12 de teste (assinada na hora): motor baixa OK e é copiado
    para `pendentes/`, apps quebra no sha → aborta; `pendentes/`
    **vazio** (o parcial do motor foi removido pela limpeza) e nenhum
    histórico gravado ✓.

### 12. S2-argv — senha nas chamadas do File Browser — ✅ mitigado + documentado (limite da CLI provado)
- **Investigação (provada contra o binário embarcado v2.32.0, que é
  estático e roda no host)**: `users add` só aceita a senha como
  argumento posicional; `users update` só via `-p/--password`; a via de
  ambiente foi testada de verdade (`FB_PASSWORD=... users update` +
  servidor no ar + login pela API): **não** muda a senha. Não há stdin
  nem env suportados → **argv é inevitável com esta CLI**.
- Mitigação aplicada: `10-firewall.start` (servicos) remonta `/proc`
  com **`hidepid=2`** a cada boot (melhor esforço, com aviso se falhar)
  — só root e o dono do processo leem `/proc/<pid>/cmdline`. Vale para
  o caminho vivo e para o ALVO (o instalador roda depois do boot, com o
  starter já executado).
- Comentários honestos nos três pontos (`aplicar-senha.sh` blocos
  4-ALVO e 4, `usuarios.py` cabeçalho + `fb_usuario`): o cabeçalho do
  usuarios.py afirmava "a senha NUNCA vai por argv" — era falso para o
  File Browser e foi corrigido.
- **Resíduo honesto**: durante a chamada curta da CLI, a senha está no
  argv do processo `filebrowser` — legível por **root** (e pelo dono do
  processo) mesmo com hidepid=2. Eliminar de vez exige trocar a CLI por
  manipulação do BoltDB ou pela API com credencial já válida — fora do
  escopo desta rodada.

### 13. M3a+M3b — `rede.sh` — ✅ corrigido + prova por leitura/help
- **M3a**: `udhcpc` residente — saiu o `-n -q`; a forma nova é
  `timeout 45 udhcpc -i $IFACE -t 6 -T 3 -p /var/run/udhcpc.<iface>.pid`:
  o BusyBox se daemoniza ao obter o lease e **renova** sozinho; o
  timeout só limita a espera do primeiro lease. Reconexão encerra o
  udhcpc anterior pelo pidfile (`-p` é obrigatório: sem ele o udhcpc
  não grava pidfile — conferido no `--help` do BusyBox 1.37 da imagem).
- **M3b**: `iface_wifi` procura `wlan* wlp* wlx* wl*` e `iface_cabo`
  `eth* enp* ens* eno* enx* en*`, nesta ordem (o caso clássico
  eth0/wlan0 continua primeiro; nomes previsíveis são o plano B).

### 14. S2-TOCTOU — `configuracoes.propria` (apps) — ✅ corrigido + prova de parse
- `.wifi-conectar.tmp` e `dados/.config/rede.conf` agora **nascem 0600
  antes** do conteúdo: `install -m 600 /dev/null <arq>` (+ `mkdir -p`)
  precede o `salvar(...)` — o `salvar()` do motor usa `fopen("wb")`,
  que trunca o arquivo existente **mantendo as permissões** (conferido
  no fonte do motor). O `chmod 600` posterior ficou como cinto extra.
- **Prova**: parse/execução sob Xvfb com o motor real — app abre e fica
  no loop da GUI sem nenhum erro (timeout esperado).

### 15. B3 — `popen`/`sh -c` — 📝 só a regra (sem mudança de código, como mandado)
**Regra permanente do projeto**: nunca concatenar valor vindo do
usuário (SSID, nome de arquivo, texto digitado) em string passada a
`/bin/sh -c` nem ao `sistema()` do motor. Valores de usuário vão por
**arquivo** (padrão rede.sh/aplicar-senha) ou por **argv array** do
`executar_cmd`. Revisão obrigatória desta regra quando um app novo
precisar montar comando com entrada do usuário.

## O que o cozimento da ISO 9.1.3 deve embarcar (checklist do bake)

1. **Componentes**: motor **9.6** e desktop **9.4.0** dos tarballs do
   build106; shell **9.5.5**, servicos **9.4.3** e apps **9.3.4** dos
   tarballs DESTE build107 — árvores **verbatim** no registro de
   componentes da imagem (`/opt/propria/componentes/<nome>/`).
2. **Fundação atualizada NOS CAMINHOS REAIS DA IMAGEM** (não basta o
   registro de componentes — estes arquivos rodam antes/do
   sombreamento): `etc/local.d/00-dados.start`,
   `etc/local.d/03-expandir.start`,
   `opt/propria/sistema/ota/expandir.py`,
   `opt/propria/sistema/ota/componentes.py`,
   `opt/propria/sistema/instalador/instalar.py` — copiar das árvores do
   servicos 9.4.3 deste build.
3. **Starters 95–99 em `/etc/local.d` da imagem**: copiar
   `95-backup.start … 99-ia.start` da árvore do servicos 9.4.3 para o
   `etc/local.d` da imagem, junto dos demais — é isso que faz o
   serviço `local` do OpenRC enumerá-los no boot (na 9.1.2 eles só
   existiam no componente e nunca eram chamados; quem rodava eram os
   ganchos). Os ganchos em `40-midia.start` (backup/eventos/publicar/
   server/ia) e `10-firewall.start` (auditoria) **podem ficar**: as
   guardas por /proc e a idempotência impedem duplicidade — conferido
   starter a starter.
4. **Checagem de identidade componente × overlay (M4-hashes)**: para
   TODO arquivo presente ao mesmo tempo na árvore da imagem e em
   qualquer componente embutido, os sha256 têm de ser **iguais**; se
   divergir sob o mesmo `versao.txt`, o build **falha**. (Na 9.1.2 o
   shell "9.5.3" da imagem diferia do componente "9.5.3" — nunca mais.)
5. O restante do bake segue a receita da 9.1.2 (build104): ovl a partir
   da base 9.1.2 com os componentes trocados, `versao` da imagem =
   9.1.3, repo OTA **congelado** no manifesto v9.

## Lacunas honestas

- C1-A/C1-B: ioctls de kernel (BLKPG/LOOP_SET_STATUS64) não foram
  exercitados em dispositivo real nesta VM (sem loop devices e sem
  disco GPT sobrando); matemática, construção dos ioctls (padrão do
  instalador) e revisão de código sustentam a correção. A prova em
  guest fica para o aceite da 9.1.3.
- S1: a tabela nft nova não foi carregada num guest (sandbox sem
  netlink); estrutura idêntica à do portão provado da 9.1.2.
- M3a: a renovação de lease em si (daemon vivo por horas) não foi
  observada — a forma do comando segue o comportamento documentado do
  udhcpc do BusyBox e o `--help` do binário da imagem.
- C3: a lógica de desambiguação foi provada por leitura e `sh -n`; o
  cenário de dois PROPRIA_DADOS simultâneos não foi montado em guest
  nesta rodada.

## Arquivos de prova (`build107/provas/`)

- `sim_instalador.py`, `sim_inprocess.py`, `stubs/` — simulação do C2
  (logs `saida-*.log`).
- `teste_componentes.sh` — M2 em namespace.
- `teste_m1.sh`, `repo-quebrado/`, `repo-falha2/` — M1 com o shell real.
- Diff completo build106→build107: só os arquivos listados nas seções
  acima + `versao.txt` das três árvores (conferido com `diff -rq`).
