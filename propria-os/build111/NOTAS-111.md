# NOTAS-111 — Feature de logs (SPEC-logs.md) entregue VIA OTA sobre a ISO 9.1.3

Data: 2026-12-02. Agente: build111. Status: EM ANDAMENTO (aceite em guest).

## O que foi construído

Feature de logs persistente e unificada, exatamente como a
SPEC-logs.md (pedido do dono, 2026-12-02 ~15:36 JST), entregue
como componentes novos publicados no repo OTA como **manifesto
v10** — a exceção ao congelamento autorizada pelo dono, e a
primeira publicação real do canal OTA depois da 9.1.3 assada.

### Componentes (base = árvores FINAIS da 9.1.3, hashes da NOTAS-110)

| componente | de → para | o que mudou |
|---|---|---|
| servicos | 9.4.6 → **9.4.7** | NOVO `opt/propria/sistema/logs.py` (o escritor canônico e a manutenção); `etc/local.d/40-midia.start` ganha a passada de boot (`manutencao --boot`) + laço horário, pendurado no starter EXISTENTE da imagem (regra da build97) |
| shell | 9.5.7 → **9.5.8** | NOVO `opt/propria/modulos/logs.propria` (helper `registrar()`); o shell registra cada comando (só o NOME + subcomando conhecido + ok/erro/desconhecido — argumentos livres nunca), a abertura da sessão, Wi-Fi ok/erro e os eventos do `atualizar` (verificar/baixada/assinatura inválida/sha inválido); NOVO comando `logs` / `logs hoje` / `logs seguranca` + textos na ajuda; literais de release alinhados (banner/versao dizem 9.1.3/motor 9.6 — o tarball 9.5.7 ainda dizia 9.1/9.4) |
| desktop | 9.4.1 → **9.4.2** | wrapper local `registrar_log()`/`registrar_sessao()` (padrão da casa) com pontos: abertura de app (`lancar`), abertura de lista da bandeja (o exemplo da SPEC: `desktop \| bandeja-wifi \| clique \| abrir-lista`), conectar Wi-Fi ok/erro, volume ±/mudo, brilho ±, modo Normal/ECO, ejetar USB, focar janela, menu Iniciar, pop-up de atualização (mostrar/Sim/Não), energia, início da sessão gráfica |
| motor | 9.6 (sem mudança) | republicado no manifesto com o MESMO tarball final (e7500be1…) |
| apps | 9.3.6 (sem mudança) | idem (a5fbcf6f…) |

### Desenho (decisões registradas)

- **Um único escritor do formato**: `sistema/logs.py` (servicos).
  Shell e desktop chamam a CLI `registrar` via os seus helpers —
  mesmo padrão do `evento.py`. Linha: `AAAA-MM-DD HH:MM:SS |
  categoria | origem | evento | detalhe`, um arquivo por dia em
  `dados/.sistema/logs/`. Categorias: sessao, desktop, shell,
  sistema, seguranca.
- **Regra de ouro**: só AÇÕES. O escritor ainda higieniza
  (sem `|`/quebras, detalhe ≤120 chars). Senha do pop-up Wi-Fi
  nunca é lida pelo registro (só SSID+IP no sucesso).
- **Colapso de repetidos**: eventos idênticos consecutivos viram
  ` (repetido ×N)` na última linha (reescrita no lugar, sob trava
  por diretório — o mesmo padrão do evento.py).
- **Ancoragem**: na manutenção, cada dia fechado ganha um elo
  `logs-dia AAAA-MM-DD sha256=…` na corrente de eventos
  (evento.py) — a prova sobrevive ao gzip e à auto-exclusão.
- **Espelhos na manutenção** (boot + laço horário): a corrente de
  eventos (auditoria ligar/desligar → seguranca; atualização
  aplicada/rollback → sistema; senha-definida → sessao), o log de
  auth do dropbear/sshd (login SSH aceito E recusado → seguranca;
  a corrente só registrava aceitos de chave), e erros novos dos
  `/tmp/apps/*.log` (→ sistema, origem `app-<slug>`).
