import os, shutil, socket, subprocess, threading, time
BASE="/home/hatch/workspace/propria-os/build91"
IMG=os.path.join(BASE,"teste-ota91.img"); SER=os.path.join(BASE,"ser-dbg91.sock"); MON=os.path.join(BASE,"mon-dbg91.sock")
for p in (SER,MON):
    if os.path.exists(p): os.unlink(p)
q=subprocess.Popen(["/home/hatch/workspace/tools/qemu","-m","2048","-hda",IMG,"-boot","order=c","-display","none","-serial",f"unix:{SER},server,nowait","-monitor",f"unix:{MON},server,nowait","-netdev","user,id=n0,hostfwd=tcp::18082-:8082","-device","e1000,netdev=n0","-no-reboot"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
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
def esperar(t,to):
    ini=time.time()
    while time.time()-ini<to:
        if t in texto(): return True
        time.sleep(0.5)
    return False
def enviar(x): s.sendall((x+"\n").encode())
def snap(nome):
    open(os.path.join(BASE,"logs","dbg-"+nome+".txt"),"w").write(texto())
print("boot...",flush=True)
print("propria>",esperar("propria> ",600),flush=True); snap("1-shell")
enviar("sair"); print("MODO TESTE",esperar("MODO TESTE",60),flush=True); snap("2-root")
enviar("echo MARCA-ROOT-1; echo; echo FIMMARCA1")
print("marca1",esperar("\nFIMMARCA1",60),flush=True); snap("3-marca1")
enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
print("shell2",esperar("propria> ",60),flush=True); snap("4-shell2")
enviar("sair"); time.sleep(5); snap("5-pos-sair")
enviar("echo MARCA-ROOT-2; echo; echo FIMMARCA2")
print("marca2",esperar("\nFIMMARCA2",60),flush=True); snap("6-marca2")
enviar("poweroff"); time.sleep(20)
q.terminate()
