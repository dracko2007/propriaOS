# Build129 — Rodada Luna (porte do pacote XP Luna do dono) — v27

Data: 2026-12-06. Empacotada como **v27** (anterior = v26
`dc5549ec38b4d3b2b1839775e15fb21f6edf80d3f86f17ec0f3911183f0ee140`).
**NÃO publicada** — a conversa principal verifica o staging e publica.

## Manifesto v27 final (staging `github-ota/v27/`)

- sha256 do manifesto: **`8d13bc111e1775366ddafb573563f0b5ca8372a476bf376ab96d2b06fc073f6e`**
- walk link `manifesto-26.json`/`.sig` = cópia byte-exata da v26 (`dc5549ec…`) ✓
- Componentes:
  - motor **9.14** — tarball sha `4755ba1c…`, 141.553 B; binário musl final sha256 `384f3922ed2fcc3797f2f69cfb09fe657195bcdc38ffd4177246f4e9dae3c030`, 170.672 B
  - desktop **9.4.21** — tarball sha `e9bae95d…`, 82.564 B
  - apps **9.3.24** — tarball sha `2f0b6bad…`, 108.993 B
  - servicos **9.4.26** e shell **9.5.11** — byte-exatos da v26 (inalterados)

Histórico do manifesto nesta rodada (cada correção do aceite reassinou):
`f8c06f62…` → `9919e731…` (wallpaper) → `4ab70246…` (botao_cor) →
`79f27931…` (handler X) → `cfccd645…` (operadores) → `363b9763…` (campo)
→ **`8d13bc11…`** (trecho, final).

## Passo zero — fonte

Pacote recopiado de `master-ts:/home/shiokawa/propriaOS-xp-luna` para
`tema-luna-dono/propriaOS-xp-luna`. **Sem mudança funcional** em relação à
cópia de 2026-12-06 00:22 (só ruído de `__pycache__`, removido).
Motor do pacote: sha256 `604a9093…`. Porte feito por deltas sobre as
árvores atuais (regra Fluent do dono) — nada foi sobreposto.

## Motor 9.14 — o porte

Primitivas portadas do motor do pacote para o motor atual
(`linguagem-propria/motor-c/propria.c`; fonte 9.13 guardada em
`logs/propria-9.13.c.fonte`):

- Novos tipos de elemento **9 = caixa, 10 = gradiente, 11 =
  caixa_arredondada** — numeração deliberadamente diferente da do pacote
  (7/8/9 lá) porque aqui **7 = cartao e 8 = barra_progresso (Fluent,
  motor 9.8) são preservados sem colisão**.
- Builtins novos: `rotulo_cor` (5º arg. de rotulo), `botao_cor`,
  `caixa`, `gradiente`, `caixa_arredondada`; `area_clique` aceita um 8º
  argumento opcional (cor de hover). Desenho com gradiente vertical,
  destaque de hover/pressionado e borda arredondada; eventos
  Enter/Leave só mudam estado visual (nenhum callback da linguagem
  dispara no passar do mouse). `botao()` comum intocado.
- `compilador.py` recusa os cinco nomes novos (provado no chroot: o
  erro nomeia `rotulo_cor`). `GUI.md` documenta as formas.
- Suítes no binário final: **linguagem 12/12, ponte 4/4, compilado
  12/12**; **GUI-7 (40 remontagens) e GUI-8 (widgets Luna) PASS no
  guest** (b129-58: `luna=ok rc=0`, `voltas=40 fim=ok`).

### Duas correções de raiz achadas pelo aceite (entram no 9.14)

1. **botao_cor de 9 argumentos.** Meu porte inicial fez o botao_cor com
   7 args (tamanho automático); a forma do pacote — a que os apps do
   dono usam — tem **9** (com largura/altura). Com 9 args, o nome do
   callback era avaliado como variável e a Calculadora morria na
   abertura ("variável não definida: b_limpar", bundle
   `2026-12-05_162559-calculadora`). O motor passou a aceitar **as duas
   formas** (callback na posição 6 ou 8); `GUI.md` documenta ambas.
