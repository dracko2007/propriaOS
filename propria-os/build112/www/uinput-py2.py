import fcntl
import os
import struct

UI_SET_EVBIT = 1074025828
UI_SET_KEYBIT = 1074025829
UI_DEV_SETUP = 21763
UI_DEV_CREATE = 21761
UI_DEV_DESTROY = 21762


def tenta(nome, bustipo, via):
    fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
    try:
        fcntl.ioctl(fd, UI_SET_EVBIT, 1)
        fcntl.ioctl(fd, UI_SET_KEYBIT, 225)
        if via == "setup":
            fcntl.ioctl(fd, UI_DEV_SETUP,
                        struct.pack("<HHHH80sI", bustipo, 4399, 1, 1,
                                    b"Propria FN Teste", 0))
        else:
            # uinput_user_dev: name80 + id(8) + ff(4) +
            # absmax/min/fuzz/flat 64*4*4 = 1024 -> 1116
            dev = struct.pack("<80sHHHHI", b"Propria FN Teste",
                              bustipo, 4399, 1, 1, 0)
            dev += bytes(1024)
            os.write(fd, dev)
        fcntl.ioctl(fd, UI_DEV_CREATE, 0)
        print(nome, "CREATE OK")
        fcntl.ioctl(fd, UI_DEV_DESTROY, 0)
    except OSError as e:
        print(nome, "ERRO", e.errno, e.strerror)
    os.close(fd)


tenta("setup BUS_VIRTUAL(6)", 6, "setup")
tenta("setup BUS_USB(3)", 3, "setup")
tenta("legado write BUS_VIRTUAL(6)", 6, "legado")
tenta("legado write BUS_USB(3)", 3, "legado")
