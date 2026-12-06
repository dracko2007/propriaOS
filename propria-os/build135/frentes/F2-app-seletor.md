# build135 — F2 (apps 9.3.34): seletor Local/Nuvem e tela da chave no app da IA

Arquivo único alterado: `comp-apps/opt/propria/apps/ia_conversa.propria`
(3.123 → 3.655 linhas; `comp-apps/versao.txt` já estava em 9.3.34 e não foi tocado).
Nada publicado; rig KVM/notebook não usados (aceite centralizado no coordenador).

## O que foi feito

### 1. Seletor Local/Nuvem (tela de conversa)
- Linha nova imediatamente **acima do "Modelo ativo:"**, no bloco pronta/pensando de
  `montar_conversa()`: rótulo `Motor:` + botões `[Local]`/`[Nuvem]` (o efetivo ganha o
  sufixo `(ativo)`) + botão `[Configurar a nuvem]` (porta da tela da chave).
- Ao abrir, `detectar()` chama o novo `ler_estado_nuvem()`: roda `ia.py nuvem estado`
  (`configurada <modelo>` / `nao-configurada`) e lê `provedor-atual.txt`.
  `provedor_efetivo()`: escolha gravada do dono manda; sem escolha → **Nuvem se houver
  chave**, senão Local; escolha `nuvem` sem chave (apagada depois) → Local.
- Sem chave, o botão vira **"Nuvem (não configurada)"**. Tocar nele **não grava**:
  `ao_motor_nuvem()` mostra na própria tela a linha
  "Configure a chave da nuvem para usar este motor." (`prov_aviso`, sob o seletor) e
  mantém o Local. Com chave, o toque grava `provedor-atual.txt` = `nuvem` na hora;
  `[Local]` grava `local` na hora — e, com a conversa pronta, roda `detectar()` para
  acordar a reserva (com pergunta em voo, só grava).
- Com o efetivo em nuvem, a linha de modelo vira "Modelo ativo: nuvem - Gemini
  (<modelo>)" e o status de geração vira "Pensando... (a IA na nuvem está respondendo)".

