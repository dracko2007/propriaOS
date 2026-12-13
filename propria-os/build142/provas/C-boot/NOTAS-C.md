# Frente C (boot pre-login): notas de integracao

## Qual componentes.py roda no boot, e onde a correcao pousou

Unico chamador no sistema inteiro: `overlay/etc/local.d/02-componentes.start`
(so existe na imagem), que roda
`python3 /opt/propria/sistema/ota/componentes.py`.

Duas copias do mesmo papel:

1. `overlay/opt/propria/sistema/ota/componentes.py` (imagem): e a copia
   presente no caminho executado quando o 02 roda num boot vindo da
   imagem. Evidencia de que a raiz rodante nao guarda o sombreamento
   entre boots: os comentarios vigentes de 05-usuarios.start e
   50-webui.start dizem "/etc vive em RAM", e o sombreamento copia a
   arvore inteira a cada boot justamente porque nada persiste na raiz.
   Nesse desenho, quem executa em todo boot e a copia da imagem.
2. `comp-servicos/opt/propria/sistema/ota/componentes.py` (9.4.34,
   vigente): e a copia que o OTA entrega e que o sombreamento copia
   sobre o caminho da imagem durante o boot (tarde demais para aquele
   boot: o processo ja leu o arquivo da imagem). Se um dia a raiz
   instalada persistir, ela passa a executar do segundo boot em diante.

Decisao: as DUAS foram corrigidas com o mesmo sombreamento
incremental e a mesma linha de tempo no ota.log.

- Entrega OTA: `build142/comp-servicos/opt/propria/sistema/ota/componentes.py`
  (merge sobre a vigente da build140, com removidos.txt intacto).
- Imagem: `overlay/opt/propria/sistema/ota/componentes.py` editado no
  lugar, para a proxima ISO ja nascer com a correcao (sem isso, o
  ganho do suspeito n. 1 nao aparece no hardware, porque o OTA sozinho
  nao troca o executor).

Divergencia pre-existente encontrada (nao mexida, fora do escopo):
a copia do overlay NAO tem o recurso removidos.txt (build107/M2), que
so existe na copia do comp-servicos. Se a copia da imagem e a
executora permanente, o removidos.txt hoje nao roda no hardware real;
vale o coordenador decidir portar o removidos.txt para o overlay na
proxima ISO.

## Marcas dos starters 01 e 02

01-atualizar.start e 02-componentes.start vivem so na imagem (nao
existem no componente servicos). As marcas deles entram na proxima
ISO: o marca-boot.sh entregue ja traz marca_inicio/marca_fim
genericas e o padrao de insercao e o mesmo dos demais starters
(source guardado por [ -f ... ] + marca_inicio/marca_fim com
2>/dev/null). O 00-dados tem o mesmo limite num boot vindo de imagem
nova: ele roda ANTES do 02 sombrear o marca-boot.sh, entao a marca
dele so aparece quando o arquivo ja esta na raiz (ISO nova ou raiz
persistente); o source guardado faz a ausencia ser inofensiva
(provado na prova d, caso 3).

## Ajustes de robustez sobre o desenho do fontes-boot

- O `.` (source) sobre arquivo ausente ENCERRA o script em ash/dash
  (provado nesta maquina: exit 2 sem rodar o resto). Por isso todos
  os starters usam `[ -f /opt/propria/sistema/marca-boot.sh ] && . ...`
  em vez do source direto do README.
- `marca_fim` e a ultima linha de cada starter: sem o marca-boot.sh,
  o comando inexistente devolveria 127 como exit do starter. Todas
  as chamadas de marca_fim levam `|| true`.
- Starters com `exit` no meio (guardas de disco nao montado, exit 1
  do 00-dados) nao executam a marca_fim daquele caminho; a
  marca_inicio fica registrada. E o desenho do fontes-boot
  (marca_fim como ultima linha), mantido.

## O que mudou, arquivo a arquivo

- comp-servicos/opt/propria/sistema/ota/componentes.py: pulo por
  tamanho+mtime (st_mtime_ns) em copiar_arquivo, que passa a
  devolver copiou/pulou; destino symlink com origem comum e
  substituido (o copy2 escreveria atraves do link); log
  "boot-tempos: componentes/<nome> levou Xs (uptime Ys); copiados
  A, pulados B" por componente. Linha "componente sombreado"
  original intacta (n = copiados + pulados). removidos.txt sem
  nenhuma alteracao.
- overlay/opt/propria/sistema/ota/componentes.py: o mesmo merge
  sobre a copia da imagem.
- comp-servicos/etc/local.d/00-dados.start: espera do
  PROPRIA_DADOS em passos de 0,2 s (PASSOS, teto 75 = 15 s);
  mensagem de aparecimento agora mostra segundos e passos. Falhas
  (exit 1) sem alteracao.
- comp-servicos/etc/local.d/90-desktop.start: udevadm settle
  --timeout=5 (era 15); SETTLE_SEG e os ecos finais intactos.
- comp-servicos/etc/local.d/{03,05,10,15,20,30,40,50,60,70,80}.start
  e os dois acima: marca_inicio/marca_fim do marca-boot.sh.
- comp-servicos/opt/propria/sistema/marca-boot.sh: novo, identico
  ao fontes-boot da investigacao.
- Desktop NAO editado: trecho exato do marca_login para o xinitrc
  em insercao-xinitrc.txt, nesta pasta.