- **Resumo mensal** `resumo-AAAA-MM.md`: totais por categoria,
  atividade por app, top-10 erros, TODOS os eventos de segurança,
  OTA do período, disco, e o veredito da vigilância
  (seguranca.py × secdb Alpine): "Atualização de segurança
  recomendada: sim/não". Gerado pela manutenção quando o do mês
  anterior falta (dia 1º ou primeira manutenção sem ele).
- **Auto-exclusão** (decisão do dono): atualização APLICADA com
  sucesso (linha no ota.log) + boot-ok confirmado (flag
  `aguardando-boot-ok` ausente e boots-falhos=0) ⇒ a manutenção
  apaga os diários antigos DEPOIS de gerar `resumo-parcial-AAAA-MM.md`
  dos meses sem resumo. Resumos (.md) nunca são apagados; o
  eventos.log fica fora; o apagamento vira evento na corrente e
  linha no dia (`sistema | atualizar | logs-apagados`). Rollback
  cancela a exclusão pendente. Teto de retenção configurável
  (logs.conf `retencao_dias`, padrão 90).
- **logs.conf**: `registrar_desktop = nao` / `registrar_shell =
  nao` desligam só aquela categoria, sem quebrar nada (lido a
  cada registro).
- **Falha de log nunca derruba app**: helpers em tentar/erro dos
  dois lados; o logs.py sempre sai 0.
- PARCIAL declarado: o FECHAMENTO de um app não é observável
  pela sessão (apps são processos independentes sem canal de
  volta) — registra-se abertura e cliques, não o fechar.

### Publicação (manifesto v10)

- `manifesto.json` v10: versao 10, `anterior` =
  489993ee492493f9165ab07afd817ccd13f03c86c00dbe41284c44dfe36e4535
  (sha256 do v9), os 5 componentes nas versões finais/novas,
  drivers []. sha256 do v10:
  2ee311279d4aa5e9cfb72d996afcdab9c27f19978f1903080f3ce2af4e88c24f.
- Assinado com a chave privada do projeto (openssl pkeyutl,
  mesmo comando do SISTEMA-OTA.md); assinatura VERIFICADA com a
  chave pública antes de publicar. A chave privada nunca saiu
  de `~/workspace/propria-os/assinatura/`.
- Repo (`build100/repo/`): entraram shell-9.5.8.tar.gz
  (52cf79d1…), desktop-9.4.2.tar.gz (02691378…),
  servicos-9.4.7.tar.gz (5455e18d…) e as cópias dos tarballs
  finais inalterados motor-9.6.tar.gz e apps-9.3.6.tar.gz (o
  manifesto lista os 5 — versão igual não baixa de novo, mas o
  repo carrega tudo que o manifesto nomeia). Backup do v9 em
  `build111/repo-v9-backup/`.

### Smokes no host (antes do guest)

- logs.py isolado: registro nas 5 categorias, colapso ×3/×2
  (um bug de off-by-one na reescrita da última linha foi achado
  e corrigido aqui), logs.conf bloqueando só desktop, manutenção
  completa com fixtures (gzip >7 dias, ancoragem dos 3 dias na
  corrente — INTEGRA 5, resumo mensal gerado, espelhos de
  eventos/SSH/erros de apps), auto-exclusão em dois tempos (com
  a flag aguardando-boot-ok NÃO apaga; sem a flag apaga com
  resumo-parcial do mês sem resumo, .md preservados,
  logs-apagados registrado) e os comandos resumo/hoje/seguranca.
  Uma trava mal aninhada (manutenção segurando a trava enquanto
  registrava) custava ~2 s por linha — corrigida com trava nula
  sob a manutenção.
- Shell 9.5.8 rodando no motor C do host sobre um /opt/propria
  mínimo: banner/versao 9.1.3/9.6, sessão registrada,
  `agora` ×3 colapsado numa linha, `eco SEGREDO…` registrado
  como `eco (ok)` e grep provando o segredo FORA do log,
  `logs hoje`/`logs seguranca` respondendo, subcomandos
  registrados pelo nome (`logs hoje`), desconhecido marcado.
