# Propria: Interface gráfica (GUI até o motor 9.18)

Primitivas gráficas do **motor C** para escrever interfaces 100% em
código `.propria`. O desenho é o do Python com Tk: a linguagem comanda
(telas, menus, lógica), o motor desenha — por baixo, Xlib puro, sem
nenhum toolkit externo.

> **Divergência de versão:** a GUI existe **só no motor C**
> (`Propria 9.18`). Os motores em Python (VM e árvore) e o
> `motor.propria` continuam na **v8.1** e não conhecem estas funções:
> um programa com `janela()` rodado neles falha com "funcao nao
> definida". A cobertura completa e atualizada das primitivas
> (9.14 em diante, contenção de erro em callback da 9.17 e as
> novidades da 9.18, como `erros_x()` e o teto de 10000 itens
> por lista) está na seção 5.9 do `Manual-Propria.md`.

Histórico: **v9.0 (passo 1)** — janela, rótulo, botão, mostrar,
fechar. **v9.1 (passo 2)** — campo de texto, lista, `mudar_texto`,
`valor`, `temporizador` e janelas múltiplas num laço só.
**v9.2 (passo 3)** — `posicao()` e o protótipo do desktop em
Propria (`apps/desktop_gui.propria`).
**v9.3 (passo 4)** — `imagem()`: PNG/JPEG do disco, escalados,
desenhados na janela — a peça do app Fotos e Vídeos.
**v9.4 (Propria UX)** — texto com **Xft** (UTF-8 antialiased,
fallback CJK por glifo e fallback core se o Xft falhar),
`tela()` (tamanho real da tela), `tema()` (paleta em runtime) e
`painel()` (janela-barra: classe propria-barra; a camada Dock vem do winoptions do IceWM).

## As primitivas

| Função | O que faz | Retorna |
|---|---|---|
| `janela(titulo, largura, altura)` | Cria uma janela (ainda invisível) | id da janela (inteiro) |
| `rotulo(janela, texto, x, y)` | Texto fixo na posição (x, y) | id do elemento |
| `botao(janela, texto, x, y, funcao)` | Botão clicável; o tamanho vem do texto (mín. 80×30) | id do elemento |
| `rotulo_cor(janela, texto, x, y, cor_texto)` | Texto fixo com cor própria (hex `"#rrggbb"`) — v9.14 | id do elemento |
| `botao_cor(janela, texto, x, y, cor_fundo, cor_texto, funcao)` ou `botao_cor(janela, texto, x, y, largura, altura, cor_fundo, cor_texto, funcao)` | Botão com cores próprias: degradê vertical, borda arredondada, hover e pressionado — v9.14 (a forma com largura/altura é a dos apps do pacote Luna) | id do elemento |
| `caixa(janela, x, y, largura, altura, cor)` | Retângulo sólido desenhado no fundo da janela — v9.14 | id do elemento |
| `gradiente(janela, x, y, largura, altura, cor_topo, cor_base)` | Retângulo com degradê vertical desenhado no fundo da janela — v9.14 | id do elemento |
| `caixa_arredondada(janela, x, y, largura, altura, raio, cor_fundo, cor_borda)` | Retângulo arredondado no fundo da janela; `cor_borda` `""` = sem borda — v9.14 | id do elemento |
| `campo(janela, x, y, largura)` | Campo de texto de uma linha (altura fixa 28) | id do elemento |
| `ao_enviar(campo, funcao)` | Registra a função chamada quando apertam Enter no campo | — |
| `lista(janela, itens, x, y, largura, altura, funcao)` | Lista de textos; clicar seleciona e chama a função com o item | id do elemento |
| `adicionar_item(lista, texto)` | Acrescenta um item ao fim da lista (e redesenha) | — |
| `valor(elemento)` | Campo: o texto atual. Lista: o item selecionado (ou `""`) | texto |
| `mudar_texto(elemento, texto)` | Troca o texto de um rótulo ou o conteúdo de um campo, redesenhando | — |
| `temporizador(milissegundos, funcao)` | Chama a função a cada intervalo, dentro do `mostrar` | — |
| `mostrar(janela)` | Exibe as janelas e roda o laço de eventos até a última fechar | — |
| `fechar(janela)` | Fecha a janela | — |
| `posicao(janela, x, y)` | Move a janela para (x, y) da tela (antes ou depois de exibida) | — |
| `imagem(janela, caminho, x, y, largura, altura)` | Carrega um PNG ou JPEG do disco, escala para a caixa e desenha | id do elemento |
| `imagem(janela, caminho, x, y, largura, altura, funcao)` | Idem, e clicar na imagem chama a função **com o caminho** | id do elemento |
| `tela()` | Tamanho real da tela (root window) | dicionário `{largura, altura}` |
| `tema(fundo, botao, texto)` | Troca a paleta (hex `"#rrggbb"`) dos elementos seguintes e dos redesenhos; a borda acompanha a cor do texto. Chamar **antes** de criar as janelas | — |
| `painel(janela)` | Marca a janela como **barra**: classe WM `propria-barra`/`PropriaBarra` (o winoptions do IceWM põe essa classe na camada Dock). Sem `_NET_WM_WINDOW_TYPE_DOCK`: medido, o IceWM move janelas com esse tipo para a borda superior. Chamar logo após `janela()`, antes do `mostrar()` | — |

