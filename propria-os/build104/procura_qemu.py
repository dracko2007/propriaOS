#!/usr/bin/env python3
# Lista QEMUs vivos cujo cmdline contem o trecho dado (sem matar).
import os
import sys
import time

trecho = sys.argv[1] if len(sys.argv) > 1 else "ser-cw"
for pid in sorted(os.listdir("/proc")):
    if not pid.isdigit():
        continue
    try:
        with open("/proc/%s/cmdline" % pid, "rb") as f:
            cmd = f.read().replace(b"\0", b" ").decode(errors="replace")
        if "qemu-system" not in cmd or trecho not in cmd:
            continue
        st = os.stat("/proc/%s" % pid)
        print(pid, "idade~%ds" % (time.time() - st.st_mtime), cmd[:110])
    except OSError:
        pass