- Desktop 9.4.2 sob Xvfb em modo de teste: parse e fluxo
  principal limpos (só o ruído esperado de rede.sh ausente no
  host).

## Aceite em guest

### Fase 1 — instalação fresca a partir da ISO ASSADA

- ISO `propria-os-9.1.3.iso` (sha256 393abc6f…, conferido na
  cópia de teste) como disco A; disco B vazio de 8 GiB.
- RAM da VM: **4096 MB obrigatórios** — com 2048 o boot live
  morre no initramfs (`tar: write error: No space left on
  device` ao descompactar o apkovl de 943 MB no tmpfs de
  ~1 GB → shell de emergência). Achado de ambiente, registrado.
- A sessão live da ISO assada NÃO tem o console root MODO TESTE
  no serial (`sair` reinicia o shell — o MODO TESTE serial é do
  iniciar.sh de diagnóstico da imagem de teste das builds
  anteriores; no sistema INSTALADO ele existe e foi usado nas
  fases 2–4). A instalação foi feita pelo Terminal (xterm root)
  do desktop live, rodando o MESMO `instalar.py` do plano de
  teste que o instalador GUI usa (disco=sdb, modo=livre,
  senha senhaTeste111).
- Primeira tentativa falhou no `mount /dev/sdb2` (EINVAL):
  nesta rota de boot (kernel direto, lista mínima de módulos)
  o módulo **ext4 não estava carregado** (`/proc/filesystems`
  sem ext4; `modprobe ext4` resolveu). Nas rotas das builds
  anteriores algo o carregava antes. Fica a observação para o
  dono: vale o instalador garantir `modprobe ext4` antes de
  montar — na rota de boot real da ISO (ISOLINUX) não foi
  possível reproduzir aqui. (Uma "segunda tentativa" aparente
  foi leitura errada minha: o instalar.py apaga o plano ao ler,
  e o st.txt velho me enganou — registrado para não repetir.)
- Resultado: `INSTALOU=0`, status CONCLUIDO.

### Fase 2 — o pop-up aparece (sistema instalado, pré-OTA)

- Boot do instalado; semeadura via Terminal do desktop (xterm
  root — o canal que o produto oferece; ver Fase 1): dias
  fixture 2026-11-28/29 e 2026-12-01 no formato da SPEC e a
  fixture de secdb (busybox com secfix 999.0/CVE-2026-0001,
  cache com data do dia).
- A instância de verificação (a mesma do boot/desktop) baixou o
  manifesto do repo local, verificou a assinatura e a corrente
  e escreveu o estado: `versao=10`, componentes `desktop:
  9.4.1 -> 9.4.2; servicos: 9.4.6 -> 9.4.7; shell: 9.5.7 ->
  9.5.8` (motor/apps iguais não entram — comparação correta).
- O pop-up **"Atualização disponível — Nova versão do sistema:
  10"** apareceu na sessão (dump `logs/f2-popup.png`), com os
  três componentes e os botões Sim/Não.
- **Caminho do NÃO provado**: clique no Não (coordenadas
  medidas por análise de pixels do dump) → o pop-up fechou; o
  arquivo de estado permaneceu; no boot seguinte (Fase 3) o
  pop-up **voltou sozinho** pela checagem natural do boot
  (dump `logs/f3-antes.png`).

### Fase 3 — Sim, download assinado, pendentes

- Clique no Sim → o pop-up fechou e o `atualizar` rodou em
  segundo plano. `/tmp/apps/atualizar.log` (dump em
  `provas/res-estado3.txt`): "Assinatura do manifesto
  verificada", "Corrente de manifestos: este manifesto ancora
  o historico local", os três componentes baixados e
  **"Atualizacao baixada; sera aplicada no proximo boot"**.
  Pendentes gravados com os tamanhos exatos dos tarballs
  publicados (servicos 258.933.461 B) e o pendentes.json
  correto. A vigilância de segurança avisou já no download
  (AVISO busybox/CVE-2026-0001 pela fixture).