- Coordenadas em pixels, a partir do canto superior esquerdo da janela.
- Fundos e cores por elemento (v9.14, porte Luna): `caixa`, `gradiente` e `caixa_arredondada` desenham na janela, atrás dos rótulos, na ordem de criação; `rotulo_cor`/`botao_cor` dão cor própria a texto e botão; `area_clique` aceita um 8º argumento opcional `cor_hover` (hex) — com ele, a área ganha realce arredondado ao passar o mouse e ao pressionar. Passar o mouse **nunca** chama função da linguagem: hover/pressionado são só estado visual do motor.
- Cores do tema: o padrão é o azul-escuro `#1e3a4c` (a cor do
  Propria OS), texto claro, botões em azul `#2f5d75`, borda clara —
  e desde a v9.4 a paleta muda em runtime com `tema()`.
- Texto (v9.4): desenhado com **Xft** (`XftDrawStringUtf8`, fonte
  DejaVu Sans via fontconfig): UTF-8 de verdade, antialiased.
  Caracteres fora da fonte principal (ex.: japonês) são desenhados
  com a fonte de fallback Noto Sans CJK, por trecho. Se a fonte
  Xft não abrir, o motor volta à fonte core `fixed` com conversão
  Latin-1 (comportamento pré-9.4) — a sessão nunca quebra por
  fonte.
- Os **ids de elemento são globais** (não repetem entre janelas) desde
  a v9.1 — é o id que `valor`, `mudar_texto`, `ao_enviar` e
  `adicionar_item` recebem.

## Imagem (v9.3)

- Formatos: **PNG** e **JPEG** (libpng + libjpeg-turbo), detectados
  pela assinatura do arquivo. A imagem é decodificada uma vez, na
  criação, escalada para a caixa `largura × altura` com o vizinho
  mais próximo e redesenhada a cada Expose — o arquivo não é relido.
- O caminho segue a mesma regra de confinamento do `carregar()`/
  `salvar()` (dentro da pasta base). Arquivo inexistente, formato
  inválido ou caminho fora da base = **erro da Propria**, capturável
  por `tentar/erro` — nunca derruba o motor.
- O 7º argumento opcional é o nome de uma função chamada **com o
  caminho** quando clicam na imagem (é o clique das miniaturas do
  app Fotos). Sem ele, a imagem é só desenho.
- Limites: imagens de até 20000×20000 px na origem; a caixa pode ter
  qualquer tamanho positivo. Sem transparência nesta versão (PNG
  com alfa é composto sem alfa — o canal é descartado na leitura).

## Janelas múltiplas (v9.1)

- `mostrar(janela)` exibe a janela indicada **e todas as outras
  janelas criadas** que ainda não foram exibidas, e roda um laço de
  eventos compartilhado.
- Fechar uma janela (no **X**, ou com `fechar()` num retorno de
  chamada) **não encerra as outras**: o `mostrar` só retorna quando a
  **última** janela exibida fecha.
- Uma janela criada dentro de um retorno de chamada, com o laço já
  rodando, é exibida na hora.
