#!/bin/sh
# rede109.sh - prova do ITEM 2 (rede aberta + validacao de
# comprimento no PBKDF2) e da remocao do arquivo de conexao
# (ITEM 1, .wifi-conectar.tmp), rodando o rede.sh REAL no
# chroot Alpine com stubs (mesma bancada do build108).
# Uso: sh rede109.sh <rede.sh> <rotulo>
# Casos: A aberta | B curta(5) | C bruto(64 hex) |
#        C2 longa-nao-hex(64) | D valida(63) | E valida(8) |
#        F ssid vazio | G acentuada (55 carac., 75 bytes) |
#        H acentuada valida (9 carac., 10 bytes)
H=/tmp/h109
P=/home/hatch/workspace/propria-os/build109/provas
REDE="$1"
ROTULO="$2"
V="$H/vereditos-$ROTULO.txt"
: > "$V"
diga() { echo "$*" | tee -a "$V"; }

esperado_psk() { # ssid senha -> PBKDF2 hex (host, referencia)
  SSID="$1" SENHA="$2" python3 -c '
import hashlib, os
s = os.environb[b"SSID"]; p = os.environb[b"SENHA"]
print(hashlib.pbkdf2_hmac("sha1", p, s, 4096, 32).hex())'
}

caso() { # nome ssid senha
  rm -f "$H/wpa-gerado.conf" "$H/udhcpc.log" "$H/timeout.log" "$H/saida.txt" "$H/erros.txt"
  printf 'ssid=%s\nsenha=%s\n' "$2" "$3" > "$H/entrada.txt"
  REDE109="$REDE" STUBS109=stubs MODO109=arquivo unshare -rm sh "$P/dentro.sh"
  SAIDA=$(cat "$H/saida.txt" 2>/dev/null)
  diga "-- caso $1 (ssid='$2', senha de ${#3} caracteres): $SAIDA"
  if [ -e "$H/entrada.txt" ]; then
    diga "   FALHA(item1): entrada.txt NAO foi apagado apos o consumo"
  else
    diga "   OK(item1): entrada.txt apagado apos o consumo"
  fi
}

conf_psk() { sed -n 's/^  psk=//p' "$H/wpa-gerado.conf" 2>/dev/null; }

# --- A: rede aberta (senha vazia) ---
caso A "RedeAberta" ""
if grep -q '^WIFIOK:' "$H/saida.txt"; then diga "   OK(A): conectou (WIFIOK)"; else diga "   FALHA(A): nao conectou"; fi
if grep -q 'key_mgmt=NONE' "$H/wpa-gerado.conf" 2>/dev/null; then diga "   OK(A): conf tem key_mgmt=NONE"; else diga "   FALHA(A): sem key_mgmt=NONE"; fi
if grep -q 'psk=' "$H/wpa-gerado.conf" 2>/dev/null; then diga "   FALHA(A): conf tem psk= (rede aberta nao pode ter)"; else diga "   OK(A): conf sem nenhum psk="; fi

# --- B: senha curta (5) ---
caso B "MinhaCasa" "curta"
if grep -q 'WIFIERR:.*fora do padrao WPA2' "$H/saida.txt"; then diga "   OK(B): erro explicito de padrao WPA2"; else diga "   FALHA(B): sem o erro explicito"; fi
if [ -e "$H/wpa-gerado.conf" ]; then diga "   FALHA(B): wpa_supplicant.conf FOI gerado"; else diga "   OK(B): nenhum wpa_supplicant.conf gerado"; fi
if [ -s "$H/udhcpc.log" ]; then diga "   FALHA(B): udhcpc foi chamado"; else diga "   OK(B): udhcpc nao foi chamado"; fi