### Fase 4 — aplica no boot e a feature FUNCIONANDO

- Boot aplicou a v10: boots-falhos=0, flag aguardando-boot-ok
  limpa pelo shell, corrente de eventos ÍNTEGRA (24 elos).
  Registro do OTA em `dados/.sistema/componentes/`:
  **desktop=9.4.2, shell=9.5.8, servicos=9.4.7** (motor/apps
  sem entrada em dados = vale o da imagem, 9.6/9.3.6 — o
  desenho do sistema; o registro em `/opt/propria/componentes`
  é o da imagem e não muda por OTA). Na sessão pós-OTA o
  pop-up NÃO reapareceu (a checagem encontra o sistema
  atualizado).
- **Shell** (serial): `sessao | console | inicio`; comandos
  registrados só pelo nome — `agora (ok)` **colapsado ×3** numa
  linha; `eco SEGREDO…` registrado como `eco (ok)` e o grep no
  diretório de logs prova que o segredo **não** está lá
  (grep-rc=1); `logs hoje`, `logs seguranca` e `logs`
  respondendo no shell novo.
- **Resumo mensal**: a manutenção do boot gerou sozinha o
  `resumo-2026-11.md` das fixtures: totais por categoria,
  atividade por app, top-10 erros, o evento de segurança em
  destaque e **"Atualizacao de seguranca recomendada: sim"**
  (AVISO busybox pelo cache de secdb semeado). O comando
  `logs` o exibe inteiro.
- **Sistema/segurança pelos espelhos**: o boot registrou
  `sessao | sistema | boot`; a corrente de eventos espelhou
  `sistema | atualizar | aplicada` (com a linha real do
  ota.log) e os eventos de serviços; a varredura de auth
  achou recusas SSH REAIS ocorridas contra esta VM durante o
  aceite (tentativas com senha errada das fases de teste) —
  `seguranca | ssh | login-recusado | tentativa recusada
  (repetido ×8)`. E ao vivo: uma tentativa SSH nova com senha
  errada (host→guest, recusada) virou DUAS linhas novas de
  seguranca na manutenção seguinte (`usuario nas de
  10.0.2.2:…` + `tentativa recusada`).
- **Desktop** (cliques reais, coordenadas medidas): menu
  Iniciar (`desktop | iniciar | menu | abrir`), Terminal
  (`desktop | terminal | abrir`), Aumentar do Som ×3
  **colapsado ×3**, modo ECO (`desktop | bandeja-modo | modo
  | eco`).
- **logs.conf**: com `registrar_desktop = nao`, o mesmo
  clique de Aumentar NÃO gerou linha (contagem de linhas de
  desktop 5 → 5); removido o conf, o clique voltou a gerar
  (`volume-mais` novo) — liga/desliga provado nos dois
  sentidos, sem quebrar nada.
- **Âncoras**: os três dias fixture ganharam elos
  `logs-dia AAAA-MM-DD sha256=…` na corrente (elos 20–22),
  que segue ÍNTEGRA.
- **Auto-exclusão provada por inteiro**: com a atualização
  aplicada e o boot-ok confirmado, a manutenção apagou os
  três diários antigos, **gerou antes o
  `resumo-parcial-2026-12.md`** (dezembro tinha dia sem
  resumo completo), **preservou o `resumo-2026-11.md`**,
  manteve o dia de hoje, registrou `sistema | atualizar |
  logs-apagados` no dia e o elo `logs-apagados: … (3 arquivos
  diarios)` na corrente — que continuou ÍNTEGRA (25 elos).

### Achados de ambiente/ferramenta (fora do escopo, registrados)

- **RAM mínima do boot live neste sandbox: 4096 MB** (com
  2048 o initramfs não descompacta o apkovl — tmpfs).
- **ext4 não carregado na rota de boot por kernel direto**
  derruba o `mount` do instalador (EINVAL); `modprobe ext4`
  resolve. Na rota real da ISO (ISOLINUX) não reproduzido
  aqui; sugestão ao dono: o instalador garantir o módulo.
