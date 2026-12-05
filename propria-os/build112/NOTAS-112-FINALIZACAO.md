# NOTAS-112-FINALIZACAO — manifesto v13 gerado, assinado e PUBLICADO no repo local

Data: 2026-12-03 (JST). Finalização do conjunto da build112
(PENDENTE.md), já autorizada pelo dono. A cadeia parte da
**v12 publicada** (UI do dono, build114): sha256 do manifesto
v12 = `31b93e5e0862efff9c7df7de289f04c1024266381025b40a87095936dd19bac2`.
O upload desta v13 para a Release `ota` do GitHub é da
conversa principal — aqui foi só a publicação LOCAL e o
conjunto preparado.

## ⚠️ Ponto crítico de conteúdo — apps é 9.3.7, NÃO 9.3.6

O conjunto pendente da build112 nomeava apps 9.3.6 (reuso).
Depois da v12, as máquinas têm apps **9.3.7** (o Atualizador
do dono). Um manifesto v13 nomeando 9.3.6 faria o atualizador
rebaixar o componente e **apagar o app do dono**. O manifesto
final nomeia apps **9.3.7** (o tarball da build114, já no
repo, sha256 `e9d8e243…`). O `manifesto-RASCUNHO.json` da
pasta pendente fica como histórico — não é o manifesto final.

## Desktop 9.4.5 — o rebase (brilho sobre o Atualizador)

Árvore nova em `finalizacao-v13/desktop-9.4.5/`, pacote
`desktop-9.4.5.tar.gz` sha256
`70f311afe403f6ed5504fe9fe35d33ab6092dc6cc08ebca121b65c215d6830df`.

Método: extraí os tarballs publicados 9.4.2, 9.4.3 e 9.4.4 e
fiz os diffs. Os dois lados mudam **só**
`opt/propria/apps/desktop_sessao.propria` (+ `versao.txt`):

- 9.4.2 → 9.4.3 (build112, 6 hunhos): comentário +
  `importar "../modulos/brilho.propria"`; comentário da
  bandeja; bandeja e popup do brilho chamando
  `brilho_percentual()`/`brilho_passo()` em vez do
  `brilho.sh` por processo; detecção de backlight por
  `brilho_dir()`.
- 9.4.2 → 9.4.4 (build114, 4 hunhos): entrada do Atualizador
  em `escolher()`/`ao_clicar_icone()`/`item_menu()` e a
  geometria do menu 376 → 416 px.

Os hunhos são ortogonais (menu × brilho). Apliquei o patch
9.4.2→9.4.3 sobre a árvore 9.4.4 (5 hunhos limpos, 1 com
offset de 10 linhas — o crescimento do menu) e conferi nos
dois sentidos:

- 9.4.5 × 9.4.4 = só os hunhos do brilho + a correção abaixo
  + `versao.txt`.
- 9.4.5 × 9.4.3 = só os hunhos do Atualizador + a correção
  abaixo + o comentário de merge. **Nada dos dois lados se
  perde.**

Correção da build111 incluída: no fim do arquivo,
`registrar_sessao("inicio", "sessao grafica")` estava DEPOIS
de `mostrar(barra)` — e o `mostrar()` bloqueia no laço de
eventos, então a linha `sessao|desktop|inicio` nunca
disparava (parcial conhecido da build111). As duas linhas
foram trocadas, com comentário explicando; agora o registro
acontece antes da barra entrar no laço.

## Manifesto v13 final

Gerado em `finalizacao-v13/manifesto.json` (+ `.sig`):

- `versao: 13`, `anterior: 31b93e5e…` (hash da v12).
- motor **9.7** — `ea782b3d430e6a116b40669dd6306cc231461af7133645512111f3c51559a3a5`
- shell **9.5.9** — `23f2511516547f2ce3824fb638ec4c7f98517aaaa496ac62b27faa90dacf7f43`
- desktop **9.4.5** — `70f311afe403f6ed5504fe9fe35d33ab6092dc6cc08ebca121b65c215d6830df`
- servicos **9.4.9** — `91428fee630e20cfb0f3bf43321df78a2b0d02b4c7f1e2b19b8aac0747aa9d3f`
- apps **9.3.7** — `e9d8e243f86e5794bc02d1b392af52d3c2ed769e3a6787a1c9c1217f16806253`

Todos os sha256 foram calculados dos arquivos reais (não
copiados das notas). Formato JSON idêntico ao da v12
(indent 1, chaves ordenadas, 920 bytes).
Assinatura: `openssl pkeyutl -sign -rawin` com a chave
privada de `~/workspace/propria-os/assinatura/` (a privada
não saiu da pasta; o procedimento foi conferido antes
re-verificando a assinatura da v12). **Verificação com a
chave pública: "Signature Verified Successfully"** — na
geração e de novo sobre a cópia publicada no repo.
sha256 do manifesto v13:
`4a1ec61fed7ea4d15fdc30b45e36b76a81468d5789241f229fc8caa7706d0b74`.

## Publicação local (build100/repo)

- Backup do manifesto v12 + `.sig` em
  `build112/repo-v12-backup-finalizacao/` (sha do backup
  conferido: `31b93e5e…`).
- Entraram no repo: `motor-9.7.tar.gz`,
  `shell-9.5.9.tar.gz`, `servicos-9.4.9.tar.gz`,
  `desktop-9.4.5.tar.gz` (apps-9.3.7 já estava) e o
  `manifesto.json` + `manifesto.json.sig` da v13.