### 2. Tela da nuvem (`montar_nuvem`, tela `"nuvem"`)
- **Onde fica:** acessível por `[Configurar a nuvem]` ao lado do seletor (conversa),
  por `[Configurar a nuvem (Gemini)]` na **tela Modelos** (linha nova sob o "Modelo
  ativo:", com o estado ao lado) e pela tela sem-modelo (`[Configurar a nuvem
  (Gemini)]` novo). `[Voltar]` retorna à tela de origem (`nuvem_volta`).
- Mostra o estado (`Chave configurada ••••` + modelo atual, ou "nenhuma chave
  configurada"), campo da chave, campo do modelo (pré-preenchido com o atual ou
  `gemini-3.6-flash`), `[Salvar]`, `[Testar conexão]`, `[Apagar chave]` (só com
  chave configurada) e `[Voltar]`.
- **Máscara: não existe.** Conferido no `GUI.md` (nenhuma menção) e no fonte do motor
  9.17 (`build134/comp-motor/propria.c`, `gui_desenhar_campo` desenha `w->texto` puro;
  não há flag de senha). Adotado o padrão **write-only**: o campo só recebe a chave
  nova; a chave salva **nunca é reexibida** (a tela mostra só o estado ••••).
- `[Salvar]`: grava a chave em `dados/.sistema/ia/nuvem-chave-tmp.txt` via `salvar()`
  (nunca em linha de comando), chama `ia.py nuvem configurar @<absoluto do tmp>` e
  apaga o tmp também pelo app (caso o ia.py não apague). Campo limpa na remontagem.
  Sem chave digitada, nada é gravado e o aviso explica o write-only.
- `[Testar conexão]`: roda `ia.py nuvem testar` destacado (padrão nohup + `.fim` da
  casa, arquivo novo `nuvem-teste.fim`); o `tique()` lê `nuvem-teste.txt`:
  `ok` → "Conexão com a nuvem OK."; `erro <codigo>` → frase simples do código
  (`frase_teste_nuvem()`, aceita o código com ou sem o prefixo `nuvem-`).
- `[Apagar chave]`: `ia.py nuvem apagar`; relê o estado e, se a escolha gravada era
  `nuvem`, grava `local` em `provedor-atual.txt` (seletor volta para Local na hora).

### 3. Selo de origem do turno
- No `tique()` (fim do turno, junto do caiu/fallback da build133/134): lê
  `resposta-origem.txt` → `origem_turno`, e apaga o arquivo. `disparar_pergunta()`
  também apaga `resposta-origem.txt` **e** `motivo-ia.txt` ao disparar (junto dos
  marcadores de sempre) — é o que garante que um motivo `nuvem-*` lido no fim do
  turno é **deste** turno, não resíduo.
- `origem == "nuvem"` → linha discreta **"☁ Nuvem (Gemini)"** sob o "Modelo ativo:",
  visível enquanto for a origem do último turno.
- `origem` local **sem** selo novo — exceto queda da nuvem no mesmo turno: turno de
  geração real (sem marca caiu/fallback) com motivo `nuvem-*` fresco → a faixa de
  aviso existente mostra a frase do motivo + a linha **"Quem respondeu foi o modelo
  local."** (a regra A1-c da build134 foi mantida para todos os outros casos: resposta
  real continua apagando banner velho). Sem duplicar texto: o app não anexa nada à
  resposta — só usa a faixa que já existia.

### 4. Medidor com `janela=0`
- `ler_uso()` agora guarda o 0: `ctx_nuvem = (janela == 0)` (antes o `> 0` escondia o
  0 e o medidor usava a janela local velha — % falsa). Com `ctx_nuvem`:
  `medidor_txt()` devolve "Contexto: X tokens · Y tok/s no último turno (nuvem)"
  (sem taxa: "Contexto: X tokens (nuvem)"; zero: "Contexto: nada usado ainda
  (nuvem)") e `atualizar_medidor()` põe a barra em 0 — **nenhuma divisão por
  `ctx_janela` com janela 0**. Com janela > 0, o texto e a % são os de sempre.

### 5. Acordar só no Local
- `detectar()`: com o efetivo em nuvem, **não lança o `ia.py acordar`** — `fase` vai
  direto para `pronta` (nem com modelo local presente). Sem modelo local **e** nuvem
  configurada, a conversa abre em `pronta` em vez de `sem-modelo` (a reserva ausente
  não trava a tela). Com o efetivo em Local, o fluxo é o de sempre, byte a byte.

### 6. Biblioteca
- `ler_biblioteca()`: o 6º campo aceita `ia-nuvem`/`ia-local` (guardados em
  `origem_prov`); o selo da linha vira **[resposta da IA · nuvem]** /
  **[resposta da IA · local]**; `ia` sozinho mantém **[resposta da IA]`. O detalhe da
  nota mostra "Origem: resposta da IA (nuvem) - ...". Marcar/desmarcar intactos
  (`origem_ia` continua verdadeiro nos três valores).

### 7. `ler_motivo()`
- Ganha o global `motivo_codigo` e as traduções dos cinco códigos novos (frases
  abaixo, em linguagem simples, no padrão das existentes). Os códigos antigos
  (memoria/arquivo/genérico) estão **idênticos** aos de antes.

## Dependências / pontos para o coordenador resolver com a F1

1. **Troca de MODELO sem troca de chave: sem canal.** O contrato do ESCOPO-135 diz
   que `nuvem configurar @arquivo` "lê a chave do arquivo" — o arquivo que o app
   manda é **só a chave crua**. Não inventei CLI (`nuvem modelo` não foi criado no
   app). Resultado: o campo Modelo é exibido/pré-preenchido/editável, mas salvar um
   modelo diferente **sem** o canal da F1 não regrava a conf — nesse caso o app
   avisa na tela: "Chave salva. O modelo continua <atual>: a troca de modelo ainda
   não tem canal no serviço da IA." **Pedido:** a F1 definir o canal (ex.: o arquivo
   do `configurar` aceitar a 2ª linha `GEMINI_MODELO=...`, ou um subcomando) e o app
   ganha a chamada numa linha.
2. **Frases dos motivos `nuvem-*`.** O ESCOPO-135 fixa os **códigos**, mas não traz
   as frases literais; escrevi as do app (conferir/alinhar com o `_linha_motivo()` da
   F1 para o usuário ler a mesma frase no balão e na faixa):
   - `nuvem-sem-chave` → "A nuvem (Gemini) ainda não tem chave configurada nesta máquina - configure a chave na tela da nuvem."
   - `nuvem-chave` → "A chave da nuvem foi recusada pelo Gemini (erro <detalhe>). Confira a chave na tela da nuvem."
   - `nuvem-cota` → "A cota gratuita da nuvem acabou por agora (erro <detalhe>). Tente de novo mais tarde."
   - `nuvem-rede` → "Não deu para falar com a nuvem: a internet parece fora do ar, ou o Gemini não respondeu (<detalhe>)."
   - `nuvem-erro` → "A nuvem (Gemini) devolveu um erro (<detalhe>)."
