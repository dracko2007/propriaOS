# NOTAS-138 — Sessão remota do servidor (lado servidor, linha principal)

Rodada aberta pelo relato do dono de 2026-12-07 21:48, corrigindo o
quadro da build137: o reboot das 21:08 **foi forçado** (o botão de
desligar da sessão remota não funcionou), os apps **não abrem** na
sessão remota e "tem muita coisa fora dos conformes". Estrutura:
frentes F1/F2/F3 + RIG-ANTES + CONTRADITÓRIO + RIG-DEPOIS (regra
permanente do contraditório). **Nada publicado, nenhuma IMG gerada.**
A staging é montada por `montar-staging.py` (contagem exata em cada
substituição) a partir das propostas das frentes.

## Vereditos por sintoma

### S1 — apps não abrem na sessão remota: TRÊS causas empilhadas
1. **A posse dos logs do vigia (provada no rig; era a H2 da F1).**
   `/tmp/apps/<slug>.log` pré-existente de root (644, criado pela
   sessão local ao lançar o mesmo app) faz o `>>` do `app-vigia.sh`
   falhar **antes** de o app executar: sem janela, sem crash, sem
   rastro — violando a promessa do próprio cabeçalho do vigia
   ("nunca impede o app de rodar"). No rig: "lancado: Calculadora"
   no log e nenhuma janela; append manual = Permission denied.
2. **A flag presa do `fechar()` (mecanismo CONFIRMADO na fonte;
   ocorrência PROVÁVEL pelo contraditório).** Janela destruída por
   fora (na remota os painéis são janelas comuns do IceWM) →
   `fechar()` dá `die` → o `longjmp` aborta o callback e a flag
   (`programas_aberto` etc.) nunca zera, porque o `fechar()` vem
   antes dela. Todo clique posterior de abertura de painel morre
   igual. Reproduzido no rig (avisos em ao_item_luna,
   ao_energia_menu, ao_sair). A "prova" original era fraca num
   ponto: a linha de lançamento vai para o log DIÁRIO (que estava
   mudo para a sessão remota: logs.py engole a falha de escrita de
   usuário comum em dados/.sistema/logs/), não para o stderr.
   Alcance: só abertura de painéis; `escolher()` lança antes de
   fechar, logo cliques em itens não eram bloqueados por isto.
3. **A marca global de pop-ups** (provada na build137): a sessão
   remota consumia a marca da local e o `rm` falhava no /tmp sticky.

**Estado pós-correção no rig:** os avisos somem (a correção das
`fechar_*` funciona no log) e a causa 1 tem correção na staging
(abaixo, pós-rig). **Resíduo NÃO isolado:** depois da sequência de
destruição externa, os itens do menu fecham o menu e não lançam
nada, em silêncio, mesmo com a parede dos logs removida por
controle. Precisa de outra rodada com instrumentação na sessão.