- Para mostrar janelas em sequência (uma depois da outra), crie a
  próxima depois que o `mostrar` anterior retornar.

## Campo de texto (v9.1)

- Clicar no campo dá o foco de teclado: a borda acende e o cursor de
  texto aparece no fim do conteúdo.
- As teclas digitadas (Latin-1) são anexadas ao fim; **Backspace**
  apaga o último caractere; **Enter** dispara a função do
  `ao_enviar`, se houver uma registrada.
- `valor(campo)` devolve o conteúdo atual; `mudar_texto(campo, "")`
  limpa o campo (é o que o botão Adicionar do exemplo faz).

## Lista (v9.1)

- `lista()` recebe uma lista da Propria com os itens iniciais (pode
  ser `[]`) e o nome da função de seleção.
- Clicar num item destaca a linha e chama a função **com um
  argumento**: o texto do item clicado — `funcao ao_escolher(item)`.
- Sem rolagem neste passo: cabem `altura / 19` itens visíveis; os que
  passarem da altura não aparecem e não são clicáveis.
- `adicionar_item` acrescenta ao fim (itens novos além da área visível
  seguem a mesma regra acima). `valor(lista)` devolve o item
  selecionado, ou `""` se nenhum.

## Temporizador (v9.1)

- `temporizador(1000, tique)` chama `tique()` a cada 1 segundo
  enquanto qualquer `mostrar` estiver rodando — é a peça dos relógios
  e dos "Situação:" que se atualizam com `mudar_texto`.
- Até **8 temporizadores**, intervalo mínimo de **10 ms**. O laço
  espera com `select()` até o próximo evento ou temporizador: sem
  girar a CPU.

## Os retornos de chamada (callbacks)

Neste motor, as funções da Propria **não são valores de primeira
classe**: elas vivem numa tabela global, registradas pelo nome quando
o comando `funcao` executa. Por isso as primitivas com retorno de
chamada recebem o **nome da função**, de duas formas equivalentes:

```propria
botao(tela, "Ligar", 24, 80, ao_ligar)      # identificador puro
botao(tela, "Fechar", 24, 130, "ao_fechar") # texto com o nome
```

O identificador puro só é aceito se for o nome de uma função já
definida; o motor converte para texto na hora da chamada. Se o nome
não existir, o registro falha na hora com
`<primitiva>(): funcao nao definida: <nome>` — erro cedo, não no
clique. Argumentos: `botao`, `ao_enviar` e `temporizador` chamam
**sem argumentos**; a `lista` chama **com um argumento** (o item).

## Exemplos completos

`apps/painel_gui.propria` (passo 1) — painel "Meu NAS" com rótulos e
dois botões; um grava um arquivo marcador via `salvar()` e o outro
fecha a janela pelo próprio retorno de chamada.

`apps/formulario_gui.propria` (passo 2) — formulário com campo,
botão Adicionar que joga `valor(campo)` na lista, seleção que imprime
o item e um contador de segundos via `temporizador` + `mudar_texto`:

```propria
funcao ao_adicionar() {
    seja t = valor(campo_nome)
    se tamanho(t) > 0 {
        adicionar_item(lista_itens, t)
        mudar_texto(campo_nome, "")
        mostre "adicionado: " + t
    }
}

funcao ao_escolher(item) {
    mostre "escolhido: " + item
    salvar("marcador-gui2.txt", item)
}

funcao tique() {
    contador = contador + 1
    mudar_texto(rotulo_cont, "Segundos: " + texto(contador))
    salvar("marcador-tempo.txt", texto(contador))
}

funcao ao_fechar() {
    fechar(tela)
}

seja contador = 0
seja tela = janela("Formulario", 460, 400)
rotulo(tela, "Nome:", 24, 20)
seja campo_nome = campo(tela, 24, 42, 300)
ao_enviar(campo_nome, ao_adicionar)
botao(tela, "Adicionar", 336, 41, ao_adicionar)
rotulo(tela, "Itens adicionados:", 24, 88)
seja lista_itens = lista(tela, [], 24, 108, 412, 118, ao_escolher)
seja rotulo_cont = rotulo(tela, "Segundos: 0", 24, 244)
botao(tela, "Fechar", 24, 280, ao_fechar)
temporizador(1000, tique)
mostrar(tela)
```

