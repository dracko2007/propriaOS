#!/usr/bin/env python3
# Servidor DHCP minimo SO PARA O TESTE do Wi-Fi (o live nao tem
# udhcpd - num uso real, quem da DHCP e o roteador do usuario).
# Escuta DISCOVER/REQUEST em wlan1 (o AP falso) e oferece sempre
# 192.168.77.10 com gateway/DNS 192.168.77.1.
import socket
import struct

IFACE = "wlan1"
SRV = "192.168.77.1"
OFERTA = "192.168.77.10"

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
s.setsockopt(socket.SOL_SOCKET, 25, IFACE.encode() + b"\0")
s.bind(("0.0.0.0", 67))
print("dhcp-teste ouvindo em", IFACE, flush=True)
while True:
    data, _addr = s.recvfrom(2048)
    if len(data) < 240:
        continue
    _op, htype, hlen, _hops, xid = struct.unpack("!BBBBI", data[:8])
    chaddr = data[28:44]
    cookie = data[236:240]
    opts = data[240:]
    mtype = None
    i = 0
    while i + 1 < len(opts):
        if opts[i] == 255:
            break
        if opts[i] == 0:
            i += 1
            continue
        if opts[i] == 53:
            mtype = opts[i + 2]
        i += 2 + opts[i + 1]
    if mtype == 1:
        resp = 2  # OFFER
    elif mtype == 3:
        resp = 5  # ACK
    else:
        continue
    pkt = struct.pack("!BBBBIHH", 2, htype, hlen, 0, xid, 0, 0)
    pkt += socket.inet_aton("0.0.0.0")
    pkt += socket.inet_aton(OFERTA)
    pkt += socket.inet_aton(SRV)
    pkt += socket.inet_aton("0.0.0.0")
    pkt += chaddr
    pkt += b"\0" * 64
    pkt += b"\0" * 128
    pkt += cookie
    o = bytes([53, 1, resp])
    o += bytes([54, 4]) + socket.inet_aton(SRV)
    o += bytes([51, 4]) + struct.pack("!I", 3600)
    o += bytes([1, 4]) + socket.inet_aton("255.255.255.0")
    o += bytes([3, 4]) + socket.inet_aton(SRV)
    o += bytes([6, 4]) + socket.inet_aton(SRV)
    o += bytes([28, 4]) + socket.inet_aton("192.168.77.255")
    o += b"\xff"
    s.sendto(pkt + o, ("255.255.255.255", 68))
    print("respondi tipo", resp, flush=True)
