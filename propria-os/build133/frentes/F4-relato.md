# F4 — Relato final (build133, pacote alvo v29.5) — MOTOR/LISTAS

## Resumo em uma frase
**O pisca inteiro da tela Modelos é 100% do APP** (os callbacks de seleção fecham a janela e o laço principal a remonta do zero); **o atropelo horizontal dos textos de lista é do MOTOR 9.14** (a `lista` não truncava/clipava o texto desenhado à faixa útil) — e esse defeito do motor foi corrigido na fonte do **motor 9.15**, sem builtin nova e sem mudar nenhum contrato.

Diagnóstico cedo (entregue primeiro, para a F3): `F4-diagnostico.md` nesta pasta.

---

## 1. Evidência — o pisca NÃO é do motor
Motor 9.14, `propria.c`:
- Clique numa `lista` (`gui_despachar`, ButtonPress tipo 4): marca `selecionado`, chama **só** `gui_desenhar_lista(w)` — redesenho restrito à janela-filha daquela lista —, dá `XFlush` e só então invoca o callback do app. Roda do mouse: idem, sem callback.
- `selecionar_lista()` (v9.13): idem — só `gui_desenhar_lista(w)` se mostrada. Foi criado exatamente para dispensar remontagem.
- `Expose` da janela-mãe: só `gui_desenhar_rotulos(j)`; de lista: só `gui_desenhar_lista(w)`. Nenhum caminho do motor destrói/recria janela em seleção.

App IA vigente (build131/comp-apps `ia_conversa.propria`):
- `ao_mod_sel` e `ao_sug_sel` terminam com `acao = "atualizar"; fechar(jan)`. Com a janela mostrada, `fechar` → o laço de `mostrar()` termina → `gui_destruir()` destrói mãe e filhas → o laço principal (`enquanto nao sair { montar(); mostrar(jan) }`) cria **janela nova e todos os widgets de novo** via `montar_modelos()`/`cabecalho()`. Janela some e reaparece = o pisca inteiro que o dono viu no hardware real. Mesmo padrão em `ao_proc_sel`/`ao_bib_sel`.
- Contexto justo: após selecionar, a Modelos exibe detalhe novo (rótulo "Selecionado:", aviso, link/nota do sugerido) e o motor não tem remover/esconder widget — a saída com o vocabulário atual é pré-criar esses rótulos na montagem e atualizá-los com `mudar_texto()` (detalhe e roteiro no diagnóstico, §5). **Correção do pisca = F3, no app; nenhuma mudança de motor é necessária nem foi feita para isso.**

## 2. Evidência — o atropelo É do motor (e a barra)
`gui_desenhar_lista()` (9.14):
- Calculava `larg_util = tem_barra ? larg-15 : larg`, mas usava essa faixa **só** no preenchimento/contorno da linha selecionada. O texto ia integral com `gui_texto(w->xwin, 6, …, w->itens[idx])`: **sem truncagem por largura medida, sem clip no GC nem no `XftDraw`** (`grep` por clip no desenho: zero ocorrências fora o atom CLIPBOARD). O único corte era a borda física da janela-filha.
- A barra de rolagem mora **dentro** da largura da lista (trilho em `larg-13`, 11 px) e é desenhada **depois** dos textos, por cima deles — texto longo e barra disputavam os mesmos pixels; o fim da linha sumia sob a barra ou era cortado a seco na borda.
- Vertical estava correta: só `alt/fh` linhas a partir de `rolagem` são desenhadas; nada vaza para a linha de baixo.

## 3. O que mudou — motor 9.15 (`build133/comp-motor/propria.c`)
Diff mínimo e só de desenho (3 pontos):
1. Nova helper interna `gui_truncar_larg(texto, larg_max)`: devolve cópia truncada para caber em `larg_max` px **medidos** (`gui_larg_texto`, a mesma medição do desenho), cortando em fronteira UTF-8 (nunca parte uma sequência; sequência truncada no fim do texto é tratada) e acrescentando "…" (U+2026); devolve NULL se o texto já cabe.
2. `gui_desenhar_lista()`: o texto **desenhado** de cada item passa a ser truncado para `larg_util - 12` px (margem 6 px de cada lado, faixa da barra fora). O item guardado **não muda**: `valor()` e o callback de seleção continuam recebendo o texto integral.
3. `--versao` → `Propria 9.15 (motor nativo em C)` + bloco de changelog v9.15 no cabeçalho da fonte.