`apps/desktop_gui.propria` (passo 3) — o protótipo do desktop,
descrito na seção "O protótipo do desktop (passo 3)" abaixo.

Rodar (precisa de uma sessão gráfica, ou seja, `DISPLAY` definido):

```sh
./motor-c/propria-c apps/formulario_gui.propria
```

Sem tela, o programa falha com mensagem clara:
`Erro: linha N: nao consegui abrir a tela grafica (X11): verifique a variavel DISPLAY`.

## Limites do passo 2 (v9.1)

- Até 32 janelas, 128 elementos por janela, 8 temporizadores.
- Campo de uma linha só, sem cursor móvel: digita sempre no fim,
  Backspace apaga o fim, Delete não faz nada. Sem seleção de texto
  nem área de transferência.
- Lista sem rolagem (ver acima) e sem remoção de itens pela API —
  para "recomeçar" uma lista, feche e recrie a janela.
- (v9.4) O limite acima caiu: o texto é Xft/UTF-8 (ver acima). O
  conteúdo do campo segue guardado em UTF-8; a digitação segue
  Latin-1 pelo teclado, como antes.
- Sem redimensionamento dinâmico: os elementos ficam onde foram
  criados, mesmo se a janela mudar de tamanho.

## O protótipo do desktop (passo 3, v9.2)

`apps/desktop_gui.propria` é uma miniatura funcional do futuro
desktop do Propria OS, escrita 100% em Propria, estilo barra do
Windows XP:

- **Janela de trabalho** de 1280×800 no fundo do tema, com botões
  de ícone (Arquivos, Terminal) e um botão Encerrar.
- **Barra inferior**: uma janela própria de 1280×40 levada ao
  rodapé (y=760) pela `posicao()` — a peça que faltava, porque a
  `janela()` sempre cria em (0, 0). Na barra: o botão **Iniciar**
  à esquerda, o rótulo de estado "NAS pronto" e o **relógio** à
  direita, com data e hora (`DD/MM/AAAA  HH:MM:SS`, montados de
  `agora()` com `dividir`) atualizados a cada segundo por
  `temporizador` + `mudar_texto`.
- **Menu Iniciar**: clicar em Iniciar cria a janela do menu logo
  acima da barra (y=636) com uma `lista` de apps — Terminal,
  Firefox, Arquivos, Torrent (`firefox-esr` na WebUI 8080),
  Painel do NAS (8082), Monitor (`xfce4-taskmanager`). Clicar de
  novo em Iniciar fecha o menu; escolher um item lança o app e
  fecha o menu.
- **Lançamento destacado**: o `executar_cmd` espera o filho
  terminar, e um lançador não pode travar a barra esperando o
  Firefox fechar — por isso o app sobe com
  `executar_cmd(["/bin/sh", "-c", "<cmd> >/dev/null 2>&1 &"])`:
  o `sh` sai na hora e solta o app. (Sem shell para todo o resto;
  é só o destacamento do lançador.)
- **Modo de teste**: com `PROPRIA_DESKTOP_TESTE` definida no
  ambiente, nada é executado — cada lançamento grava o nome do
  app em `marcador-desktop.txt` e cada segundo grava o texto do
  relógio em `marcador-relogio.txt`. É o que o
  `testes/gui-v9/testar-gui3.sh` usa.

## Limites do passo 3 (v9.2)

- É um **protótipo de shell, não um gerenciador de janelas**: os
  apps lançados são clientes X comuns, sem moldura, sem mover/
  redimensionar e sem alternância — quem faz esse papel hoje é o
  IceWM. A pergunta "gerenciador próprio ou IceWM por baixo" é o
  passo 4.
- O menu é recriado a cada abertura; se ele for fechado por fora
  (botão X de um gerenciador de janelas), o estado interno não
  fica sabendo — o próximo clique em Iniciar tentaria fechar uma
  janela morta. Sem gerenciador (Xvfb, sessão crua) isso não
  acontece.
- Geometria fixa de 1280×800 pensada para o teste; a `posicao()`
  move a janela, mas nada lê o tamanho real da tela ainda.
