# Diário da build128 (v26) — 2026-12-05 noite

## Tarefa zero (provas b127)
- `master-ts:/tmp/b127-*.png`: **não existem mais** — o /tmp do host foi limpo
  (o notebook reiniciou; uptime de minutos ao abrir a rodada). Nada a recolher.
  Em `build127/aceite/provas/` restam só os 2 PNGs da F6 já copiados na época.

## Ambiente
- Rig: VM `a122` = disco `discos/a122.qcow2` (vm.sh usa discos/<nome>.qcow2),
  2048 MB, KVM, pid 3788. Guest herdado da build127 (fixture 30 aplicada).
- Árvores base copiadas de build127 → build128 (comp-desktop/servicos/apps/shell/motor).

## Leitura de código (antes do guest)
- `popup_vigia.py` (desktop): grab síncrono do botão 1 na raiz; classifica com
  `_eh_da_sessao` (desce pelo PRIMEIRO filho até 5 níveis; sobe pelos pais até 5).
  Grava a marca /tmp/propria-fechar-popups (trava de 300 ms entre marcas).
- `desktop_sessao.propria` (2356 linhas, 9.4.16):
  - `vigia_popup_tick()`: consome a marca se idade ≤1 s (F10/build127) e chama
    `fechar_popups()` (menu + bandeja + janelas).
  - `ao_bandeja_abrir()`: rm da marca → `abrir_pop_status()` — que ANTES de criar
    a janela roda `rede.sh estado` + `rede.sh escanear` (varredura Wi-Fi, lenta)
    e `usb_montados()`. Janela só aparece depois.
  - `tique()`: energia pendente (spawn-por-tique da F2/build127) é o 1º ato.
  - `sessao-loop.sh`: relança o xinit para sempre; saída do X vai para
    /var/log/desktop.log (na RAIZ, não persiste coleta estruturada — F3).
- Hipótese de trabalho p/ F1: corrida entre a marca do vigia (gravada ao
  processar o MESMO clique que abre o painel, se a classificação falhar ou
  demorar) e a abertura lenta do painel (scan) — a marca fresca fecha o painel
  recém-aberto no tique seguinte ("pisca e fecha"). E/ou exceção no caminho do
  painel derrubando o processo do desktop (sessão reinicia). A instrumentar.

## Guest reancorado na v25.5 REAL (provado por hash)
- A cadeia do guest: reais até o manifesto 27 (=v25) + fixtures 28/29/30.
- Os tarballs das fixtures são BYTE-IDÊNTICOS aos publicados da v25.5:
  apps "9.3.24" = fe2d19ad = apps-9.3.23 real; servicos "9.4.26" = fcd505d7
  = servicos-9.4.25 real; desktop da fixture 30 = o próprio tarball do
  staging. E `versao_instalada` lê o versao.txt do componente (real:
  9.3.23/9.4.25) — por isso o verificar/atualizar disseram "nada de novo"
  para a fixture 31 (c6b6c893): o CONTEÚDO do guest já é a v25.5 publicada.
- Fixture 31 fica de reserva; a fixture da v26 (32) encadeia na 30
  (anterior = 8b3894b1bbf432855e9af155a811c0b133850f574821369b1727b331719e32a3).
- Login no guest: senha teste122; o clique no campo do greeter tem de ser
  no MEIO do campo (y=384 em 1280x800) — na borda (y=372) não foca.
  Framebuffer do guest = 1280x800 (cliques com 1280x800 por aqui).

## Semântica do motor (lida no fonte, motor-c/propria.c)
- `mostrar(X)`: mapeia X e TODAS as janelas criadas ainda não exibidas, e
  entra no gui_laco COMPARTILHADO, que só sai quando NENHUMA janela está
  mostrada — ou seja, mostrar() chamado de um callback NÃO retorna (a barra
  vive aberta); o código depois dele num callback é inalcançável na prática.
  Janela criada SEM mostrar() fica invisível até um mostrar() qualquer a
  mapear como efeito colateral.
