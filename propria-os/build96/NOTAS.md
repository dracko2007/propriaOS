# Propria OS — Etapa 7: fluxo loja ↔ NAS (build96)

Data: 2026-11-30. Base: OS 9.1 (Etapa 4) + OTA cumulativo.
Tudo via OTA (componentes), nenhuma imagem nova. Motor NÃO
tocado (9.4). Trabalho em `~/workspace/propria-os/build96/`.

## Versões publicadas (repo build96/repo, cumulativo)

| componente | versão | mudança |
|---|---|---|
| motor | 9.4 | inalterado |
| desktop | 9.2.2 | inalterado |
| apps | 9.3.1 | inalterado |
| servicos | 9.1.0 → **9.2.1** | `sistema/publicar.py` (novo); starter `97-publicar.start` (novo); vigia lançado também pelo `40-midia.start` (ver "Defeito de plataforma"); `20-torrent.start` garante `WebUI\LocalHostAuth=false` |
| shell | 9.2.1 → **9.3.0** | comandos `publicar` e `publicar verificar`; `ajuda` com os dois + seção PUBLICAR |

Manifesto **v4** da sequência, `"anterior"` =
`26688cd9424ed7177013afba91ceecf08fe1cafb3af26d6485caefedf0c1250f`
(sha256 do manifesto v3/build95), assinado com a chave do projeto
e verificado com a pública antes do aceite. sha256 do manifesto
v4 = `070bb9d8f7f5487c321ed6a178a66ec7d74b2b2268020eb37856464a7ceca337`.
(O servicos 9.2.0 foi um pacote interno de pré-aceite, substituído
pelo 9.2.1 antes de qualquer entrega; o manifesto v4 final já
nasce com o 9.2.1.)

## O fluxo (publicar.py, componente servicos)

- **Vigia**: laço de ~30 s sobre `dados/publicar/` (criada no
  boot). Arquivo só é processado com tamanho+mtime **estáveis em
  duas leituras seguidas**. Estado em
  `dados/.sistema/publicar-estado.json` (nome → sha256/tamanho/
  mtime publicados + últimas leituras). Originais **ficam** em
  publicar/ (nada do usuário é apagado); só arquivos regulares no
  topo da pasta (subpastas e dotfiles ignorados).
- **Republicação**: mesmo nome com hash diferente ⇒ substitui a
  cópia em midia, remove o torrent antigo da WebAPI
  (`deleteFiles=false`), cria/semeia o .torrent novo e atualiza a
  entrada. Provada na bancada do host (infohash trocou).
- **Ao processar**: (a) cópia atômica para `dados/midia/<nome>`
  com modo **644** — nenhuma permissão de `dados/midia` é tocada
  (medido 755 antes e depois); (b) sha256; (c) `.torrent` de
  arquivo único com **bencode próprio** (python3+hashlib, peças
  de 256 KiB, sha1 das peças, sem dependência externa), guardado
  em `dados/.sistema/torrents/` (fora da pasta compartilhada);
  (d) **infohash** = sha1 do dicionário info bencodado;
  (e) `lista.json` atualizado + eventos na corrente
  (`publicado:` e, após a autoverificação, `publicacao-verificada:`).

### qBittorrent pela WebAPI — caminho das credenciais

A senha do usuário existe **só como hash PBKDF2** no
`qBittorrent.conf` (irrecuperável; guardá-la em claro seria um
furo). Caminho escolhido e documentado no código: **sessão
local** — `WebUI\LocalHostAuth=false` no conf dispensa senha
**somente para conexões de 127.0.0.1** (deste aparelho); quem
acessa a WebUI pela rede continua precisando de usuário/senha.
O `20-torrent.start` garante a linha a cada boot; se faltar
(perfil antigo), o próprio publicar.py a aplica no conf e
reinicia o qBittorrent uma vez (autocorreção logada + evento).
No aceite, `GET /api/v2/app/version` sem login respondeu
`v5.0.2` e a linha constava no conf. O torrent é adicionado com
`savepath=dados/midia` (a cópia já presente), `skip_checking=
false` (ele **confere** as peças) e entra semeando:
estado observado `stalledUP`, progress `1`.

### lista.json, Merkle e assinatura do aparelho

`dados/midia/lista.json`: `{gerado, arquivos[{nome, tamanho,
sha256, infohash, publicado}] (ordenados por nome), merkle_raiz,
assinatura}`.

- **Merkle (desenho exato)**: folhas = os 32 bytes do sha256 de
  cada arquivo, na ordem por nome; cada nível junta pares com
  `sha256(esq‖dir)`; folha ímpar sobrando é **promovida como
  está** (não duplica); lista vazia ⇒ raiz = `sha256("")` =
  `e3b0c442…b855`.
- **Assinatura**: par Ed25519 **do aparelho**, gerado na primeira
  necessidade em `dados/.config/publicar-chave.pem` (privada,
  600, nunca sai de `.config`); pública exportada para
  `dados/midia/lista.json.pub`. Domínio de confiança **distinto**
  da chave do projeto (que assina manifestos OTA e nunca entra
  no OS). A assinatura cobre a forma canônica: JSON de
  `{"arquivos": [...], "merkle_raiz": "..."}` com chaves
  ordenadas, separadores `,`/`:` sem espaços, UTF-8, via
  `openssl pkeyutl -sign -rawin`.
- **Verificação** (`publicar verificar` e interna pós-publicação):
  recalcula o sha256 de cada arquivo em midia, reconstrói a
  árvore e confere raiz + assinatura (pública derivada de
  `.config`, a mesma exportada). Íntegra:
  "lista íntegra: N arquivos, raiz confere, assinatura válida".
  Divergência: `ADULTERADO: <nome> (sha256 nao confere)`; se
  nenhum arquivo difere, diz se falhou a **raiz** ou a
  **assinatura**.

