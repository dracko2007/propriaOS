# Build131 — diário

## 2026-12-06 — abertura
- Rodada dupla: FRENTE A (Luna fiel ao preview do dono, SPEC-luna-fiel-ao-preview.md)
  e FRENTE B (honestidade da IA: fallback declarado, detecção de eco, aviso de RAM
  no gerenciador — achados de build130/aceite/PROVA-TETRIS-8B.md). Pacote alvo: v28.5.
- Árvores copiadas: comp-desktop da build129 (9.4.21), comp-servicos e comp-apps
  da build130 (9.4.28 / 9.3.25). Guest a122 rodando no rig (fixture 45 = v28,
  Qwen3-8B ativo, vault de 10 notas).
- Preview relido + fotos da v27 conferidas: a moldura IceWM XP-Luna JA aplica nas
  janelas (Calculadora com barra azul/X vermelho); o que esta longe do preview e
  menu (painel pequeno), barra (chapada, "VPN off", relogio em 1 linha, bandeja
  so wifi/som) e icones da area de trabalho (conjunto UX). Plano fechado nos dois
  fronts; comeco pela FRENTE B (ia.py + ia_conversa), depois a A (desktop).
- FRENTE B pronta no codigo: ia.py (servicos 9.4.29) com fallback ROTULADO +
  marca resposta-fallback.txt + fontes vazias nos 3 caminhos (sem-modelo, excecao
  no meio, servidor fora), deteccao de eco (_eh_eco, difflib >=0,90) no caminho
  fundamentado, e gerenciador com estimativa de cabimento (parser de metadados
  GGUF + KV de 16k q8_0 contra /proc/meminfo; campo 6 'cabe/nao-cabe' na
  listagem). ia_conversa (apps 9.3.26): le o campo 6, mostra o aviso no detalhe
  do instalado E do sugerido (campo kv por sugestao + RAM lida na deteccao),
  marca de fallback liga o aviso de indisponibilidade, texto do aviso refeito.
  Testes locais: 13/13 + 7/7 (eco via modelo simulado, sintese normal com
  fontes, fallback sem fontes com marca). Parse Propria OK nos dois .propria.
- FRENTE A pronta no codigo: desktop 9.4.22 - menu Luna de duas colunas fiel
  ao preview (gradiente, foto, colunas branca/azul-clara, Todos os programas,
  rodape Fazer logoff/Desligar pelos fluxos reais), barra com gradiente +
  botao Janelas + slots com caixa_arredondada + bandeja completa (tray_*) +
  relogio EMPILHADO, popup Data e Hora (cartao arredondado, Segundos/Data
  alternam o ux.conf, Mais... -> Configuracoes), quick-settings com faixa em
  gradiente no Luna, interface-aplicar.sh troca os icones da area de trabalho
  (3 XP com destinos reais; classicos guardados e restaurados no UX).
  UX intocado nos ramos. Parse OK; sh -n OK.
- Fixture 46 no rig: repo146 servido na 8081 (throttle_server; a 80 era
  enfeite - o guest aponta para 10.0.2.2:8081). atualizar baixou apps
  9.3.26/desktop 9.4.22/servicos 9.4.29, aplicou no boot (QEMU -no-reboot:
  religado pelo vm.sh com 4096 MB), login no greeter com a senha de
  fixture. Desktop UX pos-update identico ao de antes (foto b131-04).
- FRENTE B (a) PROVADO no shell: pergunta fundamentada com o 8B ativo
  (servidor nao sobe) -> "O modelo esta indisponivel agora. Trecho mais
  relevante das suas notas/documentos:" + trecho, SEM "Fontes:".
- FRENTE B (c) PROVADO no ia.py modelos (guest, MemTotal 4014876 kB):
  Qwen3-8B -> nao-cabe; Qwen3-1.7B -> cabe; Ternary-Bonsai-8B -> cabe
  (parser GGUF real nos 3 arquivos).