- **ACHADO F2 (raiz, no código)**: `pedir_confirmacao()` (desktop
  9.4.14/15/16) cria a janela de confirmação, monta os botões e marca
  conf_aberto — mas NUNCA chama `mostrar(janela_conf)`. É a ÚNICA janela do
  arquivo sem mostrar(). Resultado: clicar Desligar/Reiniciar no menu
  Energia fecha o menu e NADA aparece (o dono: "quando consegue nao aparece
  confirmar no popup do centro da tela"); às vezes a janela pendente é
  mapeada por um mostrar() alheio e "aparece do nada". Correção: mostrar()
  ao fim de pedir_confirmacao, como todas as outras.

## CORREÇÃO + DIAGNÓSTICO COMPLETO DA F1/F2 (provado no guest, 2026-12-05 ~22:46 JST)
A leitura acima estava INCOMPLETA: `janela()` no motor, quando o laço já
roda, EXIBE a janela na hora (`if (gui_alguma_aberta()) gui_exibir(j);`) —
a janela de confirmação NASCE mapeada mesmo sem mostrar(). O aceite no
guest (desktop instrumentado com marcadores salvar() + vigia instrumentado
com log de cada clique) provou TRÊS defeitos encadeados:

- **D1 — o SOLTAR fecha o painel (o "pisca e fecha")**: o motor despacha o
  callback de `area_clique` no PRESSIONAR (clique_tipo 1), no ARRASTAR (2)
  e no SOLTAR (3) — contrato do gesto de seleção da v9.10. `ao_bandeja_abrir`
  NÃO filtra clique_tipo: o pressionar abre o painel (build + mostrar) e o
  SOLTAR do mesmo clique, despachado dentro do laço aninhado, reentra em
  ao_bandeja_abrir → pop_jan != 0 → fechar_bandeja(). No guest parece
  "nunca abre" (vive ~0 quadros); no hardware real é o "pisca e fecha" do
  dono. Marcadores no guest: clique→entrou→estado→scan→**fechou** no mesmo
  segundo. O menu Iniciar não sofre (é botao, tipo 2 = só pressionar).
  Mesmo defeito latente nos demais handlers de área do painel (som +/-
  dispararia 2×, linhas de Wi-Fi/modo idem).
- **D2 — corrida de enquadramento**: a janela nasce mapeada com a classe
  padrão propria-gui; `painel()` troca para propria-barra DEPOIS. Se o
  IceWM processa o MapRequest antes da troca de classe, enquadra a janela
  da sessão como app comum (o painel Energia apareceu COM barra de título
  do IceWM no guest). É corrida — às vezes ganha, às vezes perde.
- **D3 — o vigia erra o clique em janela enquadrada**: com o painel
  Energia enquadrado, o clique em "Desligar" caiu no FRAME do IceWM
  (sub=0x80010b) e a descida pelo PRIMEIRO filho não achou a classe da
  sessão → dentro=False → **o próprio clique gravou a marca** → o tique
  de 250 ms consumiu a marca fresca → fechar_popups() → fechar_conf()
  destruiu a confirmação recém-criada pelo pressionar. Reproduzido no
  guest, palavra por palavra do relato do dono: "a lista some, não
  aparece confirmar no popup do centro".
- D4: pedir_confirmacao também NÃO chama painel() — a janela de
  confirmação nunca tem a classe da sessão.
- As 4 mortes da sessão (hardware real): callbacks de evento NÃO têm
  setjmp no gui_despachar (só timers têm, gui_disparar_timer) — um erro
  em callback (ex.: widget de janela destruída na dança abre/fecha dos
  defeitos acima) longjmp p/ o tratador do main = processo do desktop
  MORRE → sessao-loop relança. A F3 (pacote da morte da sessão) captura
  exatamente essa evidência daqui em diante. Correção de motor
  (proteger o despacho de eventos como os timers) fica PROPOSTA p/ uma
  rodada de motor futura — fora desta (regra da tarefa).

Correções desta rodada (desktop 9.4.17 + vigia):
1. Filtro `clique_tipo() != 1 → retorne` em TODOS os handlers de área
   com semântica de clique do desktop (bandeja, relógio, menu, janelas,
   energia, handlers do painel de status).
2. Vigia: `_eh_da_sessao` passa a varrer a subárvore (todos os filhos,
   profundidade ≤3, limitado) em vez de só o primeiro filho — janela
   enquadrada da sessão classifica "dentro" em qualquer ordem de filhos.
3. pedir_confirmacao ganha painel() + mostrar() (padrão da casa).
4. Instrumentação de causas no log do dia: abertura/fecho de cada
   painel com a causa (alternar/clique-fora/escolha/outro-painel/
   botão-fechar) e consumo de marca com a IDADE dela no vigia_popup_tick.
5. Bandeja redesenhada (adendo do dono 22:21): grupo de ÍCONES na barra
   (Wi-Fi/som/bateria) em vez dos rótulos de texto; painel único estilo
   quick-settings (tile de bateria, sliders de volume/brilho por
   clique/arrasto na barra de progresso, tiles de rede/Bluetooth/
   desempenho/USB) com a identidade Luna do Propria.

## Implementação (2026-12-05 noite, continuação)

Correção de leitura: pedir_confirmacao JÁ chamava painel() — o D4 real é
só a falta do mostrar() (adicionado, com log de abertura). A causa do
"confirmar não aparece" é o D3 (marca do vigia) + o D1 na dança de
abre/fecha, não a classe da janela.

Desktop 9.4.17 (comp-desktop):
- Filtro clique_tipo()!=1 no topo de: ao_bandeja_abrir, ao_relogio_clique,
  ao_area_menu, ao_area_janela, ao_linha_energia, ao_bandeja_rede,
  ao_usb_ejetar, ao_modo. (D1 fechado no código.)
- pedir_confirmacao: mostrar(janela_conf) + registrar abrir-confirmacao.
- Causas no log do dia: global causa_fecho; fechar_menu/bandeja/janelas/
  energia/programas/confirmacao registram popups|fechar-*|<causa>;
  tique do vigia recebe a IDADE da marca (fresca fecha com causa
  clique-fora + log fechar-pela-marca; velha loga marca-velha-descartada);
  clique da bandeja logado ANTES de abrir; abrir-energia e
  abrir-bandeja registrados.
- Bandeja nova: barra com grupo de ícones (wifi.png/som.png/bateria.png
  novos, PIL, glifo claro c/ contorno ardósia) + UMA area_clique do grupo;
  atualizar_bandeja enxuta (só dados — mudar_texto nos rot_bandeja_*
  mortos derrubaria a sessão); painel quick-settings: tile de bateria,
  sliders de volume/brilho (barra_progresso + area: pressionar/arrastar
  ajustam, soltar ignorado), tiles Rede/Bluetooth(display)/Desempenho
  (clica e cicla)/USB (abre o painel de ejeção), lista Wi-Fi e linhas
  USB como eram. som/brilho_atualizar_rotulos sincronizam os sliders.
- F3: etc/propria/sessao-crash.sh (novo) + gancho no laço do desktop do
  xinitrc (marca bytes do desktop.log + início; saída sem marca de fim
  de sessão chama o script: delta do log, pula 143-sem-Erro (pkill das
  Configurações), pacote <ts>-sessao-grafica com info/saida, logs.py +
  evento.py, marca /tmp/propria-crash após 4 s).
- F5: bloco no xinitrc antes do login grava dados/.sistema/entrada.log
  (N:/H: de /proc/bus/input/devices + rabo do Xorg.0.log.old; apara
  >256 KB p/ 128 KB).
- popup_vigia.py: _eh_da_sessao com varredura limitada da subárvore
  (<=24 janelas, novo helper _filhos) em vez da descida pelo 1º filho
  (D3 fechado no código).

Serviços 9.4.26 (comp-servicos): ia.py F4 —
- _resposta_e_nao_sei(): admissão nas primeiras 220 chars (dobrada)
  -> perguntar devolve fontes [] na síntese fundamentada (o app não
  imprime "Fontes:"); caminho bom continua citando.
- Portão: trecho_relevante ganha idf_max (recuperar_com_notas devolve
  4-tupla): 2+ casados exige nota>=0.10 E idf_max>=2.5 (IDF_ESPECIFICO);
  termo único inalterado. Calibrar no guest com o índice real.

Empacotamento (empacotar-v26.py):
- v26 staging pronto: manifesto sha256 46d9ac982294d10c6b379a81555816e1408ea9268abf31e26cf1b9c4edd46df1,
  anterior a387649e (v25.5 final), walk link manifesto-25.5 byte-exato;
  desktop-9.4.17.tar.gz 99dab730... (63.130 B), servicos-9.4.26.tar.gz
  c199e177... (372.272.679 B); motor/shell/apps byte-exatos da v25.5.
- fixture 32: sha256 939aeb570d7d05d158460033a84159446a0e038aaa1a46572879cbf07def9c78,
  anterior = fixture 30 (8b3894b1), walk link manifesto-30 da
  fixture-repo30; servicos com rótulo-fixture 9.4.27.

## Correção de cadeia no guest (2026-12-05 23:1x)

O guest tinha a fixture 31 ANCORADA (sha c6b6c893...) — não a 30,
como o resumo da sessão dizia. A fixture 32 (anterior=30) foi
recusada pelo atualizador com o erro honesto de histórico. Gerada
a fixture 33: anterior = fixture 31 (c6b6c893...), walk link
manifesto-31 da fixture-repo31, mesmos componentes da 32
(desktop 9.4.17 real; servicos rótulo-fixture 9.4.27).
Fixture 33 sha256: be881b354d76e63198432f828ebaa997aa6ca23f59a77b5f53ea04e3f69e1a2c.
