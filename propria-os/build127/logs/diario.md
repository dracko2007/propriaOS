# build127 — diario de trabalho (as NOTAS-127.md sao o relatorio final)

## Inventario (feito)
- Arvores build126/comp-* copiadas para build127/comp-* (apps 9.3.22,
  desktop 9.4.14, motor 9.13, servicos 9.4.24, shell 9.5.11).
- Guest a126 no rig (disco a122.qcow2), fixture 28 aplicada
  (manifesto 49a267fd...), conf -> http://10.0.2.2:8081 (repo126).
- Senha do greeter do guest: teste122 (a do SSH nao serve; o aceite
  e pela GUI). Cliques: q125.py com 1366x768 (drv123 so teclas).
- Guest: apaguei o gemma-4-E4B (5,15 GB) da prateleira (fixture) -
  modelos caiu para 3,7 GB e liberou espaco para a fixture 29.

## Diagnosticos por frente
- F1: mime COMPLETO na imagem (a leitura inicial de "mime vazio"
  era erro de comando). Defeitos provados: (a) loaders.cache VELHO
  com 11 loaders, SEM o svg - gdk-pixbuf-query-loaders no guest
  gera 12 (com svg); o tema do GTK falha no bullet-symbolic.svg =
  a ultima linha antes do "Segmentation fault" nos DOIS pacotes
  reais do dono; (b) ~/Templates ausente (aviso nos dois pacotes).
  O segfault em navegacao NAO reproduziu no guest (home, dados com
  44 itens incl. GGUF, capturas, midia, varias abas) - declarar.
  Correcao: loaders.cache regenerado (bytes gerados pelo proprio
  guest, via nc) em comp-servicos/usr/lib/gdk-pixbuf-2.0/2.10.0/
  + bloco Templates no 05-usuarios.start.
- F2: energia.sh novo em comp-servicos/opt/propria/sistema/ -
  passos com sync na trilha dados/.sistema/energia.log, IA para
  primeiro, "tudo pronto" + sync antes do comando final; marca
  de fim de sessao so nas 3 acoes terminais. Desktop: acao_energia
  delega por NOME (com fallback ao comando cru se o script faltar).
- F3: RAIZ = a area_clique da regiao (criada por ultimo) cobria a
  lista de Sugeridos e os botoes; maxoff da regiao = 0 (conteudo
  cabe) -> roda virava remontagem (piscar) e a lista nunca recebia
  a roda. Fix: area so na faixa da barra (tam_l-34, 26 px) e so
  quando total > view; guarda anti-remontagem com maxm == 0.
- F4: VPN ganhou botao "Copiar URL" (ajudante ia_janela.py copiar,
  o caminho provado da build124) + rotulo de confirmacao. Modelos:
  o "Copiar o link" ja existia - estava morto sob a area da F3.
- F5: ia.py - vigia grava taxa_txt (media acumulada desde o 1o
  token); chamar_modelo grava a taxa exata (timings
  predicted_per_second, senao tokens/tempo). App: medidor mostra
  "gerando a X tok/s" / "X tok/s no ultimo turno".
- F6: popup - um componente por linha, janela cresce 22 px/linha.
- F7: medidor - % com 1 casa por aritmetica inteira (96/16384 ->
  "0,6").
- F8: RAIZ dupla - garantir_servidor desistia em ~90 s com o
  processo vivo E a limpeza de pid matava a carga com >100 s:
  na rota PRISM (carga de minutos) o resumir-conversa voltava
  sempre vazio e a pergunta seguinte recomecava a carga do zero.
  Fix: pid vivo de llama-server = esperar a saude (teto 600 s,
  morte detectada na hora); pid reciclado nao e mais morto (so
  limpa o arquivo); espera por configuracao com teto de 600 s.
- F9: HIPOTESE - o motor repinta a janela a cada evento do
  arrasto e apaga os preenchimentos XOR; o ajudante so desenhava
  na MUDANCA do arquivo. Fix no ia_janela.py: preenchidos com
  GXcopy no ambar 0x7A6414 + repintura a cada volta (40 ms);
  apagar via XClearArea com expose (o motor repinta o texto).
- F10: HIPOTESE - a marca propria-fechar-popups nao tinha
  frescor: um tique atrasado (CPU ocupada) consumia a marca de
  um clique fora ANTIGO e fechava o menu recem-aberto; o dono
  reabria e o ciclo virou "abrir x10" no log. Fix em 2 camadas:
  frescor de 1 s no vigia_popup_tick (padrao da marca de
  energia) + os abridores (Iniciar/Janelas/bandeja) apagam a
  marca pendente ao abrir.