- **Passo 4 (próximo)**: virar a sessão do OS — o `xinitrc` do
  Propria OS sobe o desktop em Propria, e decide-se o papel do
  gerenciador de janelas (IceWM por baixo da barra Propria ou
  gerência própria no motor).

## Testes automáticos (sem tela de verdade)

`testes/gui-v9/testar-gui.sh` (passo 1),
`testes/gui-v9/testar-gui2.sh` (passo 2),
`testes/gui-v9/testar-gui3.sh` (passo 3) e
`testes/gui-v9/testar-gui4.sh` (passo 4: `imagem()` com um PNG de 4
quadrantes coloridos e um JPEG de 2 metades gerados na hora, mais os
erros capturáveis) sobem os exemplos numa tela
virtual (Xvfb), interagem com xdotool (clique e digitação de
verdade) e conferem marcadores, saída e encerramento:

```sh
testes/gui-v9/testar-gui.sh             # motor normal
testes/gui-v9/testar-gui2.sh            # idem, passo 2
testes/gui-v9/testar-gui3.sh            # idem, passo 3 (desktop)
testes/gui-v9/testar-gui2.sh "$PWD/motor-c/propria-c-asan"  # ASan/UBSan
```

Resultado na v9.1: **PASSOU** nos dois scripts e nos dois binários
(normal e ASan/UBSan); as capturas ficam em `testes/gui-v9/tela.png`
e `testes/gui-v9/tela2.png`. Janelas múltiplas conferidas à parte:
fechar a janela B com a A aberta mantém o programa rodando; fechar a
última encerra o `mostrar` com saída limpa.

Resultado na v9.3: o `testar-gui4.sh` **PASSOU** no binário normal
e no ASan/UBSan — a captura `testes/gui-v9/tela4.png` foi lida e
confere: PNG com vermelho/verde/azul/amarelo nos quadrantes certos e
JPEG magenta/ciano nas metades certas, ambos escalados; arquivo
inexistente e formato inválido viraram erro capturável. Os testes
dos passos 1–3 seguem passando nos dois binários e a suíte
`./testar` segue 11/11.

Resultado na v9.2: o `testar-gui3.sh` **PASSOU** no binário normal
e no ASan/UBSan — barra conferida em (0, 760) com 1280×40, relógio
avançando entre duas leituras do marcador, menu em (0, 636),
clique em "Terminal" gerando o marcador e fechando o menu, e
encerramento limpo pelo botão Encerrar; os testes dos passos 1–2
seguem passando. Capturas lidas e conferidas:
`testes/gui-v9/tela3.png` (desktop com barra e relógio) e
`testes/gui-v9/tela3-menu.png` (menu Iniciar aberto).

## Gestos do mouse e medida de texto (v9.10, build125)

A rodada da tela da conversa da IA (build125 do Propria OS)
pediu duas coisas que a GUI não tinha: **arrastar** (para
selecionar texto com o mouse) e **medir texto** (para quebrar
linhas pela largura real, não por contagem de caracteres).

- `medir_texto(texto)` → a largura em pixels do texto na
  fonte da GUI — a MESMA medida (`XftTextExtentsUtf8`) com
  que o motor desenha os rótulos. `medir_texto("")` = 0.
- A `area_clique` agora assina também soltar e arrastar
  (`ButtonReleaseMask | Button1MotionMask`). A cada evento,
  o callback lê o gesto pelas novas primitivas:
  - `clique_tipo()` → 1 apertou, 2 arrastou, 3 soltou
    (0 = nenhum);
  - `clique_x()` / `clique_y()` → as coordenadas do evento,
    relativas à janela da área;
  - `clique_botao()` (v9.9) segue valendo: 1/2/3 botões,
    4/5 = roda para cima/baixo.
  O arrasto é estrangulado a ~3 px por evento entregue (o
  gesto continua fluido sem inundar o callback), e o X11
  entrega o gesto inteiro à janela do aperto (grab implícito
  do servidor) — a área recebe o arrastar e o soltar mesmo
  com o ponteiro fora dela.
- O compilador 10.x recusa as quatro primitivas novas pelo
  nome, como já fazia com `clique_botao` (são da GUI
  interpretada).

