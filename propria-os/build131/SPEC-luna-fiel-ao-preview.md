# Build131 — Luna fiel ao preview do dono (correção da v27)

**Ordem do dono (2026-12-06 08:17–08:18 JST):** "o que quero é igual o preview que te
enviei do último luna — menu iniciar, bordas arredondadas e tudo mais."
A referência ÚNICA é a foto `preview/preview_desktop_xp.png` do pacote dele
(cópia local: `~/workspace/propria-os/tema-luna-dono/propriaOS-xp-luna/preview/`,
mais `preview_icones_xp.png`). A v27 (build129) portou o tema, mas o resultado
visual ficou longe do preview — esta rodada alinha o modo Luna à foto, item a item.
Base: v28 publicada (o Luna mora no desktop 9.4.21; nada de servicos/motor muda
por desenho — se o motor precisar de algo, justificar no NOTAS). Pacote alvo: **v28.5**.

## Diferenças medidas (preview × v27 no guest)

1. **Menu Iniciar** — preview: menu XP grande, cabeçalho azul em gradiente com a
   foto do usuário e "Propria OS"; coluna esquerda BRANCA com os apps fixos
   (Navegador, Bloco de Notas, Calculadora, Terminal, Explorador de Arquivos,
   Fotos e Vídeos, Painel do NAS, Central de apps) e "Todos os programas ▸" no pé;
   coluna direita azul-clara com os lugares (Meus Documentos, Meu Computador,
   Painel de Controle, VPN, Compartilhar, Monitor, Saúde, Instalar o Propria OS,
   Executar...); rodapé com **[Fazer logoff] laranja** e **[Desligar o computador]
   vermelho**. v27: um painel escuro pequeno com meia dúzia de itens e botões
   Energia/Todos os programas — NÃO é o menu do preview. **Refazer o menu do Luna
   igual à foto**, com os destinos reais de hoje (os nomes canônicos não mudam;
   Fazer logoff = Sair pela trilha de energia; Desligar o computador = o fluxo de
   energia com confirmação — nunca poweroff cru).
2. **Barra de tarefas** — preview: barra azul Luna com gradiente/brilho, botão
   Iniciar verde com a bandeirinha, botão **Janelas**, botões das janelas abertas,
   bandeja com o conjunto de ícones (wifi, som, USB, brilho, bateria, escudo) e
   **relógio empilhado** (hora sobre a data). v27: barra azul chapada, texto
   "VPN off" no meio, relógio numa linha só. **Refazer a barra do Luna igual à
   foto** — mantendo por baixo os comportamentos da v26 (painel quick-settings ao
   clicar na bandeja, filtros de clique, slots de janela sem remontagem).
3. **Ícones da área de trabalho (modo Luna)** — preview: **Meu Computador,
   Meus Documentos, Lixeira** (ícones XP). v27: o conjunto atual (Arquivos,
   Firefox, Raiz, Torrent...). No modo Luna, a área de trabalho mostra os três do
   preview, com destinos reais (Meu Computador → visão do computador no gerenciador
   de arquivos; Meus Documentos → pasta de documentos; Lixeira → lixeira real).
   O modo Propria UX não muda.
4. **Bordas arredondadas e janelas** — preview: janelas com cantos arredondados e
   barra de título em gradiente Luna (inclusive as janelinhas do sistema, ex. o
   popup **Data e Hora** com botões Segundos/Data/Mais.../Fechar). No Luna, as
   janelas/painéis desenhados pelo sistema usam `caixa_arredondada`/`gradiente`
   do motor 9.14 nesse espírito, e o tema IceWM XP-Luna fica aplicado de verdade
   às janelas enquadradas. O popup **Data e Hora** ao clicar no relógio entra
   como no preview (sem matar o quick-settings da bandeja, que é da v26).
5. **Ícones do menu e da bandeja**: os do pacote dele (pasta luna/), como no
   preview_icones_xp.png — conferir um a um contra a foto.

## O que NÃO muda
- Modo Propria UX: pixel a pixel o de hoje.
- Comportamentos provados: fluxo de energia com log por último, painel
  quick-settings, filtros de clique (clique_tipo), vigia de popups, troca de
  interface nos dois sentidos (a troca continua nas Configurações).
- Nomes canônicos dos apps (os rótulos XP são só de exibição, como na v27).

## Aceite (guest, rig) — a foto do preview ao lado das fotos do guest
1. Boot no Luna: área de trabalho com os 3 ícones XP + Bliss.
2. Menu Iniciar aberto: foto comparável à do preview (duas colunas, cabeçalho,
   rodapé laranja/vermelho) — e os botões funcionam (logoff volta ao login;
   desligar abre a confirmação de energia).
3. Uma janela de app aberta: moldura Luna + cantos arredondados visíveis.
4. Barra: Janelas, slots das janelas abertas, relógio empilhado; clique no
   relógio abre o Data e Hora; clique na bandeja abre o quick-settings (v26).
5. Volta ao Propria UX: tudo como hoje (regressão zero).
