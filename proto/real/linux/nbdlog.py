#!/usr/bin/env python3
"""A user-space stand-in for dm-log-writes: an NBD server that records every request the kernel sends.

The OrbStack 7.2.12 kernel has no dm-log-writes and no dm-flakey (CONFIG_DM_LOG_WRITES / CONFIG_DM_FLAKEY
unset, no modules; `dmsetup targets` = linear, striped, error). It does have nbd.ko. This server exports
a backing image over NBD with NBD_FLAG_SEND_FLUSH | NBD_FLAG_SEND_FUA, so the block layer treats the
device as having a volatile write cache and sends REQ_PREFLUSH as NBD_CMD_FLUSH and REQ_FUA as the FUA
command flag -- the same information dm-log-writes records (WRITE, FLUSH, FUA, and user marks).

Log file format (little endian), one record after another:
  b'W' u8 flags(1=FUA) u64 offset u32 length  <length bytes>
  b'F'                                          a completed flush
  b'M' u32 length <name bytes>                  a mark sent by the workload on the UNIX socket
Requests are handled one at a time and replied to in order, so the log order is completion order: every
write before an 'F' completed before that flush completed.

Usage: nbdlog.py <backing.img> <log> <port> <mark-socket>
"""
import os
import socket
import struct
import sys
import threading

NBDMAGIC, IHAVEOPT = 0x4E42444D41474943, 0x49484156454F5054
REPLY_MAGIC_OPT = 0x0003E889045565A9
REQ_MAGIC, REPLY_MAGIC = 0x25609513, 0x67446698
F_FIXED_NEWSTYLE, F_NO_ZEROES = 1, 2
T_HAS_FLAGS, T_SEND_FLUSH, T_SEND_FUA = 1, 4, 8
OPT_EXPORT_NAME, OPT_ABORT, OPT_INFO, OPT_GO = 1, 2, 6, 7
REP_ACK, REP_INFO, REP_ERR_UNSUP = 1, 3, (1 << 31) + 1
CMD_READ, CMD_WRITE, CMD_DISC, CMD_FLUSH = 0, 1, 2, 3
CMD_FLAG_FUA = 1

img_path, log_path, port, sock_path = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
img = os.open(img_path, os.O_RDWR)
size = os.fstat(img).st_size
log = open(log_path, "ab", buffering=0)
lock = threading.Lock()
counts = {"W": 0, "F": 0, "FUA": 0, "M": 0, "R": 0}
TFLAGS = T_HAS_FLAGS | T_SEND_FLUSH | T_SEND_FUA


def rd(c, n):
    b = bytearray()
    while len(b) < n:
        x = c.recv(n - len(b))
        if not x:
            raise EOFError
        b += x
    return bytes(b)


def opt_reply(c, opt, typ, data=b""):
    c.sendall(struct.pack(">QIII", REPLY_MAGIC_OPT, opt, typ, len(data)) + data)


def handshake(c):
    c.sendall(struct.pack(">QQH", NBDMAGIC, IHAVEOPT, F_FIXED_NEWSTYLE | F_NO_ZEROES))
    cflags = struct.unpack(">I", rd(c, 4))[0]
    while True:
        magic, opt, ln = struct.unpack(">QII", rd(c, 16))
        data = rd(c, ln) if ln else b""
        if opt == OPT_EXPORT_NAME:
            c.sendall(struct.pack(">QH", size, TFLAGS) + (b"" if cflags & F_NO_ZEROES else b"\0" * 124))
            return
        if opt in (OPT_GO, OPT_INFO):
            opt_reply(c, opt, REP_INFO, struct.pack(">HQH", 0, size, TFLAGS))
            opt_reply(c, opt, REP_INFO, struct.pack(">HIII", 3, 512, 4096, 32 << 20))   # block sizes
            opt_reply(c, opt, REP_ACK)
            if opt == OPT_GO:
                return
            continue
        if opt == OPT_ABORT:
            opt_reply(c, opt, REP_ACK)
            raise EOFError
        opt_reply(c, opt, REP_ERR_UNSUP)


def serve(c):
    handshake(c)
    while True:
        magic, flags, typ, handle, off, ln = struct.unpack(">IHHQQI", rd(c, 28))
        assert magic == REQ_MAGIC, hex(magic)
        if typ == CMD_READ:
            data = os.pread(img, ln, off)
            counts["R"] += 1
            c.sendall(struct.pack(">IIQ", REPLY_MAGIC, 0, handle) + data)
        elif typ == CMD_WRITE:
            data = rd(c, ln)
            with lock:
                os.pwrite(img, data, off)
                fua = 1 if flags & CMD_FLAG_FUA else 0
                log.write(b"W" + struct.pack("<BQI", fua, off, ln) + data)
                counts["W"] += 1
                counts["FUA"] += fua
            c.sendall(struct.pack(">IIQ", REPLY_MAGIC, 0, handle))
        elif typ == CMD_FLUSH:
            with lock:
                log.write(b"F")
                counts["F"] += 1
            c.sendall(struct.pack(">IIQ", REPLY_MAGIC, 0, handle))
        elif typ == CMD_DISC:
            return
        else:
            c.sendall(struct.pack(">IIQ", REPLY_MAGIC, 22, handle))       # EINVAL


def marks():
    if os.path.exists(sock_path):
        os.unlink(sock_path)
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.bind(sock_path)
    s.listen(16)
    while True:
        c, _ = s.accept()
        f = c.makefile("rwb", buffering=0)
        for line in f:
            name = line.strip()
            if name == b"__counts__":
                f.write((repr(counts) + "\n").encode())
                continue
            with lock:
                log.write(b"M" + struct.pack("<I", len(name)) + name)
                counts["M"] += 1
            f.write(b"ok\n")
        c.close()


threading.Thread(target=marks, daemon=True).start()
srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv.bind(("127.0.0.1", port))
srv.listen(4)
print("READY", flush=True)
while True:
    conn, _ = srv.accept()
    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    def run(c=conn):
        try:
            serve(c)
        except (EOFError, ConnectionError):
            pass
        finally:
            c.close()
    threading.Thread(target=run, daemon=True).start()
