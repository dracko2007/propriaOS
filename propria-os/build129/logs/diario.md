# Build129 — diário

## 2026-12-06 — passo zero
- Pacote recopiado de `master-ts:/home/shiokawa/propriaOS-xp-luna` via tar/SSH para `~/workspace/propria-os/tema-luna-dono/propriaOS-xp-luna`.
- Comparação contra a cópia local de 2026-12-06 00:22: nenhum arquivo funcional mudou; a única diferença foi `linguagem-propria/__pycache__/propria.cpython-313.pyc`, ruído gerado localmente no PC do dono e removido da cópia de trabalho.
- Portanto o porte usa exatamente a versão já analisada pela conversa principal (motor com rotulo_cor/botao_cor, gradiente, caixa_arredondada e hover; dois temas IceWM; Bliss; três apps; ícones XP/tray).

## Motor 9.14 — porte e provas (chroot build112)
- Porte aplicado em `linguagem-propria/motor-c/propria.c` a partir do 9.13: rotulo_cor/botao_cor, caixa (tipo 9), gradiente (tipo 10), caixa_arredondada (tipo 11), hover/pressionado em botao_cor e em area_clique com cor_hover opcional (8º argumento). Tipos 7/8 (cartao/barra) intactos; colar/selecionar_lista/arrasto intactos.
- Conflito resolvido: o 9.13 já tinha `gui_pixel_rgb` (seção de imagens) — removida a duplicata do porte e mantida declaração antecipada; clamps aplicados nos pontos de chamada.
- Compilado no chroot Alpine (build112), gcc -Wall limpo. `--versao` = "Propria 9.14". Binário musl sha256 `b5255202c0c3c9054db0bb3c36764305f0a9c92f6e018eaf8a54146ffb8a1cd1`.
- Suítes no binário musl final: linguagem **12/12**, ponte **4/4**, compilado **12/12**. Recusa por nome no modo compilado provada (`rotulo_cor` nomeado no erro).
- Teste novo `testes/gui-v9/luna_gui.propria` + `testar-gui8.sh` criados; o chroot não tem Xvfb — a execução X (gui7/gui8) fica para o guest do rig, declarada no aceite.
- compilador.py: novos builtins na lista RECUSADOS. GUI.md documentada.

## Arquivos portados (comp-desktop)
- Temas IceWM `PropriaXP` e `XP-Luna` copiados para `etc/icewm/themes/` (ao lado do PropriaUX atual).
- Ícones do pacote em `opt/propria/icones/luna/` (conjunto XP + iniciar_xp + tray_* + usuario_xp); `calc.png`, `notepad.png`, `energia.png` também na raiz de icones (ícones dos apps novos nos dois modos).
- `opt/propria/recursos/wallpapers/bliss.png` como papel de parede oferecido no modo Luna.

