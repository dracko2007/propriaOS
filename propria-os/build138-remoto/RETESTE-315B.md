# RETESTE pré-publicação da v31.5 — build138-remoto, rodada B (2026-12-07 noite)

Repetição do RETESTE-315 após a correção de modo do `app-vigia.sh`
(750 → **755** na staging e na tabela do `montar-staging.py`; conteúdo
inalterado, sha256 `c5ad9d3c7c3f836fa0389866b801124b5eb4045b42da35dd1f9679c17ea58b1f`).
**Nada foi empacotado nem publicado: só o reteste.**

Procedimento (o mesmo do reteste original): guest a132 (v31) no rig
KVM, bancada S0 declarada e permanente (usuário `remoto` uid 1003,
dirs 711, ld-musl path + cópia de /usr/lib em dados). Instalação da
staging por qemu-nbd com a VM desligada (`instalar-off-b.sh`, cópia
do `instalar-off.sh` original com o app-vigia a 755): os 9 arquivos
nos DOIS lugares (árvore do componente em dados/.sistema/componentes/
e caminho vivo na raiz), com os modos finais da tabela atual do
montar-staging.py, e a quebra proposital de modos no vivo para a
regressão do servidor.sh. Boot pelo `vm132.sh`; hostfwd 3389
adicionado via HMP (`hostfwd_add net0 tcp::3389-:3389`, conferido no
`info usernet`); sessão RDP real via xfreerdp3 do host (Xvfb :99,
usuário `remoto`); comandos no guest via SSH como `remoto`
(porta 2223) e, para a trilha do vigia root, leitura do
`energia.log`. Guest desligado ao final pelo fluxo normal (ver
"Estado ao fim"). Evidências em `reteste-315b/` ao lado deste arquivo
e em `~/propria-aceite/b315b/` + `~/propria-aceite/incoming-315b/`
no host.

## PASSOU — item que falhou no RETESTE-315: app-vigia.sh na sessão remota

- Instalação offline: `app-vigia.sh` gravado a **755** nos dois
  lugares, sha256 `c5ad9d3c…58b1f` nos dois (log
  `reteste-315b/instalar-off-b.log`). No guest pós-boot, o vivo
  confere: 755, mesmo sha256 (`reteste-315b/check1.log`).
- A parede dos logs estava presente NATURALMENTE neste boot:
  `/tmp/apps/calculadora.log` root 644, 0 bytes, de 2026-12-06
  (sessão local de root anterior) — nenhuma fabricação necessária.
- Como `remoto`, na sessão RDP (DISPLAY=:10), chamada direta
  equivalente à função `lancar` do desktop_sessao.propria:
  `nohup /opt/propria/sistema/app-vigia.sh "Calculadora" calculadora ./propria-c apps/calculadora.propria`
  (de `/opt/propria`, com wrapper que grava o RC do vigia).
  Resultado (`reteste-315b/lanca.log`):
  - **sem Permission denied** (saída do vigia vazia; no reteste
    original era RC=126 antes de qualquer app);
  - vigia rodando como `remoto` (pid 4498) e o app atrás dele
    (`./propria-c apps/calculadora.propria`, pid 4505);
  - **a janela da Calculadora abriu na sessão RDP** — screenshot
    `reteste-315b/rdp-calculadora.png` (janela "Calculadora" visível
    e na barra de tarefas do IceWM);
  - o vigia caiu para o **log por-uid**: criou
    `/tmp/apps/calculadora-1003.log` (dono `remoto`), com o log
    padrão root 644 intocado — exatamente o comportamento da
    correção de conteúdo, agora alcançável pelo modo 755.
- Fechada a janela da Calculadora (WM_DELETE via xdotool), o vigia
  encerrou limpo: **RC=0** gravado pelo wrapper, nenhum processo
  restante (`reteste-315b/fecha.log`).

## PASSOU — regressões do RETESTE-315

### (a) servidor.sh (reparo de boot) + energia-vigia.sh rodando
- Quebrados de propósito na instalação offline, só no vivo:
  /opt 700, /opt/propria 700, barra_strut.py 750, popup_vigia.py 660.
- Após o boot: **/opt 755, /opt/propria 755, ajudantes 644**
  (`reteste-315b/check1.log`).
- Vigia de energia (root): a trilha registra
  `2026-12-07 14:50:57 vigia | vigia de energia iniciado (pid 3121)`
  neste boot (`reteste-315b/check3.log`). Prova funcional de que
  segue no laço: um pedido inválido criado como `remoto`
  (`acao=teste-invalido`) foi **consumido em menos de 5 s** e a
  trilha registrou às 14:53:43
  `pedido de 'remoto' DESCARTADO: acao invalida 'teste-invalido'`
  (`reteste-315b/pedido.log`). (O `ps` de usuário comum não enxerga
  processos root neste guest — hidepid — por isso a prova é pela
  trilha + consumo do pedido, como no rig-depois a prova foi pela
  coleta root.)

### (b) Sessão RDP: ajudantes como `remoto` + workarea
- Sessão RDP real aberta (screenshot `reteste-315b/rdp1.png`);
  Xvnc :10 como `remoto`.
- `barra_strut.py` (pid 3900) e `popup_vigia.py` (pid 3901)
  **rodando como o usuário `remoto`**, lançados pela
  sessao-remota.sh — no rig-depois nasciam mortos a 750/660
  (`reteste-315b/sessao.log`).
- `_NET_WORKAREA` do desktop atual = **1280x760**
  (`reteste-315b/workarea.log`; a faixa de 40 px do strut).

### (c) Modos finais de pacote dos 9 arquivos
- Conferidos arquivo a arquivo na instalação offline, nos dois
  lugares, **iguais à tabela atual do montar-staging.py**:
  desktop_sessao.propria 640, popup_vigia.py 644, barra_strut.py
  644, energia.sh 755, **app-vigia.sh 755**, energia-vigia.sh 750,
  sessao-remota.sh 750, servidor.sh 750, 40-midia.start 750
  (`reteste-315b/instalar-off-b.log`).
- Nota (não é desvio deste item, que é o da instalação offline como
  no reteste original): pós-boot, o aplicador de componentes do
  próprio sistema normaliza alguns modos do vivo (desktop 644,
  energia-vigia 754, sessao-remota 755, servidor.sh 754 —
  `reteste-315b/modos.log`), os mesmos valores observados no vivo
  no rig-depois; os modos de pacote/dados são os da tabela.

## Estado ao fim
- Guest **desligado pelo fluxo normal**: login local do `nas` →
  Iniciar → "Desligar o computador" → Desligar → Confirmar
  (screenshot `reteste-315b/confirmacao-desligar.png`); o rig
  confirmou "nenhuma VM rodando". Desvio menor de procedimento a
  registrar: os cliques via QMP no botão [Desligar] do greeter não
  dispararam nesta sessão (a entrada por QMP funcionava — foco e
  digitação no campo de senha provados), então o desligamento foi
  pelo fluxo normal da sessão local já logada, nunca por QMP quit
  nem kill do QEMU.
- O guest ficou com a staging corrigida instalada e a bancada S0,
  como estava. **Nenhum pacote, manifesto ou publicação foi feito
  nesta rodada.**