3. **Formato do código em `nuvem-teste.txt`:** o app aceita `erro chave` e
   `erro nuvem-chave` (normaliza o prefixo). Se a F1 gravar outro formato, só
   `frase_teste_nuvem()` muda.
4. **`provedor-atual.txt` ausente no 1º uso:** o app só grava o arquivo no toque do
   seletor; antes disso vale a regra do ia.py (nuvem com chave) — consistente dos
   dois lados.
5. **Troca para Local no meio da sessão sem o app acordar:** `[Local]` com pergunta
   em voo só grava a escolha (não acorda, para não matar o turno); o `perguntar` com
   provedor local nesse estado depende do ia.py se garantir (a superfície
   `gerar_texto` da F1 acorda a reserva via `garantir_servidor()` — confirmar que o
   `perguntar` local puro também acorda quando o servidor nunca subiu na sessão).

## Checagens feitas (nesta VM, sem rig)

1. **Auditoria de aridade por script:** todas as 109 assinaturas × registros de
   callback (`botao`→0, `lista`→1, `area_clique`→1, `temporizador`→0, `ao_enviar`→0):
   **nenhum desencontro**; nenhum callback existente mudou de aridade; os 8 callbacks
   novos são todos de 0 argumentos (botões), como os da casa.
2. **Abertura com o motor C estático 9.10** (`linguagem-propria/motor-c/propria-c-static`,
   o binário 9.17 da árvore da build134 é musl e não executa nesta VM glibc; compilar
   o 9.17 aqui esbarra na falta do `jpeglib.h`): o arquivo **parseia inteiro e executa
   até a fronteira GUI** — `detectar()` roda (as duas chamadas ao ia.py aparecem:
   `modelos` e a nova `nuvem estado`) e o processo para em "funcao nao definida:
   janela" (build headless), **exatamente como a baseline conhecida-boa da build134**
   rodada no mesmo motor (que para no mesmo ponto, com uma chamada a menos ao ia.py).
3. **Harness headless das funções puras novas** (arquivo sem o fluxo principal +
   `ia.py` stub respondendo `configurada gemini-3.6-flash` ao `nuvem estado`):
   - `ler_estado_nuvem`/`provedor_efetivo`: configurada+modelo lidos; padrão=nuvem;
     escolha `local` gravada vence; escolha `nuvem` idem. ✔
   - `ler_motivo` com `nuvem-cota|429`: frase correta, `motivo_e_nuvem()`=verdadeiro;
     com `memoria|...`: frase antiga, `motivo_e_nuvem()`=falso. ✔
   - `frase_teste_nuvem("chave")` e `("nuvem-rede")`: frases corretas nos dois
     formatos de código. ✔
   - `ler_uso` com `janela=0`: `ctx_nuvem`=verdadeiro e o medidor sai
     "Contexto: 150 tokens · 12,5 tok/s no último turno (nuvem)" (sem %, sem divisão
     por zero); com janela 16384, o medidor local sai idêntico ao de antes
     ("Contexto: 150 de 16384 tokens (0,9%) · ..."). ✔
4. **Não verificado aqui** (fica para o aceite central no guest): desenho real das
   telas novas no motor 9.17/X (larguras dos botões do seletor são estimadas pelo
   padrão da casa — `[Nuvem (não configurada)]` é o botão mais largo, em x=200, com
   `[Configurar a nuvem]` em x=430; conferir na foto do aceite), o glifo **☁** na
   fonte do motor (a linha do selo é a do enunciado; se a fonte não tiver o glifo,
   a troca é de um caractere), e o fluxo completo contra a F1 real (a F1 ainda não
   estava na árvore quando esta frente rodou — o `ia.py` da build135 não tinha a
   CLI `nuvem` nem os códigos novos; tudo foi escrito contra o contrato do escopo).

## Desvios do enunciado
- Nenhum estrutural. Dois registros: (a) o botão de configurar na conversa chama-se
  **[Configurar a nuvem]** (e não `[Nuvem]`, para não colidir com o botão Nuvem do
  próprio seletor); (b) a linha complementar da queda aparece como
  "Quem respondeu foi o modelo local." — frase completa própria na faixa, em vez de
  fragmento no meio da frase do motivo.
