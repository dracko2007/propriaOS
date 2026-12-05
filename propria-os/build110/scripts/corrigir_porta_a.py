#!/usr/bin/env python3
# PORTA A (pre-cozimento): correcoes dos escritores de segredo
# fora da lista conhecida, nas arvores de origem (copias em
# build110/comp-fix/), com bump de versao e repacote em
# build110/pacotes/:
#   desktop 9.4.0 -> 9.4.1: desktop_sessao.propria (popup Wi-Fi
#     da bandeja, build106) gravava .wifi-conectar.tmp e
#     rede.conf com salvar() + chmod DEPOIS (janela TOCTOU
#     0644 com a senha dentro) e nao removia o tmp. Correcao:
#     nasce-0600 (install -m 600 /dev/null) antes do salvar()
#     + rm -f apos a chamada - o idioma exato do
#     configuracoes.propria (build107/S2).
#   servicos 9.4.5 -> 9.4.6: server/nextcloud-setup.sh gravava
#     a senha admin gerada com printf > + chmod depois.
#     Correcao: install -m 600 /dev/null antes do printf.
import os
import subprocess
import sys

B110 = "/home/hatch/workspace/propria-os/build110"
COMP = os.path.join(B110, "comp")
FIX = os.path.join(B110, "comp-fix")
PAC = os.path.join(B110, "pacotes")


def run(cmd):
    subprocess.run(cmd, shell=True, check=True)


def troca(path, old, new, n=1):
    with open(path, encoding="utf-8") as f:
        txt = f.read()
    c = txt.count(old)
    assert c == n, "%s: padrao aparece %d vezes (esperado %d)" \
        % (path, c, n)
    with open(path, "w", encoding="utf-8") as f:
        f.write(txt.replace(old, new))
    print("corrigido:", os.path.relpath(path, B110))


def main():
    if os.path.exists(FIX):
        run("rm -rf %s" % FIX)
    os.makedirs(FIX)
    run("cp -a --no-preserve=ownership %s %s"
        % (os.path.join(COMP, "desktop"),
           os.path.join(FIX, "desktop")))
    run("cp -a --no-preserve=ownership %s %s"
        % (os.path.join(COMP, "servicos"),
           os.path.join(FIX, "servicos")))

    # --- desktop 9.4.1 ---
    p = os.path.join(FIX, "desktop/opt/propria/apps/"
                     "desktop_sessao.propria")
    troca(p,
          '    salvar("dados/.sistema/.wifi-conectar.tmp", '
          '"ssid=" + wifi_alvo + "\\nsenha=" + senha + "\\n")\n'
          '    executar_cmd(["chmod", "600", '
          '"/opt/propria/dados/.sistema/.wifi-conectar.tmp"])\n'
          '    seja out = aparar(executar_cmd(["/bin/sh", '
          '"/opt/propria/sistema/rede.sh", "conectar", '
          '"/opt/propria/dados/.sistema/.wifi-conectar.tmp"]))\n',
          '    # build110/Porta A (S2-TOCTOU): o arquivo nasce 0600\n'
          '    # ANTES de receber a senha - mesmo padrao do\n'
          '    # configuracoes.propria e do shell (build107/108/109).\n'
          '    # Sem pre-criar, o salvar() nascia 0644 (umask) e a\n'
          '    # senha ficava legivel por qualquer usuario local ate\n'
          '    # o chmod do comando seguinte.\n'
          '    executar_cmd(["mkdir", "-p", '
          '"/opt/propria/dados/.sistema"])\n'
          '    executar_cmd(["install", "-m", "600", "/dev/null", '
          '"/opt/propria/dados/.sistema/.wifi-conectar.tmp"])\n'
          '    salvar("dados/.sistema/.wifi-conectar.tmp", '
          '"ssid=" + wifi_alvo + "\\nsenha=" + senha + "\\n")\n'
          '    executar_cmd(["chmod", "600", '
          '"/opt/propria/dados/.sistema/.wifi-conectar.tmp"])\n'
          '    seja out = aparar(executar_cmd(["/bin/sh", '
          '"/opt/propria/sistema/rede.sh", "conectar", '
          '"/opt/propria/dados/.sistema/.wifi-conectar.tmp"]))\n'
          '    executar_cmd(["rm", "-f", '
          '"/opt/propria/dados/.sistema/.wifi-conectar.tmp"])\n')
    troca(p,
          '        salvar("dados/.config/rede.conf", '
          '"wifi_ssid=" + wifi_alvo + "\\nwifi_senha=" + senha '
          '+ "\\n")\n',
          '        # build110/Porta A: idem p/ o rede.conf '
          'persistente.\n'
          '        executar_cmd(["mkdir", "-p", '
          '"/opt/propria/dados/.config"])\n'
          '        executar_cmd(["install", "-m", "600", '
          '"/dev/null", "/opt/propria/dados/.config/rede.conf"])\n'
          '        salvar("dados/.config/rede.conf", '
          '"wifi_ssid=" + wifi_alvo + "\\nwifi_senha=" + senha '
          '+ "\\n")\n')
    with open(os.path.join(FIX, "desktop/versao.txt"), "w") as f:
        f.write("9.4.1\n")

    # --- servicos 9.4.6 ---
    p = os.path.join(FIX, "servicos/opt/propria/sistema/server/"
                     "nextcloud-setup.sh")
    troca(p,
          "  printf '%s\\n' \"$RAND\" > "
          "/opt/propria/dados/.config/nextcloud-admin.txt\n"
          "  chmod 600 "
          "/opt/propria/dados/.config/nextcloud-admin.txt\n",
          "  # build110/Porta A: o arquivo nasce 0600 ANTES da "
          "senha\n"
          "  # (antes: printf criava 0644 e o chmod vinha depois).\n"
          "  install -m 600 /dev/null "
          "/opt/propria/dados/.config/nextcloud-admin.txt\n"
          "  printf '%s\\n' \"$RAND\" > "
          "/opt/propria/dados/.config/nextcloud-admin.txt\n"
          "  chmod 600 "
          "/opt/propria/dados/.config/nextcloud-admin.txt\n")
    with open(os.path.join(FIX, "servicos/versao.txt"), "w") as f:
        f.write("9.4.6\n")

    # --- repacote (mesmo formato dos tarballs de componente) ---
    for nome, arvore in (("desktop-9.4.1", "desktop"),
                         ("servicos-9.4.6", "servicos")):
        out = os.path.join(PAC, nome + ".tar.gz")
        if os.path.exists(out):
            os.remove(out)
        run("tar --numeric-owner --owner=0 --group=0 -czf %s "
            "-C %s ." % (out, os.path.join(FIX, arvore)))
        r = subprocess.run(["sha256sum", out], capture_output=True,
                           text=True)
        print(r.stdout.strip(),
              os.path.getsize(out), "bytes")


if __name__ == "__main__":
    main()
