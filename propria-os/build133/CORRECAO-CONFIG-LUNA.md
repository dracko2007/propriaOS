# Correção — Configurações no Luna vira "Painel de Controle" (apps 9.3.31)

Item do dono (2026-12-06 15:33): *"No preview que mandei tinha
configuração abria uma janela com todos as configurações."*
FALHA confirmada no aceite da build133 (provas
`aceite/provas/f1-rev-B-config-direto.png` e
`f1-sim-programas-config.png`): no modo Luna, o índice do app
Configurações era o painelzinho escuro do modo UX — lista de
texto sobre o fundo do tema, sem cara de janela Luna.

## O que mudou (só `comp-apps/opt/propria/apps/configuracoes.propria`)

- Nova `montar_indice_luna()`: janela **"Painel de Controle"**
  (660×470) no idioma visual do preview e da sessão Luna —
  faixa de título em `gradiente` `#3f8cf3→#245edb` com o ícone
  de engrenagem e os dois rótulos brancos; corpo **branco** com
  as **seis seções numa tela só**, em grade 2×3 de itens grandes
  (ícone 48×48 + título em `#14346b` + descrição em duas linhas);
  rodapé em gradiente com **[Fechar]** vermelho (`botao_cor`,
  como o popup Data e Hora da sessão). A moldura da janela
  (título em gradiente, cantos arredondados, 3 botões) é a do
  tema IceWM Luna, como em todas as janelas do sistema.
- Cada item abre a seção de hoje, sem nenhuma mudança nelas;
  [Voltar] de qualquer seção remonta o índice — já no formato
  Luna. O atalho `abrir-config.txt` (ex.: clique direito no
  relógio → Data e Hora) não passa pelo índice e não mudou.
- **Modo Propria UX intocado**: `montar_indice()` só ganhou o
  desvio no topo; com `interface` ≠ `luna`, o índice é
  byte-a-byte o de antes (provado na verificação local).

## Como o app decide o modo

O mesmo de sempre: `ler_conf()` lê `dados/.config/ux.conf` e o
fluxo principal copia `conf["interface"]` para
`interface_escolhida` (a mesma chave que a seção Aparência
grava ao trocar a interface). `montar_indice()` testa
`interface_escolhida == "luna"` → `montar_indice_luna()`;
senão, o índice antigo. Nenhuma chave nova, nenhum arquivo novo
de estado.

## Ícones

- Existentes: Aparência → `icones/luna/config.png` (a engrenagem
  do próprio Painel de Controle do menu); Drivers →
  `icones/dispositivos.png` (a pastilha do Gerenciador).
- **Novos, desenhados nesta correção** (48×48, estilo simples e
  chapado do conjunto Luna, paleta `#245edb/#3f8cf3/#14346b`),
  dentro da própria árvore de apps, sem colisão de nomes com o
  componente desktop: `icones/relogio.png` (Data e Hora),
  `icones/impressora.png` (Impressoras), `icones/wifi-luna.png`
  (Rede e Wi-Fi), `icones/energia-luna.png` (Energia). Os
  `wifi.png`/`bateria.png` do conjunto principal são glifos
  brancos (feitos para fundo escuro) — sumiriam no corpo claro.

## Aridade (a classe do crash do dono)

Despacho conferido na fonte do motor 9.15 (`comp-motor/propria.c`):
`area_clique` chama o callback **sempre com 1 argumento** (o texto
guardado) e também no soltar/arrastar; `botao`/`botao_cor` chamam
com **0**; `lista` com **1**; `temporizador` com **0**.

- Novo handler `ao_abrir_secao_luna(nome)` — 1 parâmetro ✓ e com
  o filtro `clique_tipo() != 1` (o soltar do mesmo clique não
  redispara sobre a janela da seção), como nos handlers da
  sessão Luna.
- [Fechar] do rodapé usa o `ao_fechar_app()` existente (0
  parâmetros) via `botao_cor` ✓. `imagem()` sem callback (6
  argumentos) — a área de clique por cima é quem recebe o clique.