2. **Erros de protocolo X não matam mais o processo.** Ao lançar a
   Calculadora no modo Luna, a sessão gráfica morreu: `X Error:
   BadWindow (X_GetProperty)` — corrida entre a lista de janelas
   (_NET_CLIENT_LIST) e a leitura dos títulos pelos slots da barra; o
   handler padrão da Xlib encerra o processo. `gui_abrir()` agora
   instala `gui_x_erro` (XSetErrorHandler próprio, só conta o erro);
   as leituras já conferiam o retorno e degradam com elegância. Erros
   de E/S X continuam fatais (handler separado, intocado). Provado: o
   mesmo lançamento que matou a sessão passou ileso (b129-38).

## Desktop 9.4.21 — o porte

- Temas IceWM **PropriaXP** e **XP-Luna** copiados para
  `etc/icewm/themes/` (ao lado do PropriaUX). Ícones do pacote em
  `opt/propria/icones/luna/` (+ `calc.png`, `notepad.png`,
  `desligar.png` — este desenhado, o pacote não traz ícone de energia —
  na raiz de icones). Wallpaper `bliss.png` em
  `opt/propria/recursos/wallpapers/`.
- **`etc/propria/interface-aplicar.sh`**: lê `interface` de
  `dados/.config/ux.conf` e aplica o conjunto da interface (tema IceWM
  via sed em preferences + restart do IceWM; wallpaper via PCManFM).
  Chamado pelo desktop na largada; o xinitrc aplica o tema IceWM antes
  do IceWM subir (boot já nasce na interface escolhida).
