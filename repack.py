#!/usr/bin/env python3
#
# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the updated TWRP for the Galaxy Note 3 out of the official one.

It takes the ramdisk of the official TWRP image, replaces /sbin/fsck.f2fs, and puts the kernel and the device trees of
the ROM in front of it. Everything else stays as TeamWin built it.

Usage: repack.py <official TWRP image> <boot.img of the ROM> <fsck.f2fs> <output image>
  official TWRP image  twrp-3.7.0_9-0-hlte.img
  boot.img of the ROM  from the ROM's zip, or built with "m bootimage"
  fsck.f2fs            statically linked, built with "m fsck.f2fs_ramdisk" and stripped
Writes <output image> and next to it <output image>.tar.md5, the package for Odin. Needs the program xz.
"""
import hashlib
import io
import lzma
import struct
import subprocess
import sys
import tarfile
import zlib

PARTITION = 13631488  # size of the recovery partition in bytes
OPTIONS = (b'console=null androidboot.hardware=qcom androidboot.bootdevice=msm_sdcc.1 user_debug=31 msm_rtb.filter=0x3F '
           b'ehci-hcd.park=3 androidboot.selinux=permissive buildvariant=eng')


def parts(path):
    """Takes a start image apart.

    path: file name. Returns (kernel, ramdisk, device trees, page size).
    """
    d = open(path, 'rb').read()
    assert d[:8] == b'ANDROID!', path + ' is not a start image'
    v = struct.unpack('<10I', d[8:48])
    kernel, ramdisk, second, page, trees = v[0], v[2], v[4], v[7], v[8]

    def up(n):
        """Rounds a size up to whole pages. n: bytes. Returns bytes."""
        return (n + page - 1) // page * page

    a = page
    b = a + up(kernel)
    c = b + up(ramdisk) + up(second)
    return d[a:a + kernel], d[b:b + ramdisk], d[c:c + trees], page


def unpack(d):
    """Decompresses a ramdisk (lzma, xz or gzip).

    d: compressed bytes. Returns the cpio archive.
    """
    if d[:3] == b'\x5d\0\0':
        return lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(d)
    if d[:6] == b'\xfd7zXZ\0':
        return lzma.decompress(d)
    return zlib.decompress(d, 31)


def entries(c):
    """Goes through a "newc" cpio archive.

    c: archive. Yields (header fields as a list of 13 numbers, name, content).
    """
    p = 0
    while True:
        assert c[p:p + 6] in (b'070701', b'070702'), 'no cpio header'
        f = [int(c[p + 6 + i * 8:p + 14 + i * 8], 16) for i in range(13)]
        name = c[p + 110:p + 110 + f[11] - 1].decode()
        q = (p + 110 + f[11] + 3) // 4 * 4
        if name == 'TRAILER!!!':
            return
        yield f, name, c[q:q + f[6]]
        p = (q + f[6] + 3) // 4 * 4


def pack(items):
    """Builds a "newc" cpio archive.

    items: list of (header fields, name, content). Returns bytes.
    """
    o = bytearray()
    for f, name, d in items:
        f = list(f)
        f[6], f[11], f[12] = len(d), len(name) + 1, 0
        o += b'070701' + b''.join(b'%08X' % x for x in f) + name.encode() + b'\0'
        o += b'\0' * (-len(o) % 4) + d
        o += b'\0' * (-len(o) % 4)
    return bytes(o)


def replace(ramdisk, name, content):
    """Replaces one file in a ramdisk and compresses it so that the kernel can read it.

    ramdisk: compressed bytes; name: path without the first slash; content: new bytes. Returns compressed bytes.
    """
    out = [(f, n, content if n == name else d) for f, n, d in entries(unpack(ramdisk))]
    assert any(n == name for _, n, _ in out), name + ' is not in the ramdisk'
    out.append(([0] * 13, 'TRAILER!!!', b''))
    return subprocess.run(['xz', '--check=crc32', '--lzma2=dict=1MiB', '-9e', '-c'], input=pack(out),
                          stdout=subprocess.PIPE, check=True).stdout


def build(kernel, ramdisk, trees, page):
    """Puts a start image together.

    kernel, ramdisk, trees: bytes; page: page size. Returns the image with Samsung's mark at the end.
    """
    def pad(x):
        """Fills up to whole pages. x: bytes. Returns bytes."""
        return x + b'\0' * (-len(x) % page)

    h = hashlib.sha1()
    for x in (kernel, ramdisk, b'', trees):
        h.update(x)
        h.update(struct.pack('<I', len(x)))
    head = b'ANDROID!' + struct.pack('<10I', len(kernel), 0x8000, len(ramdisk), 0x2000000, 0, 0xf00000, 0x1e00000,
                                     page, len(trees), 0)
    head += b'\0' * 16 + OPTIONS.ljust(512, b'\0') + h.digest().ljust(32, b'\0')
    return pad(head) + pad(kernel) + pad(ramdisk) + pad(trees) + b'SEANDROIDENFORCE'


def odin(image, name):
    """Makes the package for Odin: an old-style tar with recovery.img, and its MD5 sum in text behind it.

    image: bytes; name: file name of the tar that is written into the sum's line. Returns bytes.
    """
    o = io.BytesIO()
    with tarfile.open(fileobj=o, mode='w', format=tarfile.USTAR_FORMAT) as t:
        i = tarfile.TarInfo('recovery.img')
        i.size, i.mode = len(image), 0o644
        t.addfile(i, io.BytesIO(image))
    d = o.getvalue()
    return d + ('%s  %s\n' % (hashlib.md5(d).hexdigest(), name)).encode()


def main():
    """See the text at the top."""
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    twrp, boot, fsck, out = sys.argv[1:]
    _, ramdisk, _, page = parts(twrp)
    kernel, _, trees, _ = parts(boot)
    image = build(kernel, replace(ramdisk, 'sbin/fsck.f2fs', open(fsck, 'rb').read()), trees, page)
    if len(image) > PARTITION:
        sys.exit('%d bytes: too big, the partition has %d' % (len(image), PARTITION))
    open(out, 'wb').write(image)
    tar = out + '.tar'
    open(tar + '.md5', 'wb').write(odin(image, tar.replace('\\', '/').split('/')[-1]))
    print('%s: %d bytes, sha256 %s' % (out, len(image), hashlib.sha256(image).hexdigest()))


main()