Resultado na v9.10: suítes da linguagem 12/12, ponte 4/4,
compilado 12/12, testes GUI 1–5 e o novo
`testes/gui-v9/arrasto_gui.propria` + `testar-gui6.sh`
**PASSOU** no binário normal e no ASan (aperto, arrasto
estrangulado passo a passo, soltura no ponto final, roda
entregue como aperto do botão 5 e `medir_texto` conferido:
"iiii" = 16 px, "WWWW" = 60 px). A ponte 9.9 (o `buscar`
do disco) foi renumerada para 9.11 no cabeçalho do motor —
a numeração segue a regra da casa: número livre seguinte.

## Temporizadores que sobrevivem a remontagens (v9.11, build125)

A regra da v9.6 continua: um `temporizador()` nasce vinculado
à janela mais recente e **morre quando ela fecha**. O que a
v9.11 muda é a contabilidade das 8 vagas: ao registrar, o
motor primeiro **reaproveita a vaga de um temporizador já
cancelado** (janela fechada); só consome vaga nova se nenhuma
estiver livre, e o erro "limite de temporizadores atingido"
só acontece com 8 temporizadores VIVOS ao mesmo tempo.

Motivo (achado do aceite da build125): um app que remonta a
tela a cada estado — a conversa da IA — tinha duas mortes
certas: registrar a cada remontagem esgotava as vagas (o app
morria ao receber a resposta), e registrar uma única vez
deixava o app sem temporizadores depois da primeira
remontagem (a vigia de tamanho e as consultas morriam
juntas). O padrão certo volta a ser o simples: **registre os
temporizadores a cada montagem da tela**, como os apps já
faziam antes.

Regressão: `testes/gui-v9/remontar_gui.propria` +
`testar-gui7.sh` — o próprio timer fecha a janela e o laço
remonta; no motor 9.10 morre na 9ª montagem com o
erro de limite, na v9.11 **PASSOU** (e as suítes seguiram:
linguagem 12/12, ponte 4/4 — glibc e musl —, compilado
12/12, GUI 1–6). A ponte (`buscar`) foi renumerada para
9.12 no cabeçalho.

## Janelas que sobrevivem a remontagens (v9.12, build125)

A v9.12 aplica às JANELAS a mesma contabilidade da v9.11:
`janela()` primeiro **reaproveita a vaga de uma janela já
fechada**; só consome vaga nova se nenhuma estiver livre, e
o erro "limite de janelas atingido" só acontece com 32
janelas VIVAS ao mesmo tempo. O identificador da janela é a
posição na tabela + 1, então a vaga reaproveitada devolve o
mesmo número da janela fechada — quem guardava o número
antigo já não podia usá-lo (`gui_pegar` exige janela ativa).

Motivo (segundo achado do aceite da build125): com os
temporizadores corrigidos, a conversa da IA passou a morrer
mais tarde, na 33ª remontagem, com `janela(): limite de
janelas atingido` (linha 1492 do app). Era o mesmo vazamento
de vagas, um nível acima.

Regressão: o mesmo `remontar_gui.propria` subiu para **40
voltas** — na v9.11 morre na 33ª montagem com o erro de
janelas; na v9.12 **PASSOU** (40/40, marcador `fim=ok`), e
as suítes seguiram: linguagem 12/12, ponte 4/4 (musl),
compilado 12/12 (musl). (GUI 1–6 não foram re-executadas
nesta rodada: o `xdotool` não está instalado neste ambiente;
elas exercitam janelas únicas, caminho idêntico ao anterior,
e a mudança só toca o reaproveitamento de vagas.)

## Compilação

`motor-c/compilar.sh` liga com `-lX11 -lpng -ljpeg` (além de
`-lssl -lcrypto`): é preciso ter os cabeçalhos no sistema de
desenvolvimento (Debian/Ubuntu: `apt-get install libx11-dev
libpng-dev libjpeg-turbo8-dev`; Alpine: `apk add libx11-dev
libpng-dev libjpeg-turbo-dev`).

**Nota para o Propria OS (Alpine/musl):** quando a GUI entrar na
imagem do OS, o fechamento de pacotes precisa incluir a libX11 do
Alpine (`libx11` e, para compilar, `libx11-dev`) e o binário do motor
deixa de ser 100% estático ou passa a ligar a Xlib dinamicamente —
decisão para a versão do OS que embarcar a v9.
