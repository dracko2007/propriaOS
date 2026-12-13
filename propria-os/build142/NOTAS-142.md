# NOTAS-142: build142 (v33.5)

Rodada dos 3 achados do dono no hardware real sobre a v33
(relatados em 2026-12-13): os 4 quadrados seguem na barra
mesmo apos reiniciar, a sessao remota (Terminal) nao mostra
barra nem Iniciar, e o boot demora ate a tela de login.
Investigacao previa: build142-investigacao/RELATORIO-142.md
(provas por renderizacao em Xvfb, nao grep).

Base: v33 publicada (manifesto 39836ad8, anterior v32.5).
Destino pelo fluxo do dono: publicar a v33.5 e o aceite
anda pelos logs do hardware real dele.

Componentes novos: **desktop 9.4.32** e **servicos 9.4.35**.
motor 9.18, shell 9.5.13 e apps 9.3.36 herdados sem mudanca
(copia byte-exata no pacote, sha conferido). Cadeia: **v33.5**
publicada, manifesto sha256
b91675138f09d36319cdaa4dffacfaec703dc32bbb6c35f58e15ec4609e7e3f7,
anterior = 39836ad8 (v33).

## Frente 1: desktop 9.4.32 (barra remota + varredura)

Causa provada na investigacao: regressao da build140
(correcao 2.17). O salvar() do motor 9.18 levanta erro ao
falhar; o desktop_sessao chama salvar("dados/.config/
ux.conf") no topo da subida (aplicar_desempenho), antes de
mostrar a barra, sem tentar/erro. Como usuario comum da
sessao remota o fopen falha (arquivo do root) e o processo
morria antes da barra, reiniciando a cada 2 s pelo laco da
sessao-remota. Os icones apareciam porque sao do pcmanfm,
processo independente.

Correcao base: tentar/erro em volta desse salvar (copia da
investigacao, funcao byte-identica a provada).

Varredura completa dos demais salvar() e escritas em
caminho do root, em todos os apps e no desktop (tabela
inteira em VARREDURA-A.md). Vereditos: contexto root
(apps de administracao so abrem com app_admin + portao do
escolher), escritos ja protegidos por tentar/erro, escritas
essenciais (mantido o erro visivel) e escritas por
executar_cmd (nunca levantam). 4 pontos novos do tipo (ii),
todos no desktop, corrigidos no mesmo padrao
(tentar { salvar(...) } erro { }):
- dados/.config/rede.conf em ao_bandeja_conectar: o erro
  abortava o callback antes do aviso "Conectado".
- dados/.sistema/abrir-config.txt em ao_relogio_clique e em
  ao_datahora_mais: marca nao essencial que abortava a
  abertura das Configuracoes.
- dados/.config/ux.conf em salvar_conf (popup Data e Hora):
  o erro abortava o fechar/reabrir do popup.
Nenhum ponto (ii) caiu em app: nao ha comp-apps nesta
rodada e o apps segue 9.3.36.

Mais o xinitrc do desktop: marca_login da instrumentacao
de boot (frente 3) inserida no laco do login, com source
guardado por [ -f ] e 2>/dev/null (falha de log nunca
quebra o xinitrc).

Provas (provas/A-desktop/, Xvfb + motor 9.18, rerodaveis
por rodar_provas.py): (a) barra local da 9.4.32 com slots
vazios: 0 px da cor #9ec3f7, gradiente puro; (b) slot
ocupado: so o titulo, sem caixa; (c) sessao remota como
nobody com ux.conf do root 644: barra completa renderizada
(0 px pretos na faixa); (d) sintaxe do arquivo final pelo
motor estatico para no mesmo primeiro builtin que a base
9.4.31, e o salvar_conf final extraido verbatim rodou como
nobody provando as marcas de continuacao.

Sobre os quadrados da foto local: a prova da investigacao
mostrou que o codigo da v33 NAO desenha os retangulos (0 px)
e o da v32.5 desenha (1.568 px). A barra fotografada roda
desktop 9.4.30 ou anterior em disco: ver a pendencia do
diagnostico abaixo e a frente 2, que fecha o caminho do
descarte silencioso.

## Frente 2: aplicador OTA sem descarte silencioso (servicos)

Defeito (investigacao, secao 2b): o aplicar.py pulava
pacote pendente ausente, aplicava o resto do plano e
apagava pendentes/ no fim: aplicacao pela metade, sem
retry nunca. Era o caminho provavel da maquina dele ficar
com apps 9.3.36 e desktop 9.4.30.

Desenho novo em aplicar.py:
- Pre-verificacao completa do plano antes de qualquer
  backup ou troca: existencia do pacote, sha256 contra o
  manifesto ancorado e versao.txt de dentro do pacote.
  Qualquer falha recusa o ciclo INTEIRO: nada troca,
  nenhum backup, nenhum aguardando-boot-ok, pendentes/
  preservado byte a byte, ota.log nomeando o pacote e o
  motivo com "(tentativa N de 3)".
- Contador persistido em .sistema/ota-tentativas (JSON,
  fora de pendentes/ de proposito): incrementa so com a
  mesma causa; causa nova recomeca em 1; sucesso ou
  rollback limpam.
- Na 3a falha pela mesma causa, a fila vai para
  .sistema/pendentes-rejeitados/ (com sufixo de data/hora
  se ja houver uma rejeicao anterior) e o log registra
  motivo e destino: o boot nunca trava para sempre.
- Caminho feliz inalterado (backup, troca, aplicados.txt
  com fsync da build140, aguardando-boot-ok) e a fila so
  e removida se todos os componentes do plano aplicaram.

Provas (provas/B-aplicador/, harness com o aplicar.py
real, 51 verificacoes PASS): desktop ausente nao aplica
nada e preserva a fila; boot seguinte com o pacote aplica
tudo; sha divergente idem; versao.txt ausente/divergente
idem (na build140 esses casos descartavam o componente);
3 boots com a mesma falha rejeitam a fila com registro e
o 4o boot e normal; caminho feliz direto; e a prova
antiga da build140 de queda no meio do laco segue verde.

## Frente 3: boot ate a tela de login (servicos + overlay)

O dono confirmou: a demora e ate aparecer o login.

(a) Sombreamento incremental no componentes.py: copiar_arquivo
pula destino com mesmo tamanho e mesmo st_mtime_ns (o
copy2 preserva o mtime, comparacao estavel entre boots) e
o log por componente no ota.log ganhou copiados, pulados
e tempo ("boot-tempos: componentes/<nome> levou Xs
(uptime Ys); copiados A, pulados B"). Semantica igual:
removidos.txt intacto, nenhuma delecao nova. Medido na
investigacao: o servicos sao 417 MB em 1.641 arquivos
copiados a cada boot; o boot normal vira varredura de
stat. A correcao pousou nas DUAS copias vivas do arquivo:
a do componente servicos (entregue nesta rodada) e a da
imagem (overlay/opt/propria/sistema/ota/componentes.py,
editada no lugar): quem executa em todo boot e a copia da
imagem, porque a raiz nao persiste entre boots; a do
componente vale se a raiz instalada um dia persistir e
para a proxima ISO ja nascer certa.
(b) 90-desktop.start: udevadm settle --timeout=5 (era 15),
com a medicao SETTLE_SEG registrada como antes. O udevd
segue assentando em background quem passar de 5 s.
(c) 00-dados.start: espera do PROPRIA_DADOS em passos de
0,2 s (contador PASSOS, teto 75 = os mesmos 15 s).
(d) Instrumentacao integrada: opt/propria/sistema/
marca-boot.sh (byte-identico ao da investigacao) e marcas
marca_inicio/marca_fim nos starters pre-login do
componente (00, 03, 05, 10, 15, 20, 30, 40, 50, 60, 70,
80, 90), com source guardado por [ -f ] e || true na
marca_fim (provado: "." sobre arquivo ausente encerra o
script em ash/dash; a instrumentacao nunca quebra nem
atrasa um starter, tudo com 2>/dev/null, nenhuma espera
nova). O 00 promove as marcas pre-mount de /tmp para
dados/.sistema/boot-tempos.log apos montar. 01 e 02
vivem so na imagem: as marcas deles entram na proxima
ISO (o marca-boot.sh ja esta pronto) e, num boot de
imagem nova, a marca do 00 so aparece quando o arquivo ja
esta na raiz sombreada; a ausencia e inofensiva pelo
source guardado. marca_login no xinitrc (frente 1).

Provas (provas/C-boot/): componentes.py real das duas
copias sobre fixture (boot 1 copia tudo, boot 2 copia 0,
arquivo com mtime ou tamanho alterado e copiado,
removidos.txt apaga o alvo); sh -n nos 13 starters e no
marca-boot.sh; laco de espera extraido do 00-dados
(dispositivo no 1o passo sai em 0,21 s; ausente para no
passo 75 em 15,38 s); marca-boot.sh real gravando no
formato certo e, com o destino do log impossivel, o
starter continua e sai 0.

Fora de escopo, registrado: a copia do overlay do
componentes.py nao tem o recurso removidos.txt (build107),
que so existe na copia do componente; se a copia da
imagem e a executora permanente, o removidos.txt hoje nao
roda no hardware real. Portar para a imagem na proxima
ISO, junto com as marcas dos starters 01/02.

Pendencia da build141 paga nesta rodada: o
instalar-modelo.sh corrigido (par do ia_conversa 9.3.36)
foi promovido para a staging do servicos
(opt/propria/sistema/ia/instalar-modelo.sh, membro MOD do
servicos 9.4.35): a fonte canonica nao fica mais dividida
entre apps e servicos.

## Publicacao

- OTA v33.5 PUBLICADA em 2026-12-13 na Release fixa ota
  (id 466430482), na ordem provada: walk-link
  manifesto-33.json/.sig, desktop-9.4.32, servicos-9.4.35
  por ultimo entre os tarballs, manifesto.json/.sig POR
  ULTIMO. Nota de processo: o publish do gh_ota lista os
  assets com per_page=100 e a release passou de 140
  assets, entao o manifesto.json antigo nao foi achado
  para substituicao e o upload respondeu 422
  already_exists; resolvido apagando os assets antigos do
  manifesto (871421530 e 871421694) e subindo os novos
  com upload direto.
- Verificacao publica sem credencial: manifesto.json
  servido com sha256 b9167513..., byte a byte igual ao
  local, assinatura Ed25519 verificada com a chave
  publica, versao 33.5 e anterior 39836ad8 (v33).
- desktop 9.4.32: sha256
  63c7dc0aff4f331e1f5a3aea05b859e97964f05a2c01104e701964f3265949c8
  (117.065 B). servicos 9.4.35: sha256
  608d423a64645d55e9def5eaab786ed9e605a871487c05f8e8daad8b63491faf
  (372.257.606 B).

## Pendencias registradas

- DIAGNOSTICO DA MAQUINA DELE (explicito, nao executado
  nesta rodada porque o notebook esta no Propria OS):
  quando ele voltar ao Debian, ler na PROPRIA_DADOS, pelo
  conector Meu PC: (1) .sistema/componentes/desktop/
  versao.txt; (2) no .sistema/ota.log, procurar
  "componente aplicado: desktop -> versao 9.4.31",
  "ERRO: pacote pendente nao encontrado:
  .../desktop-9.4.31.tar.gz" ou "ROLLBACK executado:
  componentes restaurados:" com desktop 9.4.30;
  (3) a linha por boot "componente sombreado: desktop
  <versao>". Isso fecha se a v33 nao aplicou o desktop
  por pacote ausente (mecanismo que a frente 2 corrige)
  ou por rollback de ciclo.
- A instrumentacao so rende numeros no proximo boot dele
  no hardware real (boot-tempos.log); nada aqui mediu o
  boot do Fujitsu.
- O sombreamento incremental so acelera do segundo boot
  em diante (o primeiro com a v33.5 copia o que mudou,
  incluindo os arquivos desta rodada).
- Aceite em guest NAO executado (fluxo do dono: ele
  atualiza o Fujitsu da v33 para a v33.5 e os crashes
  viram log).
