# NOTAS-141: build141-correcoes (v33)

Rodada dos 3 achados do dono no hardware real sobre a v32.5
(relatados e investigados em 2026-12-13, causas provadas
antes desta rodada). Base: fontes da build140-auditoria
(v32.5 publicada, manifesto e580d0c2, anterior v32).
Destino pelo fluxo do dono: publicar e o aceite anda pelos
logs do hardware real dele.

Componentes novos: **apps 9.3.36** e **desktop 9.4.31**.
motor 9.18, shell 9.5.13 e servicos 9.4.34 herdados sem
mudanca (copia byte-exata no pacote). Cadeia: **v33**
publicada, manifesto sha256
39836ad8380d571d530e09c6be6fff285aedc39018baf23df252064fc283f309,
anterior = e580d0c2 (v32.5).

Provas: provas/prova_build141.py -> provas/resultado.txt
(5 provas, todas verdes).

## Correcao 1: os 4 quadradinhos da barra Luna (desktop)

Causa (investigacao): os fundos dos slots de janela
(caixa_arredondada "#2f6fd0" no laco de criacao dos slots,
desktop_sessao.propria) nasciam com a barra e nunca eram
apagados; slot vazio mostrava o quadrado.

Correcao (a pedida pelo dono, literal): a linha da
caixa_arredondada do laco de slots foi REMOVIDA. Slot
vazio nao mostra nada; ocupado mostra so o titulo (o
rotulo e a area_clique nao mudaram; atualizar_slots ja
era so mudar_texto). Modo UX, bandeja, relogio e botao
Janelas intocados: o diff contra a build140 tem UM hunk,
o do laco de slots.

Prova: PROVA 1 (grep da linha: 1 na base, 0 na build141;
diff de 1 hunk; balanceamento) e PROVA 2 (o arquivo
interpretado pelo motor ate o primeiro builtin de GUI,
identico a base).

## Correcao 2: a tela da IA some 2 a 3 s nas acoes (apps)

Causa: toda acao destruia e recriava a janela e a
remontagem rodava 2 a 4 python3 ia.py sincronos
bloqueantes (no "usar", 4 partidas frias, 2 redundantes).

Aplicado no ia_conversa.propria:
- (a) ao_usar_sel: sumiram o executar_cmd sincrono do
  "usar" e o ler_modelos() duplicado (o detectar() ja
  relia). O "usar" agora e DESTACADO (disparar_usar):
  nohup + usar.fim vigiado pelo tique, o nome vai por
  arquivo (usar-nome.txt, o cuidado do importar), sem
  waitpid no callback; o tique conclui a troca de tela
  com a janela viva. O mesmo caminho vale para o
  ao_usar_importado (o "Usar agora" do Procurar, mesma
  acao e mesmo defeito). Aviso "Trocando o modelo
  ativo para X..." escrito no lugar.
- (b) Excluir em 2 toques: o 1o toque NAO fecha mais a
  janela: arma, escreve o aviso por definir_mod_aviso e
  acende o "Confirmar exclusao?" no rotulo PRE-ALOCADO
  ao lado do botao (rot_excluir_id). DESVIO registrado:
  o texto do BOTAO em si nao muda, porque o mudar_texto
  do motor 9.18 so aceita rotulo (tipo 1) e campo
  (tipo 3) e ENCERRA o app em botao (tipo 2) - prova no
  fonte do motor (comp-motor/propria.c, mudar_texto) e
  na PROVA 3 (o app nao chama mudar_texto em botao).
  O resultado visual e o mesmo (a confirmacao aparece
  junto do botao, sem remontar). O 2o toque executa o
  rm, invalida o cache, rele a prateleira UMA vez e
  remonta SO para reconstruir a lista (o widget de
  lista do motor nao tem remover item); essa remontagem
  nao roda python nenhum (prateleira em cache recem-lida
  e nuvem em cache). Selecionar outro modelo desarma e
  apaga o rotulo (ao_mod_sel/ao_sug_sel).
- (c) Baixar: iniciar_download NAO fecha a janela
  quando a origem e a tela de Modelos (volta="modelos"):
  o script ja roda em nohup; o tique (agora registrado
  tambem em montar_modelos e montar_procurar) vigia o
  download.fim e atualiza a tela no fim. Da conversa, o
  comportamento e o de sempre (a tela de progresso mora
  la, achado do aceite build124).
- (d) Cache da prateleira: ler_modelos() e
  ler_estado_nuvem() guardam o resultado
  (prateleira_cache/nuvem_cache) e so reexecutam o
  python quando invalidado: fim de usar, fim de
  download, fim de importacao, exclusao, salvar/apagar
  a chave da nuvem (6 pontos de invalidacao, PROVA 3).
  Montar a tela nao rele mais nada.

Provas: PROVA 2 (interpretacao completa pelo motor,
comparativa com a base) e PROVA 3 (greps estruturais de
cada caminho). Limite honesto: o app grafico nao executa
nesta VM (sem X) - a prova e interpretacao + estrutura,
o padrao das frentes de GUI da build140.