## DEFEITO DE PLATAFORMA achado no aceite (e contornado)

O primeiro aceite falhou em bloco: a pasta `dados/publicar`
nunca era criada. Investigação com starters-marcador plantados
no componente ativo (posições 04/50/94/96/98/99, modos 755 e
750, dois boots, logs em `logs/debug96*.log`): **nenhum
disparou**, embora o sombreamento copiasse todos os arquivos
(ota.log: "30 arquivos sobre a imagem").

Causa: o serviço `local` do OpenRC expande a lista
`/etc/local.d/*.start` **uma única vez, com os arquivos da
imagem 9.1**. Starter **substituído** roda com o conteúdo novo
(o caminho já estava na lista — é por isso que o OTA sempre
funcionou para 20/40/50…), mas starter **novo** (95, 96, 97…)
nunca entra na fila, e a raiz não persiste entre boots para
corrigir isso no boot seguinte. Consequência herdada: o laço do
backup (95) e o espelho de eventos (96) da Etapa 6 também nunca
rodaram no boot — as provas da Etapa 6 eram todas por invocação
manual (`backup agora`, shell), que segue funcionando; fica o
registro para a coordenação decidir o conserto estrutural
(imagem futura ou gancho equivalente).

Contorno desta etapa (só sobrescreve, sem imagem nova): o vigia
é lançado pelo **`40-midia.start`** (starter da imagem,
substituído por este componente), com guarda anti-duplicidade
por `/proc`. O `97-publicar.start` permanece no componente como
ponto oficial para imagens futuras, com a mesma guarda.

## Aceite QEMU (9.1 pristine + disco PROPRIA_BACKUP + repo build96)

Driver `testar_ota96.py` (log `logs/driver96b.log`, resumo
`logs/aceite96.log`): **54/55** — a única "falha"
(`eventos: ha evento de publicacao`) era artefato de captura do
driver (o segmento voltava antes das linhas de eventos); a prova
direta veio no boot de conferência `logs/debug96g.log`:
`eventos.log` com exatamente 4 elos — `publicado: teste1.bin`,
`publicacao-verificada: integra (teste1.bin)`, idem foto2.png —
e `evento.py verificar` = **INTEGRA 4**.

Resultados objetivos:

- OTA: 5 componentes baixados/aplicados (servicos 9.0→9.2.1,
  shell 9.1→9.3.0 etc.); no boot 2, `atualizar` sob o shell novo
  **ancorou** a corrente local no v4 e `atualizar historico`
  mostrou "manifesto 4 … corrente integra (OK)".
- Arquivo 1 (`teste1.bin`, 300 KiB, seed fixa 42):
  sha256 `e7a205d2…443131` idêntico no host, no original e na
  cópia em midia (644); infohash na lista e na API =
  `9924b1d1a73e8032a82dde8f51a6de6531ce4042` (o mesmo calculado
  na bancada do host — criação determinística); API:
  `stalledUP`, progress `1` (semeando o conferido, sem baixar).
- `lista.json` com 1 arquivo: raiz = o próprio sha256 (folha
  única); com 2 arquivos (`foto2.png`, sha256 `b1ff9c8e…46640`):
  raiz `f724d13d…5a05e4de1`, **recalculada no host** pelo script
  independente (`hosttest/verificar_independente.py`) a partir
  da lista capturada + cópias = CONFERE; assinatura **válida**
  via `openssl pkeyutl -verify` com a `lista.json.pub` exportada
  — no host e dentro do guest (VEREDITO: INTEGRA nos dois).
- Adulteração: 1 byte trocado na cópia ⇒ `publicar verificar` =
  `ADULTERADO: teste1.bin (sha256 nao confere)`; byte restaurado
  ⇒ "lista íntegra: 1 arquivos, raiz confere, assinatura válida".
- Compartilhamento somente-leitura: publicado visível em
  `arquivos/midia` (painel; login JWT ok) e GET HTTPS 8443 com
  sha256 idêntico; modo de `dados/midia` **755 antes e depois**.
- Regressões: versao/ajuda/discos/backup status/painel/eventos
  íntegros, como nas etapas anteriores.

## Bancada no host (antes do QEMU)

`hosttest/`: mock da WebAPI + publicar.py com
`PROPRIA_BASE_DADOS`/`PROPRIA_QBIT_URL` de teste — publicação,
Merkle de 1 e 2 folhas, adulteração acusada, **republicação**
(hash novo ⇒ infohash novo `d70747e0…`, torrent antigo removido)
e verificação independente, tudo verde. O mock recalculou o
infohash a partir do `.torrent` recebido e obteve o mesmo valor
do publicar.py (bencode canônico conferido por terceiro).

## Fronteira honesta

- O lado da loja (Vercel/Firestore) consumir o `lista.json` é
  passo futuro, fora desta etapa. O lado do NAS está completo e
  provado, com a pública exportada para a loja verificar.
- Estado de seeding sem pares é `stalledUP` (família uploading);
  com pares, o qBittorrent mostra `uploading` — os dois são
  "semeando" e o fluxo aceita a família inteira.
- Arquivo reescrito no mesmo segundo, com mesmo tamanho e mtime
  de precisão de float igual, poderia escapar da detecção de
  mudança até o mtime mudar (o hash é conferido sempre que
  tamanho/mtime diferem do publicado).
- O app Compartilhar não ganhou a linha de publicados (opcional
  da etapa); o obrigatório (shell + serviço) está completo.