- Auditoria automática do arquivo inteiro: **57 registros de
  callback conferidos, 0 desencontros** (48 botao, 2 area_clique,
  1 botao_cor, 4 lista, 2 temporizador).

## Verificação local (sem o guest — ele estava com o aceite)

Motor 9.15 compilado da fonte da build133 só para o teste,
Xvfb 1366×768, cliques sintéticos (XSendEvent na janela-folha):

- Índice Luna renderiza completo (faixa, 6 itens com ícone e
  descrição, rodapé com [Fechar]) — foto
  `correcao-config-luna/local-luna-painel.png`;
- clique em **Data e Hora** abre a seção; **[Voltar]** volta ao
  Painel de Controle Luna;
- clique em **Impressoras** abre a seção (ramo "CUPS não
  instalado" no ambiente de teste, sem os scripts de serviços);
- **[Fechar]** do rodapé do índice encerra o app; **[Fechar]**
  de uma seção encerra o app;
- com `interface=ux`, o índice é o painel escuro de antes e o
  clique em Energia abre a seção — foto
  `correcao-config-luna/local-ux-indice-intacto.png`.
- Log do app limpo em todas as corridas (sem erro de aridade).

Ressalva do ambiente local: no Xvfb sem compositor, os pixels
transparentes dos PNGs pintam de preto atrás dos glifos (o mesmo
que o programa `teste-icone-alfa.propria` da F4 mostra aqui). É o
caminho de alfa do ambiente de teste, não do app — o painel usa o
mesmo `imagem()` do menu Iniciar Luna, cujas fotos no guest
mostram os ícones em cor sobre o fundo claro. A foto decisiva é a
do reteste no guest (abaixo), junto do item de alfa da F4.

## Staging regerado

`empacotar-v29.5.py` adaptado (apps 9.3.30 → **9.3.31**) e rodado:

- **manifesto v29.5 novo: sha256
  `373f4a814e3c8910c1571ac60151b1fcaf26c665b2c7edac758f48606dcbda09`**
  (o anterior era `667118f9…`), anterior = v29 `73343724…`,
  walk link `manifesto-29.json` byte-exato conferido;
- apps **9.3.31** (`apps-9.3.31.tar.gz` sha256 `84fd1050…`,
  129.181 B — conteúdo conferido == árvore comp-apps, com
  `versao.txt` 9.3.31 e os 4 ícones novos);
- motor 9.15, shell 9.5.12, desktop 9.4.26 regerados das árvores
  **inalteradas** (conteúdo == árvores, conferido por diff);
  servicos 9.4.30 byte-exato da v29 (assert do script);
  assinatura verificada com a chave pública pelo próprio script.
- **Nada publicado.**

## A foto que o reteste no guest precisa tirar

No guest limpo com a v29.5 aplicada, em sessão **Luna**
(1366×768, desktop Luna visível ao fundo):

1. abrir o menu Iniciar Luna → **Painel de Controle** (e, numa
   segunda abertura, **Todos os programas → Configurações**) e
   fotografar a janela aberta: moldura Luna do IceWM (título
   "Painel de Controle" em gradiente, 3 botões), faixa azul,
   corpo claro com os **6 itens e seus ícones em cor** (sem
   quadrados pretos), rodapé com [Fechar];
2. clicar **Data e Hora** e fotografar a seção aberta (a sessão
   continua viva); [Voltar] e fotografar o Painel de Controle
   Luna de novo;
3. clicar **[Fechar]** do rodapé e confirmar que o app encerrou
   sem pacote de crash em `dados/.sistema/crashes/`.

## Observação fora do escopo (só registro)

`caixa_arredondada()` no motor espera **(janela, x, y, larg, alt,
RAIO, cor_fundo, cor_borda)** — é o que a GUI.md documenta e o que
os apps do pacote do dono usam. Mas os portes da build129 em
`comp-apps` (`bloco_de_notas.propria`, `calculadora.propria`) e o
popup Data e Hora do desktop chamam na ordem (fundo, borda, raio)
— com o motor atual isso zera o raio e desloca as cores. Não
corrigi aqui (fora do item); fica para o juiz decidir se vira
frente própria.
