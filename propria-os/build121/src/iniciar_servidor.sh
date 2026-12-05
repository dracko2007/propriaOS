#!/usr/bin/env bash
# Script para iniciar o Estudos Shougakkou: sobe o Ollama (IA local do
# Professor Virtual), sobe o servidor Node (app na porta 8931 + API na
# porta 9000) e só então abre o navegador — com os dois serviços já no ar,
# em um único duplo-clique.

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"
[ -f app.js ] || { echo "Compilando o app (primeira vez)..."; npm install --no-audit --no-fund && npm run build; }

echo "========================================================"
echo "       🎒 Estudos Shougakkou - Servidor Local"
echo "========================================================"
echo "Pasta: $DIR"
echo "Endereço: http://127.0.0.1:8931/index.html"
echo "========================================================"

PID_SERVER=""
CLEANED_UP=0
cleanup() {
    [ "$CLEANED_UP" = "1" ] && return
    CLEANED_UP=1
    echo ""
    echo "Encerrando servidor..."
    [ -n "$PID_SERVER" ] && kill "$PID_SERVER" 2>/dev/null
    exit 0
}
trap cleanup SIGINT SIGTERM SIGHUP EXIT

wait_for_port() {
    # wait_for_port <host> <porta> <rótulo> <segundos>
    local host="$1" port="$2" label="$3" timeout="${4:-20}" waited=0
    while ! (exec 3<>"/dev/tcp/$host/$port") 2>/dev/null; do
        exec 3>&- 2>/dev/null
        waited=$((waited + 1))
        if [ "$waited" -ge "$timeout" ]; then
            echo "⚠️  $label não respondeu em ${timeout}s — seguindo mesmo assim."
            return 1
        fi
        sleep 1
    done
    exec 3>&- 2>/dev/null
    echo "✅ $label online."
    return 0
}

# ---- 1) Ollama (IA local do Professor Virtual) ----
# phi4-mini nesta máquina roda a ~3,7 tokens/s e leva ~45s para carregar a frio.
# Por isso: garantir que o modelo está instalado e deixá-lo residente (keep_alive
# de 30 min), para a fábrica de exercícios do servidor não pagar o load a cada uso.
OLLAMA_MODEL="${OLLAMA_MODEL:-phi4-mini:3.8b-q4_K_M}"
echo "Verificando Ollama (IA local)..."
if command -v ollama >/dev/null 2>&1; then
    if command -v systemctl >/dev/null 2>&1 && systemctl --user list-unit-files ollama.service >/dev/null 2>&1; then
        systemctl --user start ollama.service 2>/dev/null
    fi
    if ! (exec 3<>/dev/tcp/127.0.0.1/11434) 2>/dev/null; then
        exec 3>&- 2>/dev/null
        echo "Iniciando Ollama manualmente..."
        nohup ollama serve >/dev/null 2>&1 &
        disown
    else
        exec 3>&- 2>/dev/null
    fi
    if wait_for_port 127.0.0.1 11434 "Ollama" 20; then
        if curl -s -m 10 http://127.0.0.1:11434/api/tags | grep -q "$OLLAMA_MODEL"; then
            echo "✅ Modelo $OLLAMA_MODEL instalado."
        else
            echo "⬇️  Modelo $OLLAMA_MODEL não encontrado — baixando (2,5 GB, uma única vez)..."
            ollama pull "$OLLAMA_MODEL" || echo "⚠️  Falha no download — o Professor Virtual usará só o banco local."
        fi
        # Carrega o modelo na RAM e o mantém residente por 30 min; roda em segundo
        # plano porque o load a frio leva ~45s e o app não precisa esperar.
        (curl -s -m 300 http://127.0.0.1:11434/api/generate \
            -H 'Content-Type: application/json' \
            -d "{\"model\":\"$OLLAMA_MODEL\",\"prompt\":\"2+2\",\"stream\":false,\"keep_alive\":\"30m\",\"options\":{\"num_predict\":1}}" \
            >/dev/null 2>&1 &)
        echo "🔥 Aquecendo $OLLAMA_MODEL em segundo plano (fica residente 30 min)."
    fi
