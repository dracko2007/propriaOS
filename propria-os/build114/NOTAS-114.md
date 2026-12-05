# Build114 — a UI do dono (Atualizador OTA) empacotada e publicada via OTA (manifesto v12)

Data: 2026-12-03 (JST). Origem: pacote do dono descompactado em
`~/workspace/propria-os/ui-dono/` (app `atualizador.propria`, 9 ícones PNG
64×64 e o motor `propria-ui-fluent.c`). Trabalho sobre cópias em
`build114/comp-apps` e `build114/comp-desktop`; builds 106–113 intocadas.

## ⚠️ DESTAQUE — coordenação de versão do desktop (ler antes de finalizar a v13)

- O conjunto pendente da build112 (futura **v13**) contém um desktop **9.4.3**
  (= base 9.4.2 + chamada da biblioteca de brilho).
- A verificação (d) concluiu que a lista de apps do desktop é **estática**,
  logo esta rodada precisou subir o desktop na v12 — e, pela coordenação
  recebida, usou **9.4.4** (NÃO 9.4.3): base 9.4.2 + entrada do Atualizador
  no menu Iniciar.
- **A finalização da v13 precisa rebasear o desktop dela**: aplicar a
  mudança do brilho (9.4.3) SOBRE a árvore da 9.4.4 desta build (que já tem
  a entrada do Atualizador) e subir a versão para além de 9.4.4, sem
  colisão. As duas mudanças são ortogonais (brilho = bandeja/sessão;
  Atualizador = `escolher()`/`ao_clicar_icone()`/`ao_iniciar()` do menu).
- Âncora da cadeia para a v13: o manifesto v12 publicado tem sha256
  **`31b93e5e0862efff9c7df7de289f04c1024266381025b40a87095936dd19bac2`**
  (é o campo `anterior` do manifesto final da v13, conforme o
  PENDENTE.md da build112).

## Entregáveis

- **apps 9.3.7** — `pacotes/apps-9.3.7.tar.gz`
  sha256 `e9d8e243f86e5794bc02d1b392af52d3c2ed769e3a6787a1c9c1217f16806253`
  = árvore extraída do tarball embarcado apps-9.3.6 (a verdade de campo;
  a árvore de trabalho build110/comp/apps é a cópia pré-correção do S2)
  + `opt/propria/apps/atualizador.propria` (cópia adaptada, ver abaixo)
  + os 9 ícones do dono em `opt/propria/icones/`.
- **desktop 9.4.4** — `pacotes/desktop-9.4.4.tar.gz`
  sha256 `539d24451d611ee4f8ebc010d5fb6a6663fe562bc4dd0cf83bdad138e3ad3104`
  = tarball embarcado desktop-9.4.2 (conferido idêntico à árvore
  build111/comp-desktop) + entrada do Atualizador no menu.
- **Manifesto v12** — `anterior` = sha256 da v11
  (`d88666f90fb3f595fc0cb22526d4ba607ed9e6586516b65a7d9aa48c6a4f9223`);
  apps 9.3.7 e desktop 9.4.4 novos; motor 9.6, shell 9.5.8 e
  servicos 9.4.8 herdados da v11. Assinado com
  `openssl pkeyutl -sign -rawin` (chave privada só na pasta
  `assinatura/`) e **verificado com a chave pública**
  ("Signature Verified Successfully"; a pública confere com a embutida
  na imagem). Publicado em `~/workspace/propria-os/build100/repo`
  (manifesto + .sig + os 2 tarballs); backup da v11 em
  `build114/repo-v11-backup/` (sha conferido: `d88666f90f…`).
- **Conjunto GitHub preparado** em `~/workspace/propria-os/github-ota/v12/`:
  `manifesto.json`, `manifesto.json.sig`, `apps-9.3.7.tar.gz`,
  `desktop-9.4.4.tar.gz` (nomes exatos; hashes conferidos). O upload
  para a Release `ota` é da conversa principal.

## Verificações obrigatórias

### (a) Parse e execução no motor corrente 9.6