### S2 — botão de desligar morto na remota: causa = PRivilégio (CONFIRMADO)
O fluxo do desktop está certo; o último elo é recusado: o
`energia.sh` roda como o usuário comum e (a) não grava a trilha
(dados/.sistema é de root), (b) o `poweroff` é openrc-shutdown e
exige uid 0 — e no PATH do usuário ele nem é achado ("poweroff:
not found"); não há doas/sudo/polkit na imagem. Todas as falhas
são mudas por construção. O ramo "sair" também era vazio:
`killall Xorg/X` não casa com Xvnc e o laço do sessao-remota.sh
relançava o desktop para sempre.
**PROVADO DE PONTA A PONTA no rig (DEPOIS):** clique → pedido
gravado em `dados/.sistema/energia-pedidos/remoto.pedido` → o
vigia root (`energia-vigia.sh`, gancho no 40-midia.start —
sombreamento de etc/ CONFIRMADO pelo contraditório) validou e
executou a mesma sequência do energia.sh → guest desligou de
verdade (trilha completa 14:24:29 UTC, VM fora em <25 s).
**Ressalvas:** a execução direta do energia.sh pelo usuário
seguia rc=126 no guest pelo modo preservado na instalação; a
staging final sai com energia.sh **755** (o desktop só o chama
se `[ -x ]` para o usuário; o script se auto-protege por uid e
quem executa a ação é o vigia root). O **Sair pela GUI** mostrou
"Encerrando a sessão…" mas **não concluiu em 60+ s** no rig
(processos da sessão vivos): mecanismo não isolado, fica aberto.

### S3 — barra flutua: causa CONFIRMADA, correção provada com ressalva de modo
`sessao-remota.sh` não lançava `barra_strut.py` nem
`popup_vigia.py` (o xinitrc local lança os dois); sem strut não
há reserva EWMH e a barra é janela comum (medido no rig: 1280×40
em y=784, sem strut/tipo). A configuração do IceWM é a MESMA nas
duas sessões (winoptions vale igual; a moldura das fotos não tem
segunda causa na fonte). **A lógica prova no rig** (com o
ajudante lançado como o usuário: `_NET_WM_STRUT_PARTIAL =
0,0,0,40`, workarea 774→760), **mas como distribuído nascia
morta**: os ajudantes viajam 750/660 de root e o usuário da
sessão nem os lê. Correção: modos 644 na staging + normalização
no boot pelo servidor.sh. Resíduo declarado: a barra não se
reposiciona se a geometria do Xvnc mudar (posição única na
subida); na foto do DEPOIS ela seguiu coberta — o strut reserva
a faixa, não move a barra.

### S0 — o guest do rig não é o produto (REFUTADO como defeito, na forma formulada)
O rig-antes achou /opt e /opt/propria em 700 no guest a132. O
contraditório refutou a forma "a imagem entrega assim": o apkovl
da ISO 9.1.3 traz os dois em **0755**; os tarballs gravam modos
de diretório (02750→0700 na v31) mas o sombreamento copia só
arquivos e nunca aplica modos de diretório à raiz (risco
latente, não entrega). O rig-depois achou o guest **muito mais
largo**: /usr, /usr/bin, /usr/lib, /usr/sbin, /usr/share e /etc
também em 700, e mesmo com diretórios em 711/755 o usuário comum
não carrega biblioteca de /usr/lib (EACCES; cópias em /tmp
carregam) — causa raiz **não identificada**; a sessão só abriu
com bancada documentada (cópia de /usr/lib em dados +
ld-musl path), que **ficou no guest** e está declarada no
relatório do rig-depois. No hardware do dono não era 700 (a
sessão do `teste` abriu). Conclusão: estado local do guest
(mutação pós-imagem; o guest mostra até dono trocado contra o
apkovl), **não** defeito do produto. Como robustez barata, a
staging estende o chmod de boot do servidor.sh para /opt e
/opt/propria (repara um 700 de qualquer origem) — registrado
como endurecimento, não como correção do S0.

## A staging (build138-remoto/comp-desktop + comp-servicos)
| Arquivo | O que muda | Prova |
|---|---|---|
| desktop_sessao.propria | 15 funções `fechar_*` robustas (handle local, flag antes, `tentar{fechar}erro{}`); marca de pop-ups por uid (`marca_popups`, 5 pontos); `tentar` no disparo de energia do tique (furo do contraditório) | avisos somem no rig; tique/marca não exercitados |
| app-vigia.sh | escolhe log gravável pelo lançador (padrão → por-uid → /dev/null) antes de rodar o app | **pós-rig** (da prova da causa 1); retestar |
| energia.sh (755) | não-root grava pedido validável; "sair" por uid | rig: pedido→desligamento real |
| energia-vigia.sh (novo) | vigia root: valida dono/ação/frescor ≤120 s, apaga antes de executar, roda o energia.sh como root | rig: executou e desligou |
| 40-midia.start | gancho que sobe o vigia (anfitrião confirmado) | rig (vigia lançado no boot de teste) |
| sessao-remota.sh | lança barra_strut + popup_vigia; laço com saída pela marca do "sair" | strut provado com bancada de modos; Sair não concluiu |
| servidor.sh | chmod de boot: + /opt e /opt/propria (travessia) e 644 nos ajudantes de /etc/propria | não exercitado (entrou pós-rig) |
| popup_vigia.py (644) | marca por uid (`os.getuid()`) | idem |
| barra_strut.py (644) | **conteúdo idêntico**, só o modo | lógica provada no rig com bancada |

## Aberto (próximas rodadas / decisão do dono)
1. S1 resíduo: pós-destruição externa, itens fecham o menu e não
   lançam, em silêncio — instrumentar a sessão e isolar.
2. Sair remoto não conclui (60+ s) — isolar (marca por uid ×
   quem executa o ramo "sair" × processos do Xvnc).
3. Reteste no rig das peças pós-rig: app-vigia (causa 1 do S1),
   servidor.sh (modos/travessia) e os modos finais de pacote.
4. O guest a132 está com a bancada do S0 (cópia de /usr/lib +
   ld-musl path) e modos remendados: **não é mais fixture limpa**
   para aceites futuros sem registro; os arquivos de sistema
   foram restaurados dos .bak-138 e ele ficou desligado.
5. Itens vizinhos já registrados e fora desta rodada: apps
   barrados por desenho para usuário comum (app_admin: 6) e os
   que escrevem como root (VPN, Compartilhar) — comportamento
   por desenho, não defeito desta rodada.
6. Publicação (OTA da linha principal) é decisão posterior do
   dono; os modos de pacote seguem a tabela do montar-staging.py
   (a guarda do empacotador barra fora do padrão).