- F11: iniciar.sh da 9.5.11 conferido intacto na arvore (a
  instrumentacao do console.log esta la); shell nao muda.

## Empacotamento (feito)
- Versoes: apps 9.3.23, servicos 9.4.25, desktop 9.4.15;
  motor 9.13 e shell 9.5.11 inalterados (tarballs byte-exatos
  da v25 no manifesto novo).
- v25.5: manifesto sha256 5a63bc220cf3b2127240047abcde373f87ab77d444813f1f4022e0dbe0ed68c0
  (staging github-ota/v25.5/, walk link manifesto-25 byte-exato).
- Fixture 29: sha256 2006ceef830b8a324b5a51941b90c43d3672e970a961764f7f998e48f1ba4d78,
  anterior = fixture 28 (49a267fd...); rotulos so-fixture
  apps 9.3.24 / servicos 9.4.26 (colisao com a fixture 28).

## Plano de provas no guest (fixture 29 aplicada)
0. reboot limpo do guest; login.
1. aplicar fixture 29 pela shell (atualizar) e conferir versoes.
2. F1: pcmanfm novo - sem "Could not load a pixbuf", sem aviso
   Templates; diff loaders.cache x query-loaders; navegar.
3. F8: resumir-conversa a frio na rota PRISM (Ternary PQ2_0) -
   tem que esperar a carga e devolver resumo nao-vazio.
4. F3/F4-Modelos: roda rola a lista de Sugeridos; clique
   seleciona (detalhe abre); Copiar o link responde.
5. F5/F7: pergunta ao modelo - medidor ao vivo com tok/s e a %
   arredondada; fim do turno com a taxa exata.
6. F9: arrasto de selecao com screendump NO MEIO do arrasto -
   a banda ambar tem que aparecer.
7. F10: marca velha (mtime -10 s) + clique no Iniciar = o menu
   fica aberto; marca fresca com o menu aberto = fecha.
8. F6: atualizacao-disponivel.txt plantado (5 componentes) +
   sessao nova = popup com um componente por linha.
9. F4-VPN: URL plantada em tailscale-login.txt; app VPN mostra
   [Copiar URL]; clicar copia (conferir com ia_janela.py colar).
10. F2: sair/reiniciar/desligar limpos com a trilha ordenada
    completa em dados/.sistema/energia.log.