else
    echo "⚠️  Ollama não encontrado — o Professor Virtual usará só o banco local de exercícios."
fi

# ---- 2) Node.js (app + API) ----
NODE_BIN="node"
if ! command -v node >/dev/null 2>&1; then
    for candidate in "$HOME"/.local/nodebin/*/bin/node; do
        if [ -x "$candidate" ]; then
            NODE_BIN="$candidate"
            break
        fi
    done
fi
if [ "$NODE_BIN" = "node" ] && ! command -v node >/dev/null 2>&1; then
    echo "❌ Erro: Node.js não encontrado. Instale o Node.js para rodar o app."
    exit 1
fi
NODE_DIR="$(dirname "$NODE_BIN")"
export PATH="$NODE_DIR:$PATH"

# Confere se já existe uma instância saudável do NOSSO servidor (não apenas
# uma porta ocupada por outro processo qualquer, ex.: uma aba de navegador
# ou outra ferramenta que sobrou de sessão anterior travada na porta 9000
# e derrubava o Node inteiro com "EADDRINUSE" antes de a API/TTS subir).
app_healthy() {
    curl -s -m 2 -o /dev/null -w '%{http_code}' "http://127.0.0.1:8931/index.html" 2>/dev/null | grep -q '^200$' \
        && curl -s -m 2 -o /dev/null -w '%{http_code}' "http://127.0.0.1:9000/api/health" 2>/dev/null | grep -q '^200$'
}

free_port() {
    # free_port <porta>: mata qualquer processo escutando na porta (exceto
    # se já for uma instância saudável do nosso próprio app).
    local port="$1" pids
    if command -v lsof >/dev/null 2>&1; then
        pids="$(lsof -ti "tcp:$port" 2>/dev/null)"
    elif command -v fuser >/dev/null 2>&1; then
        pids="$(fuser -n tcp "$port" 2>/dev/null)"
    fi
    if [ -n "$pids" ]; then
        echo "⚠️  Porta $port ocupada por processo(s) $pids (não é nossa instância) — liberando..."
        kill $pids 2>/dev/null
        sleep 1
        kill -9 $pids 2>/dev/null
    fi
}

if app_healthy; then
    echo "ℹ️  Já existe uma instância saudável do servidor (App 8931 + API/TTS 9000). Reaproveitando."
else
    free_port 8931
    free_port 9000
    echo "Iniciando servidor (App + API/TTS)..."
    "$NODE_BIN" server.js &
    PID_SERVER=$!
    sleep 1
    if ! kill -0 "$PID_SERVER" 2>/dev/null; then
        echo "❌ O servidor não iniciou (veja o erro acima). Abortando."
        exit 1
    fi
fi
wait_for_port 127.0.0.1 8931 "Servidor (App)" 20
wait_for_port 127.0.0.1 9000 "API/TTS" 20
if ! kill -0 "$PID_SERVER" 2>/dev/null && [ -n "$PID_SERVER" ]; then
    echo "❌ O servidor caiu logo após iniciar — verifique se alguma outra porta 8931/9000 ficou presa e rode de novo."
fi

URL="http://127.0.0.1:8931/index.html"
echo "Abrindo navegador em $URL ..."
if command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$URL" >/dev/null 2>&1 &
elif command -v google-chrome >/dev/null 2>&1; then
    google-chrome "$URL" >/dev/null 2>&1 &
elif command -v firefox >/dev/null 2>&1; then
    firefox "$URL" >/dev/null 2>&1 &
fi

echo ""
echo "✅ Tudo pronto! Ollama + servidor no ar, app aberto no navegador."
echo "Pressione Ctrl+C para encerrar."
echo ""

wait
