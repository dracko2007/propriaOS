import os, socket, subprocess, threading, time
BASE="/home/hatch/workspace/propria-os/build91"
IMG=os.path.join(BASE,"teste-ota91.img"); SER=os.path.join(BASE,"ser-dbgf.sock"); MON=os.path.join(BASE,"mon-dbgf.sock")
for p in (SER,MON):
    if os.path.exists(p): os.unlink(p)
q=subprocess.Popen(["/home/hatch/workspace/tools/qemu","-m","2048","-hda",IMG,"-boot","order=c","-display","none","-serial",f"unix:{SER},server,nowait","-monitor",f"unix:{MON},server,nowait","-no-reboot"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
s=None
for _ in range(100):
    try:
        s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM); s.connect(SER); s.settimeout(2); break
    except OSError: time.sleep(0.2)
buf=[]; lock=threading.Lock()
def leitor():
    while True:
        try:
            b=s.recv(4096)
            if not b: break
            with lock: buf.append(b.decode("utf-8","replace"))
        except Exception: continue
threading.Thread(target=leitor,daemon=True).start()
def texto():
    with lock: return "".join(buf)
def esperar(t,to,desde=0):
    ini=time.time()
    while time.time()-ini<to:
        if t in texto()[desde:]: return True
        time.sleep(0.5)
    return False
def enviar(x): s.sendall((x+"\n").encode())
def cmd(c,m,to=90):
    a=len(texto()); enviar(c+"; echo; echo "+m); ok=esperar("\n"+m,to,a); print("###",c,"->",ok); print(texto()[a:][-1500:],flush=True)
print("boot", esperar("propria> ",600), flush=True)
enviar("sair"); print("root", esperar("MODO TESTE",60), flush=True)
cmd("ls -la /opt/propria/dados/.config/tls.pem; openssl x509 -in /opt/propria/dados/.config/tls.pem -noout -subject 2>&1","F1")
cmd("cat /etc/vsftpd/vsftpd.conf","F2")
cmd("vsftpd /etc/vsftpd/vsftpd.conf; echo RC=$?; sleep 2; netstat -tln | grep ':21 '","F3",120)
cmd("tail -5 /var/log/vsftpd.log 2>/dev/null; ls /var/log/","F4")
enviar("poweroff"); time.sleep(15); q.terminate()