# --- C: PSK bruto (64 hex) - adendo: aceito, gravado
# direto como psk=<hex>, SEM PBKDF2 ---
S64=$(printf '0123456789abcdef%.0s' $(seq 4))
caso C "MinhaCasa" "$S64"
if grep -q '^WIFIOK:' "$H/saida.txt"; then diga "   OK(C): conectou (WIFIOK)"; else diga "   FALHA(C): nao conectou"; fi
[ "$(conf_psk)" = "$S64" ] && diga "   OK(C): psk= e a chave crua de 64 hex, verbatim" || diga "   FALHA(C): psk nao e a chave crua"
ESP64=$(esperado_psk "MinhaCasa" "$S64")
[ "$(conf_psk)" != "$ESP64" ] && diga "   OK(C): psk NAO e o PBKDF2 da string (bruto confirmado)" || diga "   FALHA(C): psk saiu via PBKDF2"

# --- C2: 64 caracteres NAO-hex -> erro explicito ---
G64=$(printf 'g%.0s' $(seq 64))
caso C2 "MinhaCasa" "$G64"
if grep -q 'WIFIERR:.*fora do padrao WPA2' "$H/saida.txt"; then diga "   OK(C2): erro explicito de padrao WPA2"; else diga "   FALHA(C2): sem o erro explicito"; fi
if [ -e "$H/wpa-gerado.conf" ]; then diga "   FALHA(C2): wpa_supplicant.conf FOI gerado"; else diga "   OK(C2): nenhum wpa_supplicant.conf gerado"; fi

# --- D: senha valida de 63 ---
S63=$(printf 'b%.0s' $(seq 63))
caso D "MinhaCasa" "$S63"
ESP=$(esperado_psk "MinhaCasa" "$S63")
if grep -q '^WIFIOK:' "$H/saida.txt"; then diga "   OK(D): conectou (WIFIOK)"; else diga "   FALHA(D): nao conectou"; fi
[ "$(conf_psk)" = "$ESP" ] && diga "   OK(D): psk= e o PBKDF2 esperado" || diga "   FALHA(D): psk diverge"

# --- E: senha valida de 8 (minimo) ---
caso E "MinhaCasa" "12345678"
ESP=$(esperado_psk "MinhaCasa" "12345678")
if grep -q '^WIFIOK:' "$H/saida.txt"; then diga "   OK(E): conectou (WIFIOK)"; else diga "   FALHA(E): nao conectou"; fi
[ "$(conf_psk)" = "$ESP" ] && diga "   OK(E): psk= e o PBKDF2 esperado" || diga "   FALHA(E): psk diverge"

# --- F: ssid vazio ---
caso F "" "qualquer123"
if grep -q 'WIFIERR:rede nao escolhida' "$H/saida.txt"; then diga "   OK(F): WIFIERR de rede nao escolhida"; else diga "   FALHA(F): saida inesperada"; fi

# --- G: acentuada longa - 55 caracteres, 75 BYTES (>63):
# com len() de caracteres passaria; em bytes tem de recusar
AG20=$(printf 'á%.0s' $(seq 20)); X35=$(printf 'x%.0s' $(seq 35)); SG="$AG20$X35"
caso G "MinhaCasa" "$SG"
if grep -q 'WIFIERR:.*fora do padrao WPA2' "$H/saida.txt"; then diga "   OK(G): erro explicito (>63 bytes, apesar de 55 caracteres)"; else diga "   FALHA(G): sem o erro explicito - validacao nao e em bytes"; fi
if [ -e "$H/wpa-gerado.conf" ]; then diga "   FALHA(G): wpa_supplicant.conf FOI gerado"; else diga "   OK(G): nenhum wpa_supplicant.conf gerado"; fi

# --- H: acentuada valida - 9 caracteres, 10 bytes: o
# PBKDF2 tem de ser sobre os bytes UTF-8 da senha ---
caso H "MinhaCasa" "senhão123"
ESP=$(esperado_psk "MinhaCasa" "senhão123")
if grep -q '^WIFIOK:' "$H/saida.txt"; then diga "   OK(H): conectou (WIFIOK)"; else diga "   FALHA(H): nao conectou"; fi
[ "$(conf_psk)" = "$ESP" ] && diga "   OK(H): psk= e o PBKDF2 sobre os bytes UTF-8" || diga "   FALHA(H): psk diverge"

diga "== fim ($ROTULO)"
