# build134 — rodada do motor (itens do dono em hardware real, 2026-12-06 20:43)

Origem: sessão dele no hardware real já na v29.5 (vídeo `gravacao-2026-12-06_20-38-24.mkv`
+ foto 20:42). Três itens, todos de motor — entram na MESMA rodada dos P1 de motor da
auditoria (rede setjmp nos callbacks de clique; trava da pilha do tentar/erro):

1. **PISCAR NO HOVER (defeito).** "A tela fica piscando toda vez que passo o mouse em
   cima de algo." Hipóteses a provar no aceite: (a) o motor repinta a cada MotionNotify
   sobre o elemento, mesmo sem mudança de estado — piscar ENQUANTO move; (b) o redesenho
   do estado hover limpa-e-desenha sem buffer (pixmap), visível sob carga de CPU
   (na sessão dele o llama-server estava a 51% de CPU). Correção-alvo: repintar só na
   TRANSIÇÃO de estado (entrar/sair/pressionar) e desenhar via pixmap.
2. **CURSOR DE MÃO (recurso novo).** Sobre qualquer elemento clicável (botao, botao_cor,
   area_clique, item de lista clicável), o cursor muda de seta para a mão (cursor X
   "hand2"); fora, volta à seta. API do motor, sem o app precisar fazer nada.
3. **BALÃO DE LEGENDA / tooltip (recurso novo).** Elemento ganha texto de dica opcional;
   com o mouse parado sobre ele por ~0,6 s, aparece um balãozinho com a dica perto do
   cursor; some ao mover/clicar. API: parâmetro opcional nos construtores existentes
   ou builtin `dica(elemento, texto)` — decidir na implementação, sem quebrar as
   assinaturas atuais (aridade é sagrada nesta casa).

Aceite: no guest do rig, com carga de CPU concorrente (geração da IA) — hover sobre
botões/listas sem piscar (gravar e conferir quadros), cursor fotografado sobre um
botão, balão fotografado após a espera. Trabalho pesado no notebook dele (Debian),
como sempre.

Adendo (mesma sessão, 20:46 — segundo vídeo dele):
1b. **A BARRA TAMBÉM PISCA A CADA ATUALIZAÇÃO.** Com o Gerenciador de Tarefas aberto,
    a cada refresh a barra de tarefas pisca junto; fechando o gerenciador, a barra
    continua piscando. O defeito é a FAMÍLIA inteira de redesenho sem buffer
    (motor + barra do desktop nos seus ticks periódicos — relógio/bandeja), não só
    o hover. O aceite cobre os dois gatilhos: movimento do mouse E ticks parados.
4. **BOTÃO EXCLUIR MODELO (pedido dele).** No gerenciador de Modelos: [Excluir] por
    modelo da prateleira, com confirmação, apagando o arquivo de
    `dados/.sistema/ia/modelos/` e liberando o espaço — para poder baixar de novo.
    Companheiro natural: a linha do modelo mostra tamanho esperado × tamanho em
    disco (divergência = arquivo truncado/quebrado, sem precisar baixar 5 GB para
    descobrir). Apps 9.3.33 na mesma OTA.
5. **BANNER QUE NÃO APAGA (apps, achado no diagnóstico de 2026-12-06 21:1x).** Na
   sessão real, o banner "o modelo não subiu" conviveu com a resposta GERADA pelo
   modelo e o medidor marcando tok/s — o banner de uma janela de carregamento não
   foi limpo quando a resposta real chegou. Regra: resposta real apaga o banner.
