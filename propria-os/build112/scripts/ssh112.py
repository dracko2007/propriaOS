#!/usr/bin/env python3
# ssh112.py "<comando>" - SSH como nas (senha da instalacao)
# no guest corrente (hostfwd 2225). So leitura/consulta: o
# root mora no Terminal do desktop.
import os
import subprocess
import sys

SENHA = "senhaTeste112"
ask = "/tmp/askpass112.sh"
with open(ask, "w") as f:
    f.write("#!/bin/sh\necho %s\n" % SENHA)
os.chmod(ask, 0o755)
env = dict(os.environ, SSH_ASKPASS=ask,
           SSH_ASKPASS_REQUIRE="force", DISPLAY=":0")
r = subprocess.run(
    ["ssh", "-o", "StrictHostKeyChecking=no",
     "-o", "UserKnownHostsFile=/dev/null",
     "-o", "PreferredAuthentications=password",
     "-o", "PubkeyAuthentication=no",
     "-o", "NumberOfPasswordPrompts=1",
     "-o", "ConnectTimeout=15",
     "-p", "2225", "nas@127.0.0.1", sys.argv[1]],
    capture_output=True, text=True,
    timeout=int(sys.argv[2]) if len(sys.argv) > 2 else 120,
    env=env)
sys.stdout.write(r.stdout)
sys.stderr.write(r.stderr)
sys.exit(r.returncode)
