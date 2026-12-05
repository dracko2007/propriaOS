import socket
import sys

s = socket.socket(socket.AF_NETLINK, socket.SOCK_DGRAM, 15)
s.bind((0, 1))
s.settimeout(25)
print("PY-PRONTO", flush=True)
try:
    dados = s.recv(8192)
    print("PY-UEVENT", dados.split(b"\x00")[0], flush=True)
except socket.timeout:
    print("PY-NENHUM", flush=True)
