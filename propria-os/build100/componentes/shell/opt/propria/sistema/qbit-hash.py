#!/usr/bin/env python3
# Propria OS: gera o hash de senha do qBittorrent 5.x
# (PBKDF2-HMAC-SHA512, sal de 16 bytes, 100 mil iteracoes, chave de
# 64 bytes, formato @ByteArray(sal:chave) em base64).
# A senha e lida da primeira linha do stdin; o hash sai no stdout.
import base64
import hashlib
import os
import sys

senha = sys.stdin.readline().rstrip("\n")
sal = os.urandom(16)
chave = hashlib.pbkdf2_hmac("sha512", senha.encode("utf-8"), sal, 100000, 64)
print("@ByteArray(%s:%s)" % (base64.b64encode(sal).decode(),
                             base64.b64encode(chave).decode()))
