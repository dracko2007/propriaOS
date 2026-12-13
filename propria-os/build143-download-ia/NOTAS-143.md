# NOTAS-143: build143 (v34 PUBLICADA em 2026-12-13)

## Publicacao

- **v34 publicada** pelo sim do dono nesta conversa.
- Manifesto v34 sha256:
  `b78ec76e5e213c4115fcbf9d4d6d2758849dbfd6899bf54710823857e8e35f19`,
  anterior = manifesto da v33.5 (`b9167513...`).
- Componentes: apps **9.3.37** (tarball sha256
  `702fd08d1a862ed1300a81364d45378b88bc2dc3d1fbf3d4aa40c962e6aa2dff`,
  145.017 B); motor 9.18, shell 9.5.13, desktop 9.4.32 e
  servicos 9.4.35 herdados byte a byte.
- Ordem de subida: walk-link manifesto-33.5.json/.sig,
  apps-9.3.37.tar.gz, manifesto.json/.sig por ultimo.
- NOTA de publicacao: o publish do manifesto esbarrou num
  422 already_exists porque a release passou de 100 assets
  e a listagem do helper (per_page=100, sem paginacao) nao
  enxergava o manifesto antigo para substituir; resolvido
  apagando os 2 assets antigos por id (paginando a API) e
  repetindo o publish. Conferir em rodadas futuras.
- Verificacao publica sem credencial: manifesto servido
  com sha identico ao local, apps-9.3.37.tar.gz servido
  com o sha do manifesto, walk-link manifesto-33.5.json
  servido = sha da v33.5. TUDO CONFERE.
- Fontes no GitHub: ver a secao final desta nota.

Rodada do achado do dono no hardware real em 2026-12-13:
a IA Propria ficou travada na tela "Baixando Qwen3-1.7B
(Q8_0)... 481 MB", sem botao de baixar outro modelo.
Foto e terminal provaram: nenhum wget/curl rodando; o
processo do download morreu (reinicio) e deixou
download-atual.txt + .tmp de 481 MB. A limpeza manual
(rm do estado e do .tmp) destravou na hora.

Base: v33.5 publicada (manifesto b9167513, anterior v33).
Componente novo: **apps 9.3.37** (ia_conversa.propria +
instalar-modelo.sh viajando neste componente, par atomico
como na build141; servicos nao republica ~372 MB por um
script). Motor, shell, desktop e servicos herdados.
Destino pelo fluxo do dono: publicar como **v34** (a
partir da 33.5 o atualizador descobre v+0.5) e o aceite
anda no hardware real. Publicada com o sim dele (ver a
secao Publicacao no topo).

## Causa raiz (provada no codigo)

- detectar() confiava so na EXISTENCIA do
  download-atual.txt: arquivo presente = fase "baixando"
  para sempre, sem conferir processo.
- O tique da fase "baixando" so esperava o download.fim,
  que um processo morto nunca grava.
- O instalar-modelo.sh nao gravava o proprio PID, nao
  tinha trap de cancelamento e o wget/curl nao tinham
  timeout de rede parada.
- A tela "Baixando" nao tinha botao de cancelar: a unica
  saida era comando de terminal, que foi o que ele pediu.

## Correcao (par app + script)

Script (instalar-modelo.sh):
- Linha 4 do download-atual.txt = PID do script.
- wget -T 30; curl --connect-timeout 30 --speed-limit
  1024 --speed-time 60. Sem teto total: download lento
  mas andando nao e cortado.
- wget/curl rodam como filho guardado; trap TERM/INT
  mata o filho, limpa .tmp e estado, grava
  download.fim "cancelado".

App (ia_conversa.propria):
- download_vivo(): pgrep -f '[i]nstalar-modelo.sh' (o
  [i] impede casar com a propria linha de comando).
- detectar(): estado presente, sem download.fim e sem
  processo = download morto: limpa estado + .tmp na
  abertura, avisa "O download anterior foi interrompido
  e foi limpo" e segue para a tela normal com botoes.
- Tique "baixando": 3 tiques seguidos (~2,7 s) sem
  processo e sem fim = morto no meio: mesma limpeza,
  volta para a tela de origem com aviso.
- Botao "Cancelar o download" na tela Baixando e na
  tela Modelos (com download em voo): TERM no PID da
  linha 4 (so digitos) ou pkill pelo nome em download
  de versao antiga; o fim "cancelado" vira a mensagem
  "Download cancelado. Pode baixar de novo quando
  quiser.", nao erro de rede.
- iniciar_download: um por vez (vivo bloqueia o segundo
  com aviso; morto limpa e o novo parte), sem PID
  herdado e sem download.fim velho.

Ressalva honesta: download de versao ANTIGA com processo
vivo mas wget engasgado nao e limpo sozinho (o timeout e
do script novo); o botao Cancelar resolve esse caso sem
terminal. Na proxima rodada que mexer no servicos,
sincronizar a staging do instalar-modelo.sh de la com
esta copia, para a fonte canonica nao regredir.

## Provas

provas/prova_build143.py, resultado em
provas/resultado.txt: TODAS VERDES.
- Motor estatico: build143 interpreta o arquivo inteiro
  e morre no mesmo primeiro builtin de GUI da base
  build141 (linha deslocada pelas linhas novas).
- Script real com wget/curl de bancada: linha 4 e o PID
  vivo; TERM nesse PID grava "cancelado", apaga estado
  e .tmp, modelo nao entra na estante; wget falhando,
  o curl assume com os timeouts nos argumentos; caminho
  ok grava "ok" e remove o estado.
- O comando de limpeza extraido do app apaga estado e
  .tmp numa arvore de bancada; o padrao pgrep nao casa
  com a propria linha de comando.
- Limite de sempre: app grafico nao executa nesta VM
  (sem X); aceite no hardware real pelo fluxo dele.

## Pendente

- (feito) O sim dele para empacotar e publicar a v34
  (apps 9.3.37 sobre a v33.5) e subir as fontes ao GitHub
  na mesma rodada, pela regra permanente.
- A maquina dele ainda nao mostrou o OTA da v33.5
  (achado anterior, build142): a v34 so chega nela
  quando a cadeia andar; o diagnostico do ota.log na
  PROPRIA_DADOS segue pendente para quando ele voltar
  ao Debian.
