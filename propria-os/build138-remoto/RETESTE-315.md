# RETESTE pré-publicação da v31.5 — build138-remoto (2026-12-07 noite)

Executado ANTES de empacotar, por instrução da tarefa de publicação.
Guest a132 (v31) no rig KVM, com a bancada S0 declarada no relatório
do rig-depois (usuário `remoto` uid 1003, dirs 711, ld-musl path +
cópia de /usr/lib em dados — sem ela a sessão remota deste guest
não abre). Instalação da staging final por qemu-nbd com a VM
desligada: os 9 arquivos nos DOIS lugares (árvore do componente em
dados/.sistema/componentes/ e caminho vivo na raiz), com os modos
finais da tabela do montar-staging.py. Guest desligado ao final
pelo fluxo normal (greeter → Desligar).

## PASSOU
1. **servidor.sh (reparo de boot)** — quebrei de propósito no vivo:
   /opt 700, /opt/propria 700, barra_strut.py 750, popup_vigia.py
   660. Após o boot: /opt 755, /opt/propria 755, ajudantes 644.
   O vigia `energia-vigia.sh` (root) estava rodando pós-boot.
2. **sessao-remota.sh + ajudantes com os modos finais** — sessão
   RDP real (xfreerdp3 do host, hostfwd 3389 via HMP): os processos
   `barra_strut.py` e `popup_vigia.py` rodando COMO o usuário
   `remoto` (no rig-depois nasciam mortos a 750/660 e só rodaram
   com chmod manual de bancada). `_NET_WORKAREA` do desktop atual
   = 1280x760 (a faixa de 40 px reservada pelo strut).
3. **Modos finais de pacote** — conferidos arquivo a arquivo na
   instalação offline (640/644 desktop; 755 energia.sh; 750 os
   demais do servicos), iguais à tabela do montar-staging.py.

## FALHOU — app-vigia.sh inalcançável na sessão remota (modo 750)
- No guest, como `remoto`: executar `/opt/propria/sistema/app-vigia.sh`
  → **Permission denied, RC=126**. O arquivo sai da staging a 750
  root:root, e o desktop chama o vigia DIRETAMENTE
  (`nohup /opt/propria/sistema/app-vigia.sh "Nome" slug comando`,
  desktop_sessao.propria, função lancar) — na sessão remota o
  desktop roda como o usuário comum, então NENHUM app lança por
  esse caminho, com ou sem a parede dos logs. É o mesmo defeito de
  modo que esta rodada corrigiu no energia.sh (750→755, exceção
  provada) e NÃO aplicou ao app-vigia.sh (a correção dele foi só
  de conteúdo, e a tabela de modos manteve o 750 da origem).
- O CONTEÚDO da correção está certo, provado em simulação fiel no
  host (dir /tmp/apps 1777 como no guest, log padrão root 644,
  usuário sem privilégio): o vigia cai para o log por-uid
  (`<slug>-<uid>.log`), roda o app e sai RC=0 com a saída no log.
- Correção indicada (decisão do dono/coordenador, NÃO aplicada):
  app-vigia.sh 750 → **755** na staging e na tabela do
  montar-staging.py, mesma exceção provada do energia.sh; depois
  repetir este reteste (o item 1 do S1 no guest) e só então
  empacotar a v31.5.

## Estado ao fim
- Publicação NÃO executada (sem manifesto, sem upload, sem push
  de fontes), conforme a instrução "se falhar, pare".
- O guest ficou com a staging instalada (útil para o reteste
  seguinte) e DESLIGADO; a bancada S0 permanece, como estava.
