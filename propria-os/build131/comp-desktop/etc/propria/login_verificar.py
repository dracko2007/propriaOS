#!/usr/bin/env python3
# login_verificar.py - Propria OS (build119, desktop 9.4.7):
# confere a senha digitada na tela de login contra o hash do
# usuario 'nas' - a senha UNICA definida na instalacao.
#
# Uso: login_verificar.py <arquivo-com-a-senha-candidata>
#   O arquivo (0600, criado pela tela de login) traz a candidata
#   na primeira linha; quem chama o apaga em seguida.
# Saida (uma palavra) e codigo:
#   OK        (0) - a senha confere
#   ERRO      (1) - a senha NAO confere
#   SEMSENHA  (3) - nao ha hash valido do 'nas' (senha ainda nao
#                   definida: estado de primeira inicializacao;
#                   a tela de login NAO barra nesse estado)
#
# O hash mora em dados/.config/usuarios.shadow (a copia
# persistente que o 05-usuarios.start usa para reconstruir o
# /etc/shadow a cada boot - a raiz e RAM). Formato: sha512crypt
# ($6$), o mesmo que o aplicar-senha.sh gera com
# 'openssl passwd -6' - a conferencia usa o proprio openssl da
# imagem, sem depender do modulo crypt do Python. A candidata e
# o hash NUNCA sao impressos.
import subprocess, sys, os

CANDIDATO = sys.argv[1] if len(sys.argv) > 1 else ""
FONTES = ["/opt/propria/dados/.config/usuarios.shadow", "/etc/shadow"]

def hash_do_nas():
    for fonte in FONTES:
        try:
            with open(fonte, encoding="utf-8", errors="replace") as f:
                for linha in f:
                    if linha.startswith("nas:"):
                        campo = linha.rstrip("\n").split(":")[1]
                        if campo.startswith("$6$") and len(campo) > 20:
                            return campo
                        return None
        except OSError:
            continue
    return None

def main():
    try:
        with open(CANDIDATO, encoding="utf-8", errors="replace") as f:
            senha = f.readline().rstrip("\n")
    except OSError:
        print("ERRO"); return 1
    if not senha:
        print("ERRO"); return 1
    h = hash_do_nas()
    if h is None:
        print("SEMSENHA"); return 3
    partes = h.split("$")
    # $6$[rounds=N$]sal$hash
    if len(partes) >= 4 and partes[2].startswith("rounds="):
        sal = partes[3]
        rondas = partes[2]
    elif len(partes) >= 4:
        sal = partes[2]
        rondas = None
    else:
        print("ERRO"); return 1
    if rondas is not None:
        # openssl passwd nao aceita rounds= personalizado; o
        # caminho do sistema (aplicar-senha.sh) nunca gera esse
        # formato - se um dia gerar, o modulo crypt cobre.
        try:
            import crypt
            ok = crypt.crypt(senha, h) == h
        except Exception:
            print("ERRO"); return 1
        print("OK" if ok else "ERRO")
        return 0 if ok else 1
    try:
        r = subprocess.run(["openssl", "passwd", "-6", "-salt", sal, "-stdin"],
                           input=senha + "\n", capture_output=True, text=True,
                           timeout=15)
        calculado = r.stdout.strip()
    except Exception:
        print("ERRO"); return 1
    import hmac
    ok = hmac.compare_digest(calculado, h)
    print("OK" if ok else "ERRO")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