- **Modo Luna do desktop_sessao** (chave `interface=luna`; ausente =
  UX): paleta do pacote (#3a6ea5/#245edb/#ffffff), botão Iniciar com a
  imagem `iniciar_xp.png`, ícones de bandeja do pacote, **slots de
  janela reais na barra** (4 slots criados com a barra; o tique só
  troca textos/ids — sem remontagem; clique filtra `clique_tipo()==1`
  como manda a build128), menu com foto do usuário (`usuario_xp.png`)
  e **rótulos XP só de exibição** (Arquivos→Meus Documentos,
  Firefox→Navegador, Terminal→Executar..., Configurações→Painel de
  Controle, Gestor→Meu Computador; Programas→"Todos os programas").
  Os nomes canônicos e os comandos não mudam.
- **Nada da build128 regrediu**: bandeja agrupada (grupo de ícones +
  painel quick-settings), filtros de clique, vigia de painéis e o
  fluxo de energia da 9.4.20 estão intactos — a bandeja foi provada
  abrindo e ficando no modo Luna (b129-52).

### Correções do aceite no desktop

3. **Wallpaper mora noutro arquivo.** A primeira versão do
   interface-aplicar.sh editava `pcmanfm.conf`; o papel de parede do
   PCManFM vive no arquivo por monitor
   `~/.config/pcmanfm/default/desktop-items-0.conf`. Mecanismo final:
   Luna → `pcmanfm --set-wallpaper <bliss>` (aplica na hora e
   persiste); UX → `pkill -9` no pcmanfm (para não regravar ao sair),
   `wallpaper=` limpo no desktop-items-0.conf e relançamento.
4. **`trecho()` não é builtin.** O `atualizar_slots()` chamava
   `trecho()` — que é uma ajudante escrita à mão na ia_conversa, não
   função do motor. Só dispara com título de janela > 21 caracteres:
   na troca Luna→UX com o Atualizador aberto, a sessão morreu na
   largada (bundle `2026-12-05_171908-sessao-grafica`: "linha 2390:
   função não definida: trecho", duração 0). A mesma ajudante foi
   definida no desktop_sessao. Prova da correção: slot da barra com
   **"Atualizador OTA ? Pr..."** truncado e a sessão viva
   (b129-73).

## Apps 9.3.24 — o porte

- **Configurações — a opção de interface (reforço do dono, 00:38):**
  seção Aparência ganhou a linha **"Interface (atual: …)"** com os
  botões **[Propria UX]** e **[XP Luna]**, persistida como
  `interface=` no `ux.conf` pelo mesmo Salvar-e-aplicar dos temas.
  **O padrão não muda para ninguém**: quem já usa continua na
  interface atual (a de fábrica segue sendo a Propria UX); o Luna é
  escolhido. Trocar aplica o conjunto inteiro (tema IceWM, ícones +
  Iniciar com imagem, Bliss oferecido, rótulos XP, slots de janela);
  voltar restaura o conjunto atual por completo.
- **calculadora.propria**: porte fiel do pacote (visor em
  caixa_arredondada, teclado em botao_cor). Adaptação de gramática:
  o pacote escreve `se nao atual == ""`; no motor atual o `nao` liga
  mais forte que o `==` e a condição nunca abria (provado com o
  binário: sem parênteses NAO, com parênteses SIM) — os operadores
  não executavam (7+8 virava "78"). Forma equivalente no porte:
  `se atual != ""`. Lógica provada sem GUI no binário real (7+8=15,
  9−4=5, limpar, div/0) e na GUI: **visor "15"** (b129-47).
- **bloco_de_notas.propria**: porte do pacote com Abrir/Salvar dentro
  de tentar/erro (caminho inalcançável vira aviso, não queda).
  Adaptação de API: o `campo()` do pacote aceita um 5º argumento
  (texto inicial); o motor atual espera 4 — chamadas adaptadas (o
  texto inicial era "" mesmo). Provado: digitar "Luna funciona",
  salvar em `dados/nota-luna.txt`, limpar e reabrir com o texto
  (b129-50, b129-51). Limite herdado do pacote: edição em campo de
  uma linha (não é editor multilinha).
- **desligar.propria REFEITO**: o do pacote chamava `/sbin/poweroff`
  direto. No porte, as quatro ações (Desligar/Reiniciar/Suspender/
  Fazer logoff) entram pelo **energia.sh** existente, com a marca de
  fim de sessão antes e a trilha persistida com o log por último —
  nunca o atalho cru. Provado: Reiniciar pelo app reiniciou o guest
  e a trilha `dados/.sistema/energia.log` mostra o bloco das 17:07 —
  pedido recebido → marca de fim de sessão → sincronização dos
  discos → tudo pronto (b129-53, b129-54, b129-56). (No rig, o QEMU
  sai no reboot por causa do `-no-reboot` do vm.sh — comportamento
  do rig, não do sistema.)
- **usuarios_terminal.propria**: checklist de apps do usuário
  terminal ganhou Calculadora e Bloco de Notas. **Desligar ficou
  fora de propósito** (energia de usuário restrito continua no
  painel Energia do desktop).
- **Central de Apps**: catálogo NÃO estendido — os três apps são do
  componente apps (núcleo, como arquivos/saude), não pacotes
  instaláveis; o registro correto é o menu Programas, onde os três
  aparecem (b129-25).

## Aceite no guest (rig KVM, guest a122)

Cadeia de fixtures sobre a âncora da build128: **37 → 38 → 39 → 40 →
41 → 42 → 43** (cada uma só com os componentes corrigidos na vez;
conteúdo = as entradas reais da v27 do momento). `atualizar
historico`: "corrente íntegra (OK) — 17 manifestos encadeados por
sha256". Aplicações limpas a cada boot, sem boots-falhos.

Provado com foto (em `aceite/provas/`):

- Troca de interface **nos dois sentidos** pela Configurações:
  UX→Luna (b129-12/13/14), Luna→UX (b129-64), UX→Luna de novo com a
  sessão sobrevivendo (b129-70) e **estado final em Propria UX**
  (b129-76).
- **Boot direto em Luna** com Bliss e barra Luna — a escolha persiste
  entre reboots (b129-23).
- Menu Luna com foto do usuário e rótulos XP (b129-24, b129-72);
  Programas com Calculadora, Bloco de Notas e Desligar (b129-25).
- Calculadora operando: 7+8 = **15** no visor (b129-47).
- Bloco de Notas: salvar e reabrir (b129-50, b129-51).
- Bandeja quick-settings da v26 abrindo e ficando no Luna (b129-52).
- Desligar→Reiniciar pelo energia.sh + trilha lida (b129-53/54/56).
- GUI-7/GUI-8 no binário final (b129-58).
- Sessão sobrevivendo ao lançamento que a matava, com slot truncado
  (b129-38, b129-73).

### Fotos-chave para anexar ao dono

1. `b129-23-luna-boot.png` — boot direto no Luna (Bliss + barra).
2. `b129-24-menu-luna.png` — menu Iniciar Luna (foto do usuário,
   rótulos XP).
3. `b129-47-calc15.png` — Calculadora com 7+8=15.
4. `b129-50-bloco2.png` — Bloco de Notas com "Salvo em:
   dados/nota-luna.txt".
5. `b129-52-bandeja.png` — bandeja quick-settings aberta no Luna.
6. `b129-53-desligar-escolha.png` — app Desligar (gradiente + 4 ações).
7. `b129-63-aparencia.png` — Configurações com a opção de Interface.
8. `b129-64-modo-ux.png` — de volta ao Propria UX (Bliss some, barra
   UX).
9. `b129-73-slot-longo2.png` — slot "Atualizador OTA ? Pr..." e
   sessão viva.
10. `b129-76-ux-final.png` — estado final do guest (Propria UX).

## Declarações honestas (o que NÃO foi provado / limites)

- **Qual mecanismo do restart do IceWM disparou** (`icewm --restart`
  vs fallback `killall -HUP`) não foi isolado — o tema trocou nas
  duas direções, sem atribuir a um dos dois.
- **pcmanfm.conf do pacote não foi portado**: o diff não trazia nada
  que o atual não cubra, e a correção da build127 (loaders/Templates)
  fica intocada. O achado real do wallpaper era o desktop-items-0.conf
  (item 3 acima).
- O guest não tem hardware de som/brilho/bateria: no painel da
  bandeja valem os estados vazios honestos da v26.
- **Quirk pré-existente do guest (não é desta rodada)**: o
  `evento.py` dos servicos cospe um traceback ao parsear o
  `eventos.log` com padding NUL durante o `atualizar` — não bloqueia
  nada; registrado para não confundir leituras futuras.
- O framebuffer do guest é **1280×800** (medido); os cliques do
  aceite foram via `qmp.py ... 1280x800` (o drv estilo 1366×768 não
  move o ponteiro deste guest).
- A nota do app Desligar ("Os serviços do NAS param junto, com o log
  por último.") corta a última palavra na largura da janela —
  cosmético, texto legível no contexto.
- Suspender pelo app Desligar não foi exercitado no guest (risco de
  o guest não acordar via QMP); o caminho é o mesmo energia.sh das
  outras ações, provadas.
- O guest terminou na **fixture 43** (= conteúdo da v27 final) em
  modo **Propria UX**, com o `atualizar.conf` apontando para o repo
  de fixtures do rig — estado só do guest, não da máquina real.

## Arquivos da rodada

- `empacotar-v27.py` … `empacotar-v27g.py` — empacotamento e as
  reemissões por correção (a/b/c/d/e/f/g).
- `fixture-repo37/` … `fixture-repo43/` — manifestos das fixtures.
- `logs/diario.md` — diário completo da rodada.
- `logs/propria-9.13.c.fonte` — fonte do motor antes do porte.
- `aceite/provas/` — 70+ capturas do aceite.
