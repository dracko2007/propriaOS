import struct
import zlib

f = open("/dev/sdb", "rb")
f.seek(512)
h = f.read(512)
print("GPT sig", h[:8])
c = struct.unpack_from("<I", h, 16)[0]
h2 = bytearray(h)
struct.pack_into("<I", h2, 16, 0)
print("GPT CRCOK", zlib.crc32(bytes(h2[:92])) & 0xFFFFFFFF == c)
print("GPT ultimo", struct.unpack_from("<Q", h, 48)[0])
elba = struct.unpack_from("<Q", h, 72)[0]
ecrc = struct.unpack_from("<I", h, 88)[0]
f.seek(elba * 512)
entries = f.read(128 * 128)
print("GPT ENT-CRCOK", zlib.crc32(entries) & 0xFFFFFFFF == ecrc)
print("GPT part ultimo", struct.unpack_from("<Q", entries, 40)[0])