## Porte desktop/apps (árvores build129)
- comp-desktop 9.4.21: temas IceWM PropriaXP + XP-Luna; ícones luna/; bliss.png; `etc/propria/interface-aplicar.sh` (sincroniza tema IceWM + wallpaper na subida da sessão, idempotente); xinitrc acerta tema/wallpaper no boot frio pela chave `interface` do ux.conf. desktop_sessao: modo_luna (paleta do pacote, Iniciar com imagem iniciar_xp, cabeçalho do menu com foto do usuário, rótulos XP via nome_exibicao sem tocar nos nomes canônicos, ícones XP via icone_exibicao, "Todos os programas", slots de janela na barra mantidos pelo tique sem remontagem, bandeja com tray_wifi/tray_som no Luna). Modo UX = 9.4.20 intacta. Paletas xp-oliva/prata/clássico que faltavam no desktop foram acrescentadas (mesmos valores das Configurações).
- comp-apps 9.3.24: Configurações ganha a escolha **Interface: Propria UX / XP Luna** na Aparência (persistida `interface=` no ux.conf; Luna acopla o tema "luna" #3a6ea5/#245edb/#ffffff; voltar ao UX restaura). Apps novos: calculadora.propria e bloco_de_notas.propria (portes do pacote; bloco com tentar/erro na abertura), desligar.propria REFEITO (confirmação + energia.sh nas 4 ações, nunca poweroff cru). usuarios_terminal: Calculadora e Bloco de Notas entram no checklist (Desligar fica fora de propósito — energia de usuário restrito segue no painel Energia do desktop).
- pcmanfm.conf do pacote NÃO entra como arquivo: as chaves dele (wallpaper Bliss, wallpaper_mode, desktop_bg) são aplicadas pelo xinitrc/interface-aplicar.sh sobre o modelo atual — sem tocar no loaders.cache/Templates da correção da build127 (que mora nos servicos).

## Empacotamento v27 (staging, NÃO publicado)
- `empacotar-v27.py`: tarballs novos motor-9.14 (`a849ad03…`, 141.417 B), desktop-9.4.21 (`97dee57c…`, 82.356 B), apps-9.3.24 (`d060afd8…`, 108.903 B); shell 9.5.11 e servicos 9.4.26 byte-exatos da v26.
- manifesto v27 sha256 `f8c06f62180bddb6aabed1e51d52fc2c011e86e9c6278bd2bcb294e45a8174a0`, anterior = v26 `dc5549ec…`; walk link manifesto-26.json/.sig no staging. Assinatura Ed25519 verificada com a chave pública.
- Fixture 37 (aceite no guest): anterior = fixture 36 `11a92c0e…` (a aplicada no guest; conteúdo = v26 real, manifesto próprio), walk link manifesto-36, componentes = as entradas reais da v27. Fixture 37 sha256 `394c8555…`.
- Parse de todos os .propria editados/criados: OK (parser da linguagem, 7 arquivos).

## Aceite no guest (rig, fixture 37)
- Guest a122 (1280x800, nao 1366x768 - o drv129 e copia do drv123 com a escala 1280x800; cliques pelo qmp.py do rig, que funciona; os cliques do drv por input-send-event nao moveram o ponteiro nesta sessao).
- Serial: `atualizar` baixou apps 9.3.24, desktop 9.4.21, motor 9.14 (shell/servicos pulados, versao igual); assinatura e corrente conferidas; aplicado no boot seguinte. `atualizar historico`: manifesto 37 na corrente, "corrente integra (OK) - 17 manifestos".
- Observacao pre-existente do guest (nao e da rodada): traceback do evento.py ao registrar durante o atualizar (seq com NULs no eventos.log do guest) - nao bloqueou nada; evento.py e dos servicos, inalterado.
- Login no greeter com a senha de fixture do guest OK.
- Testes X do motor NO guest (via Terminal + scripts do repo da fixture): GUI-8 Luna = "luna=ok" rc 0; GUI-7 remontagem = "voltas=40 fim=ok" rc 0.

## Aceite (cont. 2) - dois defeitos reais achados e corrigidos
- A Calculadora caiu na 1a abertura: "variavel nao definida:
  b_limpar" - meu botao_cor do motor tinha 7 args; a forma do
  pacote (a dos apps do dono) tem 9 (com largura/altura).
  Motor 9.14 passou a aceitar AS DUAS formas (callback na
  posicao certa de cada uma). Binario novo registrado abaixo.
- A sessao grafica MORREU ao lancar a Calculadora no modo
  Luna: X Error BadWindow em X_GetProperty - corrida entre o
  _NET_CLIENT_LIST e a leitura do titulo (os slots da barra
  Luna consultam janelas_abertas() a cada tique; um painel se
  fechando no mesmo instante derrubava o processo pelo
  handler padrao fatal da Xlib). Correcao na raiz, no motor:
  XSetErrorHandler proprio que so conta o erro (gui_x_erro);
  as leituras ja conferem o retorno. Provado: o mesmo
  lancamento que matou a sessao agora passa e a barra segue
  viva com o slot da Calculadora.
- Os operadores da Calculadora nao executavam: o pacote
  escreve "se nao atual == \\"\\"" e na gramatica do motor
  atual o "nao" liga mais forte que o "==" ((nao atual) == ""
  e sempre falso - provado com o binario: sem parenteses NAO,
  com parenteses SIM). Adaptacao do porte: "se atual != \\"\\""
  nas duas condicoes do op(). Logica provada sem GUI no
  binario real: 7+8=15, 9-4=5, limpar, div/0 tratado.
- O "botao %" que parecia faltar NAO existe no layout do
  pacote (fileira C, <-, /) - leitura minha errada da foto;
  o espaco e do desenho original.
- salvar() para /tmp nao grava (defeito antigo conhecido do
  motor) - um teste de marcadores em /tmp deu vazio por isso;
  registrado para nao confundir leituras futuras.

## Aceite (cont. 3) - wallpaper, botao_cor de 9 args e o handler X
- Wallpaper Bliss nao aplicava na troca: o papel de parede
  do PCManFM mora no arquivo por monitor
  ~/.config/pcmanfm/default/desktop-items-0.conf, nao no
  pcmanfm.conf. interface-aplicar.sh reescrito: Luna usa
  `pcmanfm --set-wallpaper <bliss>` (aplica e persiste);
  UX mata o pcmanfm com -9 (para nao regravar ao sair),
  limpa o wallpaper= e relanca. Fixture 38; boot direto em
  Luna com Bliss provado (b129-23).
- Calculadora caia na abertura: meu botao_cor tinha 7 args
  e a forma do pacote (a dos apps do dono) tem 9, com
  largura/altura - o callback era avaliado como variavel
  ("b_limpar nao definida"). Motor 9.14 aceita as DUAS
  formas. Fixture 39; GUI-7/GUI-8 reprovados no guest.
- A sessao grafica morreu ao lancar a Calculadora: X Error
  BadWindow em X_GetProperty - corrida entre a lista de
  janelas e a leitura dos titulos (slots da barra Luna).
  Correcao no motor: XSetErrorHandler proprio (gui_x_erro)
  que so conta o erro; erros de protocolo X nao matam mais
  nenhum app Propria. Fixture 40; o mesmo lancamento que
  matou a sessao passou a ser inofensivo (b129-38).

## Aceite (cont. 4) - operadores, campo() e a funcao trecho
- Operadores da Calculadora nao executavam (7+8 virava
  "78"): o pacote escreve `se nao atual == ""` e na
  gramatica do motor atual o `nao` liga mais forte que o
  `==` - provado com o binario (sem parenteses: NAO; com
  parenteses: SIM). Adaptacao do porte: `se atual != ""`.
  Logica provada sem GUI no binario real (7+8=15, 9-4=5,
  div/0) e depois na GUI (b129-47, visor "15"). Fixture 41.
  (O "botao %" que parecia faltar nao existe no layout do
  pacote - leitura errada minha da foto.)
- Bloco de Notas caia na abertura: o campo() do pacote
  aceita um 5o argumento (texto inicial); o motor atual
  espera 4. Adaptacao do porte: chamadas na forma de 4
  argumentos (o texto inicial era "" mesmo). Fixture 42.
  Provado: digitar, salvar em dados/nota-luna.txt e
  reabrir com o texto (b129-50, b129-51).
- A troca Luna->UX matou a sessao na largada: o
  atualizar_slots() chamava trecho(), que NAO e builtin do
  motor - e uma ajudante escrita a mao na ia_conversa. So
  dispara com titulo de janela > 21 caracteres (o
  Atualizador aberto na troca). Correcao: a mesma ajudante
  definida no desktop_sessao. Bundle 171908-sessao-grafica
  guarda o erro ("linha 2390: funcao nao definida:
  trecho"). Fixture 43.
- Provas finais: bandeja quick-settings abre e fica no
  Luna (b129-52); app Desligar -> Reiniciar -> Confirmar
  reiniciou pelo energia.sh e a trilha persistida mostra
  pedido/marca/sincronizacao/tudo pronto (b129-53/54/56);
  GUI-7 e GUI-8 no binario final (b129-58); troca de
  interface nos DOIS sentidos pela Configuracoes
  (b129-64 UX, b129-70/73 Luna de volta com slot truncado
  "Atualizador OTA ? Pr..." e sessao viva, b129-76 UX
  final). Guest deixado em Propria UX com a fixture 43.
- Manifesto v27 final: 8d13bc11... (staging NAO publicado;
  quem publica e a conversa principal).
