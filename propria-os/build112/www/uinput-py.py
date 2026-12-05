import fcntl
import os
import struct

UI_SET_EVBIT = 1074025828
UI_SET_KEYBIT = 1074025829
UI_DEV_SETUP = 21763
UI_DEV_CREATE = 21761
UI_DEV_DESTROY = 21762

fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)


def passo(nome, req, arg):
    try:
        if isinstance(arg, bytes):
            fcntl.ioctl(fd, req, arg, True)
        else:
            fcntl.ioctl(fd, req, arg)
        print(nome, "OK")
    except OSError as e:
        print(nome, "ERRO", e.errno, e.strerror)


passo("SET_EVBIT KEY", UI_SET_EVBIT, 1)
passo("SET_KEYBIT 225", UI_SET_KEYBIT, 225)
passo("SET_KEYBIT 30", UI_SET_KEYBIT, 30)
setup = struct.pack("<HHHH80sI", 6, 4399, 1, 1, b"Propria FN Teste", 0)
print("setup len", len(setup))
passo("DEV_SETUP", UI_DEV_SETUP, setup)
passo("DEV_CREATE", UI_DEV_CREATE, 0)
passo("DEV_DESTROY", UI_DEV_DESTROY, 0)
os.close(fd)