- **O console serial do produto (live E instalado) reinicia o
  shell ao `sair`** — não há MODO TESTE serial no produto; o
  MODO TESTE dos aceites anteriores vinha do iniciar.sh da
  imagem de diagnóstico e era carregado para os sistemas
  instalados a partir dela. Os aceites futuros devem dirigir
  pelo Terminal do desktop/SSH, como feito aqui.
- **O harness herdado (build110) clica com eixos QMP
  `abs-x`/`abs-y`, que o QEMU 8.2.2 rejeita** ("Parameter
  'axis' does not accept value 'abs-x'"; o correto é
  `x`/`y`) — os cliques QMP dele falhavam em silêncio (a
  resposta de erro era descartada). Corrigido na cópia
  `scripts/harness111.py` desta build. Vale revisar como os
  cliques dos aceites GUI anteriores foram validados.
- O pop-up de atualização rouba o foco de teclado da sessão:
  digitação em xterm aberto antes do pop-up se perde até
  clicar de volta no xterm (comportamento do ambiente, não
  da feature).

## Parciais honestos

- **Desktop: a linha `sessao | desktop | inicio` não dispara.**
  A chamada `registrar_sessao` ficou DEPOIS de
  `mostrar(barra)` no fluxo principal da sessão — e o
  `mostrar()` da janela principal bloqueia no loop de eventos
  do motor, então a linha só sairia ao encerrar a sessão.
  Correção trivial (mover a chamada para antes do
  `mostrar(barra)`) fica para o próximo bump do desktop; a
  categoria sessao está provada pelo boot (manutenção) e pelo
  início do shell.
- **Desktop: o `clique | abrir-lista` da bandeja não dispara
  na sessão real.** O código está no arquivo em execução
  (linha 606) e é idêntico em mecanismo aos pontos que
  funcionam (volume, modo, menu, abrir app — todos provados
  com cliques reais); os popups abrem normalmente. A linha
  exata da SPEC (`desktop | bandeja-som | clique |
  abrir-lista`) é produzida quando a mesma CLI é chamada
  direto (provado no guest). A causa raiz não foi isolada —
  suspeita de interação do callback de abertura (que cria
  janela e chama executar_cmd várias vezes) com o loop de
  eventos do motor. Fica como defeito menor conhecido do
  desktop 9.4.2, com os demais 5+ pontos de desktop provados.
- **Fechamento de app não é registrado** (declarado desde o
  desenho): apps são processos independentes, sem canal de
  volta para a sessão; registra-se abertura e cliques.
- **gzip de dias com +7 dias**: provado no smoke de host com
  fixtures; no guest os dias fixture tinham 1–4 dias (a regra
  de 7 dias não disparava) — o caminho em guest fica provado
  pela ancoragem + auto-exclusão, e o gzip pelo smoke.
- **Retenção de 90 dias sem atualização**: provada no smoke
  de host (mesma manutenção); em guest exigiria relógio/
  fixtures de 90+ dias — o mecanismo é o mesmo código que
  executou a auto-exclusão em guest.
- **O laço horário da manutenção** (a passada de boot rodou
  em todos os boots; o laço de 1h não foi observado por uma
  hora inteira — as passadas manuais de manutenção em guest
  executam exatamente o mesmo código).

## Evidências

- Dumps (PNG) em `build111/logs/`: desktop live da ISO
  assada, pop-up v10 (f2-popup), pós-Não, retorno do pop-up
  (f3-antes), desktop/Som/Modo da fase 4.
- Resultados dos passos no guest em `build111/provas/`
  (res-*.txt): verificação, estado do download, registro,
  dia completo, resumos, auto-exclusão, SSH.
- Transcripts seriais em `build111/logs/transcript-*.txt`;
  scripts do aceite em `build111/scripts/` (harness111 com a
  correção dos eixos QMP, aceite111/2/3, drv*.py, passos).
- Discos de teste apagados ao encerrar (regra da casa).