**Nenhuma builtin nova** → não se aplica a "recusa por nome no modo compilado" (não há nome novo para recusar). Nenhum outro widget foi tocado (campo/botão/rótulo seguem como na 9.14).

Árvore entregue em `~/workspace/propria-os/build133/comp-motor/`:
- `propria.c` — fonte 9.15 corrigida;
- `compilar.sh` — o script de compilação de sempre;
- `teste-lista-longa.propria` — teste mínimo visual: lista 640×150 com itens longos demais + 12 itens (barra presente), `selecionar_lista(idl, 1)` e marcador com o texto integral ao clicar (prova desenho truncado × valor integral).

Validação feita nesta VM (leve, sem produzir binário): `gcc -fsyntax-only -std=gnu11 -Wall` com os cflags de Xft/fontconfig/freetype → **SYNTAX_OK**, sem warnings apontados no trecho novo.

## 4. O que FICOU PENDENTE — e por quê (bloqueio real, não escolha)
**Compilação no notebook, suíte completa e prova no guest NÃO rodaram: o notebook está inalcançável nesta sessão.**
- Conector Meu PC (`pc.py status`): `RemoteDisconnected: Remote end closed connection without response` — repetido em 4+ tentativas espaçadas.
- SSH (`ssh -F ~/workspace/tools/ssh_config master-ts`): `proxy closed during CONNECT`, exit 255.
- Ou seja: o agente `muse-pc` não responde e o SSH via Tailscale não completa — notebook fora do Debian, desligado ou agente caído (o guest já começava a rodada ocupado pela build132, conforme o briefing). Pela regra permanente da casa, **não** compilei nem rodei as suítes pesadas nesta VM sandbox para "adiantar": o binário musl e os números abaixo têm de nascer no notebook dele.
- Claim do rig registrado em `build133/logs/rig-claim-F4.txt` (2026-12-06T04:17Z); nenhum QEMU foi tocado/morto; nenhuma foto de guest foi produzida (pasta `aceite/provas/` sem arquivos `f4-`).

### Para fechar a F4 quando o notebook voltar ao Debian (roteiro pronto)
1. Copiar `build133/comp-motor/` para o notebook, montar a árvore da linguagem (a suíte usa `motor-c/propria-c` da raiz do projeto), compilar com `compilar.sh` e conferir `./propria-c --versao` = 9.15. Para o pacote, gerar também o binário **musl** no chroot Alpine, como nas rodadas anteriores, e deixá-lo em `comp-motor/` ao lado da fonte.
2. Rodar a suíte completa: linguagem (`testar.py --motor=c`) **12/12**, ponte (`testar-ponte.py`) **4/4**, compilado (`testar-compilado.py`) **12/12**.
3. No guest do rig (1366×768, um guest por vez, respeitar claims): rodar `teste-lista-longa.propria`, fotografar para `build133/aceite/provas/f4-lista-longa.png` — esperado: itens longos terminam em "…" **antes** da faixa da barra, barra e borda limpas, linha 2 selecionada com o contorno laranja; clicar no 1º item grava o texto **integral** no marcador.
4. Só então a F4 marca o 9.15 como provado; até lá ele é **fonte corrigida + sintaxe validada, NÃO publicado** (a F4 não publica nada, em nenhuma hipótese).

## 5. Entregáveis
- ✅ `build133/frentes/F4-diagnostico.md` (cedo, para a F3)
- ✅ `build133/comp-motor/` — fonte 9.15 + `compilar.sh` + teste mínimo
- ⏳ `comp-motor` binário musl + suítes 12/12 · 4/4 · 12/12 + prova no guest — bloqueados pelo notebook inalcançável (ver §4)
- ✅ Este relato: `build133/frentes/F4-relato.md`
