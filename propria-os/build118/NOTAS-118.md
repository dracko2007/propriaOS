# NOTAS-118 — UX parte 2: Progresso + portagem Fluent (manifesto v17)

Rodada autorizada pelo dono em 2026-12-03 ("Pode começar a rodada de UX
quando a v15 fechar"). Parte 1 (Janelas) = build117/v16. Esta é a parte 2:
SPEC-progresso.md + as peças Fluent do fork dele portadas para o motor
atual + seção de UX nas Configurações.

## Entregas

### Motor 9.8 — Fluent PORTADO para cima do 9.7 (nunca linha paralela)

- Fonte: `linguagem-propria/motor-c/propria.c` (backup do 9.7 em
  `propria-9.7.c.bak`). Diff em `build118/logs/motor-9.7-vs-9.8.diff`.
- Portado do `ui-dono/linguagem/motor-c/propria-ui-fluent.c`: widgets
  `cartao` (tipo 7) e `barra_progresso` (tipo 8) com cantos arredondados,
  builtins `cartao()`, `barra_progresso()`, `mudar_progresso()` e o
  **PNG com alfa** (o fork misturava o alfa com a cor de fundo do tema;
  o 9.7 descartava o alfa). Cor de preenchimento da barra fiel ao fork
  (#e95420).
- Suítes: linguagem **12/12**, ponte **4/4**, compilado **12/12** — no
  binário glibc do host E no binário musl (chroot Alpine), com o harness
  real. Os 3 builtins novos são **recusados pelo nome** no modo
  compilado, como os demais de GUI (provado um a um).
- Binário musl do pacote: sha256
  `ccdcc630d3f19d8822cda42a51274c5c0a5c21b63e2eeb9033b741683624e2be`.
- Smoke Xvfb com leitura de screenshot: cartão arredondado com rótulos
  por cima, barra 40%→75% via `mudar_progresso` em temporizador, PNG
  com alfa (faixa 50% escurecida pela mistura com o fundo; faixa
  transparente = fundo exato). Prova: `aceite/provas/host-smoke-fluent.png`.

**Numeração (decisão registrada):** o Fluent pegou o próximo número
livre, **9.8**. A rodada que o dono chamou de "ponte 9.8" (buscar/lseek
+ abrir privado 0600, pré-condição p/ migrar expandir/instalar p/ a
disco.propria) NÃO está neste motor — continua rodada separada e pegará
o próximo número livre (9.9). Nada dela entrou aqui.

### servicos 9.4.10 — o canal de progresso

- `instalar.py`: a fase de cópia publica `PROG:<pct>|copiando o sistema`
  no arquivo de status (thread monitora; denominador = bytes da origem
  medidos com a mesma função da cópia, numerador = du do destino menos
  a base pré-cópia; teto 99% — a fase seguinte anuncia a conclusão).
  `status()` ganhou lock. Diff: `logs/servicos-instalar.diff`.
- `ota/aplicar.py` (entra no componente; antes só existia na imagem):
  loga `aplicando componente N de M (NN%)` antes de cada componente e
  `[N de M - NN%]` ao concluir cada um. Diff: `logs/servicos-aplicar.diff`.
  ⚠️ Efeito só a partir do boot SEGUINTE ao que aplica o 9.4.10 (o
  01-atualizar.start roda antes do sombreamento de componentes) —
  declarado como parcial P-A abaixo.

### apps 9.3.10 — progresso visível + seção UX

- **atualizador.propria (a vitrine)**: o worker baixa em pedaços e
  publica `RUN:<fase>|<pct>` com **% real de bytes** (Content-Length ou
  tamanho do arquivo local); fases sem fração (assinatura, sha256,
  preparação) publicam -1 = indeterminado. Na tela: com Fluent ligado,
  **cartao + barra_progresso + %**; fase indeterminada = varredura
  animada SEM número (nunca % inventado); com os ajustes desligados,
  degrada p/ texto clássico. O formato do status que o app 9.3.8 já
  usava foi mantido (RUN:/OK_/ERR:), só ganhou o campo de progresso.
- **configuracoes.propria**: seção **Experiência (UX)** de verdade —
  botões Progresso / Animação / Visual Fluent gravando
  `progresso/animacao/fluent` no ux.conf; o Salvar agora PRESERVA as
  chaves alheias (mescla — antes reescrevia só as suas 4 e apagaria o
  `desempenho` da bandeja). **Overflow do rodapé corrigido**: a linha
  única que cortava em "…ficam apos rebo" (prova da build117) virou
  duas linhas curtas, inteiras na janela. Slots de rede 6→4 p/ caber.
- **central.propria**: apk roda em SEGUNDO PLANO (arquivo de status);
  durante a operação uma barra indeterminada varre (só animação, sem
  %); fechar a janela NÃO mata a operação (regra da SPEC); botões
  travados durante a operação.
- **instalador.propria**: a tela 5 lê o canal novo — `PROG:` vira barra
  + "FASE: … - NN%"; fases sem fração varrem indeterminadas; CONCLUIDO
  = 100%, ERRO = 0.

### Pacotes e manifesto v17

| componente | arquivo | sha256 |
|---|---|---|
| motor 9.8 | motor-9.8.tar.gz | `48247893872a69ec74b9e2afacdaf3110020f8db3c3e081cf1578fbc80522fc0` |
| apps 9.3.10 | apps-9.3.10.tar.gz | `66b450b9954031821161b46aa57bbd636e868e8c150f21983fbb8b964463b47f` |
| servicos 9.4.10 | servicos-9.4.10.tar.gz | `8417a7a0121bfc3c2dc4c32832ce900409b9a3455fd99b6053eb4b882bac93a2` |
| desktop 9.4.6 (=) | desktop-9.4.6.tar.gz | `7575fc8005939a4b44d0305efdd3f7fd4602882dd8c31c53ced6b8a0ecebce10` |
| shell 9.5.10 (=) | shell-9.5.10.tar.gz | `a4ef8ed63625255526394eba617bf876263f710a5f1594396228881815accf1b` |
| **manifesto v17** | manifesto.json | **`dab338d42035f85984da4b5b97ccad57b11b09e90742fe1ba260ff8146b489ea`** |

- v17: anterior = v16 (`c276312a…`); assinado Ed25519 e verificado com
  a chave pública. Publicado no repo LOCAL (build100/repo; backup da
  v16 em `build118/repo-v16-backup/`). Set staged em
  `github-ota/v17/` (5 tarballs + manifesto.json/.sig).
- ⚠️ **Para a conversa principal, no upload ao GitHub:** subir também o
  elo de caminhada **manifesto-16.json/.sig** (= build117/manifesto-v16),
  senão máquinas com shell 9.5.10 presas antes da v16 não cruzam p/ a v17.

## Aceite em guest (rig KVM do dono, 1366×768) — PASSOU

Provas (63 arquivos) em `build118/aceite/provas/`, todas LIDAS.
VM `a118` no rig (KVM, 4096 MB), ISO 9.1.3, discos A 24G + B 20G.

1. Instalação limpa no disco A (com o `modprobe ext4` manual — P1 da
   build117), reboot pelo disco.
2. OTA pela shell apontada p/ o repo do rig: assinatura verificada,
   5 componentes baixados (motor 9.6→9.8, apps→9.3.10, desktop→9.4.6,
   servicos→9.4.10, shell→9.5.10), reboot, aplicação no boot.
3. **Estado pós-OTA conferido no guest**: registro motor **9.8** /
   apps **9.3.10** / desktop **9.4.6** / servicos **9.4.10** / shell
   **9.5.10**; **boots-falhos = 0**; manifesto ancorado
   `17.json` sha256 = `dab338d4…` (idêntico ao publicado).
4. **Configurações**: seção Experiência (UX) visível com os 3 botões e
   status sim/sim/sim; rodapé em duas linhas INTEIRAS (overflow
   corrigido) — `provas118-30-config.png`.
5. **Atualizador Fluent em ação** (fixture local assinada com a chave
   real, servida do rig): cartão + barra em repouso; download de
   120 MB → 100% "Pronto! 1 componente(s) preparados"; download de
   800 MB capturado NO MEIO: **"Baixando apps 9.3.12 - 8%"** com barra
   e rótulo em 8% (`fluent-desktop.png`); conclusão em 100% com o
   componente [DISPONIVEL]. Pendentes das fixtures APAGADOS no guest
   e repo restaurado p/ o real antes de qualquer reboot (conferido
   por `ls` — provas118-39).
6. **Toggle da seção UX**: Visual Fluent → nao + Salvar → Atualizador
   reabre em modo CLÁSSICO (sem cartão/barra); Configurações reaberta
   lê "nao" do ux.conf (persistência); restaurado p/ sim + Salvar.
7. **Central de Apps**: barra presente em repouso; nano e git
   instalados de verdade (lista remonta com [instalado], "OK: …
   instalado.") — caminho FIM provado 2×.
8. **Instalador com progresso REAL**: do sistema já na v17, o
   instalador (apps 9.3.10) instalou no disco B (sda protegido como
   disco de boot). Tela 5: **21% → 55% → 80%** com a barra andando; o
   arquivo de status no mesmo instante dizia `PROG:80|copiando o
   sistema` — canal e tela em acordo exato. Instalação CONCLUÍDA.

**Entrega visual do dono:** `build118/aceite/provas/fluent-desktop.png`
— o Atualizador no guest com a v17, meio do download, cartão Fluent +
barra + % real na tela.

## Parciais honestos

- **P-A (aplicar.py)**: as linhas "componente N de M" só valem do boot
  seguinte ao da aplicação do servicos 9.4.10 (ordem dos.start). O
  código está no pacote e o diff revisado; a exibição no boot fica
  p/ a próxima rodada de OTA demonstrar.
- **P-B (Central)**: a VARREDURA da barra durante a operação não foi
  capturada em screenshot — nano e git levaram 2–3 s (CDN rápida via
  NAT), abaixo da cadência do screendump QMP; a barra em repouso, o
  mecanismo (tique de 300 ms) e o caminho FIM estão provados. (Mesma
  cadência: a rajada de 6 screendumps do download de 800 MB saiu com
  frames idênticos — o frame de 8% é genuíno, com relógio e conteúdo
  próprios, entre o "antes" e o "depois" diferentes.)
- **P-C (superfícies da SPEC fora desta fatia)**: backup.py e
  publicar.py (agendados/sem tela — a superfície deles é log/status) e
  exclusões no gerenciador de arquivos (o app não tem fluxo de apagar)
  ficam p/ a próxima fatia da SPEC-progresso. Encolhimento/e2fsck
  seguem indeterminados POR DESENHO (a SPEC abençoa); a cópia carrega
  o % real.
- **P-D**: a primeira instalação do aceite usou o instalador embutido
  na ISO 9.1.3 (com o contorno `modprobe ext4` da P1/build117). A
  próxima ISO deve embutir servicos ≥ 9.4.7 — e ≥ 9.4.10 p/ o canal
  de progresso já nascer nela.
- Cosméticos observados (sem correção nesta rodada): a 2ª linha do
  rodapé das Configurações encosta no topo dos botões Salvar/Fechar
  (legível; o corte horizontal da build117 acabou); a tela inicial do
  instalador ainda diz "Propria OS 9.1.2" (texto herdado do app);
  janelas de apps abertos sobrevivem ao "Salvar" das Configurações
  sobrepostas (a sessão não as fecha — comportamento herdado).

## Estado final

- Repo local servindo a v17; rig do dono servindo a v17 (porta 8077);
  VM de aceite desligada e discos de teste apagados; fixtures
  removidas do rig e do guest.
- **GitHub: NADA foi enviado** — o upload da v17 (+ elo manifesto-16)
  é da conversa principal, a partir de `github-ota/v17/`.
