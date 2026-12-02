import subprocess, threading, time

IMG = "/home/hatch/workspace/propria-os/propria-os-9.0-combinada-teste.img"
cmd = ["/home/hatch/workspace/tools/qemu", "-m", "2048", "-hda", IMG,
       "-boot", "order=c", "-nographic", "-no-reboot", "-monitor", "none"]
p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT)
buf = []
lock = threading.Lock()

def leitor():
    while True:
        b = p.stdout.read(1)
        if not b:
            break
        with lock:
            buf.append(b.decode("utf-8", "replace"))

threading.Thread(target=leitor, daemon=True).start()

def texto():
    with lock:
        return "".join(buf)

def esperar(trecho, timeout):
    ini = time.time()
    while time.time() - ini < timeout:
        if trecho in texto():
            return True
        if p.poll() is not None:
            return False
        time.sleep(0.5)
    return False

def enviar(s):
    p.stdin.write((s + "\n").encode())
    p.stdin.flush()

resultados = []
def nota(nome, ok):
    resultados.append((nome, ok))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)

if esperar("propria> ", 480):
    nota("boot pela imagem unica (disco, sem CD)", True)
    enviar("sair")
    if esperar("MODO TESTE", 60):
        time.sleep(2)
        antes = len(texto())
        enviar("printf 'propria123\\n' | sh /opt/propria/sistema/aplicar-senha.sh; echo FIMAPLICA")
        nota("aplicar-senha (gancho de teste) definiu a senha dos servicos",
             esperar("\nFIMAPLICA", 120) and "concluido" in texto()[antes:])
        time.sleep(5)
        antes = len(texto())
        enviar("mount | grep propria; echo FIMMNT")
        nota("particao PROPRIA_DADOS montada do mesmo pendrive",
             esperar("\nFIMMNT", 40) and "/opt/propria/dados" in texto()[antes:])
        antes = len(texto())
        enviar("ls /opt/propria/dados/; echo FIMLS")
        nota("conteudo do disco de dados presente",
             esperar("\nFIMLS", 30) and "midia" in texto()[antes:])
        antes = len(texto())
        enviar("echo gravou > /opt/propria/dados/prova.txt; cat /opt/propria/dados/prova.txt; echo FIMRW")
        nota("particao de dados gravavel",
             esperar("\nFIMRW", 30) and "gravou" in texto()[antes:])
        antes = len(texto())
        enviar("netstat -tln | grep -E ':(445|8082|22|8080) '; echo FIMNET")
        esperar("\nFIMNET", 40)
        seg = texto()[antes:]
        nota("SMB 445 ouvindo", ":445" in seg)
        nota("painel web 8082 ouvindo", ":8082" in seg)
        nota("SSH 22 ouvindo", ":22" in seg)
        antes = len(texto())
        enviar("smbclient //127.0.0.1/dados -U nas%propria123 -c 'get midia/leia-me.txt -' 2>/dev/null; echo FIMSMB")
        nota("SMB com login leu arquivo",
             esperar("\nFIMSMB", 60) and "Pasta de midia" in texto()[antes:])
        antes = len(texto())
        enviar("ls /opt/propria/dados/.config/ | grep passdb; echo FIMCFG")
        nota("passdb.tdb criado na particao de dados",
             esperar("\nFIMCFG", 30) and "passdb.tdb" in texto()[antes:])
        antes = len(texto())
        enviar("cd /opt/propria && QBIT_USER=admin QBIT_PASS=propria123 ./propria-c apps/cliente_torrent.propria; echo FIMCLI")
        nota("qBittorrent WebUI aceita admin/propria123 (cliente Propria)",
             esperar("\nFIMCLI", 90) and "Login ok" in texto()[antes:])
        antes = len(texto())
        enviar("cat /etc/apk/repositories; echo FIMREPO")
        nota("etc/apk/repositories com os repos de internet",
             esperar("\nFIMREPO", 30) and "dl-cdn.alpinelinux.org" in texto()[antes:])
        antes = len(texto())
        enviar("cat /etc/resolv.conf; echo FIMDNS")
        seg = texto()[antes:]
        esperar("\nFIMDNS", 30)
        seg = texto()[antes:]
        nota("resolv.conf com DNS do DHCP + reservas 1.1.1.1/8.8.8.8",
             "nameserver 10.0.2.3" in seg and "1.1.1.1" in seg and "8.8.8.8" in seg)
        antes = len(texto())
        enviar("apk update 2>&1 | tail -8; echo FIMAPK")
        okapk = esperar("\nFIMAPK", 240)
        segapk = texto()[antes:]
        nota("apk update alcanca main+community (milhares de pacotes)",
             okapk and "dl-cdn.alpinelinux.org" in segapk and "packages available" in segapk)
        print("APKSEG:", segapk[-1200:], flush=True)
        enviar("poweroff")
        ini = time.time()
        while p.poll() is None and time.time() - ini < 60:
            time.sleep(0.5)
else:
    nota("boot pela imagem unica (disco, sem CD)", False)
if p.poll() is None:
    p.kill()
ok = sum(1 for _, r in resultados if r)
print(f"RESULTADO: {ok}/{len(resultados)}")
