# build142 Frente A: varredura de salvar() e escritas em caminho do root

Base varrida: apps vigentes 9.3.36 (tarball v33 publicado; identico a
build140-auditoria/comp-apps, exceto ia_conversa.propria, identico ao de
build141-correcoes/comp-apps) e o desktop_sessao.propria 9.4.32 final.

Criterio de contexto, provado no codigo:
- Apps de administracao (Configuracoes, Central de apps, Atualizador,
  Usuarios Terminal, Instalador, Painel do NAS) so abrem para root:
  desktop_sessao.propria app_admin() (linhas 1988 a 1995 da 9.4.31) e o
  escolher() barra nao-root. Escrita deles roda em contexto root.
- Callbacks de GUI (clique, area_clique, lista, Enter) sao despachados
  pelo motor 9.18 via gui_chamar_seguro (propria.c:2770): um erro vira
  aviso no stderr e o processo NAO morre; o que se perde e o resto do
  callback. Timers tem a mesma rede (gui_disparar_timer), mas o timer
  e desativado apos o erro.
- executar_cmd() com redirecionamento em shell nunca levanta erro no
  Propria: a falha do comando externo nao mata app nenhum. Todos os
  pontos desse tipo foram classificados como seguros sem correcao.
- Perigoso de verdade: salvar() fora de tentar/erro e fora de callback,
  em especial no topo da subida (foi o caso do ux.conf).

## desktop_sessao.propria (linhas da 9.4.31; o arquivo final e o da investigacao mais os 4 envoltorios novos)

- :225 salvar("marcador-relogio.txt") em tique(): so no modo de teste
  (PROPRIA_DESKTOP_TESTE), caminho relativo da pasta de teste, e tique
  e timer protegido. Seguro, sem mexer.
- :251 e :1832 salvar("marcador-desktop.txt") em lancar()/acao_energia():
  idem, so em modo de teste; acao_energia ja e chamada dentro de
  tentar/erro no tique. Seguro, sem mexer.
- :758 salvar("dados/.sistema/.wifi-conectar.tmp") em
  ao_bandeja_conectar(): escrita ESSENCIAL (e o arquivo que o rede.sh
  le para conectar, com a senha). Contexto: callback protegido.
  Veredito (iii): manter o erro visivel, sem mexer.
- :767 salvar("dados/.config/rede.conf") em ao_bandeja_conectar():
  persistencia da rede DEPOIS da conexao ja ter dado certo; nao
  essencial para a sessao atual. Como usuario comum o erro abortaria
  o callback antes do aviso "Conectado" e da remontagem do painel.
  Veredito (ii): CORRIGIDO na 9.4.32 final (tentar/erro em volta).
- :950 (961 no final) salvar("dados/.config/ux.conf") em
  aplicar_desempenho(): o defeito da sessao remota. Ja corrigido na
  investigacao, mantido identico. Veredito (ii), feito.
- :2665 salvar("dados/.sistema/abrir-config.txt") em
  ao_relogio_clique(): marca nao essencial; o ato essencial e o
  escolher("Configuracoes") logo depois, que o erro abortaria.
  Veredito (ii): CORRIGIDO na 9.4.32 final.
- :2713 salvar("dados/.config/ux.conf") em salvar_conf(), chamado por
  ao_datahora_segundos()/ao_datahora_data(): persistir exibicao
  (segundos/data) e nao essencial, mesmo criterio do desempenho; o
  erro abortaria o fechar e reabrir do popup Data e Hora.
  Veredito (ii): CORRIGIDO na 9.4.32 final.
- :2742 salvar("dados/.sistema/abrir-config.txt") em
  ao_datahora_mais(): igual ao :2665. Veredito (ii): CORRIGIDO.
- Escritas por executar_cmd no desktop (touch da marca de crash em
  ao_crash_enviar, rm de marcas, mkdir/install/chmod do Wi-Fi):
  shell nao levanta; seguras, sem mexer.

## Apps 9.3.36 (arquivo:linha, funcao)

Ja protegidos por tentar/erro no proprio codigo, sem mexer:
- bloco_de_notas.propria:36 (b_salvar, caminho escolhido pelo usuario;
  ja avisa na tela quando nao salva)
- cadeia.propria:83 (topo do app de console dentro de tentar/erro
  geral; ARQUIVO = dados/cadeia-loja.json)
- central.propria:78 (registrar_apps_central; e app admin/root alem disso)
- gerenciador.propria:24 (console, dentro de tentar/erro; escreve
  dados/relatorio.txt relativo)
- vpn.propria:90 (ao_copiar_url)
- ia_conversa.propria: 632, 2007, 2076, 2139, 2407, 2770, 2781,
  2815, 2884, 2903, 2928, 3035, 3833, 3845 (todos dentro de tentar/erro)

Contexto root (app admin, ver criterio acima), sem mexer:
- atualizador.propria:325 (ao_salvar_repo, CONF_OTA =
  dados/.config/atualizar.conf; escrita essencial do app)
- atualizador.propria:462 (iniciar_worker, WORKER_ARQ =
  dados/.sistema/tmp-ota/ota-ui-worker.py; essencial: e o codigo do
  worker da OTA)
- configuracoes.propria:128 (salvar_conf, ux.conf), :472
  (ao_aplicar_fuso, hora.conf), :587 (ao_salvar_energia,
  energia.conf), :688 (ao_salvar_rede, .redes-tmp): todas essenciais
  e em app que so o root abre. Veredito (i)/(iii).
- usuarios_terminal.propria:129 (salvar_acessos,
  dados/.config/acesso-usuarios.txt) e :206 (escrever_senha_tmp,
  dados/.sistema/.tmp-senha-usuarios): app admin/root, escritas
  essenciais. Veredito (i)/(iii).
- instalador.propria:261, :314, :490, :496, :499: roda so na sessao
  live de instalacao, como root; arquivos na pasta do app
  (/opt/propria) e essenciais ao plano de instalacao. Veredito (i)/(iii).

Usuario comum, callback protegido, escrita essencial, sem mexer
(veredito iii; o erro fica visivel no stderr e a acao nao finge
sucesso):
- ia_conversa.propria:1643 (escrever_banda, ARQ_BANDA: IPC da janela
  de banda), :1780 e :1814 (ao_area, idem), :1984 (disparar_pergunta,
  ARQ_PERGUNTA: e a pergunta que o backend le), :2101 e :2102
  (copiar_texto, copia e destino escolhido), :2533 (ao_copiar_link),
  :2590 (ao_importar, ARQ_IMP_CAMINHO: IPC da importacao), :2989
  (ao_nuvem_salvar, ARQ_NUVEM_TMP: staging da chave da nuvem)

Escritas por executar_cmd em dados/.config, dados/.sistema e
/opt/propria (shell, nunca levanta; sem mexer): atualizador :324,
:461, :667; captura :116, :287; central :197, :199, :202;
configuracoes :682, :852, :1048; ia_conversa :918, :1985, :2009,
:2103, :2410, :2534, :2591, :2772, :3020, :3835; instalador :262,
:315, :501; vpn :88, :94, :187, :189.

Apps sem nenhum salvar(): arquivos, calculadora, cliente_torrent,
compartilhar, desligar, dispositivos, fotos, saude, torrent.

## Resultado da varredura

- Nenhum ponto do tipo (ii) caiu em app: nenhum app foi copiado para
  a build142 (nao existe comp-apps nesta frente).
- Os 4 pontos (ii) novos caem todos no desktop e foram corrigidos no
  comp-desktop da build142, no mesmo padrao da correcao do ux.conf
  (tentar { salvar(...) } erro { }, gramatica sem variavel no erro).
