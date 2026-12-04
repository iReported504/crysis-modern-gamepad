# -*- coding: utf-8 -*-
"""
Writes DXT5 .dds textures, the same format as the original menu textures. ps_controller_image.py
uses save_dds_dxt5(); run on its own, this script converts raw 256x256 BGRA images.

Usage:  python -I dds_texture.py <base> <output folder>
  reads <base>_silhouette.bgra and <base>_lines.bgra
  writes Options_Texture_01.dds (silhouette) and Options_Texture_02.dds (lines)
"""
import os
import struct
import sys

SIZE = 256


def _from565(c):
    return (((c >> 11) & 31) * 255 // 31, ((c >> 5) & 63) * 255 // 63, (c & 31) * 255 // 31)


def _to565(r, g, b):
    return ((r * 31 + 127) // 255) << 11 | ((g * 63 + 127) // 255) << 5 | ((b * 31 + 127) // 255)


def _alpha_block(alphas):
    a0, a1 = max(alphas), min(alphas)
    if a0 == a1:
        return bytes([a0, a1, 0, 0, 0, 0, 0, 0])
    pal = [a0, a1] + [((6 - k) * a0 + (k + 1) * a1) // 7 for k in range(6)]
    bits = 0
    for k, a in enumerate(alphas):
        bits |= min(range(8), key=lambda i: abs(pal[i] - a)) << (3 * k)
    return bytes([a0, a1]) + bits.to_bytes(6, 'little')


def _color_block(px):
    visible = [p for p in px if p[3] > 8] or px
    lum = lambda p: p[0] * 3 + p[1] * 6 + p[2]
    c0 = _to565(*max(visible, key=lum)[:3])
    c1 = _to565(*min(visible, key=lum)[:3])
    if c0 < c1:
        c0, c1 = c1, c0
    if c0 == c1:
        return struct.pack('<HHI', c0, c1, 0)
    p0, p1 = _from565(c0), _from565(c1)
    cols = [p0, p1, tuple((2 * a + b) // 3 for a, b in zip(p0, p1)), tuple((a + 2 * b) // 3 for a, b in zip(p0, p1))]
    idx = 0
    for k, p in enumerate(px):
        idx |= min(range(4), key=lambda i: sum((cols[i][j] - p[j]) ** 2 for j in range(3))) << (2 * k)
    return struct.pack('<HHI', c0, c1, idx)


def save_dds_dxt5(path, rgba, w=SIZE, h=SIZE):
    header = bytearray(128)
    header[0:4] = b'DDS '
    struct.pack_into('<IIIIIII', header, 4, 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x80000, h, w, (w // 4) * (h // 4) * 16, 0, 0)
    struct.pack_into('<II4s', header, 76, 32, 0x4, b'DXT5')
    struct.pack_into('<I', header, 108, 0x1000)
    data = bytearray()
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            px = []
            for k in range(16):
                o = ((by + k // 4) * w + bx + k % 4) * 4
                px.append(tuple(rgba[o:o + 4]))
            data += _alpha_block([p[3] for p in px]) + _color_block(px)
    with open(path, 'wb') as f:
        f.write(bytes(header) + bytes(data))


def bgra_to_rgba(raw):
    out = bytearray(len(raw))
    out[0::4], out[1::4], out[2::4], out[3::4] = raw[2::4], raw[1::4], raw[0::4], raw[3::4]
    return bytes(out)


def main():
    base, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    for name, dds in (('silhouette', 'Options_Texture_01.dds'), ('lines', 'Options_Texture_02.dds')):
        with open('%s_%s.bgra' % (base, name), 'rb') as f:
            raw = f.read()
        if len(raw) != SIZE * SIZE * 4:
            raise SystemExit('Unexpected size: %s_%s.bgra' % (base, name))
        save_dds_dxt5(os.path.join(out_dir, dds), bgra_to_rgba(raw))
        print('  %s' % os.path.join(out_dir, dds))


if __name__ == '__main__':
    main()