- Estado final conferido: `build100/repo/manifesto.json`
  com sha256 `4a1ec61f…` e assinatura verificada no lugar.

## Conjunto GitHub preparado

`~/workspace/propria-os/github-ota/v13/` com os 6 arquivos
de nomes exatos: `manifesto.json`, `manifesto.json.sig`,
`motor-9.7.tar.gz`, `shell-9.5.9.tar.gz`,
`desktop-9.4.5.tar.gz`, `servicos-9.4.9.tar.gz` — hashes
conferidos um a um após a cópia. (apps-9.3.7 já está na
Release pela v12; o atualizador só baixa o que muda de
versão/arquivo em relação ao registro da máquina — e, de
quebra, o manifesto nomeia o mesmo tarball já publicado.)

## Smoke visual do desktop 9.4.5 (Xvfb, motor 9.7) — LIDO

Fixture em `finalizacao-v13/smoke/`: sessão 9.4.5 + apps
9.3.7 (atualizador.propria presente) + módulos
brilho/sis **extraídos do tarball servicos-9.4.9 publicado**
+ ícones dos dois componentes + ux.conf do fixture da
build114, rodando no binário 9.7 glibc da árvore
(`motor-c/propria-c --versao` → "Propria 9.7"), com
`PROPRIA_DESKTOP_TESTE=1` e backlight falso por
`PROPRIA_SYSFS_BRILHO` (brightness 468 / max 937 — os
mesmos números das provas da build112). Screenshots em
`finalizacao-v13/smoke/*.png`, todos lidos:

- `barra945.png` — a sessão sobe no motor 9.7 (o `importar`
  da biblioteca não derruba a sessão) e a bandeja mostra
  **"Brilho: 49%"** — o percentual veio da biblioteca
  (468/937), não de processo externo.
- `menu945.png` — o menu Iniciar abre com os 15 itens +
  **Atualizador** com o ícone do dono, seção "Energia e
  sessão" reposicionada, geometria de 416 px fechando
  sobre a barra.
- `popup-brilho945b.png` — clique na área do brilho abre o
  popup "Brilho da tela / Brilho atual: 49%".
- `popup-brilho945c.png` — clique em **Aumentar**: o
  arquivo `brightness` do sysfs falso passou a **561**
  (468 + passo 93, a aritmética da build112) e popup +
  bandeja mostram **"Brilho: 59%"**. O caminho inteiro —
  bandeja → popup → `brilho_passo()` → ponte → sysfs →
  rótulos — responde na árvore rebaseada.

(Um clique preliminar caiu na área USB e abriu o popup USB
— a geometria foi então calculada do código-fonte,
`x_bandeja = x_dispositivos + 116`, e o clique certo foi o
de x=950.)

## Aceite em guest — PENDENTE (slot de VM ocupado)

Não executado nesta finalização: durante toda a janela de
trabalho, o único slot de VM esteve ocupado pelo aceite em
guest da **v12** da build114 (QEMU ativo sobre
`build114/aceite/`, com sockets `mon-inst/qmp-inst` e a
fase de instalação em andamento). Pela regra da casa (uma
VM por vez), o aceite da v13 ficou para quando o slot
liberar. Procedimento que falta, no padrão das builds
111–113/112: instalação fresca → `atualizar` assinado até
a v12 → aplicar a v13 do repo local → conferir o
registro-sombra **motor 9.7 / shell 9.5.9 / desktop 9.4.5 /
apps 9.3.7 MANTIDO / servicos 9.4.9**, boots-falhos=0,
Atualizador presente no menu, brilho pela biblioteca na
sessão do guest e a linha `sessao|desktop|inicio` presente
no log do dia (a prova de campo da correção do
registrar_sessao). Os insumos já estão todos no lugar
(repo local na v13; o www da build112 serve de modelo de
harness).

## Parciais honestos

- O aceite em guest da v13 não rodou (acima). O que prova o
  desktop 9.4.5 por enquanto é o smoke em Xvfb no motor 9.7
  real + os diffs conferidos nos dois sentidos; o que
  prova o conjunto motor/shell/serviços é o aceite em
  guest da própria build112 (§6 das NOTAS-112, sobre a
  preparação equivalente) — a v13 muda em relação a ele
  só no desktop rebaseado, no apps 9.3.7 mantido e no
  encadeamento.
- A linha `sessao|desktop|inicio` está corrigida no código
  e a ordem nova é visível no diff, mas a prova de campo
  (a linha no log do guest) faz parte do aceite pendente.
  No smoke Xvfb o registro é pulado por desenho
  (`PROPRIA_DESKTOP_TESTE=1` não registra — não é sessão
  real).
- Backlight de verdade segue sendo prova do dono no
  Fujitsu dele, como nas rodadas anteriores.

## Arquivos desta finalização

- `finalizacao-v13/desktop-9.4.5/` — árvore do desktop
  rebaseado; `finalizacao-v13/desktop-9.4.5.tar.gz`.
- `finalizacao-v13/manifesto.json` (+ `.sig`) — a v13.
- `finalizacao-v13/smoke/` — fixture e screenshots lidos.
- `repo-v12-backup-finalizacao/` — manifesto v12 + `.sig`.
- `~/workspace/propria-os/build100/repo/` — repo local na
  v13 (publicado).
- `~/workspace/propria-os/github-ota/v13/` — conjunto
  pronto para a conversa principal subir à Release.
- Builds 106–114 e artefatos entregues intocados; nenhum
  disco de teste foi criado nesta finalização (o smoke foi
  Xvfb no host); GitHub e Drive não foram tocados.
