#!/bin/sh
# energia-vigia.sh - Propria OS (build138, F2): o consumidor ROOT
# dos pedidos de energia das sessoes de usuario comum.
#
# Quem chama: o gancho no fim do 40-midia.start (starter que JA
# existe na imagem 9.1 - regra da build97: servico novo de OTA
# pendura em starter da imagem; e o mesmo starter que lanca o
# servidor.sh do xrdp, o publicar, o backup e a manutencao de
# logs). Roda como root, em laco, a vida inteira da maquina -
# inclusive SEM nenhuma sessao grafica aberta (servidor headless
# so com sessao remota e exatamente o caso do defeito S2).
#
# O problema que ele resolve: na sessao remota o desktop roda
# como o usuario comum; o energia.sh dele nao consegue gravar a
# trilha (dados/.sistema e de root), nem executar o poweroff
# (openrc-shutdown exige uid 0; nao ha doas/sudo na imagem).
# Entao o energia.sh de usuario comum grava um PEDIDO e este
# vigia executa a sequencia de verdade, como root, pelo MESMO
# energia.sh - uma sequencia so, uma trilha so.
#
# Validacao de cada pedido (arquivo
# dados/.sistema/energia-pedidos/<usuario>.pedido):
#   1. o DONO do arquivo (stat %U) tem de ser o <usuario> do nome
#      do arquivo E o usuario= declarado dentro dele - ninguem
#      pede em nome de outro (o diretorio e 1777/sticky: um
#      usuario nao apaga nem sobrescreve o pedido de outro);
#   2. acao= tem de ser desligar, reiniciar ou suspender
#      ("sair" NUNCA passa por aqui: e assunto da propria
#      sessao, resolvido pelo energia.sh sem root);
#   3. quando= com no maximo 120 s de idade - pedido velho
#      (gravado e nunca consumido, ex.: vigia fora do ar) e
#      descartado e registrado, nunca executado atrasado.
# O pedido e APAGADO ANTES de executar: um pedido = uma execucao.
# Tudo o que o vigia faz fica na trilha (como root, ela grava).
DADOS=/opt/propria/dados
PEDIDOS="$DADOS/.sistema/energia-pedidos"
TRILHA="$DADOS/.sistema/energia.log"
ENERGIA=/opt/propria/sistema/energia.sh

mkdir -p "$PEDIDOS" 2>/dev/null
chmod 1777 "$PEDIDOS" 2>/dev/null

trilha() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') vigia | $1" >> "$TRILHA" 2>/dev/null
    sync
}

trilha "vigia de energia iniciado (pid $$)"

while true; do
    for F in "$PEDIDOS"/*.pedido; do
        [ -f "$F" ] || continue
        BASE=$(basename "$F" .pedido)
        DONO=$(stat -c %U "$F" 2>/dev/null)
        ACAO_P=$(sed -n 's/^acao=//p' "$F" 2>/dev/null | head -1 | tr -d '[:space:]')
        USU_P=$(sed -n 's/^usuario=//p' "$F" 2>/dev/null | head -1 | tr -d '[:space:]')
        QUANDO=$(sed -n 's/^quando=//p' "$F" 2>/dev/null | head -1 | tr -d '[:space:]')
        # Apaga ANTES de qualquer desfecho: valido ou nao, o
        # pedido nao e processado duas vezes.
        rm -f "$F" 2>/dev/null
        case "$ACAO_P" in
            desligar|reiniciar|suspender) ;;
            *)
                trilha "pedido de '$BASE' DESCARTADO: acao invalida '$ACAO_P'"
                continue
                ;;
        esac
        if [ "$DONO" != "$BASE" ] || [ "$USU_P" != "$BASE" ]; then
            trilha "pedido de '$BASE' DESCARTADO: dono '$DONO' / declarado '$USU_P' nao conferem"
            continue
        fi
        AGORA=$(date +%s)
        case "$QUANDO" in ''|*[!0-9]*)
            trilha "pedido $ACAO_P de '$BASE' DESCARTADO: sem carimbo de tempo valido"
            continue
            ;;
        esac
        if [ $((AGORA - QUANDO)) -gt 120 ] || [ $((AGORA - QUANDO)) -lt -10 ]; then
            trilha "pedido $ACAO_P de '$BASE' DESCARTADO: velho demais ($((AGORA - QUANDO))s)"
            continue
        fi
        trilha "pedido $ACAO_P de '$BASE' aceito - executando como root"
        # A sequencia em passos (trilha, IA primeiro, log por
        # ultimo, comando final) e a do energia.sh como root:
        # um caminho so para clique local e clique remoto.
        /bin/sh "$ENERGIA" "$ACAO_P"
        # Se o comando final era suspender, a maquina volta e o
        # laco continua. Desligar/reiniciar nao retornam daqui
        # na pratica (a maquina desce com este processo junto).
    done
    sleep 2
done