- App IA 9.3.26: acordar falhou com o 8B e o aviso NOVO apareceu
  ("O modelo nao subiu nesta maquina; o que a IA mostra vem marcado
  como trecho..."). Micro-ressalva cosmetica: a 2a linha do aviso
  encosta no botao [Tentar de novo] - encurtar o texto se houver
  reempacote.
- Rig: sessao grafica roda como root (HOME=/root); Desktop real =
  /root/Desktop com .desktop classicos; "_" nao digita no xterm
  (layout do guest: shift-menos = "=") - usar glob "?" nos caminhos.
- FRENTE B (a) no app PROVADO (b131-25): balao rotulado "O modelo esta
  indisponivel agora. Trecho mais relevante..." sem Fontes.
- FRENTE B (c) no app PROVADO: 8B selecionado -> aviso "pode nao caber
  na memoria... A troca nao e bloqueada" (b131-27); 1.7B e Ternary sem
  aviso (b131-28).
- FRENTE B (b) PROVADO (b131-31): com o 1.7B a mesma pergunta ganhou
  resposta GERADA ("As pecas se movem com as setas, giram com a tecla
  espaco...") COM "Fontes: Receita do Tetris (§...), (§Parte 3...)" e
  sem rotulo. Memoria da conversa e medidor vivos no mesmo fio.
- FRENTE A: troca para Luna pela Configuracoes funcionou - sessao
  reiniciou em Luna: Bliss, 3 icones XP (Lixeira/Meu Computador/Meus
  Documentos; classicos guardados), barra gradiente com Iniciar verde,
  Janelas, bandeja (wifi/som/USB/escudo) e RELOGIO EMPILHADO
  (00:54:23 sobre 06/12/2026). Fotos b131-38/39.
- DEFEITO 1 (crash): abrir o menu Luna derrubou o desktop - pacote
  2026-12-06_005701-sessao-grafica: "Erro: linha 2801: chave nao
  encontrada: pc:documentos". No laco da coluna direita de
  abrir_menu_luna, icone_de[par[0]] roda ANTES do desvio do
  pc:documentos. A sessao se recuperou sozinha em 2s (desenho da
  build126 funcionou: pacote + alerta com [Enviar log]).
- DEFEITO 2: Meu Computador (pcmanfm computer:///) e Lixeira
  (trash:///) -> "Operation not supported" (a imagem nao tem gvfs
  p/ essas URIs). Meus Documentos (caminho puro) OK.
- Convencao dos .desktop classicos (lida no guest): apps Propria via
  /bin/sh -c "cd /opt/propria && exec ./propria-c apps/<app>.propria".
  Correcoes: Meu Computador -> Gestor (arquivos.propria, o mesmo do
  item de menu); Lixeira -> pcmanfm $HOME/.local/share/Trash/files
  com mkdir -p no interface-aplicar.
- Fixture 47 aplicada (desktop 9.4.23 + apps 9.3.27; servicos pulado).
  Boot direto em Luna. MENU LUNA ABRIU SEM CRASH e fiel ao preview
  (foto b131-59): cabecalho gradiente com foto, coluna branca
  (Navegador...Central de apps + Todos os programas), coluna azul
  (Meus Documentos...Executar...), rodape [Fazer logoff] laranja e
  [Desligar o computador] vermelho.
- Menu "Meu Computador" abre o PCManFM em /opt/propria (a vista de
  sistema do SO: 36 itens, espaco livre do disco). Para o icone da
  area de trabalho abrir O MESMO destino, o Exec vira
  "pcmanfm /opt/propria" (desktop 9.4.24, fixture 48).
- Fixture 48 (desktop 9.4.24): Meu Computador do icone abre o
  PCManFM em /opt/propria (foto b131-66) e a Lixeira abre a pasta
  real Trash/files (b131-68). Data e Hora provado (b131-69) e o
  botao Segundos tira os segundos do relogio empilhado (b131-70).
  Bandeja abre o quick-settings da v26 com a faixa em gradiente
  Luna (b131-71). Menu final identico (b131-72); Bloco de Notas
  abre do menu com moldura Luna e slot na barra (b131-73); o
  botao Janelas lista e levanta a janela (b131-74);
  [Desligar o computador] abre o painel Energia e sessao
  (b131-75); [Fazer logoff] volta a tela de login (b131-76).
- Volta ao Propria UX pelas Configuracoes: os 8 icones classicos
  restaurados da guarda, barra e menu UX intactos (b131-79).
  Guest deixado em UX, como foi encontrado. App da IA (9.3.27)
  abre saudavel: modelo 1.7B ativo, medidor 445 tokens, sem o
  aviso de queda (b131-81).
- ACEITE BUILD131 COMPLETO nas duas frentes.