- Provas concluidas: F1 (pixbuf=0/Templates=0 no log novo do pcmanfm; 3 Templates existem; navegacao ok, vivo), F10 (marca velha 2020 plantada -> menu abriu e FICOU; clique fora real -> fechou), F4-VPN (Copiar URL -> rotulo virou e ia_janela colar imprimiu a URL exata), F7 (medidor "2,5%" e "0,5%"), F5-final (turno Q1: "0,1 tok/s no ultimo turno"; resposta Paris correta via PRISM no guest).
- F5 ao vivo: turno 2 (liste dez capitais) em andamento; uso-atual.txt ja no formato novo (taxa_txt= vazio durante prompt-processing; prompt=668).
- Achado lateral: o [Reiniciar agora] do desktop ANTIGO (9.4.14) nao desceu neste guest (ficou em "Reiniciando..." sem processo de reboot; o reboot digitado no xterm desceu na hora) - observar no desktop NOVO durante a prova F2.
- 20:0x JST: host master SAIU do Tailscale (proxy closed during CONNECT) no meio da prova F5-ao-vivo (turno 3 da IA travado em "Pensando" ha ~4 min; suspeita: prompt grande processando MUITO devagar no guest, ou servidor PRISM encravado; o /slots ia esclarecer). Guest segue rodando no host (QEMU daemonizado). Aguardar o host voltar e retomar: slots, F9, F3, F8, F6, F2.
- F5: taxa EXATA de fim de turno provada 2x (0,1 tok/s); a foto "gerando a" ao vivo nao saiu (janelas de decode curtas demais p/ o polling; prompt-processing domina no guest). Declarar assim no NOTAS se nao sair na retomada.
- F3 PROVADA: wheel CERTO (q125 wheel down X Y RES N - a sintaxe era outra) rolou a lista Sugeridos ate o fim (thumb desceu, SEM piscar); clique no Bonsai-27B selecionou (contorno laranja) e o detalhe abriu com o link oficial; regiao rolou junto.
- F4-Modelos PROVADA: Copiar o link -> clipboard = URL oficial do Bonsai-27B-Q1_0 (conferido com ia_janela colar).
- F9: banda durante o arrasto NAO apareceu nem com o ajudante novo; arrastar a barra da conversa tambem nao rolou -> eventos de MOVIMENTO (clique_tipo 2) nao chegam ao app nos arrastos sinteticos do guest (press/release chegam; o destaque ao soltar esta perfeito). Causa estreitada a entrega de movimento (motor x tablet absoluto do rig); com mouse real a conversa e outra. Declarar parcial honesto.
- F5: taxa exata de fim de turno provada 3x (0,1 tok/s no guest); o "gerando a" ao vivo nao foi fotografado (decode curto demais p/ o polling; prompt-processing domina). Declarar.
- F8: servidor PRISM morto via pkill (frio real); fixture via base64 (o type come aspas/chaves/colchetes - layout do guest); resumir-conversa @/tmp/hist.json disparado 11:24:54 UTC, aguardando.
- Laco while do xterm morto via q125 key ctrl-c (drv123 ctrl c NAO funciona p/ acordes; q125 key SIM).
- F8 PROVADA: resumo a frio (PRISM morto) em 10min21s no guest: NAO-vazio e correto (Carlos/Fukuyama/42/NAS 8 TB/respostas curtas). O codigo velho voltava vazio.
- F2 ACHADO MAIOR: pelo menu Energia, o desktop (9.4.14 E 9.4.15) NAO executa o comando de energia apos a confirmacao (janela "Encerrando..." e nada acontece; energia.log inexistente; servidor da IA vivo). MESMO sintoma do [Reiniciar agora] da fixture 29 E do travamento do dono no hardware real. Rodando energia.sh sair NA MAO: funciona perfeito - trilha completa e ordenada (pedido/marca/servidor da IA parado/sincronizacao/tudo pronto) e a sessao caiu para o greeter. O defeito esta no spawn do desktop nesse caminho (executar_cmd apos mostrar_encerrando), nao no script. Investigar a fundo = frente da proxima rodada (motor/desktop); v25.5 entrega script+trilha corretos.
- F11: console.log existe e e escrito (320 B).
- F6: arquivo plantado intacto; o desktop nao mostrou o popup na sessao pos-login (a verificacao da shell sobrescreve some com o arquivo quando o repo responde "sem novidade" - matei o http.server do host; prova via reboot).
- F6 PROVADA: replantei o arquivo no formato CERTO (versao=/componentes=; o parser ignora linhas cruas - meu erro inicial) -> popup com os 5 componentes, UM POR LINHA, nada cortado; respondido Nao.
- F2 script: reiniciar e desligar executados pelo energia.sh no guest - trilhas completas e ordenadas lidas no arquivo (sair 11:39, reiniciar 11:51, desligar 11:55), cada acao com efeito real (sessao caiu / QEMU saiu por reboot / QEMU saiu por poweroff).
- F2 CORRECAO DO SPAWN (desktop 9.4.16): hipotese - o spawn da energia se perde no callback que ja fez outro spawn (touch) e criou a janela Encerrando; o spawn unico do download (que funciona) nao tem essa forma. Fix robusto p/ qualquer dos mecanismos: ao_confirmar/ao_sair so AGENDAM (agendar_energia); o TIQUE dispara acao_energia como seu primeiro spawn. Parse OK no motor real (chroot build112, modo teste).
- REEMPACOTADO: v25.5 nova com desktop 9.4.16 - manifesto sha256 a387649e69384cdd643d685ff704f6b3a335e345a9a5514636ec95895817748f (substitui o 5a63bc22 da 9.4.15). Fixture 30 gerada (sha 8b3894b1...; anterior = fixture 29 aplicada 2006ceef..., preservada em fixture29-orig/).
- Fixture 30 aplicada pelo fluxo real (popup -> Sim -> baixada). Guest reiniciado p/ ativar a 9.4.16; host caiu do Tailscale ANTES do clique no menu Energia - prova final da F2 (menu Reiniciar na 9.4.16) PENDENTE do host voltar.
- /tmp do sandbox foi limpo no meio da sessao: os PNGs das provas intermediarias (lidos e registrados aqui) se perderam antes da copia; restaram os da fixture 30 (copiados p/ aceite/provas/). Os originais existem no /tmp do HOST - recuperar quando ele voltar.
- NOTAS-127.md escrito.