## Correcao 3: o progresso mostra o nome de outro modelo

Causa: o download em si e integro (URL, arquivo e total
nascem do mesmo registro); o nome exibido vinha da
variavel de sessao dl_rotulo, e a selecao dos Sugeridos
era invisivel na tela.

Aplicado:
- (a) Fonte unica do progresso: o tique le o NOME da
  linha 2 do download-atual.txt e o TOTAL da linha 3
  (nova) a cada tique, e o detectar() restaura os dois
  ao reabrir. A linha 3 e gravada pelo
  instalar-modelo.sh a partir da variavel nova
  IA_MODELO_BYTES, que o iniciar_download passa do
  registro do catalogo. Sem a variavel (download
  partido por fora do app), a linha 3 vai vazia e o
  progresso mostra so os MB, como antes.
- (b) Rotulo "Selecionado: <rotulo>" para os SUGERIDOS
  em montar_modelos (rot_sug_sel_id pre-alocado na
  regiao rolavel, faixa de 22 px somada ao
  mod_total_alt), atualizado em atualizar_detalhe() -
  espelho do que ja existia para os Instalados.
- (c) Defesa em ao_baixar_sel: antes de partir, o
  aviso recebe "Baixando <rotulo> (<tamanho>)..." do
  MESMO registro s que alimenta o iniciar_download.

DECISAO de empacotamento (o script): o
instalar-modelo.sh NAO esta na arvore da build140; a
copia vigente e a da build135, byte-identica ao membro
./opt/propria/sistema/ia/instalar-modelo.sh do tarball
servicos-9.4.34 publicado (sha256 69589bd9...5e953e4e,
conferido byte a byte). A copia corrigida viaja NESTA
rodada no componente APPS como membro novo
./opt/propria/sistema/ia/instalar-modelo.sh (modo 0750,
o dele no servicos), porque: (1) a correcao e um par
app+script (o contrato IA_MODELO_BYTES/linha 3) e tem
de pousar atomica - apps separados quebrariam o par;
(2) o servicos nao tem nenhuma outra mudanca e
republicar ~372 MB por um script de 4 KB nao se
justifica; (3) o mecanismo de sombreamento
(componentes.py) copia qualquer caminho da arvore do
componente sobre a raiz, sem territorio por componente
(a trava de territorio e so do removidos.txt). Numa
rodada futura do servicos, o script corrigido deve ser
promovido a staging do servicos tambem, para a fonte
canonica nao ficar dividida - registrado como
pendencia abaixo.

Provas: PROVA 4 (o script REAL roda com wget de
bancada: download-atual.txt nasce com as 3 linhas,
linha 3 = 1834426016 com a variavel e vazia sem ela;
download.fim ok e o modelo entra na estante) e PROVA 5
(o parse das linhas 2/3, transcrito do tique, roda no
motor sobre a fixture capturada do script real:
nome=Teste (Q4), total=1834426016).

## Pendencias registradas

- Selecao por INDICE no motor (a selecao por texto do
  app continua): fica para outra rodada, como mandado.
- Promover o instalar-modelo.sh corrigido para a
  staging do servicos na proxima rodada que mexer no
  servicos (a fonte canonica hoje esta na build135 e,
  a partir da v33, o membro vigente vem do apps).
- Aceite em guest NAO executado (fluxo do dono: ele
  atualiza o Fujitsu da v32.5 para a v33 e os crashes
  viram log).

## Publicacao

- OTA v33 PUBLICADA em 2026-12-13 na Release fixa ota
  (id 466430482), na ordem provada: sonda, walk-link
  manifesto-32.5.json/.sig, apps-9.3.36 e desktop-9.4.31
  (motor/shell/servicos ja estavam na release com nome
  e tamanho identicos - o publish respondeu 422
  already_exists e nada foi substituido), manifesto.json
  e manifesto.json.sig POR ULTIMO. Verificacao publica
  sem credencial: manifesto.json servido com sha256
  39836ad8..., byte a byte igual ao local.
- apps 9.3.36: sha256
  2da7502cc5e4d434f64064d80b20d7eed553fddad15e0f3ba023779b60ce1b12
  (142.723 B). desktop 9.4.31: sha256
  5cd465deb0dede93d8404682fb3e73ba474d228b42b4eaf8782b5906bbbcc590
  (116.201 B).
- Fontes no GitHub: os 9 arquivos da rodada estao
  staged em github-push/staging/propria-os/
  build141-correcoes/ com o lote
  github-push/chunks/lote-b141-1.paths pronto. O push
  (snapshot, branch main) foi tentado duas vezes: a
  primeira morreu num restart do servico (conferido:
  nada subiu, head segue d3babe08) e a segunda parou no
  cartao de aprovacao do GitHub, que expirou sem o toque
  do dono. PENDENTE do toque dele para repetir o push.