Motor de prova: binário 9.6 **puro**, compilado nesta rodada a partir
de `motor-c/propria-9.6.c.bak` (2.853 linhas; `--versao` → "Propria
9.6") com as flags do `compilar.sh` — o binário embarcado no
motor-9.6.tar.gz é musl e não executa neste host glibc, e o
`motor-c/propria-c` da árvore já é o 9.7 da build112.

O fonte ORIGINAL do dono **não roda no motor oficial 9.6**: ele foi
escrito no dialeto do motor fluent dele. Quatro incompatibilidades
achadas e corrigidas na cópia empacotada (detalhe na seção
"Adaptações"), todas provadas com sondas mínimas no motor 9.6:

1. `Erro: linha 238: caractere inesperado: ;` — o lexer oficial não
   aceita `;` como separador (linhas 238/276 do original; os `;` das
   linhas 182/194 são dentro de strings Python e são legítimos).
2. `Erro: linha 59: esperado {` — a forma `tentar { } erro e { }`
   **não faz parte da gramática**: `e` é a palavra-chave lógica
   ("esperado OP, veio Token(E,'e')" no motor de referência) e
   **qualquer** nome após `erro` quebra o parse — inclusive a
   correção que o dono aplicou na cópia dele, `erro err { }`
   (provado aqui: exit 1, "esperado {"). A forma da SPEC é
   `tentar { ... } erro { ... }`, sem variável; o texto do erro fica
   na variável pré-definida `mensagem_erro` (provado no 9.6:
   `erro { mostre "capturado: " + mensagem_erro }` imprimiu o erro
   capturado). **Correção do dono + ajuste de forma exigido pela
   gramática**: as 5 ocorrências viraram `erro {` — o app não usa a
   variável do erro em nenhum dos 5 blocos (conferido na leitura),
   logo o comportamento é idêntico. ⚠️ A cópia do outro PC / o zip
   do dono ainda carregam a forma quebrada (`erro err`); ele precisa
   corrigir lá também na próxima vez que editar o app.
3. `senao se` também não existe no parser oficial ("esperado {";
   o código embarcado nunca usa) — a cadeia do `tique_progresso`
   foi reescrita como `se` aninhado em `senao`, textos intactos.
4. `resto_depois` (5 chamadas) e `contem_txt` (1 chamada) **não são
   builtins nem estão definidos no app** — são helpers do shell
   (`propria_os.propria`). Sondas no 9.6: "funcao nao definida"
   para ambos. É a mesma classe do defeito do aceite S2 da
   build110 (lá, o `configuracoes.propria` morria ao exibir o
   resultado do Wi-Fi); aqui, o campo do repositório nunca
   carregaria, os textos de progresso nunca apareceriam e a
   confirmação do rollback morreria DEPOIS de executar a cópia.

Depois das adaptações, o app **abre e funciona** no 9.6 sob Xvfb
(screenshots lidos em `build114/scratch/`):

- `app-adaptado2.png` — janela no tema oceano, campo do
  repositório preenchido a partir do `atualizar.conf`
  (`ler_repo()` + `resto_depois` operantes).
- `app-adaptado3.png` — após a adaptação 4 (abaixo): "Estado OTA:
  Sistema estavel | boots-falhos: - | Assinatura: Ed25519" e os 5
  componentes "ativo X (imagem, img X) | repo: - [atual]".
- `tour1-detalhe.png` — clique na lista seleciona o componente e o
  detalhe responde ("Detalhe [shell]: ativo=9.5.8 | rollback=nao |
  sem manifesto carregado").
- `tour5-historico.png` — "Historico / Log" abre a janela de info
  com a corrente de manifestos e o ota.log do fixture.

Adaptação 4 (exibição/estado, achada pelo screenshot 2):
`carregar()` de arquivo inexistente devolve `""` no 9.6 (NÃO
levanta erro — provado por sonda), então o sentinela `"-"` de
`versao_arq()` nunca disparava: sem `pendentes.json` o app dizia
"Pendente p/ proximo boot" e componente só da imagem aparecia
"ativo (disco, img X)" sem versão. Correção mínima na própria
`versao_arq()`: `""` também vira `"-"`. Nenhuma ação destrutiva
dependia disso (o rollback real reconfere via shell e cai na
mensagem de "nenhum backup").

Diff completo original × empacotado:
`build114/logs/atualizador-original-vs-empacotado.diff` (152
linhas). O original em `ui-dono/` está **intocado**.

### (b) Compatibilidade do pendentes.json — COMPATÍVEL, sem adaptação

O aplicador de boot (`sistema/ota/aplicar.py`, fundação da imagem)
lê `pendentes/pendentes.json` e usa só `componentes[nome].arquivo`
(tarball ao lado no mesmo diretório; exige `versao.txt` dentro do
pacote). O worker do app escreve exatamente
`{versao, componentes:{nome:{arquivo, versao}}}` e copia os
tarballs conferidos (sha256 × manifesto) para `pendentes/` — o
mesmo formato que o atualizador do shell grava
(`plano[nome] = {"arquivo", "versao"}`). Diferenças de
comportamento (não de formato), registradas:

- O shell encena incrementalmente e só remove parciais da própria
  execução; o app apaga `pendentes/` inteiro e grava um plano
  completo novo — mas só DEPOIS de baixar e conferir tudo (falha
  no meio não toca no plano anterior). "O plano mais novo vence."
- O botão Rollback do app copia `anteriores/*` →
  `componentes/` na hora e pede reboot, sem passar pelo contador
  de boots-falhos do `aplicar.py` (que é o caminho do shell).
  Desenho do dono; documentado, não alterado.

### (c) Ancoragem de manifestos — mesmo esquema, sem conflito destrutivo

O worker do app ancora igual ao shell: copia o manifesto
verificado para `dados/.sistema/manifestos/<versao>.json` e
acrescenta a linha `<versao>.json=<sha256>` em `indice.txt`
(mesmos nomes e formato que `propria_os.propria` usa). A cópia é
byte a byte o manifesto cuja assinatura Ed25519 e cujos sha256 de
pacotes o worker conferiu — a conferência de corrente do shell
(`conferir_guardados`) lê esses arquivos sem estranhar.

Ressalva honesta: o app **não** valida a corrente (campo
`anterior`) antes de ancorar, como o shell faz. Se o app for
usado para SALTAR uma versão de manifesto (ex.: ancorar a v12
numa máquina cujo último ancorado é a v10), a corrente local fica
com um elo faltando e o `atualizar` do shell passa a abortar em
voz alta ("elo quebrado") nas execuções seguintes — falha
visível e não destrutiva, mas registrada. Na progressão normal
(v11 → v12), nenhum conflito.

### (d) Exposição no desktop — lista ESTÁTICA; entrada adicionada (desktop 9.4.4)

A sessão (`desktop_sessao.propria`, componente desktop) NÃO
varre `opt/propria/apps/`: os apps são uma lista estática em três
lugares — `escolher()` (nome → comando), `ao_clicar_icone()`
(nome do PNG → app) e `item_menu()` em `ao_iniciar()`. Edições
nesta build, no mesmo padrão dos outros 14 itens:

- `escolher()`: `"Atualizador"` →
  `lancar("Atualizador", "./propria-c apps/atualizador.propria")`
- `ao_clicar_icone()`: `atualizador.png` → `escolher("Atualizador")`
- `ao_iniciar()`: `item_menu(10, 318, "atualizador.png",
  "Atualizador")`; menu cresce de 376 → 416 px e a seção
  "Energia e sessão" desce 40 px (rótulo 324→364, botões
  344→384), com o comentário de geometria atualizado.

Ícones: confirmado que `opt/propria/icones/` **é** o caminho que
o desktop usa (`imagem(janela_menu, "icones/" + icone, …)`; os
PNGs atuais moram no componente desktop nesse caminho). Os 9
PNGs do dono foram empacotados no componente **apps** nesse
mesmo caminho (o layout do zip dele), sem colisão de nomes com
os 14 ícones do desktop. O menu IceWM de contingência
(`etc/icewm/menu`) ficou intocado de propósito: ele não lista
nenhum outro app Propria (só Firefox/Arquivos/Terminal/NAS).

Prova visual (Xvfb, motor 9.6, sessão em modo de teste):
`sessao944-barra.png` (barra completa) e `sessao944-menu.png` —
o menu Iniciar abre com os 15 itens + **Atualizador** com o
ícone do dono (setas circulares azuis), seção de energia
reposicionada e geometria fechando exata sobre a barra.

### (e) Builtins usados × motor 9.6

Conferência por grep contra o fonte do 9.6
(`propria-9.6.c.bak`): presentes — janela, rotulo, campo, botao,
lista, valor, mudar_texto, ao_enviar, temporizador, mostrar,
fechar, tema, carregar, salvar, executar_cmd, de_json, dividir,
aparar, tem_chave, comeca_com, tamanho, adicionar, termina_com,
texto, numero, imagem, posicao, area_clique, ambiente. Ausentes
— só `resto_depois` e `contem_txt` (helpers do shell), tratados
na adaptação 1. Nenhum uso de `cartao()`/`barra_progresso()`/
`mudar_progresso()` no app — ele roda no motor oficial sem as
primitivas fluent.

## Adaptações na cópia empacotada do app (resumo)

Todas mínimas, comentadas no próprio arquivo (bloco "build114"
após as constantes) e no diff salvo. Comportamento e textos do
dono preservados; o original não foi tocado.

1. Definições de `resto_depois()` e `contem_txt()` copiadas do
   shell (semântica idêntica) — precedente: correção do S2 na
   build110.
2. Dois blocos de uma linha com `;` viraram blocos multilinha.
3. `erro e {` → `erro {` (5×) e cadeia `senao se` → `se`
   aninhado — forma exigida pela gramática oficial.
4. `versao_arq()`: `""` de `carregar()` também vira `"-"`.

## propria-ui-fluent.c — caracterizado, NÃO compilado, NÃO empacotado

- 2.961 linhas; cabeçalho "Propria v9.5" — base **anterior ao
  9.6 oficial** (2.853 linhas) e ao motor atual 9.7 (3.275
  linhas). O `--versao` do fork imprime "Propria 9.6", mas é a
  numeração do fork: o conteúdo diverge do 9.6 oficial (que
  trouxe o cancelamento de timers ao fechar janela, build106).
- Extras do fork: `cartao()`, `barra_progresso()` e
  `mudar_progresso()` — 17 menções aos três nomes; despacho em
  2705/2722/2739 sob o comentário "GUI v9.6 (Fluent / Ubuntu)";
  tipos de widget novos 7 (cartao) e 8 (barra_progresso).
- O restante confere com a base oficial: sha256, area_clique,
  janelas_abertas, ativar_janela, painel, tela, numero presentes
  com as mesmas contagens do 9.6 oficial. É também o dialeto
  dele que explica as divergências de sintaxe do app (`;`,
  `erro e`, `senao se`).
- Futuro: portar os 3 builtins SOBRE o motor corrente (9.7+),
  nunca publicar o fork como linha paralela de motor — um
  manifesto posterior o sobrescreveria.

## Parciais honestos

- **Smoke em guest NÃO executado nesta rodada.** Na checagem
  final nenhum QEMU estava rodando (build112 concluída, slot
  livre, ISO 9.1.3 presente) — o salto foi uma decisão de
  escopo: as provas desta rodada são estáticas + motor 9.6 real
  sob Xvfb com screenshots lidos, e a mecânica OTA da v12 é a
  mesma das v10/v11 (provadas em guest e, a v10, em hardware
  real). Recomendado: aceite em guest da v12 no padrão
  build111/113 antes do upload ao GitHub, ou a puxada do dono
  no hardware real como prova.
- O **worker** do app (baixar/verificar/encenar) foi conferido
  estaticamente contra `aplicar.py` e o atualizador do shell;
  não foi executado ponta a ponta (ele usa caminhos absolutos
  `/opt/propria/...` e a chave pública embutida, não exercitáveis
  neste sandbox). Os botões "Verificar Agora"/"Baixar e
  Preparar" não foram clicados no Xvfb.
- Diálogos de confirmação (Reiniciar/Rollback) e o clique no
  item Atualizador do menu não foram exercitados por clique no
  Xvfb sem gerenciador de janelas (a geometria de hitbox ali se
  mostrou imprecisa — vários cliques documentados erraram por
  ~22 px); parse, renderização, seleção na lista e a janela de
  Histórico foram exercitados de verdade.
- A prova em hardware real (o notebook puxando a v12 e abrindo
  o Atualizador pelo menu) é do dono, como nas rodadas
  anteriores.
