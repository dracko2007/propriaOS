import os, socket, subprocess, threading, time
BASE="/home/hatch/workspace/propria-os/build98/scratch"
IMG=os.path.join(BASE,"dump91.img"); SER=os.path.join(BASE,"d.sock"); MON=os.path.join(BASE,"m.sock")
for p in (SER,MON):
    if os.path.exists(p): os.unlink(p)
q=subprocess.Popen(["/home/hatch/workspace/tools/qemu","-m","2048","-hda",IMG,"-boot","order=c","-display","none","-serial",f"unix:{SER},server,nowait","-monitor",f"unix:{MON},server,nowait","-netdev","user,id=n0","-device","e1000,netdev=n0","-no-reboot"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
s=None
for _ in range(100):
    try:
        s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM); s.connect(SER); s.settimeout(2); break
    except OSError: time.sleep(0.2)
buf=[]; lock=threading.Lock(); vivo=[True]
def leitor():
    while vivo[0]:
        try:
            b=s.recv(4096)
            if not b: break
            with lock: buf.append(b.decode("utf-8","replace"))
        except (socket.timeout,TimeoutError): continue
        except OSError: break
threading.Thread(target=leitor,daemon=True).start()
def texto():
    with lock: return "".join(buf)
def esperar(t,to):
    ini=time.time()
    while time.time()-ini<to:
        if t in texto(): return True
        time.sleep(0.5)
    return False
def enviar(x): s.sendall((x+"\n").encode())
print("shell:", esperar("propria> ",600), flush=True)
enviar("sair"); print("root:", esperar("MODO TESTE",60), flush=True)
antes=len(texto())
enviar("apk info | sort > /tmp/pkgs.txt; echo; echo COMECO; cat /tmp/pkgs.txt; echo; echo TERMINO")
ok=esperar("\nTERMINO",120)
t=texto()[antes:]
i=t.find("\nCOMECO\n"); j=t.find("\nTERMINO")
seg=t[i:j] if i>=0 and j>i else ""
open(os.path.join(BASE,"pkgs91.txt"),"w").write(seg)
print("captured chars:", len(seg), flush=True)
enviar("poweroff")
ini=time.time()
while q.poll() is None and time.time()-ini<90: time.sleep(1)
vivo[0]=False
if q.poll() is None: q.kill()
